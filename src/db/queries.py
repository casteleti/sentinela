"""Consultas nomeadas — UNICO ponto de acesso a dados (docs/01-arquitetura.md §1.2).

Usado pelo servidor MCP (src/mcp_server/) E pelo dashboard (src/dashboard/) —
nunca SQL solto em nenhum dos dois. Funcoes de escrita tem prefixo `write_`
(docs/11-dashboard.md §11.5) para permitir checagem estatica simples de que o
dashboard nunca as importa.

Toda funcao recebe uma conexao/cursor psycopg ja aberta (row_factory=dict_row) —
este modulo nao gerencia conexao, so consulta (ver src/db/connection.py).
"""
from __future__ import annotations

import json
from typing import Any, Iterable, Optional

import psycopg

from analysis.taxonomy import validate_tags

Row = dict[str, Any]


# ── Roster (sem RLS) ─────────────────────────────────────────────────────

def list_clients(conn: psycopg.Connection) -> list[Row]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.slug, c.name, c.primary_event, c.target_cpa, c.target_roas,
                   c.ga4_property_id, c.notes, c.created_at,
                   c.metrica_primaria, c.metrica_secundaria_restricao, c.meta_valor_alvo,
                   c.meta_limite_toleravel, c.meta_prazo_dias, c.margem_liquida_pct, c.modo_volume,
                   COALESCE(array_agg(a.id) FILTER (WHERE a.id IS NOT NULL), '{}') AS ad_account_ids
            FROM clients c
            LEFT JOIN ad_accounts a ON a.client_id = c.id
            GROUP BY c.id
            ORDER BY c.name
            """
        )
        return cur.fetchall()


def get_client_by_slug(conn: psycopg.Connection, slug: str) -> Optional[Row]:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM clients WHERE slug = %s", (slug,))
        return cur.fetchone()


def get_ad_accounts(conn: psycopg.Connection, client_id: int) -> list[Row]:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM ad_accounts WHERE client_id = %s ORDER BY id", (client_id,))
        return cur.fetchall()


def resolve_ga4_property_id(conn: psycopg.Connection, ad_account_id: str) -> Optional[str]:
    """COALESCE(ad_accounts.ga4_property_id, clients.ga4_property_id) — doc 05 §5.1b."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(a.ga4_property_id, c.ga4_property_id) AS property_id
            FROM ad_accounts a JOIN clients c ON c.id = a.client_id
            WHERE a.id = %s
            """,
            (ad_account_id,),
        )
        row = cur.fetchone()
        return row["property_id"] if row else None


# ── write_: cadastro (scripts/seed.py, doc 07 §7.2b) ────────────────────

def write_upsert_client(
    conn: psycopg.Connection,
    slug: str,
    name: str,
    primary_event: str = "purchase",
    target_cpa: float | None = None,
    target_roas: float | None = None,
    notes: str | None = None,
    ga4_property_id: str | None = None,
    metrica_primaria: str | None = None,
    metrica_secundaria_restricao: str | None = None,
    meta_valor_alvo: float | None = None,
    meta_limite_toleravel: float | None = None,
    meta_prazo_dias: int | None = None,
    margem_liquida_pct: float | None = None,
    modo_volume: bool | None = None,
    update: bool = False,
) -> Row:
    """Doc 16 SS16.5: campos de meta/margem sao opcionais e aditivos -- cliente
    segue funcionando sem eles (analysis/economics.py declara a limitacao
    explicitamente quando margem_liquida_pct e NULL, nunca silencia)."""
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM clients WHERE slug = %s", (slug,))
        existing = cur.fetchone()
        if existing and not update:
            raise ValueError(f"CLIENT_ALREADY_EXISTS: slug={slug!r} (use update=True)")
        if existing:
            cur.execute(
                """
                UPDATE clients SET name=%s, primary_event=%s,
                       target_cpa=COALESCE(%s, target_cpa), target_roas=COALESCE(%s, target_roas),
                       notes=COALESCE(%s, notes), ga4_property_id=COALESCE(%s, ga4_property_id),
                       metrica_primaria=COALESCE(%s, metrica_primaria),
                       metrica_secundaria_restricao=COALESCE(%s, metrica_secundaria_restricao),
                       meta_valor_alvo=COALESCE(%s, meta_valor_alvo),
                       meta_limite_toleravel=COALESCE(%s, meta_limite_toleravel),
                       meta_prazo_dias=COALESCE(%s, meta_prazo_dias),
                       margem_liquida_pct=COALESCE(%s, margem_liquida_pct),
                       modo_volume=COALESCE(%s, modo_volume)
                WHERE slug = %s RETURNING *
                """,
                (
                    name, primary_event, target_cpa, target_roas, notes, ga4_property_id,
                    metrica_primaria, metrica_secundaria_restricao, meta_valor_alvo,
                    meta_limite_toleravel, meta_prazo_dias, margem_liquida_pct, modo_volume,
                    slug,
                ),
            )
        else:
            cur.execute(
                """
                INSERT INTO clients (
                    slug, name, primary_event, target_cpa, target_roas, notes, ga4_property_id,
                    metrica_primaria, metrica_secundaria_restricao, meta_valor_alvo,
                    meta_limite_toleravel, meta_prazo_dias, margem_liquida_pct,
                    modo_volume
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s, true))
                RETURNING *
                """,
                (
                    slug, name, primary_event, target_cpa, target_roas, notes, ga4_property_id,
                    metrica_primaria, metrica_secundaria_restricao, meta_valor_alvo,
                    meta_limite_toleravel, meta_prazo_dias, margem_liquida_pct, modo_volume,
                ),
            )
        return cur.fetchone()


def write_upsert_ad_account(
    conn: psycopg.Connection,
    ad_account_id: str,
    client_id: int,
    name: str | None = None,
    ga4_property_id: str | None = None,
    platform: str | None = None,
) -> Row:
    """`platform` (doc 16 §16.1, migration 007): 'meta'|'google_ads', aditivo,
    default 'meta' no banco -- so passar quando a conta e de fato Google Ads."""
    if platform is not None and platform not in ("meta", "google_ads"):
        raise ValueError(f"platform invalida: {platform}")
    with conn.cursor() as cur:
        cur.execute("SELECT client_id FROM ad_accounts WHERE id = %s", (ad_account_id,))
        existing = cur.fetchone()
        if existing and existing["client_id"] != client_id:
            raise ValueError(f"AD_ACCOUNT_ALREADY_LINKED: {ad_account_id!r} pertence a outro cliente")
        cur.execute(
            """
            INSERT INTO ad_accounts (id, client_id, name, ga4_property_id, platform)
            VALUES (%s, %s, %s, %s, COALESCE(%s, 'meta'))
            ON CONFLICT (id) DO UPDATE SET name = COALESCE(EXCLUDED.name, ad_accounts.name),
                ga4_property_id = COALESCE(EXCLUDED.ga4_property_id, ad_accounts.ga4_property_id),
                platform = COALESCE(%s, ad_accounts.platform)
            RETURNING *
            """,
            (ad_account_id, client_id, name, ga4_property_id, platform, platform),
        )
        return cur.fetchone()


# ── write_: snapshots e metricas (B2, normalize.py alimenta estas) ──────

def write_upsert_entity_snapshot(conn: psycopg.Connection, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO entity_snapshots
              (client_id, ad_account_id, snapshot_date, entity_type, entity_id, parent_id,
               name, status, effective_status, objective, optimization_goal, bid_strategy,
               daily_budget, lifetime_budget, learning_stage, targeting_summary, extra)
            VALUES (%(client_id)s, %(ad_account_id)s, %(snapshot_date)s, %(entity_type)s, %(entity_id)s,
                    %(parent_id)s, %(name)s, %(status)s, %(effective_status)s, %(objective)s,
                    %(optimization_goal)s, %(bid_strategy)s, %(daily_budget)s, %(lifetime_budget)s,
                    %(learning_stage)s, %(targeting_summary)s, %(extra)s)
            ON CONFLICT (entity_type, entity_id, snapshot_date) DO UPDATE SET
                name = EXCLUDED.name, status = EXCLUDED.status,
                effective_status = EXCLUDED.effective_status, objective = EXCLUDED.objective,
                optimization_goal = EXCLUDED.optimization_goal, bid_strategy = EXCLUDED.bid_strategy,
                daily_budget = EXCLUDED.daily_budget, lifetime_budget = EXCLUDED.lifetime_budget,
                learning_stage = EXCLUDED.learning_stage, targeting_summary = EXCLUDED.targeting_summary,
                extra = EXCLUDED.extra
            """,
            {**row, "targeting_summary": json.dumps(row.get("targeting_summary")) if row.get("targeting_summary") is not None else None,
             "extra": json.dumps(row.get("extra")) if row.get("extra") is not None else None},
        )


def write_upsert_metric_daily(conn: psycopg.Connection, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO metrics_daily
              (client_id, ad_account_id, entity_type, entity_id, date, spend, impressions, reach,
               frequency, clicks, link_clicks, ctr, link_ctr, cpc, cpm, conversions, conversion_value,
               cpa, roas, actions_raw)
            VALUES (%(client_id)s, %(ad_account_id)s, %(entity_type)s, %(entity_id)s, %(date)s,
                    %(spend)s, %(impressions)s, %(reach)s, %(frequency)s, %(clicks)s, %(link_clicks)s,
                    %(ctr)s, %(link_ctr)s, %(cpc)s, %(cpm)s, %(conversions)s, %(conversion_value)s,
                    %(cpa)s, %(roas)s, %(actions_raw)s)
            ON CONFLICT (entity_type, entity_id, date) DO UPDATE SET
                spend=EXCLUDED.spend, impressions=EXCLUDED.impressions, reach=EXCLUDED.reach,
                frequency=EXCLUDED.frequency, clicks=EXCLUDED.clicks, link_clicks=EXCLUDED.link_clicks,
                ctr=EXCLUDED.ctr, link_ctr=EXCLUDED.link_ctr, cpc=EXCLUDED.cpc, cpm=EXCLUDED.cpm,
                conversions=EXCLUDED.conversions, conversion_value=EXCLUDED.conversion_value,
                cpa=EXCLUDED.cpa, roas=EXCLUDED.roas, actions_raw=EXCLUDED.actions_raw,
                collected_at = now()
            """,
            {**row, "actions_raw": json.dumps(row.get("actions_raw")) if row.get("actions_raw") is not None else None},
        )


def get_metrics_series(
    conn: psycopg.Connection, entity_type: str, entity_id: str, metric: str, days: int = 30
) -> list[Row]:
    allowed = {"spend", "impressions", "clicks", "ctr", "cpc", "cpm", "conversions", "cpa", "roas", "frequency"}
    if metric not in allowed:
        raise ValueError(f"metric invalida: {metric}")
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT date, {metric} AS value
            FROM metrics_daily
            WHERE entity_type = %s AND entity_id = %s
              AND date >= CURRENT_DATE - %s::int
            ORDER BY date
            """,
            (entity_type, entity_id, days),
        )
        return cur.fetchall()


def get_entity_snapshots_latest(conn: psycopg.Connection, client_id: int, entity_type: str | None = None) -> list[Row]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (entity_id) *
            FROM entity_snapshots
            WHERE client_id = %s AND (%s::text IS NULL OR entity_type = %s)
            ORDER BY entity_id, snapshot_date DESC
            """,
            (client_id, entity_type, entity_type),
        )
        return cur.fetchall()


def get_entity_snapshots_with_diff(conn: psycopg.Connection, client_id: int, entity_type: str | None = None) -> list[Row]:
    """Ultima foto por entidade + campos-chave da foto anterior, para diff simples
    (doc 11 §11.3, rota /clients/{slug}/snapshots: 'diff simples vs. dia anterior')."""
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH ranked AS (
              SELECT *, ROW_NUMBER() OVER (PARTITION BY entity_id ORDER BY snapshot_date DESC) AS rn
              FROM entity_snapshots
              WHERE client_id = %s AND (%s::text IS NULL OR entity_type = %s)
            )
            SELECT
              curr.*,
              prev.snapshot_date AS prev_snapshot_date,
              prev.status AS prev_status,
              prev.effective_status AS prev_effective_status,
              prev.daily_budget AS prev_daily_budget,
              prev.lifetime_budget AS prev_lifetime_budget
            FROM ranked curr
            LEFT JOIN ranked prev ON prev.entity_id = curr.entity_id AND prev.rn = 2
            WHERE curr.rn = 1
            ORDER BY curr.entity_type, curr.name
            """,
            (client_id, entity_type, entity_type),
        )
        return cur.fetchall()


def get_structural_changes(conn: psycopg.Connection, client_id: int, entity_type: str | None = None) -> list[Row]:
    """Doc 16 §16.12 (guardrail GR-14, changelog): mesmo dado de
    get_entity_snapshots_with_diff, mas filtrado só para entidades onde
    status/effective_status/budget de fato mudou entre a última e a
    penúltima foto -- e exposto como tool MCP (B4), não só na rota do
    dashboard. Nunca é "rollback" real (o agente não escreve na Meta,
    CLAUDE.md regra 1) -- é visibilidade do que mudou na conta desde a
    última coleta, para citar como evidência num diagnóstico."""
    rows = get_entity_snapshots_with_diff(conn, client_id, entity_type)
    changed = [
        r for r in rows
        if r["prev_snapshot_date"] is not None
        and (
            r["status"] != r["prev_status"]
            or r["effective_status"] != r["prev_effective_status"]
            or r["daily_budget"] != r["prev_daily_budget"]
            or r["lifetime_budget"] != r["prev_lifetime_budget"]
        )
    ]
    return changed


# ── write_: diagnosticos e recomendacoes (C1/C2) ────────────────────────

CONFIDENCE_LEVELS = ("alto", "medio", "baixo")


def write_save_diagnosis(
    conn: psycopg.Connection,
    client_id: int,
    ad_account_id: str,
    audit_run_id: str,
    check_id: str,
    severity: str,
    finding: str,
    evidence: dict[str, Any],
    entity_type: str | None = None,
    entity_id: str | None = None,
    confidence: str | None = None,
) -> int:
    """`entity_type`/`entity_id` (doc 16 §16.6 item 4): nullable -- preencher
    quando o achado é sobre uma entidade específica (campaign/adset/ad), não
    a conta inteira. Base do guardrail "uma variável por vez" em
    `get_open_recommendations_for_entity`. `confidence` (GR-18, doc 16 §16.12):
    nullable, não substitui a evidência numérica obrigatória (regra 3)."""
    if severity not in ("info", "atencao", "critico"):
        raise ValueError(f"severity invalida: {severity}")
    if entity_type is not None and entity_type not in ("account", "campaign", "adset", "ad"):
        raise ValueError(f"entity_type invalido: {entity_type}")
    if confidence is not None and confidence not in CONFIDENCE_LEVELS:
        raise ValueError(f"confidence invalida: {confidence} (validos: {CONFIDENCE_LEVELS})")
    required_evidence_keys = {"metric", "period", "value"}
    if not required_evidence_keys.issubset(evidence.keys()):
        raise ValueError(f"evidence incompleta: exige {required_evidence_keys}")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding,
                                    evidence, entity_type, entity_id, confidence)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
            """,
            (client_id, ad_account_id, audit_run_id, check_id, severity, finding, json.dumps(evidence),
             entity_type, entity_id, confidence),
        )
        return cur.fetchone()["id"]


def write_save_recommendation(
    conn: psycopg.Connection,
    client_id: int,
    ad_account_id: str,
    audit_run_id: str,
    title: str,
    rationale: str,
    hypothesis: str,
    impact: int,
    effort: int,
    risk: int,
    remeasure_after_days: int,
    diagnosis_ids: Iterable[int],
    confidence: str | None = None,
) -> int:
    """`confidence` (GR-18, doc 16 §16.12): nullable, mesma semântica de
    `write_save_diagnosis`."""
    if not hypothesis.strip():
        raise ValueError("hypothesis vazia")
    for v, name in ((impact, "impact"), (effort, "effort"), (risk, "risk")):
        if not (1 <= v <= 5):
            raise ValueError(f"{name} fora do intervalo 1-5: {v}")
    if confidence is not None and confidence not in CONFIDENCE_LEVELS:
        raise ValueError(f"confidence invalida: {confidence} (validos: {CONFIDENCE_LEVELS})")
    # priority_score calculado aqui, nunca aceito como parametro do modelo (doc 02 C2)
    priority_score = impact * (6 - effort) * (6 - risk)
    diagnosis_ids = list(diagnosis_ids)
    if not diagnosis_ids:
        raise ValueError("recommendation_diagnoses nao pode ser vazio (doc 04 SYN-02)")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO recommendations
              (client_id, ad_account_id, audit_run_id, title, rationale, hypothesis,
               impact, effort, risk, priority_score, remeasure_after_days, confidence)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
            """,
            (client_id, ad_account_id, audit_run_id, title, rationale, hypothesis,
             impact, effort, risk, priority_score, remeasure_after_days, confidence),
        )
        rec_id = cur.fetchone()["id"]
        for diag_id in diagnosis_ids:
            cur.execute(
                "INSERT INTO recommendation_diagnoses (recommendation_id, diagnosis_id, client_id) VALUES (%s, %s, %s)",
                (rec_id, diag_id, client_id),
            )
        return rec_id


def get_diagnosis_entities(conn: psycopg.Connection, client_id: int, diagnosis_ids: Iterable[int]) -> list[Row]:
    """Doc 16 §16.6 item 4: entity_type/entity_id (quando preenchidos) dos
    diagnosis_ids informados -- usado por save_recommendation para checar
    conflito antes/depois de salvar."""
    diagnosis_ids = list(diagnosis_ids)
    if not diagnosis_ids:
        return []
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, entity_type, entity_id FROM diagnoses "
            "WHERE client_id = %s AND id = ANY(%s) AND entity_id IS NOT NULL",
            (client_id, diagnosis_ids),
        )
        return cur.fetchall()


def get_open_recommendations_for_entity(
    conn: psycopg.Connection, client_id: int, entity_type: str, entity_id: str
) -> list[Row]:
    """Doc 16 §16.6 item 4 / GR-08 ("uma variável por vez"): recomendações
    com status='proposta' (ainda não decididas) que já tocam a mesma
    entidade, via diagnoses.entity_id -> recommendation_diagnoses. Usado por
    save_recommendation para sinalizar conflito ao operador -- nunca bloqueia
    o salvamento, só avisa (doc 16: "sinaliza o conflito ao apresentar ao
    operador, em vez de deixar passar silenciosamente")."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT r.id, r.title, r.status, r.created_at
            FROM recommendations r
            JOIN recommendation_diagnoses rd ON rd.recommendation_id = r.id
            JOIN diagnoses d ON d.id = rd.diagnosis_id
            WHERE r.client_id = %s AND r.status = 'proposta'
              AND d.entity_type = %s AND d.entity_id = %s
            ORDER BY r.created_at
            """,
            (client_id, entity_type, entity_id),
        )
        return cur.fetchall()


# ── write_: decisoes e execucoes (C3/C4) ────────────────────────────────

def write_log_decision(
    conn: psycopg.Connection, recommendation_id: int, client_id: int, decision: str, decided_by: str, reason: str
) -> int:
    if decision not in ("aprovada", "rejeitada", "adiada"):
        raise ValueError(f"decision invalida: {decision}")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO decisions (recommendation_id, client_id, decision, decided_by, reason)
            VALUES (%s, %s, %s, %s, %s) RETURNING id
            """,
            (recommendation_id, client_id, decision, decided_by, reason),
        )
        decision_id = cur.fetchone()["id"]
        cur.execute("UPDATE recommendations SET status = %s WHERE id = %s", (decision, recommendation_id))
        return decision_id


def write_log_execution(
    conn: psycopg.Connection,
    recommendation_id: int,
    client_id: int,
    executed_by: str,
    executed_at: str,
    notes: str | None,
    remeasure_after_days: int,
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO executions (recommendation_id, client_id, executed_by, executed_at, notes, remeasure_on)
            VALUES (%s, %s, %s, %s, %s, (%s::timestamp + (%s || ' days')::interval)::date) RETURNING id
            """,
            (recommendation_id, client_id, executed_by, executed_at, notes, executed_at, remeasure_after_days),
        )
        exec_id = cur.fetchone()["id"]
        cur.execute("UPDATE recommendations SET status = 'executada' WHERE id = %s", (recommendation_id,))
        return exec_id


def write_save_learning(
    conn: psycopg.Connection,
    scope: str,
    statement: str,
    epistemic_status: str,
    revalidate_after: str,
    client_id: int | None = None,
    evidence_refs: list[int] | None = None,
    tags: dict[str, str] | None = None,
) -> int:
    """`tags` (doc 16 SS16.7): vocabulario controlado, coluna propria
    (`learnings.tags`, migration 004) -- NAO reaproveita `evidence_refs`, que
    tem contrato documentado como list[int] de recommendation_id (doc 02/03);
    misturar os dois quebraria esse contrato para leitores existentes."""
    if scope not in ("cliente", "geral"):
        raise ValueError(f"scope invalido: {scope}")
    if scope == "cliente" and client_id is None:
        raise ValueError("scope=cliente exige client_id")
    if scope == "geral" and client_id is not None:
        raise ValueError("scope=geral exige client_id NULL")
    tag_errors = validate_tags(tags)
    if tag_errors:
        raise ValueError(f"TAGS_INVALIDAS: {'; '.join(tag_errors)}")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO learnings (scope, client_id, statement, epistemic_status, evidence_refs, revalidate_after, tags)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
            """,
            (
                scope, client_id, statement, epistemic_status,
                json.dumps(evidence_refs or []), revalidate_after,
                json.dumps(tags) if tags else None,
            ),
        )
        return cur.fetchone()["id"]


# ── Historico (C6) ───────────────────────────────────────────────────────

def query_history(
    conn: psycopg.Connection, kind: str, client_id: int, status: str | None = None, since: str | None = None
) -> list[Row]:
    table = {
        "diagnoses": "diagnoses",
        "recommendations": "recommendations",
        "decisions": "decisions",
        "learnings": "learnings",
        "executions": "executions",
    }.get(kind)
    if table is None:
        raise ValueError(f"kind invalido: {kind}")
    with conn.cursor() as cur:
        if table == "learnings":
            cur.execute(
                "SELECT * FROM learnings WHERE (client_id = %s OR client_id IS NULL) ORDER BY created_at DESC",
                (client_id,),
            )
        elif table == "decisions":
            cur.execute(
                """
                SELECT d.* FROM decisions d
                JOIN recommendations r ON r.id = d.recommendation_id
                WHERE r.client_id = %s ORDER BY d.decided_at DESC
                """,
                (client_id,),
            )
        elif table == "executions":
            cur.execute(
                """
                SELECT e.* FROM executions e
                JOIN recommendations r ON r.id = e.recommendation_id
                WHERE r.client_id = %s ORDER BY e.executed_at DESC
                """,
                (client_id,),
            )
        else:
            clauses = ["client_id = %s"]
            params: list[Any] = [client_id]
            if status:
                clauses.append("status = %s")
                params.append(status)
            if since:
                clauses.append("created_at >= %s")
                params.append(since)
            cur.execute(f"SELECT * FROM {table} WHERE {' AND '.join(clauses)} ORDER BY created_at DESC", params)
        return cur.fetchall()


def get_audit_detail(conn: psycopg.Connection, client_id: int, audit_run_id: str) -> dict[str, list[Row]]:
    """Visao consolidada de uma auditoria (doc 11 §11.3, rota
    /clients/{slug}/audits/{audit_run_id}): diagnosticos + recomendacoes + decisoes
    + execucoes ligadas ao mesmo audit_run_id."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM diagnoses WHERE client_id = %s AND audit_run_id = %s::uuid "
            "ORDER BY (severity = 'critico') DESC, (severity = 'atencao') DESC, created_at",
            (client_id, audit_run_id),
        )
        diagnoses = cur.fetchall()

        cur.execute(
            "SELECT * FROM recommendations WHERE client_id = %s AND audit_run_id = %s::uuid "
            "ORDER BY priority_score DESC",
            (client_id, audit_run_id),
        )
        recommendations = cur.fetchall()

        rec_ids = [r["id"] for r in recommendations]
        decisions: list[Row] = []
        executions: list[Row] = []
        if rec_ids:
            cur.execute(
                "SELECT * FROM decisions WHERE recommendation_id = ANY(%s) ORDER BY decided_at", (rec_ids,)
            )
            decisions = cur.fetchall()
            cur.execute(
                "SELECT * FROM executions WHERE recommendation_id = ANY(%s) ORDER BY executed_at", (rec_ids,)
            )
            executions = cur.fetchall()

    return {"diagnoses": diagnoses, "recommendations": recommendations, "decisions": decisions, "executions": executions}


def pending_recommendations_count(conn: psycopg.Connection, client_id: int) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS n FROM recommendations WHERE client_id = %s AND status = 'proposta'", (client_id,)
        )
        return cur.fetchone()["n"]


def pending_remeasurements(conn: psycopg.Connection, client_id: int) -> list[Row]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT e.* FROM executions e
            JOIN recommendations r ON r.id = e.recommendation_id
            WHERE r.client_id = %s AND e.remeasure_on <= CURRENT_DATE AND e.outcome IS NULL
            """,
            (client_id,),
        )
        return cur.fetchall()


def get_home_summary(conn: psycopg.Connection) -> Row:
    """Agregados cross-cliente para os stat tiles da home do dashboard (doc 11
    §11.3, rota /) — sentinela_dashboard ve todos os clientes por design
    (BYPASSRLS, doc 03 §3.3), entao isto e so agregacao, nunca dado individual
    fora de contexto."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM clients")
        clients_count = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) AS n FROM ad_accounts")
        ad_accounts_count = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(DISTINCT (entity_type, entity_id, snapshot_date)) AS n FROM entity_snapshots")
        snapshots_count = cur.fetchone()["n"]
        cur.execute("SELECT MAX(snapshot_date) AS d FROM entity_snapshots")
        last_snapshot_date = cur.fetchone()["d"]
        cur.execute("SELECT COUNT(*) AS n, COUNT(*) FILTER (WHERE severity = 'critico') AS critico FROM diagnoses")
        diag_row = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n, COUNT(*) FILTER (WHERE status = 'proposta') AS pendentes FROM recommendations")
        rec_row = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM executions")
        executions_count = cur.fetchone()["n"]
        cur.execute("SELECT MAX(executed_at) AS d FROM executions")
        last_execution_at = cur.fetchone()["d"]
    return {
        "clients_count": clients_count,
        "ad_accounts_count": ad_accounts_count,
        "snapshots_count": snapshots_count,
        "last_snapshot_date": last_snapshot_date,
        "diagnoses_count": diag_row["n"],
        "diagnoses_critico": diag_row["critico"],
        "recommendations_count": rec_row["n"],
        "recommendations_pendentes": rec_row["pendentes"],
        "executions_count": executions_count,
        "last_execution_at": last_execution_at,
    }


# ── Benchmarks (C7) — via funcao SECURITY DEFINER, doc 03 §3.3 ─────────

def get_benchmarks(conn: psycopg.Connection, metric: str, objective: str, period: str) -> Row:
    with conn.cursor() as cur:
        try:
            cur.execute("SELECT * FROM get_benchmarks_agg(%s, %s, %s)", (metric, objective, period))
        except psycopg.errors.RaiseException as exc:
            return {"ok": False, "error": {"code": "INSUFFICIENT_N", "message": str(exc), "retryable": False}}
        row = cur.fetchone()
        return {"ok": True, "data": row}


# ── write_: ga4_metrics_daily (doc 05 §5.2, migration 002 -- tabela existia
# desde o MVP mas nunca teve funcao de escrita ate esta rodada) ────────────

def write_upsert_ga4_metric_daily(conn: psycopg.Connection, row: dict[str, Any]) -> None:
    """UNIQUE NULLS NOT DISTINCT (property_id, date, campaign_name, source,
    medium) -- upsert idempotente, mesmo padrao de write_upsert_metric_daily
    (doc 03 §3.2b). `row` exige client_id, property_id, date; demais campos
    (campaign_name/source/medium/sessions/key_events/revenue) opcionais."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO ga4_metrics_daily
              (client_id, property_id, date, campaign_name, source, medium, sessions, key_events, revenue)
            VALUES (%(client_id)s, %(property_id)s, %(date)s, %(campaign_name)s, %(source)s, %(medium)s,
                    %(sessions)s, %(key_events)s, %(revenue)s)
            ON CONFLICT (property_id, date, campaign_name, source, medium) DO UPDATE SET
                sessions = EXCLUDED.sessions, key_events = EXCLUDED.key_events,
                revenue = EXCLUDED.revenue, collected_at = now()
            """,
            {
                "client_id": row["client_id"],
                "property_id": row["property_id"],
                "date": row["date"],
                "campaign_name": row.get("campaign_name"),
                "source": row.get("source"),
                "medium": row.get("medium"),
                "sessions": row.get("sessions"),
                "key_events": row.get("key_events"),
                "revenue": row.get("revenue"),
            },
        )


def get_ga4_metrics_series(
    conn: psycopg.Connection, client_id: int, since: str | None = None, until: str | None = None
) -> list[Row]:
    with conn.cursor() as cur:
        clauses = ["client_id = %s"]
        params: list[Any] = [client_id]
        if since:
            clauses.append("date >= %s")
            params.append(since)
        if until:
            clauses.append("date <= %s")
            params.append(until)
        cur.execute(
            f"SELECT * FROM ga4_metrics_daily WHERE {' AND '.join(clauses)} ORDER BY date, campaign_name",
            params,
        )
        return cur.fetchall()


# ── client_events (doc 16 §16.11 item 2, GR-19) ─────────────────────────

CLIENT_EVENT_TIPOS = ("feriado", "mudanca_politica", "promocao_concorrente", "outro")


def write_add_client_event(
    conn: psycopg.Connection, client_id: int, event_date: str, tipo: str, descricao: str
) -> int:
    if tipo not in CLIENT_EVENT_TIPOS:
        raise ValueError(f"tipo invalido: {tipo} (validos: {CLIENT_EVENT_TIPOS})")
    if not descricao.strip():
        raise ValueError("descricao vazia")
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO client_events (client_id, event_date, tipo, descricao) VALUES (%s,%s,%s,%s) RETURNING id",
            (client_id, event_date, tipo, descricao),
        )
        return cur.fetchone()["id"]


def get_client_events(
    conn: psycopg.Connection, client_id: int, since: str | None = None, until: str | None = None
) -> list[Row]:
    with conn.cursor() as cur:
        clauses = ["client_id = %s"]
        params: list[Any] = [client_id]
        if since:
            clauses.append("event_date >= %s")
            params.append(since)
        if until:
            clauses.append("event_date <= %s")
            params.append(until)
        cur.execute(f"SELECT * FROM client_events WHERE {' AND '.join(clauses)} ORDER BY event_date DESC", params)
        return cur.fetchall()


# ── tool_logs (G5, doc 07 §7.3) ──────────────────────────────────────────

def log_tool_call_start(
    conn: psycopg.Connection, session_id: str, client_id: int | None, tool_name: str, params_redacted: dict[str, Any]
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO tool_logs (session_id, client_id, tool_name, params_redacted, status)
            VALUES (%s, %s, %s, %s, NULL) RETURNING id
            """,
            (session_id, client_id, tool_name, json.dumps(params_redacted)),
        )
        return cur.fetchone()["id"]


def log_tool_call_end(
    conn: psycopg.Connection, log_id: int, status: str, duration_ms: int, items_returned: int | None
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE tool_logs SET status=%s, duration_ms=%s, items_returned=%s WHERE id=%s",
            (status, duration_ms, items_returned, log_id),
        )


def get_tool_logs(conn: psycopg.Connection, client_id: int | None = None, status: str | None = None, limit: int = 200) -> list[Row]:
    clauses = []
    params: list[Any] = []
    if client_id is not None:
        clauses.append("client_id = %s")
        params.append(client_id)
    if status:
        clauses.append("status = %s")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM tool_logs {where} ORDER BY called_at DESC LIMIT %s", (*params, limit))
        return cur.fetchall()

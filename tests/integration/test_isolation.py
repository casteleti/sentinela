"""docs/09-testes.md — RLS por client_id (garantia primaria, doc 03 §3.3).

Precisa de Postgres local rodando com as migrations aplicadas (DATABASE_URL_MCP).
Cria e limpa seus proprios dados de teste (clients com slug prefixado `_test_iso_`).
"""
import os
import uuid

import psycopg
import pytest
from psycopg.rows import dict_row

from db import queries as q

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL_MCP"), reason="Postgres local nao configurado")


@pytest.fixture
def two_clients():
    dsn = os.environ["DATABASE_URL_MIGRATE"]
    conn = psycopg.connect(dsn, row_factory=dict_row, autocommit=True)
    slug_a, slug_b = f"_test_iso_a_{uuid.uuid4().hex[:6]}", f"_test_iso_b_{uuid.uuid4().hex[:6]}"
    with conn.cursor() as cur:
        cur.execute("INSERT INTO clients (slug, name) VALUES (%s,'A'),(%s,'B') RETURNING id, slug", (slug_a, slug_b))
        rows = cur.fetchall()
        ids = {r["slug"]: r["id"] for r in rows}
        cur.execute("INSERT INTO ad_accounts (id, client_id) VALUES (%s,%s),(%s,%s)",
                     (f"act_{ids[slug_a]}01", ids[slug_a], f"act_{ids[slug_b]}01", ids[slug_b]))
    yield ids[slug_a], ids[slug_b]
    with conn.cursor() as cur:
        cur.execute("DELETE FROM recommendation_diagnoses WHERE client_id IN (%s,%s)", (ids[slug_a], ids[slug_b]))
        cur.execute("DELETE FROM recommendations WHERE client_id IN (%s,%s)", (ids[slug_a], ids[slug_b]))
        cur.execute("DELETE FROM diagnoses WHERE client_id IN (%s,%s)", (ids[slug_a], ids[slug_b]))
        cur.execute("DELETE FROM ad_accounts WHERE client_id IN (%s,%s)", (ids[slug_a], ids[slug_b]))
        cur.execute("DELETE FROM clients WHERE id IN (%s,%s)", (ids[slug_a], ids[slug_b]))
    conn.close()


def _mcp_conn() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL_MCP"], row_factory=dict_row, autocommit=True)


def test_rls_blocks_cross_client_read(two_clients):
    client_a, client_b = two_clients
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        cur.execute(
            "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence) "
            "VALUES (%s, %s, gen_random_uuid(), 'T', 'info', 'a', '{}')",
            (client_a, f"act_{client_a}01"),
        )

        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_b),))
        cur.execute(
            "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence) "
            "VALUES (%s, %s, gen_random_uuid(), 'T', 'info', 'b', '{}')",
            (client_b, f"act_{client_b}01"),
        )

        # sessao volta a ser a do cliente A: nao pode ver a linha do cliente B
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        cur.execute("SELECT client_id, finding FROM diagnoses WHERE client_id IN (%s,%s)", (client_a, client_b))
        rows = cur.fetchall()
    conn.close()
    assert len(rows) == 1
    assert rows[0]["client_id"] == client_a
    assert rows[0]["finding"] == "a"


def test_rls_join_does_not_leak(two_clients):
    """Caso mais facil de vazar isolamento sem perceber: JOIN entre tabelas com RLS."""
    client_a, client_b = two_clients
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        cur.execute(
            "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence) "
            "VALUES (%s, %s, gen_random_uuid(), 'T', 'info', 'a', '{}') RETURNING id",
            (client_a, f"act_{client_a}01"),
        )
        diag_a = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO recommendations (client_id, ad_account_id, audit_run_id, title, rationale, hypothesis, "
            "impact, effort, risk, priority_score) VALUES (%s,%s,gen_random_uuid(),'t','r','h',3,3,3,27) RETURNING id",
            (client_a, f"act_{client_a}01"),
        )
        rec_a = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO recommendation_diagnoses (recommendation_id, diagnosis_id, client_id) VALUES (%s,%s,%s)",
            (rec_a, diag_a, client_a),
        )

        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_b),))
        cur.execute(
            "SELECT r.* FROM recommendations r JOIN recommendation_diagnoses rd ON rd.recommendation_id = r.id "
            "WHERE r.id = %s", (rec_a,),
        )
        leaked = cur.fetchall()
    conn.close()
    assert leaked == [], "JOIN vazou dado do cliente A para a sessao do cliente B"


def test_learnings_geral_visible_regardless_of_active_client(two_clients):
    client_a, client_b = two_clients
    statement = f"aprendizado geral de teste {uuid.uuid4().hex[:8]}"
    conn = _mcp_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO learnings (scope, client_id, statement, epistemic_status, revalidate_after) "
                "VALUES ('geral', NULL, %s, 'hipotese', CURRENT_DATE + 30) RETURNING id",
                (statement,),
            )
            learning_id = cur.fetchone()["id"]
            cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
            cur.execute("SELECT COUNT(*) AS n FROM learnings WHERE id = %s", (learning_id,))
            n = cur.fetchone()["n"]
    finally:
        conn.close()
        # DELETE exige superusuario: sentinela_mcp so tem SELECT/INSERT/UPDATE (doc 03 §3.3)
        admin = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], autocommit=True)
        with admin.cursor() as cur:
            cur.execute("DELETE FROM learnings WHERE statement = %s", (statement,))
        admin.close()
    assert n == 1


def test_get_benchmarks_agg_rejects_below_n_floor(two_clients):
    conn = _mcp_conn()
    with conn.cursor() as cur, pytest.raises(psycopg.errors.RaiseException, match="INSUFFICIENT_N"):
        cur.execute("SELECT * FROM get_benchmarks_agg('cpa', 'OUTCOME_SALES', 'last_30d')")
    conn.close()


@pytest.fixture
def five_clients_with_campaign_metrics():
    """5 clientes distintos, cada um com 1 campanha + 1 linha de metrics_daily —
    piso n>=5 satisfeito. `spend` é parametrizável por chamador via closure para
    testar a regra de dominância (doc 02 C7 / doc 03 §3.3)."""
    dsn = os.environ["DATABASE_URL_MIGRATE"]
    conn = psycopg.connect(dsn, row_factory=dict_row, autocommit=True)
    objective = f"_TEST_OBJ_{uuid.uuid4().hex[:8]}"  # objective unico isola do resto do banco
    client_ids: list[int] = []

    def _seed(spends: list[float]):
        with conn.cursor() as cur:
            for i, spend in enumerate(spends):
                slug = f"_test_bench_{uuid.uuid4().hex[:6]}"
                cur.execute("INSERT INTO clients (slug, name) VALUES (%s, %s) RETURNING id", (slug, slug))
                cid = cur.fetchone()["id"]
                client_ids.append(cid)
                acct = f"act_{cid}b"
                cur.execute("INSERT INTO ad_accounts (id, client_id) VALUES (%s, %s)", (acct, cid))
                entity_id = f"camp_{cid}"
                cur.execute(
                    "INSERT INTO entity_snapshots (client_id, ad_account_id, snapshot_date, entity_type, "
                    "entity_id, objective) VALUES (%s, %s, CURRENT_DATE, 'campaign', %s, %s)",
                    (cid, acct, entity_id, objective),
                )
                cur.execute(
                    "INSERT INTO metrics_daily (client_id, ad_account_id, entity_type, entity_id, date, spend, cpa) "
                    "VALUES (%s, %s, 'campaign', %s, CURRENT_DATE, %s, %s)",
                    (cid, acct, entity_id, spend, 20.0 + i),
                )
        return client_ids

    yield _seed, objective
    with conn.cursor() as cur:
        if client_ids:
            cur.execute("DELETE FROM metrics_daily WHERE client_id = ANY(%s)", (client_ids,))
            cur.execute("DELETE FROM entity_snapshots WHERE client_id = ANY(%s)", (client_ids,))
            cur.execute("DELETE FROM ad_accounts WHERE client_id = ANY(%s)", (client_ids,))
            cur.execute("DELETE FROM clients WHERE id = ANY(%s)", (client_ids,))
    conn.close()


def test_get_benchmarks_agg_rejects_dominance_over_50pct(five_clients_with_campaign_metrics):
    """Doc 02 C7: 1 client_id com >50% do spend do grupo -> recusa mesmo com n>=5."""
    seed, objective = five_clients_with_campaign_metrics
    # 1 cliente domina (600) frente a 4 outros pequenos (50 cada) -> 600/(600+200) = 75%
    seed([600, 50, 50, 50, 50])
    conn = _mcp_conn()
    with conn.cursor() as cur, pytest.raises(psycopg.errors.RaiseException, match="dominancia"):
        cur.execute("SELECT * FROM get_benchmarks_agg('cpa', %s, 'last_30d')", (objective,))
    conn.close()


def test_get_benchmarks_agg_accepts_balanced_group_and_hides_client_id(five_clients_with_campaign_metrics):
    """n>=5 e nenhum cliente domina -> retorna agregado, nunca client_id."""
    seed, objective = five_clients_with_campaign_metrics
    seed([100, 110, 90, 105, 95])  # nenhum passa de 50% do total
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM get_benchmarks_agg('cpa', %s, 'last_30d')", (objective,))
        row = cur.fetchone()
    conn.close()
    assert row["n"] == 5
    assert row["mediana"] is not None
    assert "client_id" not in row  # garantia doc 03 §3.3: nunca coluna identificadora


def test_get_structural_changes_isolation(two_clients):
    """Doc 16 §16.12 (get_structural_changes, tool B4) -- CLAUDE.md exige teste
    de isolamento para toda query nova que toca tabela com client_id. Mesmo se
    o codigo da aplicacao passar o client_id errado (sessao/pool mal
    gerenciado), RLS bloqueia -- nao deve depender só do WHERE client_id=%s
    da query."""
    client_a, client_b = two_clients
    conn = _mcp_conn()
    with conn.cursor() as cur:
        for client_id in (client_a, client_b):
            cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
            for i, status in enumerate(("ACTIVE", "PAUSED")):
                cur.execute(
                    "INSERT INTO entity_snapshots (client_id, ad_account_id, snapshot_date, entity_type, "
                    "entity_id, name, status, effective_status) VALUES (%s,%s,%s,'campaign',%s,%s,%s,%s)",
                    (client_id, f"act_{client_id}01", f"2026-08-{10+i:02d}", f"camp_{client_id}", "c", status, status),
                )

        # Sessao ativa e do cliente A, mas o codigo (por bug) pede client_id=B.
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        leaked = q.get_structural_changes(conn, client_b)
        assert leaked == [], "RLS deveria bloquear get_structural_changes com client_id de outra sessao"

        # Caminho normal: sessao e client_id batem, muda de ACTIVE -> PAUSED e aparece.
        changes_a = q.get_structural_changes(conn, client_a)
        assert len(changes_a) == 1
        assert changes_a[0]["status"] == "PAUSED"
        assert changes_a[0]["prev_status"] == "ACTIVE"
    conn.close()
    # sentinela_mcp nao tem DELETE em entity_snapshots (so SELECT/INSERT/UPDATE,
    # migration 001) -- limpeza precisa da role de migracao, mesmo padrao das
    # outras fixtures deste arquivo.
    cleanup = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    with cleanup.cursor() as cur:
        cur.execute("DELETE FROM entity_snapshots WHERE client_id IN (%s,%s)", (client_a, client_b))
    cleanup.close()


def test_get_open_recommendations_for_entity_isolation(two_clients):
    """Doc 16 §16.6 item 4 / GR-08 -- mesmo entity_id (colisao proposital entre
    contas de clientes diferentes) nao pode vazar recomendacao de um cliente
    para o guardrail de outro."""
    client_a, client_b = two_clients
    conn = _mcp_conn()
    rec_ids = {}
    with conn.cursor() as cur:
        for client_id in (client_a, client_b):
            cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
            cur.execute(
                "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, "
                "evidence, entity_type, entity_id) VALUES (%s,%s,gen_random_uuid(),'STR-01','atencao','x','{}', "
                "'campaign','camp_shared') RETURNING id",
                (client_id, f"act_{client_id}01"),
            )
            diag_id = cur.fetchone()["id"]
            cur.execute(
                "INSERT INTO recommendations (client_id, ad_account_id, audit_run_id, title, rationale, "
                "hypothesis, impact, effort, risk, priority_score, remeasure_after_days) "
                "VALUES (%s,%s,gen_random_uuid(),'t','r','h',3,3,3,27,14) RETURNING id",
                (client_id, f"act_{client_id}01"),
            )
            rec_id = cur.fetchone()["id"]
            rec_ids[client_id] = rec_id
            cur.execute(
                "INSERT INTO recommendation_diagnoses (recommendation_id, diagnosis_id, client_id) VALUES (%s,%s,%s)",
                (rec_id, diag_id, client_id),
            )

        # Sessao do cliente A nao pode ver a recomendacao de B, mesmo com entity_id identico.
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        matches_a = q.get_open_recommendations_for_entity(conn, client_a, "campaign", "camp_shared")
        assert [r["id"] for r in matches_a] == [rec_ids[client_a]]

        # Pedido com client_id de B na sessao de A: RLS bloqueia, nao so o WHERE client_id=%s.
        leaked = q.get_open_recommendations_for_entity(conn, client_b, "campaign", "camp_shared")
        assert leaked == []
    conn.close()
    cleanup = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    with cleanup.cursor() as cur:
        cur.execute("DELETE FROM recommendation_diagnoses WHERE client_id IN (%s,%s)", (client_a, client_b))
        cur.execute("DELETE FROM recommendations WHERE client_id IN (%s,%s)", (client_a, client_b))
        cur.execute("DELETE FROM diagnoses WHERE client_id IN (%s,%s)", (client_a, client_b))
    cleanup.close()


def test_ga4_metrics_daily_isolation(two_clients):
    """Doc 05 §5.2 / migration 002 -- ga4_metrics_daily tinha RLS desde o
    inicio mas nunca teve funcao de escrita testada (Docs/19 §3, achado desta
    sessao). RLS isola mesmo se o codigo passar o client_id errado."""
    client_a, client_b = two_clients
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        q.write_upsert_ga4_metric_daily(conn, {
            "client_id": client_a, "property_id": "999999999", "date": "2026-08-10",
            "campaign_name": "camp_a", "source": "facebook", "medium": "cpc",
            "sessions": 10, "key_events": 2, "revenue": 100.0,
        })

        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_b),))
        q.write_upsert_ga4_metric_daily(conn, {
            "client_id": client_b, "property_id": "888888888", "date": "2026-08-10",
            "campaign_name": "camp_b", "source": "facebook", "medium": "cpc",
            "sessions": 20, "key_events": 4, "revenue": 200.0,
        })

        # Sessao volta a ser do cliente A: nao pode ver a linha do cliente B.
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        rows_a = q.get_ga4_metrics_series(conn, client_a)
        assert len(rows_a) == 1
        assert rows_a[0]["campaign_name"] == "camp_a"

        # Pedido com client_id de B na sessao de A: RLS bloqueia, nao so o WHERE client_id=%s.
        leaked = q.get_ga4_metrics_series(conn, client_b)
        assert leaked == []
    conn.close()
    cleanup = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    with cleanup.cursor() as cur:
        cur.execute("DELETE FROM ga4_metrics_daily WHERE property_id IN ('999999999','888888888')")
    cleanup.close()


def test_client_events_isolation(two_clients):
    """Doc 16 §16.11 item 2 (client_events, migration 006, GR-19) -- RLS
    isola mesmo se o codigo da aplicacao passar o client_id errado."""
    client_a, client_b = two_clients
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        ev_a = q.write_add_client_event(conn, client_a, "2026-08-10", "feriado", "feriado nacional")

        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_b),))
        ev_b = q.write_add_client_event(conn, client_b, "2026-08-10", "promocao_concorrente", "concorrente lancou campanha")

        # Sessao volta a ser do cliente A.
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_a),))
        events_a = q.get_client_events(conn, client_a)
        assert [e["id"] for e in events_a] == [ev_a]

        # Pedido com client_id de B na sessao de A: RLS bloqueia.
        leaked = q.get_client_events(conn, client_b)
        assert leaked == []
    conn.close()
    cleanup = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    with cleanup.cursor() as cur:
        cur.execute("DELETE FROM client_events WHERE id IN (%s,%s)", (ev_a, ev_b))
    cleanup.close()

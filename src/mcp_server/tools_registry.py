"""Ferramentas de registro (banco; unicas de escrita, e so no banco local) —
docs/02-mcp-tools-spec.md Grupo C.
"""
from __future__ import annotations

from typing import Optional

from db import queries as q
from mcp_server.context import get_conn, require_active_client
from mcp_server.logging_mw import logged_tool


def register(mcp) -> None:
    mcp.tool(name="save_diagnosis")(save_diagnosis)
    mcp.tool(name="save_recommendation")(save_recommendation)
    mcp.tool(name="log_decision")(log_decision)
    mcp.tool(name="log_execution")(log_execution)
    mcp.tool(name="save_learning")(save_learning)
    mcp.tool(name="query_history")(query_history)
    mcp.tool(name="get_benchmarks")(get_benchmarks)
    mcp.tool(name="add_client_event")(add_client_event)


@logged_tool("save_diagnosis")
def save_diagnosis(
    ad_account_id: str, check_id: str, severity: str, finding: str, evidence: dict, audit_run_id: Optional[str] = None,
    entity_type: Optional[str] = None, entity_id: Optional[str] = None, confidence: Optional[str] = None,
) -> dict:
    """C1. evidence obrigatorio e validado — implementa a regra 3 do CLAUDE.md.

    `entity_type`/`entity_id` (doc 16 §16.6, opcional): preencher quando o
    achado é sobre uma campanha/conjunto/anúncio específico, não a conta
    inteira — alimenta o guardrail de `save_recommendation` abaixo.
    `confidence` (GR-18, doc 16 §16.12, opcional): alto|medio|baixo.
    """
    import uuid

    client_id = require_active_client()
    audit_run_id = audit_run_id or str(uuid.uuid4())
    diag_id = q.write_save_diagnosis(
        get_conn().conn, client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence,
        entity_type, entity_id, confidence,
    )
    return {"diagnosis_id": diag_id, "audit_run_id": audit_run_id}


@logged_tool("save_recommendation")
def save_recommendation(
    ad_account_id: str, diagnosis_ids: list[int], title: str, rationale: str, hypothesis: str,
    impact: int, effort: int, risk: int, remeasure_after_days: int = 14, audit_run_id: Optional[str] = None,
    confidence: Optional[str] = None,
) -> dict:
    """C2. priority_score calculado pela ferramenta, nunca pelo modelo.

    `confidence` (GR-18, doc 16 §16.12, opcional): alto|medio|baixo.
    Guardrail "uma variável por vez" (doc 16 §16.6 item 4, GR-08): se algum
    dos `diagnosis_ids` tem entidade (`entity_type`/`entity_id`) e já existe
    outra recomendação `proposta` (ainda não decidida) tocando a mesma
    entidade, o retorno inclui `concurrent_warning` — nunca bloqueia o
    salvamento, só sinaliza para o operador decidir com esse contexto.
    """
    import uuid

    client_id = require_active_client()
    audit_run_id = audit_run_id or str(uuid.uuid4())
    conn = get_conn().conn

    entities = q.get_diagnosis_entities(conn, client_id, diagnosis_ids)
    concurrent_warning = []
    seen = set()
    for e in entities:
        key = (e["entity_type"], e["entity_id"])
        if key in seen:
            continue
        seen.add(key)
        conflicts = q.get_open_recommendations_for_entity(conn, client_id, e["entity_type"], e["entity_id"])
        if conflicts:
            concurrent_warning.append({
                "entity_type": e["entity_type"], "entity_id": e["entity_id"],
                "conflicting_recommendation_ids": [c["id"] for c in conflicts],
            })

    rec_id = q.write_save_recommendation(
        conn, client_id, ad_account_id, audit_run_id, title, rationale, hypothesis,
        impact, effort, risk, remeasure_after_days, diagnosis_ids, confidence,
    )
    result = {"recommendation_id": rec_id, "status": "proposta"}
    if concurrent_warning:
        result["concurrent_warning"] = concurrent_warning
    return result


@logged_tool("log_decision")
def log_decision(recommendation_id: int, decision: str, decided_by: str, reason: str) -> dict:
    """C3. Append-only (decisions nunca sofre UPDATE/DELETE)."""
    client_id = require_active_client()
    decision_id = q.write_log_decision(get_conn().conn, recommendation_id, client_id, decision, decided_by, reason)
    return {"decision_id": decision_id}


@logged_tool("log_execution")
def log_execution(recommendation_id: int, executed_by: str, executed_at: str, notes: Optional[str] = None, remeasure_after_days: int = 14) -> dict:
    """C4. Transiciona status -> executada e agenda remeasure_on."""
    client_id = require_active_client()
    exec_id = q.write_log_execution(get_conn().conn, recommendation_id, client_id, executed_by, executed_at, notes, remeasure_after_days)
    return {"execution_id": exec_id}


@logged_tool("add_client_event")
def add_client_event(event_date: str, tipo: str, descricao: str) -> dict:
    """C8. Doc 16 §16.11 item 2 (GR-19): anota evento externo (feriado,
    mudança de política, promoção de concorrente) de forma estruturada, em
    vez de texto livre perdido em clients.notes — para citar como contexto
    ao interpretar uma anomalia, não para contaminar o teste em silêncio."""
    client_id = require_active_client()
    event_id = q.write_add_client_event(get_conn().conn, client_id, event_date, tipo, descricao)
    return {"client_event_id": event_id}


@logged_tool("save_learning")
def save_learning(
    scope: str,
    statement: str,
    epistemic_status: str,
    revalidate_after: str,
    evidence_refs: Optional[list[int]] = None,
    tags: Optional[dict[str, str]] = None,
) -> dict:
    """C5. Aprendizados tem epistemic_status; hipotese != fato.

    `tags` (doc 16 SS16.7, opcional): vocabulario controlado
    (angulo|formato|funnel_stage, ver analysis/taxonomy.py) para permitir
    cruzar aprendizados por tema depois — validado contra o vocabulario
    fechado antes de gravar; chave/valor fora dele e ValueError, nao gravacao
    silenciosa de tag invalida.
    """
    client_id = require_active_client() if scope == "cliente" else None
    learning_id = q.write_save_learning(
        get_conn().conn, scope, statement, epistemic_status, revalidate_after, client_id, evidence_refs, tags
    )
    return {"learning_id": learning_id}


@logged_tool("query_history")
def query_history(kind: str, status: Optional[str] = None, since: Optional[str] = None) -> list:
    """C6. Consulta obrigatoria antes de recomendar (doc 04 SYN-01)."""
    client_id = require_active_client()
    return q.query_history(get_conn().conn, kind, client_id, status, since)


@logged_tool("get_benchmarks")
def get_benchmarks(metric: str, objective: str, period: str) -> dict:
    """C7. Apenas agregados cross-cliente (n>=5 + regra de dominancia, doc 02 §C7)."""
    result = q.get_benchmarks(get_conn().conn, metric, objective, period)
    if not result["ok"]:
        # devolve o erro como excecao para o logged_tool formatar no envelope padrao
        raise RuntimeError(result["error"]["message"])
    return result["data"]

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


@logged_tool("save_diagnosis")
def save_diagnosis(
    ad_account_id: str, check_id: str, severity: str, finding: str, evidence: dict, audit_run_id: Optional[str] = None
) -> dict:
    """C1. evidence obrigatorio e validado — implementa a regra 3 do CLAUDE.md."""
    import uuid

    client_id = require_active_client()
    audit_run_id = audit_run_id or str(uuid.uuid4())
    diag_id = q.write_save_diagnosis(get_conn().conn, client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence)
    return {"diagnosis_id": diag_id, "audit_run_id": audit_run_id}


@logged_tool("save_recommendation")
def save_recommendation(
    ad_account_id: str, diagnosis_ids: list[int], title: str, rationale: str, hypothesis: str,
    impact: int, effort: int, risk: int, remeasure_after_days: int = 14, audit_run_id: Optional[str] = None,
) -> dict:
    """C2. priority_score calculado pela ferramenta, nunca pelo modelo."""
    import uuid

    client_id = require_active_client()
    audit_run_id = audit_run_id or str(uuid.uuid4())
    rec_id = q.write_save_recommendation(
        get_conn().conn, client_id, ad_account_id, audit_run_id, title, rationale, hypothesis,
        impact, effort, risk, remeasure_after_days, diagnosis_ids,
    )
    return {"recommendation_id": rec_id, "status": "proposta"}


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

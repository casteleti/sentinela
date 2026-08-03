from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from dashboard.sparkline import render_sparkline
from dashboard.templating import templates
from db import queries as q
from db.connection import dashboard_connection

router = APIRouter()

_METRICS_ALLOWED = ("spend", "impressions", "clicks", "ctr", "cpc", "cpm", "conversions", "cpa", "roas", "frequency")


def _get_client_or_404(conn, slug: str):
    client = next((c for c in q.list_clients(conn) if c["slug"] == slug), None)
    if client is None:
        raise HTTPException(status_code=404, detail=f"Cliente nao encontrado: {slug}")
    return client


@router.get("/clients/{slug}")
def client_detail(request: Request, slug: str):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        cid = client["id"]
        diagnoses = q.query_history(conn, "diagnoses", cid)
        seen: set[str] = set()
        audit_runs = []
        for d in diagnoses:
            run_id = str(d["audit_run_id"])
            if run_id not in seen:
                seen.add(run_id)
                audit_runs.append({"audit_run_id": run_id, "created_at": d["created_at"]})
        snapshots = q.get_entity_snapshots_latest(conn, cid)
        pending_remeasure = q.pending_remeasurements(conn, cid)

        kpi = {
            "diagnoses_critico": sum(1 for d in diagnoses if d["severity"] == "critico"),
            "diagnoses_atencao": sum(1 for d in diagnoses if d["severity"] == "atencao"),
            "recommendations_pending": q.pending_recommendations_count(conn, cid),
            "remeasure_pending": len(pending_remeasure),
            "last_snapshot_date": max((s["snapshot_date"] for s in snapshots), default=None),
            "entities_tracked": len(snapshots),
        }

        data = {
            "client": client,
            "kpi": kpi,
            "ad_accounts": q.get_ad_accounts(conn, cid),
            "snapshots": snapshots,
            "diagnoses": diagnoses,
            "recommendations": q.query_history(conn, "recommendations", cid),
            "decisions": q.query_history(conn, "decisions", cid),
            "executions": q.query_history(conn, "executions", cid),
            "learnings": q.query_history(conn, "learnings", cid),
            "audit_runs": audit_runs[:10],
        }
    return templates.TemplateResponse(request, "client_detail.html", data)


@router.get("/clients/{slug}/diagnoses")
def client_diagnoses(request: Request, slug: str, severity: str | None = None):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        rows = q.query_history(conn, "diagnoses", client["id"])
        if severity:
            rows = [r for r in rows if r["severity"] == severity]
    return templates.TemplateResponse(request, "list_generic.html", {
        "client": client, "title": "Diagnosticos", "rows": rows,
        "columns": ["created_at", "check_id", "severity", "finding"],
    })


@router.get("/clients/{slug}/recommendations")
def client_recommendations(request: Request, slug: str, status: str | None = None):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        rows = q.query_history(conn, "recommendations", client["id"], status=status)
    return templates.TemplateResponse(request, "list_generic.html", {
        "client": client, "title": "Recomendacoes", "rows": rows,
        "columns": ["created_at", "title", "status", "priority_score"],
    })


@router.get("/clients/{slug}/decisions")
def client_decisions(request: Request, slug: str):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        rows = q.query_history(conn, "decisions", client["id"])
    return templates.TemplateResponse(request, "list_generic.html", {
        "client": client, "title": "Decisoes (append-only)", "rows": rows,
        "columns": ["decided_at", "decision", "decided_by", "reason"],
    })


@router.get("/clients/{slug}/executions")
def client_executions(request: Request, slug: str):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        rows = q.query_history(conn, "executions", client["id"])
    return templates.TemplateResponse(request, "list_generic.html", {
        "client": client, "title": "Execucoes e reavaliacoes", "rows": rows,
        "columns": ["executed_at", "executed_by", "remeasure_on", "outcome"],
    })


@router.get("/clients/{slug}/learnings")
def client_learnings(request: Request, slug: str):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        rows = q.query_history(conn, "learnings", client["id"])
    return templates.TemplateResponse(request, "list_generic.html", {
        "client": client, "title": "Aprendizados", "rows": rows,
        "columns": ["scope", "epistemic_status", "statement", "revalidate_after"],
    })


@router.get("/clients/{slug}/snapshots")
def client_snapshots(request: Request, slug: str, entity_type: str | None = None):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        rows = q.get_entity_snapshots_with_diff(conn, client["id"], entity_type)
    for r in rows:
        changed = []
        if r.get("prev_snapshot_date") is not None:
            if r.get("status") != r.get("prev_status"):
                changed.append(f"status: {r['prev_status']} -> {r['status']}")
            if r.get("effective_status") != r.get("prev_effective_status"):
                changed.append(f"effective_status: {r['prev_effective_status']} -> {r['effective_status']}")
            if r.get("daily_budget") != r.get("prev_daily_budget"):
                changed.append(f"daily_budget: {r['prev_daily_budget']} -> {r['daily_budget']}")
        r["diff_summary"] = "; ".join(changed) if changed else ("sem foto anterior" if r.get("prev_snapshot_date") is None else "sem mudanca")
    return templates.TemplateResponse(request, "snapshots.html", {
        "client": client, "rows": rows, "entity_type": entity_type,
    })


@router.get("/clients/{slug}/metrics")
def client_metrics(request: Request, slug: str, entity_type: str | None = None, metric: str = "spend", days: int = 30):
    if metric not in _METRICS_ALLOWED:
        raise HTTPException(status_code=400, detail=f"metric invalida: {metric}")
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        entities = q.get_entity_snapshots_latest(conn, client["id"], entity_type)
        rows = []
        for e in entities:
            series = q.get_metrics_series(conn, e["entity_type"], e["entity_id"], metric, days)
            values = [p["value"] for p in series]
            rows.append({
                "entity_type": e["entity_type"],
                "entity_id": e["entity_id"],
                "name": e.get("name") or e["entity_id"],
                "last_value": values[-1] if values else None,
                "sparkline": render_sparkline(values),
            })
    return templates.TemplateResponse(request, "metrics.html", {
        "client": client, "rows": rows, "entity_type": entity_type, "metric": metric, "days": days,
        "metrics_allowed": _METRICS_ALLOWED,
    })


@router.get("/clients/{slug}/audits/{audit_run_id}")
def client_audit_detail(request: Request, slug: str, audit_run_id: str):
    with dashboard_connection() as conn:
        client = _get_client_or_404(conn, slug)
        detail = q.get_audit_detail(conn, client["id"], audit_run_id)
    return templates.TemplateResponse(request, "audit_detail.html", {
        "client": client, "audit_run_id": audit_run_id, **detail,
    })

from __future__ import annotations

from fastapi import APIRouter, Request

from db import queries as q
from db.connection import dashboard_connection
from dashboard.templating import templates

router = APIRouter()


@router.get("/benchmarks")
def benchmarks(request: Request, metric: str = "cpa", objective: str = "OUTCOME_SALES", period: str = "last_30d"):
    with dashboard_connection() as conn:
        result = q.get_benchmarks(conn, metric, objective, period)
    return templates.TemplateResponse(request, "benchmarks.html", {
        "metric": metric, "objective": objective, "period": period, "result": result,
    })

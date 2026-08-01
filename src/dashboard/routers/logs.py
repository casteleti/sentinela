from __future__ import annotations

from fastapi import APIRouter, Request

from db import queries as q
from db.connection import dashboard_connection
from dashboard.templating import templates

router = APIRouter()


@router.get("/logs")
def logs(request: Request, status: str | None = None):
    with dashboard_connection() as conn:
        rows = q.get_tool_logs(conn, status=status)
    return templates.TemplateResponse(request, "logs.html", {"rows": rows, "status": status})

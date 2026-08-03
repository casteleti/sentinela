from __future__ import annotations

from fastapi import APIRouter, Request

from db import queries as q
from db.connection import dashboard_connection
from dashboard.templating import templates

router = APIRouter()


@router.get("/")
def home(request: Request):
    with dashboard_connection() as conn:
        clients = q.list_clients(conn)
        for c in clients:
            c["pending_recommendations"] = q.pending_recommendations_count(conn, c["id"])
            c["pending_remeasurements"] = len(q.pending_remeasurements(conn, c["id"]))
        summary = q.get_home_summary(conn)
    return templates.TemplateResponse(request, "home.html", {"clients": clients, "summary": summary})

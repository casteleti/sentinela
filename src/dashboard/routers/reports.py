from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request

from dashboard.templating import templates

router = APIRouter()
REPORTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "reports"


@router.get("/reports")
def reports(request: Request):
    files = sorted(REPORTS_DIR.glob("*.md"), reverse=True) if REPORTS_DIR.exists() else []
    return templates.TemplateResponse(request, "reports.html", {"files": [f.name for f in files]})

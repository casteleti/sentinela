"""Entrypoint do dashboard (FastAPI + HTMX/Jinja2) — docs/11-dashboard.md.

Somente leitura, por design em DUAS camadas (docs/11-dashboard.md §11.5):
1. Banco: conecta com o role `sentinela_dashboard` (so SELECT concedido, BYPASSRLS).
2. Codigo: nunca importa src/meta/, src/ga4/ ou src/mcp_server/; toda rota e GET.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from fastapi import FastAPI  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from dashboard.templating import templates  # noqa: E402,F401 (reexportado p/ compat)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Sentinela — Dashboard (somente leitura)")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

from dashboard.routers import benchmarks, clients, home, logs, reports  # noqa: E402

app.include_router(home.router)
app.include_router(clients.router)
app.include_router(benchmarks.router)
app.include_router(logs.router)
app.include_router(reports.router)


def run() -> None:
    import uvicorn

    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.environ.get("DASHBOARD_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run()

"""docs/09-testes.md §9.1 — dashboard sem rotas de escrita (banco + codigo)."""
import os

import psycopg
import pytest


def test_no_non_get_routes_registered():
    from dashboard.app import app

    schema = app.openapi()
    offending = []
    for path, methods in schema["paths"].items():
        for method in methods:
            if method.upper() not in ("GET", "HEAD"):
                offending.append(f"{method.upper()} {path}")
    assert not offending, f"Rotas de escrita encontradas no dashboard: {offending}"


@pytest.mark.skipif(not os.environ.get("DATABASE_URL_DASHBOARD"), reason="Postgres local nao configurado")
def test_dashboard_role_has_no_write_grants():
    """Confirma no information_schema que sentinela_dashboard so tem SELECT."""
    dsn = os.environ["DATABASE_URL_MIGRATE"]
    conn = psycopg.connect(dsn)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT privilege_type FROM information_schema.role_table_grants
            WHERE grantee = 'sentinela_dashboard'
            """
        )
        privileges = {row[0] for row in cur.fetchall()}
    conn.close()
    assert privileges <= {"SELECT"}, f"sentinela_dashboard tem privilegios alem de SELECT: {privileges}"


@pytest.mark.skipif(not os.environ.get("DATABASE_URL_MIGRATE"), reason="Postgres local nao configurado")
def test_dashboard_role_cannot_insert():
    """Prova em tempo real (nao so metadado) que o INSERT e recusado pelo banco."""
    dsn = os.environ["DATABASE_URL_DASHBOARD"]
    conn = psycopg.connect(dsn)
    conn.autocommit = True
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with conn.cursor() as cur:
            cur.execute("INSERT INTO clients (slug, name) VALUES ('nope', 'nope')")
    conn.close()

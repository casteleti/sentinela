"""docs/09-testes.md §9.1 — 'Banco': trigger append-only de decisions (+ REVOKE) e
UNIQUE/upsert idempotente de metrics_daily/entity_snapshots. Precisa de Postgres
local com as migrations aplicadas (mesmo requisito de tests/integration/test_isolation.py).
"""
import os
import uuid

import psycopg
import pytest
from psycopg.rows import dict_row

from db import queries as q

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL_MCP"), reason="Postgres local nao configurado")


@pytest.fixture
def one_client():
    dsn = os.environ["DATABASE_URL_MIGRATE"]
    conn = psycopg.connect(dsn, row_factory=dict_row, autocommit=True)
    slug = f"_test_integrity_{uuid.uuid4().hex[:6]}"
    with conn.cursor() as cur:
        cur.execute("INSERT INTO clients (slug, name) VALUES (%s, %s) RETURNING id", (slug, slug))
        client_id = cur.fetchone()["id"]
        acct = f"act_{client_id}i"
        cur.execute("INSERT INTO ad_accounts (id, client_id) VALUES (%s, %s)", (acct, client_id))
    yield client_id, acct
    with conn.cursor() as cur:
        # decisions e append-only por trigger (doc 03 §3.2) — mesmo o superusuario
        # esbarra nele (e o que os testes abaixo provam). Para a limpeza de teste
        # conseguir apagar as linhas de teste, desabilita o trigger so aqui, so
        # temporariamente, e reabilita em seguida — nunca faz isso fora de teardown
        # de teste.
        cur.execute("ALTER TABLE decisions DISABLE TRIGGER decisions_no_delete")
        cur.execute("DELETE FROM decisions WHERE client_id = %s", (client_id,))
        cur.execute("ALTER TABLE decisions ENABLE TRIGGER decisions_no_delete")
        cur.execute("DELETE FROM recommendation_diagnoses WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM recommendations WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM diagnoses WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM metrics_daily WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM entity_snapshots WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM ad_accounts WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM clients WHERE id = %s", (client_id,))
    conn.close()


def _mcp_conn() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL_MCP"], row_factory=dict_row, autocommit=True)
    return conn


def _seed_decision(migrate_conn: psycopg.Connection, client_id: int, ad_account_id: str) -> int:
    with migrate_conn.cursor() as cur:
        cur.execute(
            "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence) "
            "VALUES (%s,%s,gen_random_uuid(),'T','info','f','{}') RETURNING id",
            (client_id, ad_account_id),
        )
        diag_id = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO recommendations (client_id, ad_account_id, audit_run_id, title, rationale, hypothesis, "
            "impact, effort, risk, priority_score) VALUES (%s,%s,gen_random_uuid(),'t','r','h',3,3,3,27) RETURNING id",
            (client_id, ad_account_id),
        )
        rec_id = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO recommendation_diagnoses (recommendation_id, diagnosis_id, client_id) VALUES (%s,%s,%s)",
            (rec_id, diag_id, client_id),
        )
        cur.execute(
            "INSERT INTO decisions (recommendation_id, client_id, decision, decided_by, reason) "
            "VALUES (%s,%s,'aprovada','op','motivo') RETURNING id",
            (rec_id, client_id),
        )
        return cur.fetchone()["id"]


# ── Trigger append-only de decisions (doc 03 §3.2) ─────────────────────────

def test_decisions_update_blocked_by_trigger_even_as_superuser(one_client):
    """Superuser (bypassa REVOKE) ainda esbarra no trigger — 2a camada de defesa."""
    client_id, acct = one_client
    migrate = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    decision_id = _seed_decision(migrate, client_id, acct)
    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        with migrate.cursor() as cur:
            cur.execute("UPDATE decisions SET reason = 'mudei de ideia' WHERE id = %s", (decision_id,))
    migrate.close()


def test_decisions_delete_blocked_by_trigger_even_as_superuser(one_client):
    client_id, acct = one_client
    migrate = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    decision_id = _seed_decision(migrate, client_id, acct)
    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        with migrate.cursor() as cur:
            cur.execute("DELETE FROM decisions WHERE id = %s", (decision_id,))
    migrate.close()


def test_decisions_update_denied_for_mcp_role_by_revoke(one_client):
    """sentinela_mcp nem chega no trigger — REVOKE barra antes (doc 03 §3.3)."""
    client_id, acct = one_client
    migrate = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    decision_id = _seed_decision(migrate, client_id, acct)
    migrate.close()

    mcp = _mcp_conn()
    with mcp.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with mcp.cursor() as cur:
            cur.execute("UPDATE decisions SET reason = 'x' WHERE id = %s", (decision_id,))
    mcp.close()


def test_write_log_decision_via_queries_never_updates_existing_row(one_client):
    """Mudanca de ideia = novo registro (doc 02 C3) — nunca um UPDATE do lado da app."""
    client_id, acct = one_client
    migrate = psycopg.connect(os.environ["DATABASE_URL_MIGRATE"], row_factory=dict_row, autocommit=True)
    with migrate.cursor() as cur:
        cur.execute(
            "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence) "
            "VALUES (%s,%s,gen_random_uuid(),'T','info','f','{}') RETURNING id", (client_id, acct),
        )
        diag_id = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO recommendations (client_id, ad_account_id, audit_run_id, title, rationale, hypothesis, "
            "impact, effort, risk, priority_score) VALUES (%s,%s,gen_random_uuid(),'t','r','h',3,3,3,27) RETURNING id",
            (client_id, acct),
        )
        rec_id = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO recommendation_diagnoses (recommendation_id, diagnosis_id, client_id) VALUES (%s,%s,%s)",
            (rec_id, diag_id, client_id),
        )
    migrate.close()

    mcp = _mcp_conn()
    with mcp.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
    q.write_log_decision(mcp, rec_id, client_id, "rejeitada", "op", "motivo inicial")
    q.write_log_decision(mcp, rec_id, client_id, "aprovada", "op", "mudei de ideia depois")
    with mcp.cursor() as cur:
        cur.execute("SELECT decision FROM decisions WHERE recommendation_id = %s ORDER BY decided_at", (rec_id,))
        rows = cur.fetchall()
    mcp.close()
    assert [r["decision"] for r in rows] == ["rejeitada", "aprovada"]  # 2 linhas, nao 1 sobrescrita


# ── UNIQUE / upsert idempotente (doc 03 §3.2, doc 08 Semana 2 DoD) ─────────

def test_metrics_daily_upsert_is_idempotent(one_client):
    client_id, acct = one_client
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
    row = {
        "client_id": client_id, "ad_account_id": acct, "entity_type": "campaign", "entity_id": "camp_x",
        "date": "2026-01-01", "spend": 100.0, "impressions": 1000, "reach": None, "frequency": None,
        "clicks": 50, "link_clicks": None, "ctr": None, "link_ctr": None, "cpc": None, "cpm": None,
        "conversions": 5.0, "conversion_value": None, "cpa": 20.0, "roas": None, "actions_raw": None,
    }
    q.write_upsert_metric_daily(conn, row)
    row2 = {**row, "spend": 150.0, "conversions": 7.0}  # mesma chave, valores diferentes
    q.write_upsert_metric_daily(conn, row2)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS n, MAX(spend) AS spend FROM metrics_daily WHERE entity_type='campaign' AND entity_id='camp_x' AND date='2026-01-01'"
        )
        result = cur.fetchone()
    conn.close()
    assert result["n"] == 1  # upsert, nao duplicou
    assert float(result["spend"]) == 150.0  # segunda chamada atualizou o valor


def test_entity_snapshots_upsert_is_idempotent(one_client):
    client_id, acct = one_client
    conn = _mcp_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
    row = {
        "client_id": client_id, "ad_account_id": acct, "snapshot_date": "2026-01-01", "entity_type": "campaign",
        "entity_id": "camp_y", "parent_id": None, "name": "Camp Y", "status": "ACTIVE", "effective_status": "ACTIVE",
        "objective": "OUTCOME_SALES", "optimization_goal": None, "bid_strategy": None, "daily_budget": 50.0,
        "lifetime_budget": None, "learning_stage": None, "targeting_summary": None, "extra": None,
    }
    q.write_upsert_entity_snapshot(conn, row)
    row2 = {**row, "status": "PAUSED", "effective_status": "PAUSED"}  # mesma chave, rodou a coleta de novo
    q.write_upsert_entity_snapshot(conn, row2)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS n, MAX(status) AS status FROM entity_snapshots "
            "WHERE entity_type='campaign' AND entity_id='camp_y' AND snapshot_date='2026-01-01'"
        )
        result = cur.fetchone()
    conn.close()
    assert result["n"] == 1  # rodar 2x no mesmo dia nao duplica (doc 08 Semana 2 DoD)
    assert result["status"] == "PAUSED"

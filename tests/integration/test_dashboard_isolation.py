"""Doc 19 §5.1 item 6: prova, com um teste executavel (nao so leitura manual de
codigo), que nenhuma rota do dashboard vaza dado de um cliente para outro. A
revisao critica externa do Doc 19 levantou isso como risco hipotetico
("SELECT * FROM diagnoses WHERE audit_run_id=:x sem checar client_id") -- o
codigo real ja filtra por client_id em toda rota (conferido manualmente), mas
sem este teste, uma mudanca futura descuidada poderia reintroduzir exatamente
esse cenario sem que ninguem percebesse.

Usa o TestClient do FastAPI contra o app real (`dashboard.app.app`), com o role
`sentinela_dashboard` de verdade (BYPASSRLS -- doc 03 §3.3, doc 11 §11.5) --
a garantia testada aqui e a de CODIGO (toda query filtra por client_id), que e
a que sobra depois do RLS, ja que o dashboard e intencionalmente isento dele.
"""
import os
import uuid

import psycopg
import pytest
from psycopg.rows import dict_row

pytestmark = pytest.mark.skipif(
    not (os.environ.get("DATABASE_URL_MIGRATE") and os.environ.get("DATABASE_URL_DASHBOARD")),
    reason="Postgres local nao configurado",
)


@pytest.fixture
def two_clients_with_distinct_data():
    dsn = os.environ["DATABASE_URL_MIGRATE"]
    conn = psycopg.connect(dsn, row_factory=dict_row, autocommit=True)
    slug_a, slug_b = f"_test_dashiso_a_{uuid.uuid4().hex[:6]}", f"_test_dashiso_b_{uuid.uuid4().hex[:6]}"
    marker_a, marker_b = f"SEGREDO-A-{uuid.uuid4().hex[:8]}", f"SEGREDO-B-{uuid.uuid4().hex[:8]}"

    with conn.cursor() as cur:
        cur.execute("INSERT INTO clients (slug, name) VALUES (%s,%s),(%s,%s) RETURNING id, slug",
                     (slug_a, slug_a, slug_b, slug_b))
        ids = {r["slug"]: r["id"] for r in cur.fetchall()}
        cid_a, cid_b = ids[slug_a], ids[slug_b]
        acct_a, acct_b = f"act_{cid_a}d", f"act_{cid_b}d"
        cur.execute("INSERT INTO ad_accounts (id, client_id) VALUES (%s,%s),(%s,%s)",
                     (acct_a, cid_a, acct_b, cid_b))

        run_a, run_b = uuid.uuid4(), uuid.uuid4()
        for cid, acct, run, marker in [(cid_a, acct_a, run_a, marker_a), (cid_b, acct_b, run_b, marker_b)]:
            cur.execute(
                "INSERT INTO diagnoses (client_id, ad_account_id, audit_run_id, check_id, severity, finding, evidence) "
                "VALUES (%s,%s,%s,'T','critico',%s,'{}') RETURNING id",
                (cid, acct, str(run), marker),
            )
            diag_id = cur.fetchone()["id"]
            cur.execute(
                "INSERT INTO recommendations (client_id, ad_account_id, audit_run_id, title, rationale, hypothesis, "
                "impact, effort, risk, priority_score) VALUES (%s,%s,%s,%s,'r','h',3,3,3,27) RETURNING id",
                (cid, acct, str(run), marker),
            )
            rec_id = cur.fetchone()["id"]
            cur.execute(
                "INSERT INTO recommendation_diagnoses (recommendation_id, diagnosis_id, client_id) VALUES (%s,%s,%s)",
                (rec_id, diag_id, cid),
            )
            cur.execute(
                "INSERT INTO decisions (recommendation_id, client_id, decision, decided_by, reason) "
                "VALUES (%s,%s,'aprovada','op',%s)",
                (rec_id, cid, marker),
            )
            cur.execute(
                "INSERT INTO learnings (scope, client_id, statement, epistemic_status, revalidate_after) "
                "VALUES ('cliente', %s, %s, 'hipotese', CURRENT_DATE + 30)",
                (cid, marker),
            )

    yield {
        "slug_a": slug_a, "slug_b": slug_b, "cid_a": cid_a, "cid_b": cid_b,
        "marker_a": marker_a, "marker_b": marker_b, "run_a": str(run_a), "run_b": str(run_b),
    }

    with conn.cursor() as cur:
        for cid in (cid_a, cid_b):
            cur.execute("ALTER TABLE decisions DISABLE TRIGGER decisions_no_delete")
            cur.execute("DELETE FROM decisions WHERE client_id = %s", (cid,))
            cur.execute("ALTER TABLE decisions ENABLE TRIGGER decisions_no_delete")
            cur.execute("DELETE FROM recommendation_diagnoses WHERE client_id = %s", (cid,))
            cur.execute("DELETE FROM recommendations WHERE client_id = %s", (cid,))
            cur.execute("DELETE FROM diagnoses WHERE client_id = %s", (cid,))
            cur.execute("DELETE FROM learnings WHERE client_id = %s", (cid,))
            cur.execute("DELETE FROM tool_logs WHERE client_id = %s", (cid,))
            cur.execute("DELETE FROM ad_accounts WHERE client_id = %s", (cid,))
        cur.execute("DELETE FROM clients WHERE id IN (%s,%s)", (cid_a, cid_b))
    conn.close()


@pytest.fixture
def dashboard_test_client():
    import sys

    sys.path.insert(0, "src")
    from fastapi.testclient import TestClient

    from dashboard.app import app

    return TestClient(app)


@pytest.mark.parametrize("route_suffix", ["", "/diagnoses", "/recommendations", "/decisions", "/learnings"])
def test_client_a_page_never_contains_client_b_marker(dashboard_test_client, two_clients_with_distinct_data, route_suffix):
    d = two_clients_with_distinct_data
    resp = dashboard_test_client.get(f"/clients/{d['slug_a']}{route_suffix}")
    assert resp.status_code == 200
    assert d["marker_a"] in resp.text
    assert d["marker_b"] not in resp.text, f"rota /clients/{{slug}}{route_suffix} vazou dado de outro cliente"


def test_audit_detail_with_client_a_slug_and_client_b_audit_run_id_returns_nothing_of_b(dashboard_test_client, two_clients_with_distinct_data):
    """O cenario exato que a revisao critica externa levantou como hipotetico:
    slug de um cliente + audit_run_id de outro. A rota deve resolver client_id
    pelo slug e filtrar por ele, entao o audit_run_id de B nunca deveria
    aparecer associado ao cliente A."""
    d = two_clients_with_distinct_data
    resp = dashboard_test_client.get(f"/clients/{d['slug_a']}/audits/{d['run_b']}")
    assert resp.status_code == 200
    assert d["marker_b"] not in resp.text
    assert d["marker_a"] not in resp.text  # run_b tambem nao e o audit_run_id do cliente A


def test_audit_detail_with_matching_slug_and_run_id_shows_the_right_data(dashboard_test_client, two_clients_with_distinct_data):
    # controle positivo: a combinacao certa (slug A + run_id A) tem que funcionar
    d = two_clients_with_distinct_data
    resp = dashboard_test_client.get(f"/clients/{d['slug_a']}/audits/{d['run_a']}")
    assert resp.status_code == 200
    assert d["marker_a"] in resp.text
    assert d["marker_b"] not in resp.text

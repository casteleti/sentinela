"""Teste de regressao do bug #5 (Docs/19 secao 3): `snapshot_account` colapsava
metricas de varias entidades numa unica linha por data, porque `FIELDS_INSIGHTS`
nao pedia `campaign_id`/`adset_id`/`ad_id` explicitamente e o codigo caia num
fallback `row.get(id_field, ad_account_id)`. A Graph API so inclui o id da
entidade se ele for pedido explicitamente em `fields` (confirmado ao vivo contra
a API real em 2026-08-01) -- sem isso, todas as campanhas de uma conta acabavam
sobrescrevendo a mesma linha (mesma `date`, mesmo `entity_id` fantasma).

Mocka a rede (httpx.Client.get), usa Postgres real para provar que a persistencia
fica correta -- e nao so que o parsing em memoria funciona.
"""
import os
import uuid

import httpx
import psycopg
import pytest
from psycopg.rows import dict_row

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL_MCP"), reason="Postgres local nao configurado")


@pytest.fixture
def one_client():
    dsn = os.environ["DATABASE_URL_MIGRATE"]
    conn = psycopg.connect(dsn, row_factory=dict_row, autocommit=True)
    slug = f"_test_snapgran_{uuid.uuid4().hex[:6]}"
    with conn.cursor() as cur:
        cur.execute("INSERT INTO clients (slug, name) VALUES (%s, %s) RETURNING id", (slug, slug))
        client_id = cur.fetchone()["id"]
        acct = f"act_{client_id}g"
        cur.execute("INSERT INTO ad_accounts (id, client_id) VALUES (%s, %s)", (acct, client_id))
    yield client_id, acct
    with conn.cursor() as cur:
        # snapshot_account roda via logged_tool (G5, doc 07 §7.3) e grava em
        # tool_logs -- precisa limpar antes de apagar o cliente (FK).
        cur.execute("DELETE FROM tool_logs WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM metrics_daily WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM entity_snapshots WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM ad_accounts WHERE client_id = %s", (client_id,))
        cur.execute("DELETE FROM clients WHERE id = %s", (client_id,))
    conn.close()


def _fake_meta_get(monkeypatch):
    """Simula as respostas da Graph API para campaigns/adsets/ads/insights, nos 3
    niveis. `insights[campaign]` inclui de proposito uma linha SEM campaign_id,
    para provar que ela e pulada (nunca cai no fallback ad_account_id)."""

    def fake_get(self, url, params=None, **kwargs):
        params = params or {}
        request = httpx.Request("GET", url)

        if url.endswith("/campaigns") or url.endswith("/adsets") or url.endswith("/ads"):
            return httpx.Response(200, json={"data": []}, request=request)

        if url.endswith("/insights"):
            level = params.get("level")
            if level == "campaign":
                body = {
                    "data": [
                        {"campaign_id": "camp_1", "spend": "10", "impressions": "100", "date_start": "2026-01-01", "date_stop": "2026-01-01"},
                        {"campaign_id": "camp_1", "spend": "12", "impressions": "110", "date_start": "2026-01-02", "date_stop": "2026-01-02"},
                        {"campaign_id": "camp_2", "spend": "20", "impressions": "200", "date_start": "2026-01-01", "date_stop": "2026-01-01"},
                        # linha sem campaign_id -- deve ser pulada, nunca persistida com o id da conta
                        {"spend": "999", "impressions": "9999", "date_start": "2026-01-03", "date_stop": "2026-01-03"},
                    ]
                }
            elif level == "adset":
                body = {"data": [{"adset_id": "adset_1", "spend": "5", "impressions": "50", "date_start": "2026-01-01", "date_stop": "2026-01-01"}]}
            elif level == "ad":
                body = {"data": [{"ad_id": "ad_1", "spend": "3", "impressions": "30", "date_start": "2026-01-01", "date_stop": "2026-01-01"}]}
            else:
                body = {"data": []}
            return httpx.Response(200, json=body, request=request)

        return httpx.Response(200, json={"data": []}, request=request)

    monkeypatch.setattr(httpx.Client, "get", fake_get)


def test_snapshot_account_never_collapses_campaigns_into_ad_account_id(monkeypatch, one_client):
    import sys

    sys.path.insert(0, "src")
    from db.connection import McpConnection
    from mcp_server import context, tools_read

    client_id, acct = one_client
    _fake_meta_get(monkeypatch)
    tools_read._meta_client = None  # forca reconstrucao do cliente HTTP sob o mock desta chamada

    conn = McpConnection()
    conn.set_active_client(client_id)
    monkeypatch.setattr(context, "_conn", conn)

    result = tools_read.snapshot_account(ad_account_id=acct)
    assert result["ok"] is True

    with conn.conn.cursor() as cur:
        cur.execute(
            "SELECT entity_type, entity_id, COUNT(*) AS n FROM metrics_daily WHERE client_id=%s "
            "GROUP BY entity_type, entity_id ORDER BY entity_type, entity_id",
            (client_id,),
        )
        rows = cur.fetchall()

    by_key = {(r["entity_type"], r["entity_id"]): r["n"] for r in rows}
    # cada campanha tem sua propria linha, com o numero certo de dias -- prova que
    # nao colapsaram na mesma entidade
    assert by_key[("campaign", "camp_1")] == 2
    assert by_key[("campaign", "camp_2")] == 1
    assert by_key[("adset", "adset_1")] == 1
    assert by_key[("ad", "ad_1")] == 1
    # a garantia central do bugfix: nenhuma linha usa o ad_account_id como entity_id
    assert (acct) not in {k[1] for k in by_key}

    conn.close()


def test_snapshot_account_skips_row_without_id_and_warns(monkeypatch, one_client):
    import sys

    sys.path.insert(0, "src")
    from db.connection import McpConnection
    from mcp_server import context, tools_read

    client_id, acct = one_client
    _fake_meta_get(monkeypatch)
    tools_read._meta_client = None

    conn = McpConnection()
    conn.set_active_client(client_id)
    monkeypatch.setattr(context, "_conn", conn)

    result = tools_read.snapshot_account(ad_account_id=acct)
    warnings = result["data"]["warnings"]
    assert any("sem campaign_id" in w for w in warnings), warnings
    conn.close()

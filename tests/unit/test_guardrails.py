"""Guard-rails criticos (docs/09-testes.md §9.1) — G1: cliente HTTP GET-only."""
import pytest

from meta.client import MetaReadOnlyClient, WriteAttemptBlocked


@pytest.fixture
def client():
    return MetaReadOnlyClient(token="dummy")


def test_post_blocked(client):
    with pytest.raises(WriteAttemptBlocked):
        client.request("POST", "act_1/campaigns", {})


def test_put_blocked(client):
    with pytest.raises(WriteAttemptBlocked):
        client.request("PUT", "act_1", {})


def test_delete_blocked(client):
    with pytest.raises(WriteAttemptBlocked):
        client.request("DELETE", "act_1/campaigns/1", {})


def test_method_override_param_blocked(client):
    with pytest.raises(WriteAttemptBlocked):
        client.request("GET", "act_1", {"method": "post"})


def test_batch_endpoint_blocked(client):
    with pytest.raises(WriteAttemptBlocked):
        client.request("GET", "batch", {})


def test_batch_param_blocked(client):
    with pytest.raises(WriteAttemptBlocked):
        client.request("GET", "act_1", {"batch": "[...]"})


def test_get_is_allowed_to_reach_network_layer(client, monkeypatch):
    """GET nao deve ser bloqueado pelo guard-rail (so testamos que passa do G1;
    a chamada de rede real falha aqui de proposito, sem token real)."""
    import httpx

    def fake_get(self, url, params=None, **kwargs):
        request = httpx.Request("GET", url)
        return httpx.Response(200, json={"data": []}, request=request)

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    result = client.request("GET", "act_1/campaigns", {})
    assert result == {"data": []}


# ── G2 (docs/07-seguranca.md §7.3): boot recusa iniciar com ads_management ─

def test_check_boot_permissions_raises_when_ads_management_granted(client, monkeypatch):
    import httpx

    def fake_get(self, url, params=None, **kwargs):
        request = httpx.Request("GET", url)
        body = {"data": [
            {"permission": "ads_read", "status": "granted"},
            {"permission": "ads_management", "status": "granted"},
        ]}
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    with pytest.raises(RuntimeError, match="G2 VIOLADO"):
        client.check_boot_permissions()


def test_check_boot_permissions_passes_with_ads_read_only(client, monkeypatch):
    import httpx

    def fake_get(self, url, params=None, **kwargs):
        request = httpx.Request("GET", url)
        body = {"data": [{"permission": "ads_read", "status": "granted"}]}
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    client.check_boot_permissions()  # nao deve levantar


def test_check_boot_permissions_ignores_declined_ads_management(client, monkeypatch):
    # status != 'granted' nao conta -- token pode ter pedido e sido negado
    import httpx

    def fake_get(self, url, params=None, **kwargs):
        request = httpx.Request("GET", url)
        body = {"data": [
            {"permission": "ads_read", "status": "granted"},
            {"permission": "ads_management", "status": "declined"},
        ]}
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    client.check_boot_permissions()  # nao deve levantar

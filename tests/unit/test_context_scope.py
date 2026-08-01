"""docs/09-testes.md §9.1 — 'SCOPE_VIOLATION ao consultar cliente != ativo'.

Nao precisa de Postgres real: mocka `get_conn()`/`db.queries.get_ad_accounts` para
testar so a logica de context.py (a checagem de aplicacao e redundante de proposito
com a RLS do banco, doc 02 §2.0 — mas precisa funcionar sozinha tambem).
"""
import pytest

from mcp_server import context


class _FakeConn:
    """Substitui McpConnection: so precisa expor .active_client_id e .conn."""

    def __init__(self, active_client_id):
        self.active_client_id = active_client_id
        self.conn = object()  # nunca usado de verdade — get_ad_accounts e mockado


@pytest.fixture(autouse=True)
def _reset_singleton(monkeypatch):
    # garante que cada teste comeca sem conexao global cacheada de outro teste
    monkeypatch.setattr(context, "_conn", None)
    yield
    monkeypatch.setattr(context, "_conn", None)


def test_require_active_client_raises_scope_violation_without_active_client(monkeypatch):
    monkeypatch.setattr(context, "get_conn", lambda: _FakeConn(None))
    with pytest.raises(context.ScopeViolation, match="Nenhum cliente ativo"):
        context.require_active_client()


def test_require_active_client_returns_id_when_set(monkeypatch):
    monkeypatch.setattr(context, "get_conn", lambda: _FakeConn(42))
    assert context.require_active_client() == 42


def test_assert_ad_account_in_active_client_raises_when_account_belongs_to_other_client(monkeypatch):
    monkeypatch.setattr(context, "get_conn", lambda: _FakeConn(1))
    monkeypatch.setattr("db.queries.get_ad_accounts", lambda conn, cid: [{"id": "act_999"}])
    with pytest.raises(context.ScopeViolation, match="nao pertence ao cliente ativo"):
        context.assert_ad_account_in_active_client("act_1")


def test_assert_ad_account_in_active_client_passes_when_account_belongs_to_active_client(monkeypatch):
    monkeypatch.setattr(context, "get_conn", lambda: _FakeConn(1))
    monkeypatch.setattr("db.queries.get_ad_accounts", lambda conn, cid: [{"id": "act_1"}, {"id": "act_2"}])
    assert context.assert_ad_account_in_active_client("act_1") == 1


def test_assert_ad_account_in_active_client_raises_without_active_client_at_all(monkeypatch):
    monkeypatch.setattr(context, "get_conn", lambda: _FakeConn(None))
    with pytest.raises(context.ScopeViolation, match="Nenhum cliente ativo"):
        context.assert_ad_account_in_active_client("act_1")

"""Estado de sessao do servidor MCP: uma conexao de banco por processo (doc 03 §3.3)."""
from __future__ import annotations

import uuid

from db.connection import McpConnection

SESSION_ID = f"mcp_{uuid.uuid4().hex[:12]}"

_conn: McpConnection | None = None


def get_conn() -> McpConnection:
    global _conn
    if _conn is None:
        _conn = McpConnection()
    return _conn


def active_client_id() -> int | None:
    return get_conn().active_client_id


class ScopeViolation(Exception):
    """SCOPE_VIOLATION — ferramenta chamada para client_id != cliente ativo da sessao."""


def require_active_client() -> int:
    cid = active_client_id()
    if cid is None:
        raise ScopeViolation("Nenhum cliente ativo — chame set_active_client primeiro.")
    return cid


def assert_ad_account_in_active_client(ad_account_id: str) -> int:
    """Confirma que ad_account_id pertence ao cliente ativo da sessao (SCOPE_VIOLATION senao)."""
    from db import queries as q

    cid = require_active_client()
    accounts = {a["id"] for a in q.get_ad_accounts(get_conn().conn, cid)}
    if ad_account_id not in accounts:
        raise ScopeViolation(f"ad_account_id {ad_account_id!r} nao pertence ao cliente ativo ({cid}).")
    return cid

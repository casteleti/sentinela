"""Conexao com PostgreSQL local (Laragon), com RLS (docs/03-schema-banco.md §3.3).

Duas formas de uso, deliberadamente diferentes:

- `McpConnection`: UMA conexao dedicada por sessao do servidor MCP, nunca
  devolvida a um pool. Por isso usa `SET app.client_id` (escopo de SESSAO, nao de
  transacao) em `set_active_client` — e seguro porque a conexao nunca e
  reaproveitada por outra "sessao logica" (doc 03 §3.3, nota de cuidado sobre
  pool: essa nota se aplica quando ha pool; aqui, deliberadamente, nao ha).
- `dashboard_engine()`: pool normal (SQLAlchemy), porque o role do dashboard
  (`sentinela_dashboard`) tem BYPASSRLS e nao depende de nenhuma variavel de
  sessao — pool e seguro para ele.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def _dsn(var_name: str) -> str:
    dsn = os.environ.get(var_name)
    if not dsn:
        raise RuntimeError(f"{var_name} ausente no ambiente — ver .env.example")
    return dsn


class McpConnection:
    """Conexao unica e de vida longa para uma sessao do servidor MCP.

    Uso:
        conn = McpConnection()
        conn.set_active_client(client_id)   # SET app.client_id (escopo de sessao)
        rows = conn.execute("SELECT ...", (...,))
    """

    def __init__(self, dsn: str | None = None):
        self._dsn = dsn or _dsn("DATABASE_URL_MCP")
        self._conn = psycopg.connect(self._dsn, row_factory=dict_row, autocommit=True)
        self.active_client_id: int | None = None

    def set_active_client(self, client_id: int) -> None:
        # set_config(..., is_local=false): escopo de SESSAO (nao de transacao),
        # valido enquanto esta conexao existir — correto aqui porque a conexao
        # nunca e compartilhada (ver docstring do modulo). SET simples nao aceita
        # parametro bind do driver, por isso set_config() em vez de "SET x = %s".
        with self._conn.cursor() as cur:
            cur.execute("SELECT set_config('app.client_id', %s, false)", (str(client_id),))
        self.active_client_id = client_id

    def clear_active_client(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute("RESET app.client_id")
        self.active_client_id = None

    @property
    def conn(self) -> psycopg.Connection:
        return self._conn

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "McpConnection":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


_dashboard_engine: Engine | None = None


def dashboard_engine() -> Engine:
    """Engine SQLAlchemy pool-safe para o dashboard (role BYPASSRLS, so SELECT)."""
    global _dashboard_engine
    if _dashboard_engine is None:
        dsn = _dsn("DATABASE_URL_DASHBOARD")
        # psycopg usa prefixo postgresql:// (SQLAlchemy aceita direto com driver psycopg)
        sa_dsn = dsn.replace("postgresql://", "postgresql+psycopg://", 1)
        _dashboard_engine = create_engine(sa_dsn, pool_size=5, max_overflow=0, pool_pre_ping=True)
    return _dashboard_engine


@contextmanager
def dashboard_connection() -> Iterator[psycopg.Connection]:
    """Conexao avulsa (fora do pool SQLAlchemy) quando o caller quer psycopg puro."""
    dsn = _dsn("DATABASE_URL_DASHBOARD")
    conn = psycopg.connect(dsn, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()

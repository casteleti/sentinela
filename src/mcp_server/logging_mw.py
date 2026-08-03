"""Middleware de logging — G5 (docs/07-seguranca.md §7.3): toda chamada de
ferramenta e logada em tool_logs ANTES de executar e ATUALIZADA depois, com
redacao de campos sensiveis (docs/02-mcp-tools-spec.md §2.0).
"""
from __future__ import annotations

import functools
import re
import time
from typing import Any, Callable

from db import queries as q
from mcp_server.context import ScopeViolation, get_conn

# Doc 19 §5.2 item 10: denylist ampliada (a original so cobria token|secret|credential
# -- nao pegava authorization/api_key/password/cookie/session, apontado pela
# revisao critica externa do Doc 19 como fragil demais).
_SENSITIVE_KEY_RE = re.compile(
    r"token|secret|credential|authoriz|api[_-]?key|access[_-]?key|password|passwd|"
    r"cookie|session[_-]?id|bearer",
    re.IGNORECASE,
)
# Redacao por VALOR, nao so por nome de campo: cobre o caso de alguem colar um
# token/JWT dentro de um campo de nome inocuo (ex.: "notes"). JWT = 3 blocos
# base64url separados por ponto; Bearer <token> = prefixo literal + opaco longo.
_BEARER_VALUE_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-_.]{10,}", re.IGNORECASE)
_JWT_VALUE_RE = re.compile(r"\beyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\b")


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        if _BEARER_VALUE_RE.search(value):
            return "***REDACTED***"
        if _JWT_VALUE_RE.search(value):
            return "***REDACTED***"
        return value
    if isinstance(value, dict):
        return redact_params(value)
    if isinstance(value, list):
        return [_redact_value(v) for v in value]
    return value


def redact_params(params: dict[str, Any]) -> dict[str, Any]:
    """Redacao recursiva (doc 19 §5.2 item 10): cobre dict aninhado, lista de
    dict, e valores que parecem token/JWT mesmo com nome de campo inocuo."""
    return {
        k: ("***REDACTED***" if _SENSITIVE_KEY_RE.search(k) else _redact_value(v))
        for k, v in params.items()
    }


def logged_tool(tool_name: str) -> Callable:
    """Decora uma funcao de ferramenta MCP: loga em tool_logs, aplica o envelope
    {"ok": ..., "data"/"error": ...} e nunca deixa vazar stacktrace cru (doc 01 §1.3)."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(**kwargs: Any) -> dict[str, Any]:
            conn = get_conn()
            client_id = conn.active_client_id
            log_id = q.log_tool_call_start(conn.conn, _session_id(), client_id, tool_name, redact_params(kwargs))
            start = time.perf_counter()
            try:
                result = fn(**kwargs)
                duration_ms = int((time.perf_counter() - start) * 1000)
                items = len(result) if isinstance(result, list) else (1 if result is not None else 0)
                q.log_tool_call_end(conn.conn, log_id, "ok", duration_ms, items)
                return {"ok": True, "data": result, "meta": {"tool": tool_name}}
            except ScopeViolation as exc:
                duration_ms = int((time.perf_counter() - start) * 1000)
                q.log_tool_call_end(conn.conn, log_id, "scope_violation", duration_ms, None)
                return {"ok": False, "error": {"code": "SCOPE_VIOLATION", "message": str(exc), "retryable": False}}
            except Exception as exc:  # nunca stacktrace cru (doc 01 CLAUDE.md)
                duration_ms = int((time.perf_counter() - start) * 1000)
                q.log_tool_call_end(conn.conn, log_id, "error", duration_ms, None)
                return {"ok": False, "error": {"code": type(exc).__name__, "message": str(exc), "retryable": False}}

        return wrapper

    return decorator


def _session_id() -> str:
    from mcp_server.context import SESSION_ID

    return SESSION_ID

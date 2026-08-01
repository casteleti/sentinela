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

_SENSITIVE_KEY_RE = re.compile(r"token|secret|credential", re.IGNORECASE)


def redact_params(params: dict[str, Any]) -> dict[str, Any]:
    return {k: ("***REDACTED***" if _SENSITIVE_KEY_RE.search(k) else v) for k, v in params.items()}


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

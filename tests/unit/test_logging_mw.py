"""docs/09-testes.md — envelope {"ok":...} de toda ferramenta MCP (doc 02 §2.0)
e SCOPE_VIOLATION propagado como erro estruturado, nunca stacktrace cru.

Mocka `db.queries.log_tool_call_start/end` para nao depender de Postgres real —
o que se testa aqui e a forma do envelope, nao a persistencia em si (essa parte
ja e coberta pelos testes de integracao com banco real).
"""
import pytest

from mcp_server import context, logging_mw
from mcp_server.logging_mw import logged_tool, redact_params


class _FakeConn:
    def __init__(self, active_client_id=1):
        self.active_client_id = active_client_id
        self.conn = object()


@pytest.fixture(autouse=True)
def _mock_db(monkeypatch):
    # logging_mw importou `get_conn` por referencia (`from ... import get_conn`),
    # entao o patch precisa mirar o nome dentro do proprio modulo logging_mw,
    # nao em mcp_server.context (patchear so o de context nao teria efeito aqui).
    monkeypatch.setattr(logging_mw, "get_conn", lambda: _FakeConn())
    monkeypatch.setattr(logging_mw.q, "log_tool_call_start", lambda *a, **k: 1)
    monkeypatch.setattr(logging_mw.q, "log_tool_call_end", lambda *a, **k: None)
    yield


def test_successful_call_wraps_result_in_ok_envelope():
    @logged_tool("dummy_tool")
    def dummy(x: int) -> dict:
        return {"value": x * 2}

    result = dummy(x=5)
    assert result == {"ok": True, "data": {"value": 10}, "meta": {"tool": "dummy_tool"}}


def test_scope_violation_becomes_structured_error_not_raised():
    @logged_tool("dummy_tool")
    def dummy():
        raise context.ScopeViolation("cliente errado")

    result = dummy()
    assert result["ok"] is False
    assert result["error"]["code"] == "SCOPE_VIOLATION"
    assert "cliente errado" in result["error"]["message"]
    assert result["error"]["retryable"] is False


def test_unexpected_exception_never_leaks_raw_stacktrace():
    @logged_tool("dummy_tool")
    def dummy():
        raise ValueError("algo especifico quebrou")

    result = dummy()
    assert result["ok"] is False
    assert result["error"]["code"] == "ValueError"
    assert result["error"]["message"] == "algo especifico quebrou"
    # nao deve conter nada parecido com um traceback (arquivos/linhas de codigo)
    assert "Traceback" not in str(result)
    assert ".py" not in str(result["error"])


def test_redact_params_hides_token_secret_credential_keys():
    redacted = redact_params({"token": "abc123", "META_SYSTEM_USER_TOKEN": "xyz", "client_slug": "acme", "api_secret": "s3cr3t"})
    assert redacted["token"] == "***REDACTED***"
    assert redacted["META_SYSTEM_USER_TOKEN"] == "***REDACTED***"
    assert redacted["api_secret"] == "***REDACTED***"
    assert redacted["client_slug"] == "acme"


def test_redact_params_preserves_non_sensitive_keys_untouched():
    redacted = redact_params({"ad_account_id": "act_1", "limit": 200})
    assert redacted == {"ad_account_id": "act_1", "limit": 200}


def test_redact_params_hides_expanded_denylist_keys():
    # doc 19 §5.2 item 10: authorization/api_key/password/cookie/session tambem
    # precisam ser cobertos, nao so token|secret|credential
    redacted = redact_params({
        "Authorization": "x", "api_key": "x", "access_key": "x", "password": "x",
        "passwd": "x", "cookie": "x", "session_id": "x",
    })
    assert all(v == "***REDACTED***" for v in redacted.values())


def test_redact_params_hides_bearer_token_inside_innocuous_field_name():
    # alguem colou um token dentro de um campo de nome inocuo (ex.: "notes")
    redacted = redact_params({"notes": "usar Bearer abc123XYZtoken456 para autenticar"})
    assert redacted["notes"] == "***REDACTED***"


def test_redact_params_hides_jwt_like_value_inside_innocuous_field_name():
    fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dQw4w9WgXcQ_fake_sig"
    redacted = redact_params({"comment": f"session salva como {fake_jwt}"})
    assert redacted["comment"] == "***REDACTED***"


def test_redact_params_is_recursive_for_nested_dict_and_list():
    redacted = redact_params({
        "meta": {"token": "abc", "ad_account_id": "act_1"},
        "items": [{"password": "x", "name": "ok"}, {"name": "also ok"}],
    })
    assert redacted["meta"]["token"] == "***REDACTED***"
    assert redacted["meta"]["ad_account_id"] == "act_1"
    assert redacted["items"][0]["password"] == "***REDACTED***"
    assert redacted["items"][0]["name"] == "ok"
    assert redacted["items"][1]["name"] == "also ok"

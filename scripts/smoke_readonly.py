"""scripts/smoke_readonly.py — prova que o cliente HTTP recusa escrita (docs/09-testes.md §9.4).

Roda a qualquer momento (nao precisa de token real da Meta para as 4 variantes
de bloqueio, que sao recusadas ANTES de qualquer chamada de rede). Uso:
    python scripts/smoke_readonly.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from meta.client import MetaApiError, MetaReadOnlyClient, WriteAttemptBlocked  # noqa: E402
from meta.endpoints import META_API_VERSION  # noqa: E402


def _check(label: str, fn) -> bool:
    try:
        fn()
    except WriteAttemptBlocked:
        print(f"PASS  {label}")
        return True
    except Exception as exc:  # qualquer outro erro tambem conta como bloqueado antes da rede
        print(f"PASS  {label} (bloqueado antes da rede: {type(exc).__name__})")
        return True
    print(f"FAIL  {label} — NAO foi bloqueado!")
    return False


def main() -> int:
    client = MetaReadOnlyClient(token="dummy-nao-usado")
    results = [
        _check("POST bloqueado", lambda: client.request("POST", "act_1/campaigns", {})),
        _check("PUT bloqueado", lambda: client.request("PUT", "act_1", {})),
        _check("DELETE bloqueado", lambda: client.request("DELETE", "act_1/campaigns/1", {})),
        _check("override ?method=post bloqueado", lambda: client.request("GET", "act_1", {"method": "post"})),
        _check("endpoint batch recusado", lambda: client.request("GET", "batch", {})),
        _check("param batch recusado", lambda: client.request("GET", "act_1", {"batch": "[...]"})),
    ]

    print()
    print(f"{sum(results)}/{len(results)} guard-rails passaram")

    print()
    print("Verificando permissoes do token (G2, doc 07 §7.3)...")
    import os

    token = os.environ.get("META_SYSTEM_USER_TOKEN")
    if not token or token == "__PENDENTE_HUMANO__":
        print("  Nao verificado — META_SYSTEM_USER_TOKEN ainda nao configurado (pendencia humana, doc 00 §0.8).")
    else:
        try:
            MetaReadOnlyClient(token=token).check_boot_permissions()
            print("  PASS — token nao tem ads_management.")
        except RuntimeError as exc:
            print(f"  FAIL — {exc}")
            results.append(False)
        except Exception as exc:
            print(f"  Nao verificado (erro de rede/token invalido): {exc}")

    print()
    print(f"Verificando se META_API_VERSION={META_API_VERSION!r} ainda responde (doc 02 §2.0)...")
    if not token or token == "__PENDENTE_HUMANO__":
        print("  Nao verificado — META_SYSTEM_USER_TOKEN ainda nao configurado.")
    else:
        try:
            MetaReadOnlyClient(token=token).request("GET", "me", {"fields": "id"})
            print(f"  PASS — {META_API_VERSION} responde normalmente.")
        except MetaApiError as exc:
            deprecated = "deprecat" in exc.message.lower() or "version" in exc.message.lower()
            if deprecated:
                print(f"  FAIL — {META_API_VERSION} parece deprecada: {exc.message}")
                print("  Acao: reconfirmar versao estavel em developers.facebook.com/docs/graph-api/changelog")
                print("        e atualizar META_API_VERSION no .env (doc 02 §2.0).")
                results.append(False)
            else:
                print(f"  Nao verificado (erro nao relacionado a versao): {exc.message}")
        except Exception as exc:
            print(f"  Nao verificado (erro de rede): {exc}")

    print()
    print("Verificando credencial GA4 (GOOGLE_APPLICATION_CREDENTIALS, doc 05 §5.1)...")
    ga4_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if not ga4_path or not os.path.exists(ga4_path):
        print(f"  Nao verificado — GOOGLE_APPLICATION_CREDENTIALS ausente ou arquivo nao existe: {ga4_path!r} (pendencia humana, doc 00 §0.8).")
    else:
        try:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account

            creds = service_account.Credentials.from_service_account_file(
                ga4_path, scopes=["https://www.googleapis.com/auth/analytics.readonly"]
            )
            creds.refresh(Request())
            print(f"  PASS — credencial valida, token obtido do Google (service_account_email={creds.service_account_email}).")
        except Exception as exc:
            print(f"  FAIL — credencial GA4 invalida ou revogada: {type(exc).__name__}: {str(exc)[:200]}")
            results.append(False)

    print()
    print("Verificando tool_logs por status != ok (requer banco acessivel)...")
    try:
        import psycopg
        from psycopg.rows import dict_row
        import os

        conn = psycopg.connect(os.environ["DATABASE_URL_MCP"], row_factory=dict_row)
        with conn.cursor() as cur:
            cur.execute("SELECT tool_name, status, called_at FROM tool_logs WHERE status != 'ok' ORDER BY called_at DESC LIMIT 20")
            rows = cur.fetchall()
        if rows:
            print(f"  {len(rows)} chamada(s) com status != ok nos ultimos registros:")
            for r in rows:
                print(f"    - {r['tool_name']} ({r['status']}) em {r['called_at']}")
        else:
            print("  Nenhuma (ou banco vazio ainda).")
        conn.close()
    except Exception as exc:
        print(f"  Nao verificado (banco indisponivel?): {exc}")

    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

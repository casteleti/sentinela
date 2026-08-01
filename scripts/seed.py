"""scripts/seed.py — cadastro de clients/ad_accounts (docs/07-seguranca.md §7.2b).

Modo nao-interativo:
    python scripts/seed.py --client-slug acme --name "Acme Ltda" --primary-event purchase \
        --ad-account act_123456 --ga4-property-id 123456789

Modo interativo: python scripts/seed.py (sem argumentos)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

from db import queries as q  # noqa: E402

AD_ACCOUNT_RE = re.compile(r"^act_\d+$")
GA4_PROPERTY_RE = re.compile(r"^\d+$")


def _connect() -> psycopg.Connection:
    import os

    dsn = os.environ.get("DATABASE_URL_MCP")
    if not dsn:
        raise SystemExit("DATABASE_URL_MCP ausente no .env")
    return psycopg.connect(dsn, row_factory=dict_row, autocommit=True)


def _parse_override(raw: str) -> tuple[str, str]:
    if ":" not in raw:
        raise SystemExit(f"--ad-account-ga4-override invalido (esperado <ad_account_id>:<property_id>): {raw!r}")
    acc, prop = raw.split(":", 1)
    return acc, prop


def run_noninteractive(args: argparse.Namespace) -> dict:
    for acc in args.ad_account:
        if not AD_ACCOUNT_RE.match(acc):
            raise SystemExit(f"--ad-account invalido (esperado act_<numero>): {acc!r}")
    if args.ga4_property_id and not GA4_PROPERTY_RE.match(args.ga4_property_id):
        raise SystemExit(f"--ga4-property-id deve ser numerico: {args.ga4_property_id!r}")

    overrides = dict(_parse_override(o) for o in (args.ad_account_ga4_override or []))
    for acc in overrides:
        if acc not in args.ad_account:
            raise SystemExit(f"--ad-account-ga4-override referencia conta nao passada em --ad-account: {acc!r}")

    conn = _connect()
    try:
        client = q.write_upsert_client(
            conn, slug=args.client_slug, name=args.name, primary_event=args.primary_event,
            target_cpa=args.target_cpa, target_roas=args.target_roas, notes=args.notes,
            ga4_property_id=args.ga4_property_id, update=args.update,
        )
        for acc in args.ad_account:
            q.write_upsert_ad_account(conn, ad_account_id=acc, client_id=client["id"], ga4_property_id=overrides.get(acc))
        accounts = q.get_ad_accounts(conn, client["id"])
        return {
            "ok": True,
            "data": {
                "client_id": client["id"],
                "slug": client["slug"],
                "name": client["name"],
                "ad_accounts": [a["id"] for a in accounts],
                "created": not args.update,
            },
            "meta": {"mode": "nao_interativo"},
        }
    finally:
        conn.close()


def run_interactive() -> dict:
    print("Cadastro interativo de cliente (Ctrl+C para cancelar)\n")
    slug = input("client_slug: ").strip()
    name = input("name: ").strip()
    primary_event = input("primary_event [purchase]: ").strip() or "purchase"
    target_cpa = input("target_cpa (opcional): ").strip() or None
    target_roas = input("target_roas (opcional): ").strip() or None
    notes = input("notes (opcional): ").strip() or None
    ga4_property_id = input("ga4_property_id (opcional): ").strip() or None
    accounts_raw = input("ad_account_ids, separadas por virgula (ex.: act_123,act_456): ").strip()
    accounts = [a.strip() for a in accounts_raw.split(",") if a.strip()]

    ns = argparse.Namespace(
        client_slug=slug, name=name, primary_event=primary_event,
        target_cpa=float(target_cpa) if target_cpa else None,
        target_roas=float(target_roas) if target_roas else None,
        notes=notes, ga4_property_id=ga4_property_id, ad_account=accounts,
        ad_account_ga4_override=[], update=False,
    )
    return run_noninteractive(ns)


def main() -> None:
    parser = argparse.ArgumentParser(description="Cadastro de clients/ad_accounts (doc 07 §7.2b)")
    parser.add_argument("--client-slug")
    parser.add_argument("--name")
    parser.add_argument("--primary-event", default="purchase")
    parser.add_argument("--target-cpa", type=float)
    parser.add_argument("--target-roas", type=float)
    parser.add_argument("--notes")
    parser.add_argument("--ga4-property-id")
    parser.add_argument("--ad-account", action="append", default=[])
    parser.add_argument("--ad-account-ga4-override", action="append", default=[])
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()

    # doc 07 §7.2b: "Modo 1 — interativo (sem argumentos)". Nao usar any(vars(args).values())
    # aqui: --primary-event tem default="purchase" (valor truthy), entao esse check
    # nunca seria False mesmo com zero flags passadas — o modo interativo ficava
    # inalcancavel (bug real, achado rodando o script de verdade em 2026-08-01).
    # len(sys.argv) == 1 (so o nome do script) e o sinal correto de "nenhum argumento".
    try:
        if args.client_slug and args.name and args.ad_account:
            result = run_noninteractive(args)
        elif len(sys.argv) == 1:
            result = run_interactive()
        else:
            parser.error("modo nao-interativo exige pelo menos --client-slug, --name e --ad-account")
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": str(exc).split(":")[0], "message": str(exc)}}, ensure_ascii=False))
        raise SystemExit(1)

    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

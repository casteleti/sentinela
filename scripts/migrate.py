"""Aplica migrations pendentes em src/db/migrations/*.sql, em ordem.

Conecta como superusuario (DATABASE_URL_MIGRATE) - unica peca do sistema que roda DDL.
Migrations sao so-aditivas; nenhuma migration aplicada e editada (docs/01 CLAUDE.md).

Uso:
    python scripts/migrate.py
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = ROOT / "src" / "db" / "migrations"


def _load_env() -> str:
    load_dotenv(ROOT / ".env")
    dsn = os.environ.get("DATABASE_URL_MIGRATE")
    if not dsn:
        raise SystemExit("DATABASE_URL_MIGRATE ausente no .env (ver .env.example)")
    return dsn


def _discover_migrations() -> list[tuple[int, Path]]:
    found = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        m = re.match(r"^(\d+)_", path.name)
        if not m:
            continue
        found.append((int(m.group(1)), path))
    found.sort(key=lambda t: t[0])
    return found


def main() -> None:
    dsn = _load_env()
    migrations = _discover_migrations()
    if not migrations:
        print("Nenhuma migration encontrada em", MIGRATIONS_DIR)
        return

    with psycopg.connect(dsn, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INT PRIMARY KEY, applied_at TIMESTAMP NOT NULL DEFAULT now())"
            )
            conn.commit()
            cur.execute("SELECT version FROM schema_migrations")
            applied = {row[0] for row in cur.fetchall()}

        for version, path in migrations:
            if version in applied:
                print(f"[skip] {path.name} (ja aplicada)")
                continue
            print(f"[apply] {path.name}")
            sql = path.read_text(encoding="utf-8")
            try:
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
            except Exception:
                conn.rollback()
                print(f"[erro] {path.name} falhou; rollback aplicado", file=sys.stderr)
                raise
            print(f"[ok] {path.name} aplicada")

    print("Migrations concluidas.")


if __name__ == "__main__":
    main()

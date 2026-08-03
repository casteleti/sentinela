"""scripts/backup_db.py — backup do PostgreSQL local (Docs/19 §5.0, item P0 #1).

Motivo de existir: o cluster local ja caiu 2x numa unica sessao de desenvolvimento
(Docs/19 §6.4) — uma vez perdendo banco e roles por completo. O banco e a memoria
institucional do projeto (diagnosticos, decisoes, aprendizados, historico de
execucao, doc 06) — sem backup, cada incidente apaga tudo nao commitado no Git
(que e so codigo, nunca dado de cliente).

Uso:
    python scripts/backup_db.py            # cria um backup, aplica retencao
    python scripts/backup_db.py --restore <arquivo>   # restaura um backup

Formato: pg_dump em formato custom (-Fc) — comprimido, restauravel seletivamente
via pg_restore. NUNCA inclui .env/secrets/ (isso e dump de DADOS do banco, nao de
configuracao) — mas o arquivo gerado tem dado real de cliente, entao a pasta de
saida (backups/) esta no .gitignore, igual data/ e reports/.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = ROOT / "backups"
RETENTION_COUNT = 14  # mantem os 14 backups mais recentes (~2 semanas se diario)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")


def _find_pg_tool(name: str) -> str:
    """Acha pg_dump/pg_restore: variavel de ambiente PGBIN_DIR, caminho padrao do
    Laragon, ou o PATH do sistema — nesta ordem."""
    env_dir = os.environ.get("PGBIN_DIR")
    if env_dir and (Path(env_dir) / f"{name}.exe").exists():
        return str(Path(env_dir) / f"{name}.exe")
    laragon_default = Path(r"C:\laragon\bin\pgsql\bin") / f"{name}.exe"
    if laragon_default.exists():
        return str(laragon_default)
    return name  # confia no PATH


def _dsn_parts() -> dict[str, str]:
    """Extrai host/port/dbname/user da DATABASE_URL_MIGRATE (superusuario — precisa
    ver todas as tabelas de todos os clientes, RLS nao deveria filtrar o backup)."""
    import re

    dsn = os.environ.get("DATABASE_URL_MIGRATE")
    if not dsn:
        raise SystemExit("DATABASE_URL_MIGRATE ausente no .env")
    m = re.match(r"postgresql://([^:@/]+)(?::[^@]*)?@([^:/]+):(\d+)/(\w+)", dsn)
    if not m:
        raise SystemExit(f"DATABASE_URL_MIGRATE em formato inesperado: {dsn!r}")
    user, host, port, dbname = m.groups()
    return {"user": user, "host": host, "port": port, "dbname": dbname}


def _apply_retention() -> list[str]:
    backups = sorted(BACKUP_DIR.glob("sentinela_*.dump"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = []
    for old in backups[RETENTION_COUNT:]:
        old.unlink()
        removed.append(old.name)
    return removed


def backup() -> dict:
    BACKUP_DIR.mkdir(exist_ok=True)
    parts = _dsn_parts()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = BACKUP_DIR / f"sentinela_{timestamp}.dump"

    pg_dump = _find_pg_tool("pg_dump")
    cmd = [
        pg_dump, "-h", parts["host"], "-p", parts["port"], "-U", parts["user"],
        "-d", parts["dbname"], "-Fc", "-f", str(out_path),
    ]
    env = {**os.environ, "PGPASSWORD": os.environ.get("PGPASSWORD", "")}
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)

    if result.returncode != 0:
        return {"ok": False, "error": {"code": "PG_DUMP_FAILED", "message": result.stderr.strip()}}

    removed = _apply_retention()
    return {
        "ok": True,
        "data": {
            "file": str(out_path),
            "size_bytes": out_path.stat().st_size,
            "removed_by_retention": removed,
            "retention_count": RETENTION_COUNT,
        },
        "meta": {"created_at": timestamp},
    }


def restore(backup_file: str) -> dict:
    path = Path(backup_file)
    if not path.is_absolute():
        path = BACKUP_DIR / backup_file
    if not path.exists():
        return {"ok": False, "error": {"code": "FILE_NOT_FOUND", "message": str(path)}}

    parts = _dsn_parts()
    pg_restore = _find_pg_tool("pg_restore")
    cmd = [
        pg_restore, "-h", parts["host"], "-p", parts["port"], "-U", parts["user"],
        "-d", parts["dbname"], "--clean", "--if-exists", str(path),
    ]
    env = {**os.environ, "PGPASSWORD": os.environ.get("PGPASSWORD", "")}
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)

    # pg_restore retorna != 0 mesmo so com warnings (ex.: objeto ja existe) —
    # nao tratar automaticamente como falha; devolver stderr para o operador julgar.
    return {
        "ok": result.returncode == 0,
        "data": {"file": str(path), "stdout": result.stdout, "stderr": result.stderr},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup/restore do Postgres local (Docs/19 §5.0)")
    parser.add_argument("--restore", metavar="ARQUIVO", help="restaura um backup (nome do arquivo em backups/, ou caminho absoluto)")
    args = parser.parse_args()

    result = restore(args.restore) if args.restore else backup()
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

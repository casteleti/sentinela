"""docs/19 §5.0 P0#1 -- backup do Postgres. Testa so a logica pura (parsing de DSN,
retencao de arquivos antigos); o backup/restore de verdade (scripts/backup_db.py)
foi validado manualmente contra o banco real em 2026-08-01 (pg_dump + pg_restore
num banco temporario, dados conferidos) -- chamar pg_dump/pg_restore de verdade
num teste automatizado exigiria os binarios do Postgres no PATH do CI, fora de
escopo aqui.
"""
import importlib.util
import sys
import time
from pathlib import Path

import pytest

BACKUP_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "backup_db.py"


@pytest.fixture
def backup_module(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL_MIGRATE", "postgresql://postgres@127.0.0.1:5432/sentinela")
    spec = importlib.util.spec_from_file_location("backup_db_under_test", BACKUP_SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.BACKUP_DIR = tmp_path  # isola do backups/ real do repositorio
    return module


def test_dsn_parts_extracts_host_port_db_user(backup_module):
    parts = backup_module._dsn_parts()
    assert parts == {"user": "postgres", "host": "127.0.0.1", "port": "5432", "dbname": "sentinela"}


def test_dsn_parts_raises_without_database_url_migrate(backup_module, monkeypatch):
    monkeypatch.delenv("DATABASE_URL_MIGRATE", raising=False)
    with pytest.raises(SystemExit):
        backup_module._dsn_parts()


def test_retention_keeps_only_the_n_most_recent_backups(backup_module):
    backup_module.RETENTION_COUNT = 3
    files = []
    for i in range(5):
        f = backup_module.BACKUP_DIR / f"sentinela_2026080{i}_000000.dump"
        f.write_text("x")
        os_time = time.time() + i  # garante ordem de mtime crescente e deterministica
        import os

        os.utime(f, (os_time, os_time))
        files.append(f)

    removed = backup_module._apply_retention()

    remaining = sorted(p.name for p in backup_module.BACKUP_DIR.glob("sentinela_*.dump"))
    assert len(remaining) == 3
    # os 3 mais recentes (maior mtime) devem sobrar; os 2 mais antigos, remover
    assert files[4].name in remaining and files[3].name in remaining and files[2].name in remaining
    assert files[0].name in removed and files[1].name in removed


def test_retention_does_nothing_when_under_the_limit(backup_module):
    backup_module.RETENTION_COUNT = 14
    (backup_module.BACKUP_DIR / "sentinela_20260101_000000.dump").write_text("x")
    removed = backup_module._apply_retention()
    assert removed == []

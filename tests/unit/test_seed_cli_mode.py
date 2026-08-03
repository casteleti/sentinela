"""Teste de regressao do bug #8 (Docs/19 secao 3): o modo interativo de
`scripts/seed.py` (doc 07 §7.2b, "Modo 1 — sem argumentos") ficava inalcancavel.
`--primary-event` tem `default="purchase"` (valor truthy), entao a deteccao antiga
`not any(vars(args).values())` nunca era `True` mesmo com zero flags passadas --
`main()` sempre caia no `parser.error(...)`. Achado testando de verdade com stdin
simulado (`printf ... | python seed.py`) em 2026-08-01. Corrigido para checar
`len(sys.argv) == 1`.

`scripts/` nao e um pacote (sem __init__.py) -- carregado por caminho de arquivo.
Nao precisa de banco: mocka `run_interactive`/`run_noninteractive` do proprio
modulo para so observar qual delas main() chama, sem executar de verdade.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

SEED_PATH = Path(__file__).resolve().parents[2] / "scripts" / "seed.py"


@pytest.fixture
def seed_module():
    spec = importlib.util.spec_from_file_location("seed_under_test", SEED_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_zero_arguments_reaches_interactive_mode(monkeypatch, seed_module):
    monkeypatch.setattr(sys, "argv", ["seed.py"])
    called = {}
    monkeypatch.setattr(seed_module, "run_interactive", lambda: called.setdefault("mode", "interactive") or {"ok": True, "data": {}})
    monkeypatch.setattr(seed_module, "run_noninteractive", lambda args: called.setdefault("mode", "noninteractive") or {"ok": True, "data": {}})

    seed_module.main()

    assert called.get("mode") == "interactive"


def test_full_flags_reach_noninteractive_mode(monkeypatch, seed_module):
    monkeypatch.setattr(sys, "argv", ["seed.py", "--client-slug", "x", "--name", "X", "--ad-account", "act_1"])
    called = {}
    monkeypatch.setattr(seed_module, "run_interactive", lambda: called.setdefault("mode", "interactive") or {"ok": True, "data": {}})
    monkeypatch.setattr(seed_module, "run_noninteractive", lambda args: called.setdefault("mode", "noninteractive") or {"ok": True, "data": {}})

    seed_module.main()

    assert called.get("mode") == "noninteractive"


def test_partial_flags_error_instead_of_silently_picking_a_mode(monkeypatch, seed_module):
    # regressao especifica do bug: com --primary-event sozinho (tem default truthy
    # mesmo sem ser passado explicitamente por outros argumentos parciais), o script
    # nao deve nem tentar interativo nem nao-interativo -- deve recusar com clareza.
    monkeypatch.setattr(sys, "argv", ["seed.py", "--client-slug", "x"])
    with pytest.raises(SystemExit):
        seed_module.main()

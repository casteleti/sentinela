"""docs/10-riscos-tecnicos.md #11: check do YAML sem handler = drift silencioso.

Garante que todo check_id de `checklists/auditoria_v1.yaml` (exceto severity=
'processo', que nao gera diagnostico por desenho — doc 04 §4.4 item 3) tem uma
entrada resolvivel em `analysis.anomalies.CHECK_HANDLERS`, e que o registro nao
lista handler para nenhum check_id que nao existe no YAML (drift nos dois sentidos).
"""
import importlib
from pathlib import Path

import yaml

from analysis.anomalies import CHECK_HANDLERS

YAML_PATH = Path(__file__).resolve().parents[2] / "checklists" / "auditoria_v1.yaml"


def _load_active_check_ids() -> dict[str, str]:
    """check_id -> severity, so das secoes ativas (nao inclui candidatos_v1_1)."""
    data = yaml.safe_load(YAML_PATH.read_text(encoding="utf-8"))
    result = {}
    for section in data["sections"]:
        for check in section["checks"]:
            result[check["check_id"]] = check.get("severity") or check.get("severity_map")
    return result


def test_every_active_non_processo_check_has_a_handler_entry():
    check_ids = _load_active_check_ids()
    for check_id, severity in check_ids.items():
        assert check_id in CHECK_HANDLERS, f"{check_id} existe no YAML mas nao em CHECK_HANDLERS (doc 10 risco #11)"
        if severity == "processo":
            assert CHECK_HANDLERS[check_id] is None, f"{check_id} e 'processo' mas tem handler mecanico registrado"
        else:
            assert CHECK_HANDLERS[check_id] is not None, f"{check_id} nao tem handler mecanico (drift YAML/codigo)"


def test_check_handlers_registry_has_no_entry_outside_the_yaml():
    check_ids = _load_active_check_ids()
    extra = set(CHECK_HANDLERS) - set(check_ids)
    assert extra == set(), f"CHECK_HANDLERS referencia check_id(s) que nao existem no YAML: {extra}"


def test_every_registered_handler_is_actually_importable():
    for check_id, dotted_path in CHECK_HANDLERS.items():
        if dotted_path is None:
            continue
        module_path, func_name = dotted_path.rsplit(".", 1)
        module = importlib.import_module(module_path)
        assert hasattr(module, func_name), f"{check_id}: {dotted_path} nao existe de verdade (registro desatualizado)"
        assert callable(getattr(module, func_name))


def test_trk04_candidate_is_not_in_active_check_ids_or_handlers():
    # TRK-04 e candidato v1.1 (doc 04 §4.5) — nao deve aparecer como check ativo,
    # nem precisar de handler registrado enquanto nao for promovido.
    check_ids = _load_active_check_ids()
    assert "TRK-04" not in check_ids
    assert "TRK-04" not in CHECK_HANDLERS

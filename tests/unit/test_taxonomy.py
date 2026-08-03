"""Docs/16-extensibilidade.md SS16.7 -- analysis/taxonomy.py."""
from analysis.taxonomy import validate_tags


def test_empty_or_none_tags_are_valid():
    assert validate_tags(None) == []
    assert validate_tags({}) == []


def test_valid_tags_pass():
    assert validate_tags({"angulo": "dor", "funnel_stage": "meio"}) == []


def test_unknown_key_is_error():
    errors = validate_tags({"cor_favorita": "azul"})
    assert len(errors) == 1
    assert "chave de tag desconhecida" in errors[0]


def test_invalid_value_for_known_key_is_error():
    errors = validate_tags({"angulo": "engracado"})
    assert len(errors) == 1
    assert "valor invalido" in errors[0]


def test_multiple_errors_accumulate():
    errors = validate_tags({"angulo": "engracado", "formato": "gif"})
    assert len(errors) == 2

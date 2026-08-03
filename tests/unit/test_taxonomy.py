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


def test_all_eight_axes_accept_valid_values():
    tags = {
        "angulo": "dor",
        "formato": "reel",
        "funnel_stage": "fundo",
        "gatilho": "scarcity",
        "oferta": "garantia",
        "cta": "falar_whatsapp",
        "layout_lp": "multi_step",
        "prova": "depoimento",
    }
    assert validate_tags(tags) == []


def test_new_axes_reject_invalid_values():
    errors = validate_tags({"gatilho": "inventado", "oferta": "inventado", "cta": "inventado"})
    assert len(errors) == 3

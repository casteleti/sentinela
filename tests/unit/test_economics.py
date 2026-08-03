"""Docs/16-extensibilidade.md SS16.5 -- analysis/economics.py."""
import pytest

from analysis.economics import assess_roas_vs_breakeven, break_even_roas


def test_break_even_roas_basic():
    assert break_even_roas(0.30) == pytest.approx(3.333, abs=0.01)


def test_break_even_roas_none_when_margin_missing():
    assert break_even_roas(None) is None


def test_break_even_roas_none_when_margin_out_of_range():
    assert break_even_roas(0) is None
    assert break_even_roas(1.5) is None
    assert break_even_roas(-0.1) is None


def test_assess_declares_explicitly_when_margin_missing():
    result = assess_roas_vs_breakeven(roas_reportado=3.0, margem_liquida_pct=None)
    assert result.break_even_roas is None
    assert "nao calculavel" in result.reason
    assert result.acima_da_meta_mas_abaixo_do_breakeven is None


def test_assess_flags_roas_above_target_but_below_breakeven():
    # margem 30% -> break-even 3.33x; meta = 3.0x; ROAS reportado = 3.1x
    # bate a meta, mas fica abaixo do break-even real -- prejuizo disfarcado.
    result = assess_roas_vs_breakeven(roas_reportado=3.1, margem_liquida_pct=0.30, meta_valor_alvo=3.0)
    assert result.acima_da_meta_mas_abaixo_do_breakeven is True
    assert "prejuizo apesar de bater a meta" in result.reason


def test_assess_positive_margin_above_breakeven():
    result = assess_roas_vs_breakeven(roas_reportado=4.0, margem_liquida_pct=0.30, meta_valor_alvo=3.0)
    assert result.acima_da_meta_mas_abaixo_do_breakeven is False
    assert "margem positiva" in result.reason


def test_assess_below_breakeven_without_meta_target():
    result = assess_roas_vs_breakeven(roas_reportado=2.0, margem_liquida_pct=0.30)
    assert result.acima_da_meta_mas_abaixo_do_breakeven is False
    assert "prejuizo" in result.reason

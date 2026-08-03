"""Docs/16-extensibilidade.md SS16.5/SS16.9 -- analysis/economics.py."""
import pytest

from analysis.economics import (
    assess_roas_vs_breakeven,
    assess_saturation,
    assess_saturation_persistent,
    break_even_roas,
    marginal_roas,
)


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


# ── SS16.9 itens 2-3: ROAS marginal / saturacao ─────────────────────────────

def test_marginal_roas_basic():
    # spend sobe de 1000 para 2000 (+1000), revenue sobe de 3000 para 4500 (+1500)
    assert marginal_roas(1000, 3000, 2000, 4500) == pytest.approx(1.5)


def test_marginal_roas_none_when_no_spend_delta():
    assert marginal_roas(1000, 3000, 1000, 3500) is None


def test_assess_saturation_below_breakeven():
    # margem 30% -> break-even 3.33x; marginal 1.5x < break-even
    result = assess_saturation(1000, 3000, 2000, 4500, margem_liquida_pct=0.30)
    assert result.saturado is True
    assert "abaixo do break-even" in result.reason


def test_assess_saturation_above_breakeven():
    # marginal roas = (10000-3000)/(2000-1000) = 7.0x, acima do break-even 3.33x
    result = assess_saturation(1000, 3000, 2000, 10000, margem_liquida_pct=0.30)
    assert result.saturado is False
    assert "ainda compensa" in result.reason


def test_assess_saturation_declares_when_breakeven_missing():
    result = assess_saturation(1000, 3000, 2000, 4500, margem_liquida_pct=None)
    assert result.saturado is False
    assert "nao calculavel" in result.reason


def test_persistent_saturation_requires_minimum_periods():
    comparisons = [(1000, 3000, 2000, 4500)]  # so 1, minimo default 3
    result = assess_saturation_persistent(comparisons, margem_liquida_pct=0.30)
    assert result.saturado is False
    assert "minimo 3" in result.reason


def test_persistent_saturation_true_when_all_recent_below_breakeven():
    comparisons = [
        (1000, 3000, 2000, 4500),   # marginal 1.5x
        (2000, 4500, 3000, 6000),   # marginal 1.5x
        (3000, 6000, 4000, 7500),   # marginal 1.5x
    ]
    result = assess_saturation_persistent(comparisons, margem_liquida_pct=0.30, min_periods=3)
    assert result.saturado is True
    assert "otimizacao local esgotada" in result.reason


def test_persistent_saturation_false_when_not_all_recent_below_breakeven():
    comparisons = [
        (1000, 3000, 2000, 4500),    # marginal 1.5x (abaixo do break-even)
        (2000, 4500, 3000, 13500),   # marginal 9.0x (acima do break-even)
        (3000, 13500, 4000, 15000),  # marginal 1.5x (abaixo do break-even)
    ]
    result = assess_saturation_persistent(comparisons, margem_liquida_pct=0.30, min_periods=3)
    assert result.saturado is False
    assert "nao persistente" in result.reason

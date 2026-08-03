"""Docs/16-extensibilidade.md SS16.6 -- analysis/significance.py."""
from analysis.significance import two_proportion_z_test


def test_insufficient_volume_is_always_inconclusive_even_if_gap_looks_big():
    # B parece 3x melhor que A, mas so 3 conversoes por braco -- anti-peeking.
    result = two_proportion_z_test(conversions_a=3, trials_a=100, conversions_b=9, trials_b=100)
    assert result.resultado == "inconclusivo"
    assert "volume insuficiente" in result.reason


def test_clear_winner_b_with_enough_volume():
    result = two_proportion_z_test(conversions_a=20, trials_a=1000, conversions_b=60, trials_b=1000)
    assert result.resultado == "vencedor_b"
    assert result.p_value is not None and result.p_value < 0.05
    assert result.rate_b > result.rate_a


def test_clear_winner_a_with_enough_volume():
    result = two_proportion_z_test(conversions_a=60, trials_a=1000, conversions_b=20, trials_b=1000)
    assert result.resultado == "vencedor_a"


def test_no_real_difference_is_inconclusive():
    result = two_proportion_z_test(conversions_a=50, trials_a=1000, conversions_b=52, trials_b=1000)
    assert result.resultado == "inconclusivo"
    assert "nao significativa" in result.reason


def test_zero_trials_never_crashes():
    result = two_proportion_z_test(conversions_a=0, trials_a=0, conversions_b=10, trials_b=100)
    assert result.resultado == "inconclusivo"
    assert result.rate_a is None


def test_custom_min_conversions_gate_is_respected():
    result = two_proportion_z_test(
        conversions_a=10, trials_a=200, conversions_b=30, trials_b=200, min_conversions_per_arm=50,
    )
    assert result.resultado == "inconclusivo"
    assert "minimo 50 por braco" in result.reason

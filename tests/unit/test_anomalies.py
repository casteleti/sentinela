"""docs/09-testes.md §9.1 — analysis/anomalies.py."""
import datetime as dt

from analysis.anomalies import check_volume_gates, detect_anomaly


def _series(values: list[float]) -> list[dict]:
    start = dt.date(2026, 1, 1)
    return [{"date": start + dt.timedelta(days=i), "value": v} for i, v in enumerate(values)]


def test_detect_anomaly_triggers_above_threshold():
    baseline = [10.0] * 14
    recent = [16.0, 16.0, 16.0]  # +60% frente a baseline de 10
    flag = detect_anomaly(_series(baseline + recent), window_days=14, recent_days=3, threshold_pct=0.30)
    assert flag.triggered is True
    assert flag.delta_pct > 0.30


def test_detect_anomaly_does_not_trigger_within_threshold():
    baseline = [10.0] * 14
    recent = [10.5, 10.5, 10.5]
    flag = detect_anomaly(_series(baseline + recent), window_days=14, recent_days=3, threshold_pct=0.30)
    assert flag.triggered is False


def test_detect_anomaly_below_direction():
    baseline = [10.0] * 14
    recent = [5.0, 5.0, 5.0]
    flag = detect_anomaly(_series(baseline + recent), window_days=14, recent_days=3, threshold_pct=0.25, direction="below")
    assert flag.triggered is True


def test_detect_anomaly_insufficient_series_never_triggers():
    flag = detect_anomaly(_series([10.0, 10.0]), min_days_series=7)
    assert flag.triggered is False
    assert "min_days_series" in flag.reason


def test_volume_gates_suppress_low_volume():
    ok, failures = check_volume_gates(impressions=500, conversions=2, spend=10, target_cpa=50)
    assert ok is False
    assert any("min_impressions_creative" in f for f in failures)
    assert any("min_conversions_cpa" in f for f in failures)


def test_volume_gates_pass_with_enough_volume():
    ok, failures = check_volume_gates(impressions=5000, conversions=10, spend=200, target_cpa=50)
    assert ok is True
    assert failures == []

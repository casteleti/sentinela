"""docs/09-testes.md §9.1 — analysis/anomalies.py."""
import datetime as dt

from analysis.anomalies import check_volume_gates, detect_anomaly, detect_anomaly_weekday_aware


def _series(values: list[float]) -> list[dict]:
    start = dt.date(2026, 1, 1)
    return [{"date": start + dt.timedelta(days=i), "value": v} for i, v in enumerate(values)]


def _weekly_series(values: list[float], start: dt.date = dt.date(2026, 1, 5)) -> list[dict]:
    """Pontos espacados 7 dias (mesmo dia da semana), um por `values`."""
    return [{"date": start + dt.timedelta(weeks=i), "value": v} for i, v in enumerate(values)]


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


# ── detect_anomaly_weekday_aware (doc 16 §16.11 item 1) ─────────────────────

def test_weekday_aware_triggers_on_spike_vs_same_weekday_baseline():
    # 4 semanas do mesmo dia da semana em 10.0, ultima semana salta para 16.0 (+60%)
    series = _weekly_series([10.0, 10.0, 10.0, 10.0, 16.0])
    flag = detect_anomaly_weekday_aware(series, reference_weeks=4, threshold_pct=0.30)
    assert flag.triggered is True
    assert flag.baseline == 10.0


def test_weekday_aware_does_not_trigger_within_threshold():
    series = _weekly_series([10.0, 10.0, 10.0, 10.0, 10.5])
    flag = detect_anomaly_weekday_aware(series, reference_weeks=4, threshold_pct=0.30)
    assert flag.triggered is False


def test_weekday_aware_insufficient_history_never_triggers():
    # so 2 semanas anteriores do mesmo dia, minimo exigido e 4
    series = _weekly_series([10.0, 10.0, 20.0])
    flag = detect_anomaly_weekday_aware(series, reference_weeks=4, threshold_pct=0.30)
    assert flag.triggered is False
    assert "menos de 4" in flag.reason


def test_weekday_aware_ignores_other_weekdays_in_baseline():
    # Intercala dia_alvo=10 (baixo) com outro dia da semana=100 (alto) --
    # se o algoritmo nao filtrasse por dia da semana, a baseline pareceria
    # muito mais alta e o spike do dia_alvo pareceria normal.
    start = dt.date(2026, 1, 5)
    series = []
    for week in range(5):
        series.append({"date": start + dt.timedelta(weeks=week), "value": 10.0})  # dia_alvo
        series.append({"date": start + dt.timedelta(weeks=week, days=1), "value": 100.0})  # outro dia
    series[-2]["value"] = 17.0  # ultimo dia_alvo salta para 17 (+70% vs baseline 10)
    # series[-1] eh o "outro dia" da ultima semana -- reordena para o dia_alvo ser o ultimo ponto
    series = sorted(series, key=lambda p: p["date"])
    # remove o ultimo ponto (outro dia) para que series[-1] seja o dia_alvo mais recente
    series = [p for p in series if not (p["date"] == start + dt.timedelta(weeks=4, days=1))]
    flag = detect_anomaly_weekday_aware(series, reference_weeks=4, threshold_pct=0.30)
    assert flag.triggered is True
    assert flag.baseline == 10.0

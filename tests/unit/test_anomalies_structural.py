"""docs/09-testes.md §9.1 — handlers estruturais novos (STR-*, TRK-02/03, BUD-03/04,
CRE-02/03/04) adicionados a analysis/anomalies.py para fechar o drift do doc 10 #11.
"""
import datetime as dt

from analysis.anomalies import (
    check_bud03_budget_misallocation,
    check_bud04_pacing,
    check_cre02_low_relative_quality,
    check_cre03_creative_concentration,
    check_cre04_stalled_creative,
    check_str01_learning_stuck,
    check_str02_fragmentation,
    check_str03_zero_conversion_spend,
    check_str04_audience_overlap,
    check_trk02_utm_missing,
    check_trk03_sudden_drop,
)


def _series(values: list[float]) -> list[dict]:
    start = dt.date(2026, 1, 1)
    return [{"date": start + dt.timedelta(days=i), "value": v} for i, v in enumerate(values)]


# ── TRK-02 ───────────────────────────────────────────────────────────────

def test_trk02_flags_ad_without_utm():
    ads = [{"ad_id": "1", "url_tags": None}, {"ad_id": "2", "url_tags": "utm_source=facebook&utm_medium=cpc&utm_campaign=x"}]
    flag = check_trk02_utm_missing(ads)
    assert flag.triggered is True
    assert flag.details["missing_ad_ids"] == ["1"]


def test_trk02_flags_ad_with_wrong_source():
    ads = [{"ad_id": "1", "url_tags": "utm_source=google&utm_medium=cpc&utm_campaign=x"}]
    flag = check_trk02_utm_missing(ads)
    assert flag.triggered is True


def test_trk02_no_flag_when_all_ads_have_valid_utm():
    ads = [
        {"ad_id": "1", "url_tags": "utm_source=facebook&utm_medium=cpc&utm_campaign=x"},
        {"ad_id": "2", "url_tags": "utm_source=meta&utm_medium=paid_social&utm_campaign=y"},
    ]
    flag = check_trk02_utm_missing(ads)
    assert flag.triggered is False
    assert flag.details["missing_count"] == 0


# ── TRK-03 ───────────────────────────────────────────────────────────────

def test_trk03_triggers_when_conversions_drop_and_spend_stable():
    conv = _series([10.0] * 14 + [3.0, 3.0, 3.0])  # -70%
    spend = _series([100.0] * 17)  # estavel
    flag = check_trk03_sudden_drop(conv, spend)
    assert flag.triggered is True


def test_trk03_does_not_trigger_when_spend_also_dropped():
    conv = _series([10.0] * 14 + [3.0, 3.0, 3.0])
    spend = _series([100.0] * 14 + [30.0, 30.0, 30.0])  # spend tambem caiu -70%
    flag = check_trk03_sudden_drop(conv, spend)
    assert flag.triggered is False


def test_trk03_does_not_trigger_without_conversion_drop():
    conv = _series([10.0] * 17)
    spend = _series([100.0] * 17)
    flag = check_trk03_sudden_drop(conv, spend)
    assert flag.triggered is False


# ── STR-01 ───────────────────────────────────────────────────────────────

def test_str01_triggers_when_learning_not_success_after_min_days():
    adset = {"start_time": "2026-01-01T00:00:00+0000", "learning_stage_info": {"status": "LEARNING"}}
    flag = check_str01_learning_stuck(adset, _series([10] * 7), today=dt.date(2026, 1, 15))
    assert flag.triggered is True
    assert flag.details["learning_stage"] == "LEARNING"


def test_str01_not_triggered_before_min_days_active():
    adset = {"start_time": "2026-01-10T00:00:00+0000", "learning_stage_info": {"status": "LEARNING"}}
    flag = check_str01_learning_stuck(adset, _series([10] * 7), today=dt.date(2026, 1, 12))
    assert flag.triggered is False
    assert "veiculacao" in flag.reason


def test_str01_not_triggered_when_success_and_volume_ok():
    adset = {"start_time": "2026-01-01T00:00:00+0000", "learning_stage_info": {"status": "SUCCESS"}}
    flag = check_str01_learning_stuck(adset, _series([10] * 7), min_weekly_conversions=50, today=dt.date(2026, 1, 15))
    assert flag.triggered is False  # SUCCESS e projetado 70 >= 50 -> nao dispara
    assert flag.details["projected_weekly_conversions"] == 70


def test_str01_triggered_when_success_but_low_projected_volume():
    adset = {"start_time": "2026-01-01T00:00:00+0000", "learning_stage_info": {"status": "SUCCESS"}}
    flag = check_str01_learning_stuck(adset, _series([1] * 7), min_weekly_conversions=50, today=dt.date(2026, 1, 15))
    assert flag.triggered is True
    assert flag.details["projected_weekly_conversions"] == 7


# ── STR-02 ───────────────────────────────────────────────────────────────

def test_str02_triggers_when_average_spend_below_target_cpa():
    flag = check_str02_fragmentation(daily_spend_per_active_adset=[5.0, 6.0, 4.0], target_cpa=50.0)
    assert flag.triggered is True


def test_str02_not_triggered_when_average_spend_above_target_cpa():
    flag = check_str02_fragmentation(daily_spend_per_active_adset=[60.0, 55.0], target_cpa=50.0)
    assert flag.triggered is False


def test_str02_not_evaluated_without_target_cpa():
    flag = check_str02_fragmentation(daily_spend_per_active_adset=[5.0], target_cpa=None)
    assert flag.triggered is False
    assert "nao configurado" in flag.reason


# ── STR-03 ───────────────────────────────────────────────────────────────

def test_str03_triggers_on_spend_without_conversion():
    flag = check_str03_zero_conversion_spend(spend_14d=500.0, conversions_14d=0, min_spend_entity=100.0)
    assert flag.triggered is True


def test_str03_not_triggered_with_conversions():
    flag = check_str03_zero_conversion_spend(spend_14d=500.0, conversions_14d=3, min_spend_entity=100.0)
    assert flag.triggered is False


def test_str03_not_triggered_below_min_spend():
    flag = check_str03_zero_conversion_spend(spend_14d=50.0, conversions_14d=0, min_spend_entity=100.0)
    assert flag.triggered is False


# ── STR-04 ───────────────────────────────────────────────────────────────

def test_str04_flags_overlap_within_same_campaign():
    adsets = [
        {"id": "a1", "campaign_id": "c1", "status": "ACTIVE", "custom_audience_ids": {"aud1", "aud2"}},
        {"id": "a2", "campaign_id": "c1", "status": "ACTIVE", "custom_audience_ids": {"aud2", "aud3"}},
    ]
    flag = check_str04_audience_overlap(adsets)
    assert flag.triggered is True
    assert flag.details["overlaps"][0]["shared_audience_ids"] == ["aud2"]


def test_str04_no_flag_across_different_campaigns():
    adsets = [
        {"id": "a1", "campaign_id": "c1", "status": "ACTIVE", "custom_audience_ids": {"aud1"}},
        {"id": "a2", "campaign_id": "c2", "status": "ACTIVE", "custom_audience_ids": {"aud1"}},
    ]
    flag = check_str04_audience_overlap(adsets)
    assert flag.triggered is False


def test_str04_ignores_paused_adsets():
    adsets = [
        {"id": "a1", "campaign_id": "c1", "status": "PAUSED", "custom_audience_ids": {"aud1"}},
        {"id": "a2", "campaign_id": "c1", "status": "ACTIVE", "custom_audience_ids": {"aud1"}},
    ]
    flag = check_str04_audience_overlap(adsets)
    assert flag.triggered is False


# ── BUD-03 ───────────────────────────────────────────────────────────────

def test_bud03_triggers_when_high_cpa_adsets_dominate_spend():
    adsets = [
        {"adset_id": "a1", "spend": 800.0, "cpa": 100.0},  # cpa > 1.5x50=75
        {"adset_id": "a2", "spend": 200.0, "cpa": 40.0},
    ]
    flag = check_bud03_budget_misallocation(adsets, target_cpa=50.0)
    assert flag.triggered is True
    assert flag.details["share_high_cpa_spend"] == 0.8


def test_bud03_not_triggered_when_high_cpa_share_is_small():
    adsets = [
        {"adset_id": "a1", "spend": 100.0, "cpa": 100.0},
        {"adset_id": "a2", "spend": 900.0, "cpa": 40.0},
    ]
    flag = check_bud03_budget_misallocation(adsets, target_cpa=50.0)
    assert flag.triggered is False


# ── BUD-04 ───────────────────────────────────────────────────────────────

def test_bud04_triggers_on_cap_hit():
    flag = check_bud04_pacing(amount_spent=950.0, spend_cap=1000.0, daily_spend_series=[], daily_budget_sum=None)
    assert flag.triggered is True
    assert flag.details["cap_hit"] is True


def test_bud04_triggers_on_subentrega():
    series = _series([20.0, 20.0, 20.0])
    flag = check_bud04_pacing(amount_spent=None, spend_cap=None, daily_spend_series=series, daily_budget_sum=100.0)
    assert flag.triggered is True
    assert flag.details["subentrega"] is True


def test_bud04_not_triggered_within_expected_pacing():
    series = _series([90.0, 95.0, 100.0])
    flag = check_bud04_pacing(amount_spent=500.0, spend_cap=2000.0, daily_spend_series=series, daily_budget_sum=100.0)
    assert flag.triggered is False


# ── CRE-02 ───────────────────────────────────────────────────────────────

def test_cre02_triggers_when_ad_ctr_well_below_adset_median():
    flag = check_cre02_low_relative_quality(ad_ctr=0.5, adset_ad_ctrs=[2.0, 2.2, 1.8])
    assert flag.triggered is True


def test_cre02_not_triggered_when_ad_ctr_close_to_median():
    flag = check_cre02_low_relative_quality(ad_ctr=1.9, adset_ad_ctrs=[2.0, 2.2, 1.8])
    assert flag.triggered is False


def test_cre02_not_evaluated_with_insufficient_peer_data():
    flag = check_cre02_low_relative_quality(ad_ctr=0.5, adset_ad_ctrs=[2.0])
    assert flag.triggered is False
    assert "insuficientes" in flag.reason


# ── CRE-03 ───────────────────────────────────────────────────────────────

def test_cre03_triggers_on_concentration_and_high_frequency():
    ads = [{"ad_id": "1", "spend": 850.0}, {"ad_id": "2", "spend": 150.0}]
    flag = check_cre03_creative_concentration(ads, frequency_7d=4.0)
    assert flag.triggered is True
    assert flag.details["top_ad_id"] == "1"


def test_cre03_not_triggered_when_spend_is_balanced():
    ads = [{"ad_id": "1", "spend": 500.0}, {"ad_id": "2", "spend": 500.0}]
    flag = check_cre03_creative_concentration(ads, frequency_7d=4.0)
    assert flag.triggered is False


def test_cre03_not_triggered_when_frequency_low_despite_concentration():
    ads = [{"ad_id": "1", "spend": 900.0}, {"ad_id": "2", "spend": 100.0}]
    flag = check_cre03_creative_concentration(ads, frequency_7d=1.0)
    assert flag.triggered is False


# ── CRE-04 ───────────────────────────────────────────────────────────────

def test_cre04_triggers_on_active_ad_with_low_impressions_in_delivering_adset():
    flag = check_cre04_stalled_creative(ad_status="ACTIVE", ad_effective_status="ACTIVE", impressions_7d=10, adset_is_delivering=True)
    assert flag.triggered is True


def test_cre04_not_triggered_when_adset_not_delivering():
    flag = check_cre04_stalled_creative(ad_status="ACTIVE", ad_effective_status="ACTIVE", impressions_7d=10, adset_is_delivering=False)
    assert flag.triggered is False


def test_cre04_not_triggered_when_ad_not_active():
    flag = check_cre04_stalled_creative(ad_status="PAUSED", ad_effective_status="PAUSED", impressions_7d=10, adset_is_delivering=True)
    assert flag.triggered is False

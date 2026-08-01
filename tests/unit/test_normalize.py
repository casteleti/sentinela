"""docs/09-testes.md §9.1 — meta/normalize.py."""
from meta.normalize import (
    cents_to_currency,
    check_primary_event_coverage,
    map_actions_to_conversions,
    normalize_campaign,
    normalize_insights_row,
    summarize_targeting,
)


def test_cents_to_currency():
    assert cents_to_currency(10050) == 100.5
    assert cents_to_currency(None) is None


def test_normalize_campaign_converts_cents():
    raw = {"id": "123", "name": "Camp 1", "objective": "OUTCOME_SALES", "status": "ACTIVE",
           "effective_status": "ACTIVE", "daily_budget": "5000", "lifetime_budget": None}
    row = normalize_campaign(raw, client_id=1, ad_account_id="act_1", snapshot_date="2026-01-01")
    assert row["daily_budget"] == 50.0
    assert row["entity_type"] == "campaign"
    assert row["entity_id"] == "123"


def test_summarize_targeting_extracts_key_fields():
    targeting = {
        "geo_locations": {"countries": ["BR"]},
        "age_min": 18, "age_max": 45, "genders": [1, 2],
        "custom_audiences": [{"id": "1", "name": "Lookalike"}],
        "targeting_automation": {"advantage_audience": 1},
    }
    summary = summarize_targeting(targeting)
    assert summary["geos"] == ["BR"]
    assert summary["age_min"] == 18
    assert summary["custom_audiences"] == [{"id": "1", "name": "Lookalike"}]
    assert summary["advantage_audience"] == 1


def test_summarize_targeting_empty():
    assert summarize_targeting(None) == {}


def test_map_actions_to_conversions_matches_primary_event():
    actions = [{"action_type": "lead", "value": "3"}, {"action_type": "purchase", "value": "7"}]
    conv, _ = map_actions_to_conversions(actions, "purchase")
    assert conv == 7.0


def test_map_actions_to_conversions_no_match():
    conv, _ = map_actions_to_conversions([{"action_type": "lead", "value": "3"}], "purchase")
    assert conv is None


def test_normalize_insights_row_computes_cpa_and_roas():
    raw = {
        "spend": "100", "impressions": "1000", "clicks": "50", "ctr": "5.0",
        "actions": [{"action_type": "purchase", "value": "5"}],
        "action_values": [{"action_type": "purchase", "value": "500"}],
    }
    row = normalize_insights_row(raw, 1, "act_1", "campaign", "123", "2026-01-01", "purchase")
    assert row["conversions"] == 5.0
    assert row["conversion_value"] == 500.0
    assert row["cpa"] == 20.0
    assert row["roas"] == 5.0


def test_check_primary_event_coverage_warns_when_spend_exists_but_never_matches():
    # achado real (2026-08-01, conta Brazilleads): primary_event='purchase' mas
    # campanhas sao de geracao de leads -> conversions sempre None apesar de spend>0
    msg = check_primary_event_coverage(campaign_spend_rows=18, campaign_conversion_matches=0, primary_event="purchase", days=90)
    assert msg is not None
    assert "purchase" in msg
    assert "18" in msg


def test_check_primary_event_coverage_silent_when_matches_exist():
    msg = check_primary_event_coverage(campaign_spend_rows=18, campaign_conversion_matches=5, primary_event="purchase", days=90)
    assert msg is None


def test_check_primary_event_coverage_silent_when_no_spend_at_all():
    # conta pausada sem nenhuma linha de spend -> nao ha base para julgar o evento
    msg = check_primary_event_coverage(campaign_spend_rows=0, campaign_conversion_matches=0, primary_event="purchase", days=90)
    assert msg is None

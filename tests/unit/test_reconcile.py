"""docs/09-testes.md §9.1 — analysis/reconcile.py (nao tinha teste ate agora)."""
from analysis.reconcile import (
    ALERTA_ABAIXO,
    ALERTA_ACIMA,
    CLICK_SESSION_RATIO_MIN,
    fallback_by_source_medium,
    join_by_campaign_name_or_id,
    reconcile_campaign,
)


def test_reconcile_campaign_within_expected_range_no_flag():
    # Meta 20% acima do GA4 -> dentro da faixa esperada (5%-40% acima), sem flag
    result = reconcile_campaign("Camp A", conv_meta=120, conv_ga4=100)
    assert result["ratio"] == 1.2
    assert result["flags"] == []


def test_reconcile_campaign_flags_acima_quando_meta_muito_maior_que_ga4():
    # Meta 50% acima do GA4 -> ultrapassa ALERTA_ACIMA (0.40)
    result = reconcile_campaign("Camp A", conv_meta=150, conv_ga4=100)
    assert result["ratio"] == 1.5
    assert "TRK-01_acima" in result["flags"]


def test_reconcile_campaign_flags_abaixo_quando_meta_menor_que_ga4():
    # Meta abaixo do GA4 -> ultrapassa ALERTA_ABAIXO (-0.05)
    result = reconcile_campaign("Camp A", conv_meta=90, conv_ga4=100)
    assert result["ratio"] == 0.9
    assert "TRK-01_abaixo" in result["flags"]


def test_reconcile_campaign_sem_conv_ga4_ratio_none():
    result = reconcile_campaign("Camp A", conv_meta=10, conv_ga4=0)
    assert result["ratio"] is None
    assert result["flags"] == []


def test_reconcile_campaign_click_session_ratio_low_flags_trk04_candidato():
    # clicks_meta >> sessions_ga4 -> ratio (sessions/clicks) baixo -> candidato dispara
    # (doc 05 §5.3 exemplo: clicks=4300, sessions=3700 -> ratio=0.86; aqui exageramos
    # a discrepancia para forcar ratio < 0.70)
    result = reconcile_campaign(
        "Camp A", conv_meta=100, conv_ga4=95, clicks_meta=1000, sessions_ga4=350,
    )
    assert result["click_session_ratio"] == 0.35
    assert result["click_session_ratio"] < CLICK_SESSION_RATIO_MIN
    assert "TRK-04_candidato" in result["flags"]
    # TRK-04 e so candidato v1.1 (doc 04 §4.5) — nao deve aparecer como TRK-01
    assert "TRK-01_acima" not in result["flags"]


def test_reconcile_campaign_click_session_ratio_none_without_clicks_or_sessions():
    result = reconcile_campaign("Camp A", conv_meta=10, conv_ga4=10, clicks_meta=None, sessions_ga4=None)
    assert result["click_session_ratio"] is None


def test_join_by_campaign_name_or_id_matches_ga4_rows_to_meta_rows():
    meta_rows = [
        {"campaign_name": "Camp A", "conversions": 100, "clicks": 500},
        {"campaign_name": "Camp B", "conversions": 50, "clicks": 200},
    ]
    ga4_rows = [
        {"sessionCampaignName": "Camp A", "sessions": 400, "keyEvents": 95},
        {"sessionCampaignName": "Camp A", "sessions": 100, "keyEvents": 5},  # agrega no mesmo nome
        {"sessionCampaignName": "Camp B", "sessions": 150, "keyEvents": 48},
    ]
    results = join_by_campaign_name_or_id(meta_rows, ga4_rows)
    assert len(results) == 2
    camp_a = next(r for r in results if r["campaign"] == "Camp A")
    assert camp_a["conv_ga4"] == 100.0  # 95 + 5, agregado por nome
    assert camp_a["sessions_ga4"] == 500.0  # 400 + 100


def test_join_by_campaign_name_or_id_sem_correspondencia_ga4_usa_zero():
    meta_rows = [{"campaign_name": "Camp Sem GA4", "conversions": 30, "clicks": 100}]
    results = join_by_campaign_name_or_id(meta_rows, ga4_rows=[])
    assert results[0]["conv_ga4"] == 0
    assert results[0]["sessions_ga4"] == 0


def test_fallback_by_source_medium_filtra_por_source_e_medium_validos():
    ga4_rows = [
        {"sessionSource": "facebook", "sessionMedium": "paid_social", "keyEvents": 40},
        {"sessionSource": "instagram", "sessionMedium": "cpc", "keyEvents": 10},
        {"sessionSource": "google", "sessionMedium": "cpc", "keyEvents": 999},  # nao deve contar
        {"sessionSource": "facebook", "sessionMedium": "organic", "keyEvents": 999},  # medium invalido, nao conta
    ]
    result = fallback_by_source_medium(conv_meta_total=55, ga4_rows=ga4_rows)
    assert result["conv_ga4"] == 50.0
    assert result["conv_meta"] == 55
    assert result["campaign"] == "__agregado_source_medium__"


def test_thresholds_match_doc05_expected_range():
    # trava de regressao: se alguem mudar a faixa esperada sem atualizar doc 05,
    # este teste falha de proposito (mesmo espirito do doc 09 §9.3 para o checklist)
    assert ALERTA_ACIMA == 0.40
    assert ALERTA_ABAIXO == -0.05

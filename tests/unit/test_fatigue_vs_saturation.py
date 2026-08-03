"""Docs/16-extensibilidade.md SS16.9 item 1 -- combine_fatigue_vs_saturation."""
from analysis.anomalies import AnomalyFlag, StructuralFlag, combine_fatigue_vs_saturation

TRIGGERED_CRE01 = AnomalyFlag(True, 0.3, 1.0, -0.70, "frequency=4.0 e ctr caiu")
NOT_TRIGGERED_CRE01 = AnomalyFlag(False, 0.9, 1.0, -0.10, "frequency dentro do limiar")
TRIGGERED_STR04 = StructuralFlag(True, {"overlaps": [{"campaign_id": "c1"}]}, "1 par de adsets sobrepostos")
NOT_TRIGGERED_STR04 = StructuralFlag(False, {"overlaps": []}, "sem overlap")


def test_both_triggered_points_to_saturacao_publico():
    verdict = combine_fatigue_vs_saturation(TRIGGERED_CRE01, TRIGGERED_STR04)
    assert verdict.veredito == "saturacao_publico"
    assert "priorizar ampliar/trocar publico" in verdict.reason


def test_only_cre01_points_to_fadiga_criativo():
    verdict = combine_fatigue_vs_saturation(TRIGGERED_CRE01, NOT_TRIGGERED_STR04)
    assert verdict.veredito == "fadiga_criativo"


def test_only_str04_points_to_overlap_sem_fadiga():
    verdict = combine_fatigue_vs_saturation(NOT_TRIGGERED_CRE01, TRIGGERED_STR04)
    assert verdict.veredito == "overlap_sem_fadiga"


def test_neither_triggered():
    verdict = combine_fatigue_vs_saturation(NOT_TRIGGERED_CRE01, NOT_TRIGGERED_STR04)
    assert verdict.veredito == "nenhum"

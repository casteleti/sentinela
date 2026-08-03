"""Flags mecanicas de anomalia (docs/04-checklist-auditoria.md §4.1-4.2).

Definicao operacional (doc 04 §4.1): valor do dia (ou media 3d) comparado a
media movel de referencia (7d/14d, EXCLUINDO o periodo comparado), com desvio
percentual minimo E volume minimo. Sem volume minimo, nenhum check dispara.

Anomalia != diagnostico (doc 04 §4.1, item 3) — este modulo so calcula a flag
mecanica; o agente (na sessao interativa ou headless, doc 12) decide se ela vira
diagnostico, com contexto do briefing.
"""
from __future__ import annotations

import datetime as dt
import statistics
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Literal, Optional
from urllib.parse import parse_qs

SeriesPoint = dict  # {"date": date, "value": float | None}


@dataclass
class AnomalyFlag:
    triggered: bool
    recent_value: Optional[float]
    baseline: Optional[float]
    delta_pct: Optional[float]
    reason: str


@dataclass
class StructuralFlag:
    """Para checks que nao sao 'valor recente vs. media movel' (AnomalyFlag), e sim
    uma condicao estrutural sobre um snapshot de entidades (doc 04, checks STR-*,
    TRK-02, BUD-03/04, CRE-02/03/04)."""

    triggered: bool
    details: dict[str, Any]
    reason: str


def moving_average(values: list[float]) -> Optional[float]:
    values = [v for v in values if v is not None]
    if not values:
        return None
    return sum(values) / len(values)


def detect_anomaly(
    series: list[SeriesPoint],
    window_days: int = 14,
    recent_days: int = 3,
    min_days_series: int = 7,
    threshold_pct: float = 0.30,
    direction: Literal["above", "below"] = "above",
) -> AnomalyFlag:
    """Motor generico de deteccao (doc 04 §4.1/4.2), reusado pelos checks BUD-01/02
    e por candidatos futuros do checklist. `series` ordenada por data ascendente,
    cobrindo pelo menos `window_days + recent_days` dias (janelas nao se sobrepoem).
    """
    if len(series) < min_days_series:
        return AnomalyFlag(False, None, None, None, f"serie < min_days_series ({min_days_series})")

    recent = series[-recent_days:]
    baseline_window = series[-(recent_days + window_days) : -recent_days] or series[:-recent_days]

    recent_value = moving_average([p["value"] for p in recent])
    baseline = moving_average([p["value"] for p in baseline_window])

    if recent_value is None or baseline is None or baseline == 0:
        return AnomalyFlag(False, recent_value, baseline, None, "dados insuficientes para comparar")

    delta_pct = (recent_value - baseline) / baseline

    if direction == "above":
        triggered = delta_pct > threshold_pct
    else:
        triggered = delta_pct < -threshold_pct

    reason = (
        f"delta {delta_pct:+.1%} frente a media móvel de {window_days}d "
        f"(limiar {threshold_pct:.0%}, direção {direction})"
    )
    return AnomalyFlag(triggered, recent_value, baseline, delta_pct, reason)


def detect_anomaly_weekday_aware(
    series: list[SeriesPoint],
    reference_weeks: int = 4,
    threshold_pct: float = 0.30,
    direction: Literal["above", "below"] = "above",
) -> AnomalyFlag:
    """Doc 16 §16.11 item 1: compara o valor mais recente com a média dos
    MESMOS dias da semana nas `reference_weeks` semanas anteriores, em vez
    da média geral dos últimos N dias (`detect_anomaly`). Reduz falso
    positivo em séries com padrão semanal forte (ex.: segunda-feira sempre
    ter CPA mais alto que a média geral).

    Função ADICIONAL, não substitui `detect_anomaly` nem os checks já
    calibrados (BUD-01/02, TRK-03) por padrão -- trocar o algoritmo de um
    check já com threshold `[HIPÓTESE]` calibrado é decisão separada, com
    PR próprio (doc 04 §4.1), não bundled aqui.
    """
    if not series:
        return AnomalyFlag(False, None, None, None, "serie vazia")

    recent_point = series[-1]
    recent_value = recent_point.get("value")
    target_weekday = recent_point["date"].weekday()
    same_weekday_values = [
        p["value"] for p in series[:-1]
        if p["date"].weekday() == target_weekday and p.get("value") is not None
    ][-reference_weeks:]

    if recent_value is None or len(same_weekday_values) < reference_weeks:
        return AnomalyFlag(
            False, recent_value, None, None,
            f"menos de {reference_weeks} semanas do mesmo dia da semana disponíveis para baseline",
        )

    baseline = sum(same_weekday_values) / len(same_weekday_values)
    if baseline == 0:
        return AnomalyFlag(False, recent_value, baseline, None, "baseline do dia da semana é zero, não avaliável")

    delta_pct = (recent_value - baseline) / baseline
    triggered = delta_pct > threshold_pct if direction == "above" else delta_pct < -threshold_pct
    reason = (
        f"delta {delta_pct:+.1%} frente à média dos últimos {reference_weeks} "
        f"mesmos-dias-da-semana anteriores (limiar {threshold_pct:.0%}, direção {direction})"
    )
    return AnomalyFlag(triggered, recent_value, baseline, delta_pct, reason)


def check_volume_gates(
    *,
    impressions: Optional[int] = None,
    conversions: Optional[float] = None,
    spend: Optional[float] = None,
    target_cpa: Optional[float] = None,
    days_series: Optional[int] = None,
    gates: dict | None = None,
) -> tuple[bool, list[str]]:
    """Gates de volume minimo (doc 04 §4.2) — sem eles, nenhum check dispara."""
    gates = gates or {
        "min_impressions_creative": 3000,
        "min_conversions_cpa": 8,
        "min_spend_entity_x_target_cpa": 3,
        "min_days_series": 7,
    }
    failures = []
    if impressions is not None and impressions < gates["min_impressions_creative"]:
        failures.append(f"impressions {impressions} < min_impressions_creative {gates['min_impressions_creative']}")
    if conversions is not None and conversions < gates["min_conversions_cpa"]:
        failures.append(f"conversions {conversions} < min_conversions_cpa {gates['min_conversions_cpa']}")
    if spend is not None and target_cpa:
        min_spend = gates["min_spend_entity_x_target_cpa"] * target_cpa
        if spend < min_spend:
            failures.append(f"spend {spend} < {gates['min_spend_entity_x_target_cpa']}x target_cpa ({min_spend})")
    if days_series is not None and days_series < gates["min_days_series"]:
        failures.append(f"days_series {days_series} < min_days_series {gates['min_days_series']}")
    return (len(failures) == 0, failures)


def check_bud01_cpa_anomaly(series: list[SeriesPoint], limiar: float = 0.30) -> AnomalyFlag:
    """BUD-01 (doc 04 §4.3): CPA em anomalia — cpa_3d > (1+limiar) x media_movel_14d."""
    return detect_anomaly(series, window_days=14, recent_days=3, threshold_pct=limiar, direction="above")


def check_bud02_roas_anomaly(series: list[SeriesPoint], limiar: float = 0.25) -> AnomalyFlag:
    """BUD-02 (doc 04 §4.3): ROAS em anomalia — roas_3d < (1-0.25) x media_movel_14d."""
    return detect_anomaly(series, window_days=14, recent_days=3, threshold_pct=limiar, direction="below")


def check_cre01_fatigue(
    frequency_7d: Optional[float], ctr_series: list[SeriesPoint], freq_threshold: float = 3.5, ctr_drop: float = 0.30
) -> AnomalyFlag:
    """CRE-01 (doc 04 §4.3): fadiga de anuncio — frequency_7d>3.5 E queda de CTR."""
    if frequency_7d is None or frequency_7d <= freq_threshold:
        return AnomalyFlag(False, frequency_7d, None, None, f"frequency {frequency_7d} <= limiar {freq_threshold}")
    ctr_flag = detect_anomaly(ctr_series, window_days=14, recent_days=3, threshold_pct=ctr_drop, direction="below")
    return AnomalyFlag(
        ctr_flag.triggered, ctr_flag.recent_value, ctr_flag.baseline, ctr_flag.delta_pct,
        f"frequency={frequency_7d} (>{freq_threshold}) e {ctr_flag.reason}",
    )


# ── TRK-02/TRK-03 (doc 04 §4.3) ─────────────────────────────────────────────

def check_trk02_utm_missing(
    ads: list[dict[str, Any]], required_source: tuple[str, ...] = ("facebook", "meta")
) -> StructuralFlag:
    """TRK-02: UTMs ausentes/fora do padrao em anuncios ATIVOS.

    `ads`: [{"ad_id": ..., "url_tags": "utm_source=facebook&utm_medium=cpc&..." | None}, ...]
    — ja filtrados pelo chamador para conter so anuncios ATIVOS (raw `url_tags` vem
    do creative associado, campo bruto da Graph API, doc 02 A6).
    """
    missing: list[Any] = []
    for ad in ads:
        parsed = parse_qs(ad.get("url_tags") or "")
        source = (parsed.get("utm_source") or [""])[0].lower()
        ok = source in required_source and bool(parsed.get("utm_medium")) and bool(parsed.get("utm_campaign"))
        if not ok:
            missing.append(ad.get("ad_id") or ad.get("id"))
    total = len(ads)
    return StructuralFlag(
        triggered=len(missing) > 0,
        details={"missing_count": len(missing), "total": total, "missing_ad_ids": missing},
        reason=f"{len(missing)}/{total} anuncio(s) ativo(s) sem UTM completa/padrao (utm_source in {required_source})",
    )


def check_trk03_sudden_drop(
    conv_series: list[SeriesPoint],
    spend_series: list[SeriesPoint],
    queda: float = 0.50,
    spend_estavel: float = 0.20,
    window_days: int = 14,
    recent_days: int = 3,
    min_days_series: int = 7,
) -> AnomalyFlag:
    """TRK-03: conv 3d media < (1-queda) x media_movel_14d, COM spend estavel (±spend_estavel)."""
    conv_flag = detect_anomaly(conv_series, window_days, recent_days, min_days_series, threshold_pct=queda, direction="below")
    if not conv_flag.triggered:
        return conv_flag
    spend_flag = detect_anomaly(spend_series, window_days, recent_days, min_days_series, threshold_pct=0.0, direction="above")
    spend_delta = spend_flag.delta_pct
    if spend_delta is None or abs(spend_delta) > spend_estavel:
        return AnomalyFlag(
            False, conv_flag.recent_value, conv_flag.baseline, conv_flag.delta_pct,
            f"queda de conversoes detectada, mas spend nao estavel (delta spend {spend_delta})",
        )
    return AnomalyFlag(
        True, conv_flag.recent_value, conv_flag.baseline, conv_flag.delta_pct,
        f"{conv_flag.reason}, com spend estavel (delta {spend_delta:+.1%})",
    )


# ── Estrutura: STR-01..04 (doc 04 §4.3) ─────────────────────────────────────

def check_str01_learning_stuck(
    adset: dict[str, Any],
    conv_series: list[SeriesPoint],
    min_days_active: int = 7,
    min_weekly_conversions: float = 50,
    today: Optional[dt.date] = None,
) -> StructuralFlag:
    """STR-01: learning_stage != SUCCESS apos min_days_active, ou volume projetado
    < min_weekly_conversions/semana. `adset`: dict bruto de get_adsets (doc 02 A4)."""
    today = today or dt.date.today()
    days_active = None
    start_time_raw = adset.get("start_time")
    if start_time_raw:
        try:
            days_active = (today - dt.datetime.fromisoformat(start_time_raw.replace("Z", "+00:00")).date()).days
        except ValueError:
            days_active = None

    if days_active is not None and days_active < min_days_active:
        return StructuralFlag(False, {"days_active": days_active}, f"apenas {days_active}d de veiculacao (< {min_days_active})")

    learning_stage = (adset.get("learning_stage_info") or {}).get("status")
    recent_week = [p["value"] for p in conv_series[-7:] if p.get("value") is not None]
    projected_weekly = sum(recent_week) if recent_week else 0.0
    triggered = (learning_stage != "SUCCESS") or (projected_weekly < min_weekly_conversions)
    return StructuralFlag(
        triggered,
        {"learning_stage": learning_stage, "projected_weekly_conversions": projected_weekly, "days_active": days_active},
        f"learning_stage={learning_stage!r}, conversoes projetadas/semana={projected_weekly:.1f} (limiar {min_weekly_conversions})",
    )


def check_str02_fragmentation(daily_spend_per_active_adset: list[float], target_cpa: Optional[float]) -> StructuralFlag:
    """STR-02: spend medio diario por adset ATIVO (com spend>0) < 1x CPA-alvo."""
    if not daily_spend_per_active_adset or not target_cpa:
        return StructuralFlag(
            False, {"n_adsets": len(daily_spend_per_active_adset)},
            "sem adsets ativos com spend>0, ou target_cpa nao configurado — check nao avaliado",
        )
    media = sum(daily_spend_per_active_adset) / len(daily_spend_per_active_adset)
    return StructuralFlag(
        media < target_cpa,
        {"spend_medio_diario_por_adset": round(media, 2), "target_cpa": target_cpa, "n_adsets": len(daily_spend_per_active_adset)},
        f"spend medio diario/adset={media:.2f} vs target_cpa={target_cpa:.2f}",
    )


def check_str03_zero_conversion_spend(spend_14d: float, conversions_14d: Optional[float], min_spend_entity: float) -> StructuralFlag:
    """STR-03: spend > min_spend_entity E conversions == 0 em 14d."""
    triggered = spend_14d > min_spend_entity and (conversions_14d or 0) == 0
    return StructuralFlag(
        triggered,
        {"spend_14d": spend_14d, "conversions_14d": conversions_14d, "min_spend_entity": min_spend_entity},
        f"spend 14d={spend_14d:.2f} (> {min_spend_entity:.2f}) com {conversions_14d or 0} conversoes",
    )


def check_str04_audience_overlap(adsets: list[dict[str, Any]]) -> StructuralFlag:
    """STR-04 (proxy estrutural): mesmos custom_audience_ids em >=2 adsets ATIVOS
    da mesma campanha. `adsets`: [{"id":.., "campaign_id":.., "status":..,
    "custom_audience_ids": set[str]|list[str]}, ...]."""
    by_campaign: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for a in adsets:
        if a.get("status") == "ACTIVE" and a.get("custom_audience_ids"):
            by_campaign[a["campaign_id"]].append(a)

    overlaps = []
    for campaign_id, group in by_campaign.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                shared = set(group[i]["custom_audience_ids"]) & set(group[j]["custom_audience_ids"])
                if shared:
                    overlaps.append({
                        "campaign_id": campaign_id,
                        "adset_ids": [group[i]["id"], group[j]["id"]],
                        "shared_audience_ids": sorted(shared),
                    })

    return StructuralFlag(
        len(overlaps) > 0,
        {"overlaps": overlaps},
        f"{len(overlaps)} par(es) de adsets ativos com publico sobreposto na mesma campanha (proxy estrutural)",
    )


# ── Orcamento: BUD-03/04 (doc 04 §4.3) ──────────────────────────────────────

def check_bud03_budget_misallocation(
    adsets_metrics: list[dict[str, Any]], target_cpa: Optional[float], cpa_ratio: float = 1.5, share_max: float = 0.30
) -> StructuralFlag:
    """BUD-03: share de spend em adsets com CPA > cpa_ratio x CPA-alvo >= share_max.
    `adsets_metrics`: [{"adset_id":.., "spend":.., "cpa":..}, ...] (janela 14d)."""
    total_spend = sum(a.get("spend") or 0 for a in adsets_metrics)
    if not total_spend or not target_cpa:
        return StructuralFlag(False, {"total_spend": total_spend}, "sem spend total ou target_cpa nao configurado")
    high_cpa_spend = sum(a.get("spend") or 0 for a in adsets_metrics if (a.get("cpa") or 0) > cpa_ratio * target_cpa)
    share = high_cpa_spend / total_spend
    return StructuralFlag(
        share >= share_max,
        {"share_high_cpa_spend": round(share, 3), "total_spend": total_spend, "high_cpa_spend": high_cpa_spend},
        f"{share:.1%} do spend em adsets com CPA > {cpa_ratio}x CPA-alvo (limiar {share_max:.0%})",
    )


def check_bud04_pacing(
    amount_spent: Optional[float],
    spend_cap: Optional[float],
    daily_spend_series: list[SeriesPoint],
    daily_budget_sum: Optional[float],
    cap_threshold: float = 0.90,
    subentrega_threshold: float = 0.60,
    dias_persistencia: int = 3,
) -> StructuralFlag:
    """BUD-04: amount_spent >= cap_threshold x spend_cap, OU gasto diario <
    subentrega_threshold x daily_budget somado por dias_persistencia dias seguidos."""
    cap_hit = bool(spend_cap and amount_spent is not None and amount_spent >= cap_threshold * spend_cap)
    recent = [p["value"] for p in daily_spend_series[-dias_persistencia:] if p.get("value") is not None]
    subentrega = bool(
        daily_budget_sum and len(recent) == dias_persistencia
        and all(v < subentrega_threshold * daily_budget_sum for v in recent)
    )
    reasons = []
    if cap_hit:
        reasons.append(f"amount_spent {amount_spent} >= {cap_threshold:.0%} de spend_cap {spend_cap}")
    if subentrega:
        reasons.append(f"gasto diario abaixo de {subentrega_threshold:.0%} do daily_budget por {dias_persistencia}d seguidos")
    return StructuralFlag(cap_hit or subentrega, {"cap_hit": cap_hit, "subentrega": subentrega}, "; ".join(reasons) or "dentro do esperado")


# ── Criativos: CRE-02/03/04 (doc 04 §4.3) ───────────────────────────────────

def check_cre02_low_relative_quality(
    ad_ctr: Optional[float], adset_ad_ctrs: list[float], ratio_mediana: float = 0.50
) -> StructuralFlag:
    """CRE-02: ctr_link do anuncio < ratio_mediana x mediana dos anuncios do MESMO
    conjunto (14d) — comparacao interna, nao benchmark externo."""
    ctrs = [c for c in adset_ad_ctrs if c is not None]
    if ad_ctr is None or len(ctrs) < 2:
        return StructuralFlag(False, {"ad_ctr": ad_ctr, "n_ads_conjunto": len(ctrs)}, "dados insuficientes para mediana do conjunto")
    mediana = statistics.median(ctrs)
    triggered = mediana > 0 and ad_ctr < ratio_mediana * mediana
    return StructuralFlag(triggered, {"ad_ctr": ad_ctr, "mediana_conjunto": mediana}, f"ctr {ad_ctr} vs {ratio_mediana:.0%} da mediana do conjunto ({mediana:.4f})")


def check_cre03_creative_concentration(
    ads_spend: list[dict[str, Any]], frequency_7d: Optional[float], share: float = 0.80, freq_threshold: float = 3.0
) -> StructuralFlag:
    """CRE-03: 1 anuncio com >= share do spend do conjunto E frequency_7d > freq_threshold.
    `ads_spend`: [{"ad_id":.., "spend":..}, ...] (todos do mesmo conjunto)."""
    total = sum(a.get("spend") or 0 for a in ads_spend)
    if not total or frequency_7d is None:
        return StructuralFlag(False, {"total_spend": total}, "sem spend total ou frequency_7d")
    top = max(ads_spend, key=lambda a: a.get("spend") or 0)
    top_share = (top.get("spend") or 0) / total
    triggered = top_share >= share and frequency_7d > freq_threshold
    return StructuralFlag(
        triggered,
        {"top_ad_id": top.get("ad_id") or top.get("id"), "top_share": round(top_share, 3), "frequency_7d": frequency_7d},
        f"anuncio concentra {top_share:.0%} do spend (limiar {share:.0%}) com frequency_7d={frequency_7d} (> {freq_threshold})",
    )


def check_cre04_stalled_creative(
    ad_status: Optional[str],
    ad_effective_status: Optional[str],
    impressions_7d: Optional[int],
    adset_is_delivering: bool,
    min_impressions: int = 100,
) -> StructuralFlag:
    """CRE-04: anuncio ACTIVE com impressoes_7d < min_impressions dentro de
    conjunto que entrega (adset_is_delivering=True)."""
    is_active = ad_status == "ACTIVE" or ad_effective_status == "ACTIVE"
    triggered = bool(is_active and adset_is_delivering and (impressions_7d or 0) < min_impressions)
    return StructuralFlag(
        triggered, {"impressions_7d": impressions_7d, "adset_is_delivering": adset_is_delivering},
        f"impressoes_7d={impressions_7d} (< {min_impressions}) em conjunto que entrega",
    )


# ── Apresentacao: fadiga vs. saturacao (doc 16 SS16.9 item 1) ───────────────

@dataclass
class FatigueSaturationVerdict:
    """Regra de apresentacao, NAO um check_id novo -- nao entra em
    CHECK_HANDLERS nem no checklist YAML. Cruza CRE-01 (fadiga de criativo,
    por frequencia) e STR-04 (overlap de publico, proxy de saturacao) para a
    MESMA campanha e declara qual variavel e mais provavel de estar quebrada,
    em vez de deixar o operador adivinhar se troca criativo ou publico."""

    veredito: Literal["saturacao_publico", "fadiga_criativo", "overlap_sem_fadiga", "nenhum"]
    reason: str


def combine_fatigue_vs_saturation(cre01: AnomalyFlag, str04: StructuralFlag) -> FatigueSaturationVerdict:
    if cre01.triggered and str04.triggered:
        return FatigueSaturationVerdict(
            "saturacao_publico",
            "CRE-01 e STR-04 dispararam juntos para a mesma campanha: frequencia "
            "alta com overlap de publico tambem alto -- saturacao de audiencia e "
            "mais provavel que fadiga de criativo; priorizar ampliar/trocar "
            "publico antes de trocar o criativo (doc 16 SS16.9 item 1).",
        )
    if cre01.triggered and not str04.triggered:
        return FatigueSaturationVerdict(
            "fadiga_criativo",
            "CRE-01 disparou sem overlap de publico (STR-04) -- fadiga de "
            "criativo isolada, priorizar novo criativo.",
        )
    if str04.triggered and not cre01.triggered:
        return FatigueSaturationVerdict(
            "overlap_sem_fadiga",
            "STR-04 disparou sem sinal de fadiga por frequencia (CRE-01) -- "
            "overlap de publico presente mas sem fadiga; investigar antes de "
            "trocar criativo ou publico, o sintoma isolado nao decide sozinho.",
        )
    return FatigueSaturationVerdict("nenhum", "nem CRE-01 nem STR-04 dispararam para esta campanha.")


# ── Registro de cobertura (doc 10, risco #11: check sem handler = falha de suite) ──
# Mapeia todo check_id da v1 (exceto severity='processo', que nao gera diagnostico
# por desenho, doc 04 §4.4 item 3) para o handler que o implementa. TRK-01 vive em
# analysis/reconcile.py (precisa de dado Meta+GA4 correlacionado, nao so metricas
# Meta). Usado por tests/unit/test_checklist_coverage.py para travar drift entre o
# YAML e o codigo de analise.
CHECK_HANDLERS: dict[str, Optional[str]] = {
    "TRK-01": "analysis.reconcile.reconcile_campaign",
    "TRK-02": "analysis.anomalies.check_trk02_utm_missing",
    "TRK-03": "analysis.anomalies.check_trk03_sudden_drop",
    "STR-01": "analysis.anomalies.check_str01_learning_stuck",
    "STR-02": "analysis.anomalies.check_str02_fragmentation",
    "STR-03": "analysis.anomalies.check_str03_zero_conversion_spend",
    "STR-04": "analysis.anomalies.check_str04_audience_overlap",
    "BUD-01": "analysis.anomalies.check_bud01_cpa_anomaly",
    "BUD-02": "analysis.anomalies.check_bud02_roas_anomaly",
    "BUD-03": "analysis.anomalies.check_bud03_budget_misallocation",
    "BUD-04": "analysis.anomalies.check_bud04_pacing",
    "CRE-01": "analysis.anomalies.check_cre01_fatigue",
    "CRE-02": "analysis.anomalies.check_cre02_low_relative_quality",
    "CRE-03": "analysis.anomalies.check_cre03_creative_concentration",
    "CRE-04": "analysis.anomalies.check_cre04_stalled_creative",
    "SYN-01": None,  # processo — nao gera diagnostico (doc 04 §4.4 item 3)
    "SYN-02": None,  # processo
}

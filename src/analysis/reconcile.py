"""Cruzamento Meta x GA4 (docs/05-integracao-ga4.md §5.3/5.4).

Chave de juncao, em ordem de preferencia (doc 05 §5.3):
1. UTM por campanha (nome ou id).
2. Fonte agregada (sessionSource/sessionMedium) quando UTM nao bate (fallback).
Sempre mesmo intervalo de datas; janelas >=7d para diluir efeito de fuso.
"""
from __future__ import annotations

from typing import Any, Optional

# Faixa esperada (doc 05 §5.4): Meta relata 5% a 40% ACIMA do GA4.
ALERTA_ACIMA = 0.40
ALERTA_ABAIXO = -0.05
CLICK_SESSION_RATIO_MIN = 0.70  # TRK-04, candidato v1.1 (doc 04 §4.5) — nao ativo, so referencia


def reconcile_campaign(
    campaign_name: str,
    conv_meta: float,
    conv_ga4: float,
    clicks_meta: Optional[int] = None,
    sessions_ga4: Optional[int] = None,
) -> dict[str, Any]:
    ratio = (conv_meta / conv_ga4) if conv_ga4 else None
    flags: list[str] = []

    if ratio is not None:
        delta = ratio - 1.0
        if delta > ALERTA_ACIMA:
            flags.append("TRK-01_acima")
        elif delta < ALERTA_ABAIXO:
            flags.append("TRK-01_abaixo")

    # sessions_ga4 / clicks_meta (nao o inverso) -- confirmado pelo exemplo numerico
    # do doc 05 §5.3 (clicks_meta=4300, sessions_ga4=3700 -> click_session_ratio=0.86).
    click_session_ratio = (sessions_ga4 / clicks_meta) if (clicks_meta and sessions_ga4) else None
    if click_session_ratio is not None and click_session_ratio < CLICK_SESSION_RATIO_MIN:
        flags.append("TRK-04_candidato")  # nao e um check ativo na v1 (doc 04 §4.5)

    return {
        "campaign": campaign_name,
        "conv_meta": conv_meta,
        "conv_ga4": conv_ga4,
        "ratio": round(ratio, 3) if ratio is not None else None,
        "clicks_meta": clicks_meta,
        "sessions_ga4": sessions_ga4,
        "click_session_ratio": round(click_session_ratio, 3) if click_session_ratio is not None else None,
        "flags": flags,
    }


def join_by_campaign_name_or_id(
    meta_rows: list[dict[str, Any]], ga4_rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Junta por nome/id de campanha (doc 05 §5.3, opcao 1)."""
    ga4_by_campaign: dict[str, dict[str, Any]] = {}
    for row in ga4_rows:
        key = row.get("sessionCampaignName")
        if key:
            agg = ga4_by_campaign.setdefault(key, {"sessions": 0, "keyEvents": 0})
            agg["sessions"] += float(row.get("sessions", 0))
            agg["keyEvents"] += float(row.get("keyEvents", 0))

    results = []
    for m in meta_rows:
        name = m.get("campaign_name") or m.get("name")
        ga4 = ga4_by_campaign.get(name, {"sessions": 0, "keyEvents": 0})
        results.append(
            reconcile_campaign(
                campaign_name=name,
                conv_meta=m.get("conversions", 0) or 0,
                conv_ga4=ga4["keyEvents"],
                clicks_meta=m.get("clicks"),
                sessions_ga4=ga4["sessions"],
            )
        )
    return results


def fallback_by_source_medium(
    conv_meta_total: float, ga4_rows: list[dict[str, Any]], sources: tuple[str, ...] = ("facebook", "instagram", "fb", "ig", "meta")
) -> dict[str, Any]:
    """Fallback agregado quando UTMs nao seguem padrao (doc 05 §5.3, opcao 2)."""
    conv_ga4_total = sum(
        float(r.get("keyEvents", 0))
        for r in ga4_rows
        if (r.get("sessionSource") or "").lower() in sources and (r.get("sessionMedium") or "").lower() in ("cpc", "paid", "paid_social")
    )
    return reconcile_campaign("__agregado_source_medium__", conv_meta_total, conv_ga4_total)

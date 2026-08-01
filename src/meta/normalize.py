"""Normalizacao: payloads da Graph API -> linhas das tabelas snapshot/metrics.

Regras-chave (docs/02-mcp-tools-spec.md, docs/10-riscos-tecnicos.md #4):
- Valores monetarios da Graph API vem em CENTAVOS da moeda da conta — a conversao
  para unidade monetaria acontece SO aqui, em um unico lugar (risco #4 do doc 10).
- `targeting` de adsets e resumido (nunca guardado bruto em coluna de ferramenta,
  doc 10 risco #5) — o resumo vai em `targeting_summary`; o resto de detalhe fica
  em `extra`.
- `actions` (conversoes) e mapeado para a coluna plana `conversions` a partir do
  `primary_event` configurado em `clients.primary_event`.
"""
from __future__ import annotations

from typing import Any, Optional


def cents_to_currency(value: Any) -> Optional[float]:
    if value is None:
        return None
    return round(float(value) / 100.0, 2)


def summarize_targeting(targeting: dict[str, Any] | None) -> dict[str, Any]:
    if not targeting:
        return {}
    geo = targeting.get("geo_locations", {})
    return {
        "geos": geo.get("countries") or geo.get("regions") or geo.get("cities"),
        "age_min": targeting.get("age_min"),
        "age_max": targeting.get("age_max"),
        "genders": targeting.get("genders"),
        "custom_audiences": [
            {"id": a.get("id"), "name": a.get("name")} for a in targeting.get("custom_audiences", [])
        ] or None,
        "advantage_audience": (targeting.get("targeting_automation") or {}).get("advantage_audience"),
    }


def normalize_campaign(raw: dict[str, Any], client_id: int, ad_account_id: str, snapshot_date: str) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "ad_account_id": ad_account_id,
        "snapshot_date": snapshot_date,
        "entity_type": "campaign",
        "entity_id": raw["id"],
        "parent_id": None,
        "name": raw.get("name"),
        "status": raw.get("status"),
        "effective_status": raw.get("effective_status"),
        "objective": raw.get("objective"),
        "optimization_goal": None,
        "bid_strategy": raw.get("bid_strategy"),
        "daily_budget": cents_to_currency(raw.get("daily_budget")),
        "lifetime_budget": cents_to_currency(raw.get("lifetime_budget")),
        "learning_stage": None,
        "targeting_summary": None,
        "extra": {
            "buying_type": raw.get("buying_type"),
            "special_ad_categories": raw.get("special_ad_categories"),
            "start_time": raw.get("start_time"),
            "stop_time": raw.get("stop_time"),
        },
    }


def normalize_adset(raw: dict[str, Any], client_id: int, ad_account_id: str, snapshot_date: str) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "ad_account_id": ad_account_id,
        "snapshot_date": snapshot_date,
        "entity_type": "adset",
        "entity_id": raw["id"],
        "parent_id": raw.get("campaign_id"),
        "name": raw.get("name"),
        "status": raw.get("status"),
        "effective_status": raw.get("effective_status"),
        "objective": None,
        "optimization_goal": raw.get("optimization_goal"),
        "bid_strategy": raw.get("bid_strategy"),
        "daily_budget": cents_to_currency(raw.get("daily_budget")),
        "lifetime_budget": cents_to_currency(raw.get("lifetime_budget")),
        "learning_stage": (raw.get("learning_stage_info") or {}).get("status"),
        "targeting_summary": summarize_targeting(raw.get("targeting")),
        "extra": {
            "billing_event": raw.get("billing_event"),
            "bid_amount": cents_to_currency(raw.get("bid_amount")),
            "promoted_object": raw.get("promoted_object"),
        },
    }


def normalize_ad(raw: dict[str, Any], client_id: int, ad_account_id: str, snapshot_date: str) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "ad_account_id": ad_account_id,
        "snapshot_date": snapshot_date,
        "entity_type": "ad",
        "entity_id": raw["id"],
        "parent_id": raw.get("adset_id"),
        "name": raw.get("name"),
        "status": raw.get("status"),
        "effective_status": raw.get("effective_status"),
        "objective": None,
        "optimization_goal": None,
        "bid_strategy": None,
        "daily_budget": None,
        "lifetime_budget": None,
        "learning_stage": None,
        "targeting_summary": None,
        "extra": {
            "creative_id": (raw.get("creative") or {}).get("id"),
            "preview_shareable_link": raw.get("preview_shareable_link"),
        },
    }


def check_primary_event_coverage(
    campaign_spend_rows: int, campaign_conversion_matches: int, primary_event: str, days: int
) -> Optional[str]:
    """Deteccao generica de `clients.primary_event` mal configurado (achado real,
    doc 04 §4.1): se a conta gastou dinheiro em alguma linha de campanha mas o evento
    configurado nunca casou com nada em `actions`, o cliente provavelmente foi
    cadastrado com o primary_event errado — todo check de conversao/CPA ficaria mudo
    silenciosamente sem este aviso. Retorna a mensagem de warning, ou None se ok."""
    if campaign_spend_rows > 0 and campaign_conversion_matches == 0:
        return (
            f"primary_event={primary_event!r} nunca apareceu em actions apesar de {campaign_spend_rows} "
            f"linha(s) de campanha com spend>0 nos ultimos {days}d — confirme se "
            f"clients.primary_event esta correto para este cliente (pode estar zerando checks de conversao/CPA em silencio)."
        )
    return None


def map_actions_to_conversions(actions: list[dict[str, Any]] | None, primary_event: str) -> tuple[Optional[float], Optional[float]]:
    """Retorna (conversions, conversion_value) a partir do array `actions`/`action_values`."""
    if not actions:
        return None, None
    for a in actions:
        if a.get("action_type") == primary_event:
            return float(a.get("value", 0)), None
    return None, None


def normalize_insights_row(
    raw: dict[str, Any],
    client_id: int,
    ad_account_id: str,
    entity_type: str,
    entity_id: str,
    date: str,
    primary_event: str,
) -> dict[str, Any]:
    conversions, _ = map_actions_to_conversions(raw.get("actions"), primary_event)
    conversion_value = None
    for av in raw.get("action_values") or []:
        if av.get("action_type") == primary_event:
            conversion_value = float(av.get("value", 0))
    spend = float(raw["spend"]) if raw.get("spend") is not None else None
    cpa = round(spend / conversions, 2) if spend and conversions else None
    roas = round(conversion_value / spend, 4) if spend and conversion_value else None
    return {
        "client_id": client_id,
        "ad_account_id": ad_account_id,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "date": date,
        "spend": spend,
        "impressions": int(raw["impressions"]) if raw.get("impressions") else None,
        "reach": int(raw["reach"]) if raw.get("reach") else None,
        "frequency": float(raw["frequency"]) if raw.get("frequency") else None,
        "clicks": int(raw["clicks"]) if raw.get("clicks") else None,
        "link_clicks": int(raw["inline_link_clicks"]) if raw.get("inline_link_clicks") else None,
        "ctr": float(raw["ctr"]) if raw.get("ctr") else None,
        "link_ctr": float(raw["inline_link_click_ctr"]) if raw.get("inline_link_click_ctr") else None,
        "cpc": float(raw["cpc"]) if raw.get("cpc") else None,
        "cpm": float(raw["cpm"]) if raw.get("cpm") else None,
        "conversions": conversions,
        "conversion_value": conversion_value,
        "cpa": cpa,
        "roas": roas,
        "actions_raw": raw.get("actions"),
    }

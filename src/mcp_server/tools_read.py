"""Ferramentas de leitura de estrutura e insights (Meta) — docs/02-mcp-tools-spec.md
Grupos A e B. Registradas em server.py via `register(mcp_server)`.
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Optional

from db import queries as q
from meta import endpoints as ep
from meta import normalize as norm
from meta.client import MetaReadOnlyClient
from mcp_server.context import assert_ad_account_in_active_client, get_conn, require_active_client
from mcp_server.logging_mw import logged_tool

_meta_client: MetaReadOnlyClient | None = None


def _client() -> MetaReadOnlyClient:
    global _meta_client
    if _meta_client is None:
        _meta_client = MetaReadOnlyClient()
    return _meta_client


def register(mcp) -> None:
    mcp.tool(name="set_active_client")(set_active_client)
    mcp.tool(name="list_clients")(list_clients)
    mcp.tool(name="get_account_overview")(get_account_overview)
    mcp.tool(name="get_campaigns")(get_campaigns)
    mcp.tool(name="get_adsets")(get_adsets)
    mcp.tool(name="get_ads")(get_ads)
    mcp.tool(name="get_creatives")(get_creatives)
    mcp.tool(name="get_audiences")(get_audiences)
    mcp.tool(name="get_insights")(get_insights)
    mcp.tool(name="snapshot_account")(snapshot_account)
    mcp.tool(name="get_metrics_series")(get_metrics_series)
    mcp.tool(name="get_structural_changes")(get_structural_changes)
    mcp.tool(name="get_client_events")(get_client_events)


@logged_tool("set_active_client")
def set_active_client(client_slug: str) -> dict:
    """A0. Define o cliente ativo da sessao. Retorna {client_id, name, ad_account_ids}."""
    conn = get_conn()
    client = q.get_client_by_slug(conn.conn, client_slug)
    if client is None:
        raise ValueError(f"Cliente nao encontrado: {client_slug!r}")
    conn.set_active_client(client["id"])
    accounts = q.get_ad_accounts(conn.conn, client["id"])
    return {"client_id": client["id"], "name": client["name"], "ad_account_ids": [a["id"] for a in accounts]}


@logged_tool("list_clients")
def list_clients() -> list:
    """A1. Lista clientes cadastrados e suas contas. Fonte: banco (roster, sem RLS)."""
    return q.list_clients(get_conn().conn)


@logged_tool("get_account_overview")
def get_account_overview(ad_account_id: str) -> dict:
    """A2. GET /{V}/{ad_account_id}?fields=... (doc 02 A2)."""
    assert_ad_account_in_active_client(ad_account_id)
    return _client().request("GET", ad_account_id, {"fields": ep.FIELDS_ACCOUNT})


@logged_tool("get_campaigns")
def get_campaigns(ad_account_id: str, status_filter: Optional[list[str]] = None, limit: int = 200) -> list:
    """A3. GET /{V}/{ad_account_id}/campaigns (doc 02 A3)."""
    assert_ad_account_in_active_client(ad_account_id)
    status_filter = status_filter or ["ACTIVE", "PAUSED"]
    params = {
        "fields": ep.FIELDS_CAMPAIGN,
        "filtering": f'[{{"field":"effective_status","operator":"IN","value":{status_filter}}}]'.replace("'", '"'),
        "limit": min(limit, 500),
    }
    data = _client().get_all_pages(f"{ad_account_id}/campaigns", params, limit_total=limit)
    for row in data:
        row["daily_budget"] = norm.cents_to_currency(row.get("daily_budget"))
        row["lifetime_budget"] = norm.cents_to_currency(row.get("lifetime_budget"))
    return data


@logged_tool("get_adsets")
def get_adsets(ad_account_id: Optional[str] = None, campaign_id: Optional[str] = None,
               status_filter: Optional[list[str]] = None, limit: int = 200) -> list:
    """A4. GET /{V}/{ad_account_id|campaign_id}/adsets (doc 02 A4)."""
    if ad_account_id:
        assert_ad_account_in_active_client(ad_account_id)
    path = f"{campaign_id}/adsets" if campaign_id else f"{ad_account_id}/adsets"
    return _client().get_all_pages(path, {"fields": ep.FIELDS_ADSET, "limit": min(limit, 500)}, limit_total=limit)


@logged_tool("get_ads")
def get_ads(ad_account_id: Optional[str] = None, adset_id: Optional[str] = None, limit: int = 200) -> list:
    """A5. GET /{V}/{ad_account_id|adset_id}/ads (doc 02 A5)."""
    if ad_account_id:
        assert_ad_account_in_active_client(ad_account_id)
    path = f"{adset_id}/ads" if adset_id else f"{ad_account_id}/ads"
    return _client().get_all_pages(path, {"fields": ep.FIELDS_AD, "limit": min(limit, 500)}, limit_total=limit)


@logged_tool("get_creatives")
def get_creatives(ad_account_id: Optional[str] = None, creative_ids: Optional[list[str]] = None) -> list:
    """A6. GET /{V}/{ad_account_id}/adcreatives ou /?ids=.. (doc 02 A6)."""
    if creative_ids:
        data = _client().request("GET", "", {"ids": ",".join(creative_ids), "fields": ep.FIELDS_CREATIVE})
        return list(data.values())
    assert_ad_account_in_active_client(ad_account_id)
    return _client().get_all_pages(f"{ad_account_id}/adcreatives", {"fields": ep.FIELDS_CREATIVE}, limit_total=500)


@logged_tool("get_audiences")
def get_audiences(ad_account_id: str, limit: int = 200) -> list:
    """A7. GET /{V}/{ad_account_id}/customaudiences (doc 02 A7)."""
    assert_ad_account_in_active_client(ad_account_id)
    return _client().get_all_pages(f"{ad_account_id}/customaudiences", {"fields": ep.FIELDS_AUDIENCE, "limit": min(limit, 500)}, limit_total=limit)


@logged_tool("get_insights")
def get_insights(
    object_id: str, level: str, date_preset: Optional[str] = "last_30d",
    time_range: Optional[dict] = None, time_increment: str = "1",
    breakdowns: Optional[list[str]] = None,
) -> list:
    """B1. GET /{V}/{object_id}/insights (doc 02 B1)."""
    params: dict = {"fields": ep.FIELDS_INSIGHTS, "level": level, "time_increment": time_increment}
    if time_range:
        params["time_range"] = time_range
    else:
        params["date_preset"] = date_preset
    if breakdowns:
        params["breakdowns"] = ",".join(breakdowns)
    return _client().get_all_pages(f"{object_id}/insights", params, limit_total=5000)


@logged_tool("snapshot_account")
def snapshot_account(ad_account_id: str, periods: Optional[list[str]] = None, daily_days: int = 90) -> dict:
    """B2. Orquestra a coleta completa e persiste (etapas 3-4 do fluxo, doc 06)."""
    client_id = assert_ad_account_in_active_client(ad_account_id)
    conn = get_conn().conn
    client_row = next(c for c in q.list_clients(conn) if c["id"] == client_id)
    primary_event = client_row["primary_event"]
    snapshot_date = dt.date.today().isoformat()
    warnings: list[str] = []
    counts = {"campaign": 0, "adset": 0, "ad": 0}

    try:
        campaigns = get_campaigns.__wrapped__(ad_account_id)
    except Exception as exc:  # sem token real, esperado neste ambiente
        warnings.append(f"campaigns: {exc}")
        campaigns = []
    for c in campaigns:
        row = norm.normalize_campaign(c, client_id, ad_account_id, snapshot_date)
        q.write_upsert_entity_snapshot(conn, row)
        counts["campaign"] += 1

    try:
        adsets = get_adsets.__wrapped__(ad_account_id=ad_account_id)
    except Exception as exc:
        warnings.append(f"adsets: {exc}")
        adsets = []
    for a in adsets:
        row = norm.normalize_adset(a, client_id, ad_account_id, snapshot_date)
        q.write_upsert_entity_snapshot(conn, row)
        counts["adset"] += 1

    try:
        ads = get_ads.__wrapped__(ad_account_id=ad_account_id)
    except Exception as exc:
        warnings.append(f"ads: {exc}")
        ads = []
    for a in ads:
        row = norm.normalize_ad(a, client_id, ad_account_id, snapshot_date)
        q.write_upsert_entity_snapshot(conn, row)
        counts["ad"] += 1

    days_loaded = 0
    # B2 (doc 02): insights nos 3 niveis (campaign/adset/ad), time_increment=1.
    # `{level}_id` precisa vir em FIELDS_INSIGHTS explicitamente (nao e automatico
    # so por causa de `level` — confirmado por chamada real em 2026-08-01). Nunca
    # cair num fallback tipo ad_account_id se o id faltar: isso colapsaria varias
    # entidades na mesma linha e corromperia a serie silenciosamente (risco ja visto
    # ao vivo nesta conta) — melhor pular a linha com warning do que persistir errado.
    # deteccao generica de primary_event mal configurado (achado real, doc 04 §4.1):
    # se a conta gastou dinheiro mas o evento configurado em clients.primary_event
    # nunca aparece no array `actions` de nenhuma linha, o cliente provavelmente foi
    # cadastrado com o `primary_event` errado — todo check baseado em conversao/CPA
    # ficaria mudo silenciosamente sem esse aviso.
    campaign_spend_rows = 0
    campaign_conversion_matches = 0

    for level in ("campaign", "adset", "ad"):
        id_field = f"{level}_id"
        try:
            insights = get_insights.__wrapped__(
                ad_account_id, level, date_preset=f"last_{min(daily_days,90)}d", time_increment="1"
            )
        except Exception as exc:
            warnings.append(f"insights[{level}]: {exc}")
            continue
        skipped = 0
        for row in insights:
            entity_id = row.get(id_field)
            if not entity_id:
                skipped += 1
                continue
            metric_row = norm.normalize_insights_row(
                row, client_id, ad_account_id, level, entity_id, row["date_start"], primary_event,
            )
            q.write_upsert_metric_daily(conn, metric_row)
            days_loaded += 1
            if level == "campaign" and (metric_row.get("spend") or 0) > 0:
                campaign_spend_rows += 1
                if metric_row.get("conversions") is not None:
                    campaign_conversion_matches += 1
        if skipped:
            warnings.append(f"insights[{level}]: {skipped} linha(s) sem {id_field}, ignoradas")

    coverage_warning = norm.check_primary_event_coverage(
        campaign_spend_rows, campaign_conversion_matches, primary_event, min(daily_days, 90)
    )
    if coverage_warning:
        warnings.append(coverage_warning)

    return {"entities": counts, "days_loaded": days_loaded, "warnings": warnings}


@logged_tool("get_metrics_series")
def get_metrics_series(entity_type: str, entity_id: str, metric: str, days: int = 30) -> list:
    """B3. Serie historica ja normalizada (banco), com media movel 7d/14d."""
    series = q.get_metrics_series(get_conn().conn, entity_type, entity_id, metric, days)
    values = [p["value"] for p in series]
    ma7 = [
        sum(v for v in values[max(0, i - 6): i + 1] if v is not None) / max(1, len([v for v in values[max(0, i - 6): i + 1] if v is not None]))
        for i in range(len(values))
    ]
    ma14 = [
        sum(v for v in values[max(0, i - 13): i + 1] if v is not None) / max(1, len([v for v in values[max(0, i - 13): i + 1] if v is not None]))
        for i in range(len(values))
    ]
    return [{"date": p["date"].isoformat(), "value": p["value"], "ma7": ma7[i], "ma14": ma14[i]} for i, p in enumerate(series)]


@logged_tool("get_structural_changes")
def get_structural_changes(entity_type: Optional[str] = None) -> list:
    """B4. Doc 16 §16.12 (guardrail GR-14): entidades cujo status/orçamento
    mudou entre a última e a penúltima coleta (snapshot_account) para o
    cliente ativo. Visibilidade do que mudou na conta desde a última
    coleta -- nunca é rollback (este agente não escreve na Meta,
    CLAUDE.md regra 1), só evidência a citar num diagnóstico."""
    client_id = require_active_client()
    return q.get_structural_changes(get_conn().conn, client_id, entity_type)


@logged_tool("get_client_events")
def get_client_events(since: Optional[str] = None, until: Optional[str] = None) -> list:
    """B5. Doc 16 §16.11 item 2 (GR-19): eventos externos anotados
    (feriado|mudanca_politica|promocao_concorrente|outro) para o cliente
    ativo, opcionalmente filtrados por período -- consultar antes de
    interpretar uma anomalia como problema interno."""
    client_id = require_active_client()
    return q.get_client_events(get_conn().conn, client_id, since, until)

"""Ferramenta GA4 (docs/05-integracao-ga4.md §5.2)."""
from __future__ import annotations

from typing import Optional

from db import queries as q
from ga4.client import Ga4Client
from mcp_server.context import assert_ad_account_in_active_client, get_conn
from mcp_server.logging_mw import logged_tool


def register(mcp) -> None:
    mcp.tool(name="get_ga4_report")(get_ga4_report)


@logged_tool("get_ga4_report")
def get_ga4_report(
    ad_account_id: str,
    date_range: Optional[dict] = None,
    dimensions: Optional[list[str]] = None,
    metrics: Optional[list[str]] = None,
    key_event_name: Optional[str] = None,
) -> dict:
    """property_id resolvido via COALESCE(ad_accounts, clients) — doc 05 §5.1b."""
    assert_ad_account_in_active_client(ad_account_id)
    property_id = q.resolve_ga4_property_id(get_conn().conn, ad_account_id)
    if not property_id:
        raise ValueError("GA4_PROPERTY_NOT_CONFIGURED: nenhuma propriedade cadastrada para esta conta/cliente")
    return Ga4Client().run_report(property_id, date_range, dimensions, metrics, key_event_name)

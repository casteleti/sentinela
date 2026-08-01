"""Cliente GA4 Data API — runReport (docs/05-integracao-ga4.md).

Somente leitura, sempre (escopo do doc 05: "somente leitura e diagnostico por
dados"). Usa GOOGLE_APPLICATION_CREDENTIALS (service account) — nao ha nenhuma
credencial real neste ambiente ainda; a estrutura ja fica pronta para quando
houver (docs/00-visao-geral.md §0.8, pendencia humana #2).
"""
from __future__ import annotations

import os
from typing import Any, Optional


class Ga4NotConfigured(Exception):
    """GOOGLE_APPLICATION_CREDENTIALS ausente ou arquivo inexistente."""


class Ga4Client:
    def __init__(self, credentials_path: Optional[str] = None):
        self._credentials_path = credentials_path or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        self._client = None  # lazy: so instancia o SDK real quando credenciais existirem

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        if not self._credentials_path or not os.path.exists(self._credentials_path):
            raise Ga4NotConfigured(
                f"GOOGLE_APPLICATION_CREDENTIALS nao encontrado: {self._credentials_path!r} "
                "— ver docs/00-visao-geral.md §0.8, pendencia humana #2"
            )
        from google.analytics.data_v1beta import BetaAnalyticsDataClient

        self._client = BetaAnalyticsDataClient()
        return self._client

    def run_report(
        self,
        property_id: str,
        date_range: dict[str, str] | None = None,
        dimensions: list[str] | None = None,
        metrics: list[str] | None = None,
        key_event_name: str | None = None,
    ) -> dict[str, Any]:
        """runReport da GA4 Data API v1 (doc 05 §5.2). Levanta Ga4NotConfigured
        se nao houver credencial real — comportamento esperado neste ambiente."""
        from google.analytics.data_v1beta.types import (
            DateRange,
            Dimension,
            Metric,
            RunReportRequest,
        )

        client = self._ensure_client()
        dimensions = dimensions or ["date", "sessionCampaignName"]
        metrics = metrics or ["sessions", "keyEvents", "totalRevenue"]
        date_range = date_range or {"start": "30daysAgo", "end": "today"}

        request = RunReportRequest(
            property=f"properties/{property_id}",
            date_ranges=[DateRange(start_date=date_range["start"], end_date=date_range["end"])],
            dimensions=[Dimension(name=d) for d in dimensions],
            metrics=[Metric(name=m) for m in metrics],
        )
        response = client.run_report(request)
        return {
            "rows": [
                {
                    **{d.name: v.value for d, v in zip(dimensions, row.dimension_values)},
                    **{m.name if hasattr(m, "name") else m: v.value for m, v in zip(metrics, row.metric_values)},
                }
                for row in response.rows
            ]
        }

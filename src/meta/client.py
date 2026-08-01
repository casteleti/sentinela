"""Cliente HTTP GET-only para a Graph API — Guard-rail G1 (docs/07-seguranca.md §7.3).

Este e o unico ponto do sistema que fala com a Meta Marketing API. Ele NAO SABE
fazer POST/PUT/DELETE — nao e uma configuracao desligavel, e uma capacidade que
o codigo simplesmente nao tem. Ver docs/07-seguranca.md §7.3 (G1) e
docs/09-testes.md (testes de guard-rail obrigatorios).
"""
from __future__ import annotations

import logging
import os
import time
from typing import Any, Optional

import httpx

from .endpoints import BASE_URL, META_API_VERSION

logger = logging.getLogger("sentinela.meta.client")


class WriteAttemptBlocked(Exception):
    """Levantada sempre que algo tenta escrever na Meta pelo MetaReadOnlyClient."""


class MetaApiError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        self.code = code
        self.message = message
        self.retryable = retryable
        super().__init__(f"{code}: {message}")


class MetaReadOnlyClient:
    """G1: cliente HTTP que so sabe fazer GET. Ver docs/07-seguranca.md §7.3."""

    _ALLOWED_METHOD = "GET"

    def __init__(self, token: Optional[str] = None, timeout: float = 30.0):
        self._token = token or os.environ.get("META_SYSTEM_USER_TOKEN")
        self._timeout = timeout
        self._http = httpx.Client(timeout=timeout)

    # ── G1: guard-rail duro ──────────────────────────────────────────────
    def request(self, method: str, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = dict(params or {})

        if method.upper() != self._ALLOWED_METHOD:
            raise WriteAttemptBlocked(f"Metodo {method} proibido no MVP (Fase 1, somente leitura).")

        # Graph API aceita override de metodo via parametro — bloquear tambem.
        if any(k.lower() == "method" for k in params):
            raise WriteAttemptBlocked("Override de metodo via parametro bloqueado.")

        # 'batch' permite embutir metodos de escrita dentro de um POST — recusar sempre.
        if "batch" in path.lower() or any(k.lower() == "batch" for k in params):
            raise WriteAttemptBlocked("Endpoint/parametro 'batch' recusado (pode embutir escrita).")

        return self._get(path, params)

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = path if path.startswith("http") else f"{BASE_URL}/{path.lstrip('/')}"
        params = {**params, "access_token": self._token}

        resp = self._http.get(url, params=params)
        self._log_rate_limit_headers(resp)

        if resp.status_code == 400:
            body = self._safe_json(resp)
            err = (body or {}).get("error", {})
            code = err.get("code")
            if code in (17, 613):
                # limite de taxa: espera e re-tenta ate 2x
                for attempt in range(2):
                    time.sleep(2 ** attempt)
                    resp = self._http.get(url, params=params)
                    if resp.status_code != 400:
                        break
            raise MetaApiError(str(code or "unknown"), err.get("message", resp.text), retryable=code in (17, 613))

        resp.raise_for_status()
        return resp.json()

    def _log_rate_limit_headers(self, resp: httpx.Response) -> None:
        usage = resp.headers.get("x-business-use-case-usage")
        throttle = resp.headers.get("x-fb-ads-insights-throttle")
        if usage:
            logger.info("x-business-use-case-usage=%s", usage)
        if throttle:
            logger.info("x-fb-ads-insights-throttle=%s", throttle)

    @staticmethod
    def _safe_json(resp: httpx.Response) -> dict[str, Any] | None:
        try:
            return resp.json()
        except ValueError:
            return None

    # ── Paginacao (doc 02 §2.0) ──────────────────────────────────────────
    def get_all_pages(self, path: str, params: dict[str, Any], limit_total: int = 500) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        next_params = dict(params)
        next_url: str | None = None
        while len(items) < limit_total:
            data = self._get(next_url or path, {} if next_url else next_params)
            items.extend(data.get("data", []))
            next_url = (data.get("paging") or {}).get("next")
            if not next_url:
                break
        return items[:limit_total]

    # ── G2: verificacao de permissao no boot (doc 07 §7.3) ──────────────
    def check_boot_permissions(self) -> None:
        data = self.request("GET", "me/permissions", {})
        granted = {p["permission"] for p in data.get("data", []) if p.get("status") == "granted"}
        if "ads_management" in granted:
            raise RuntimeError(
                "G2 VIOLADO: token tem ads_management — recuse iniciar e regenere o token com apenas ads_read."
            )

    def close(self) -> None:
        self._http.close()

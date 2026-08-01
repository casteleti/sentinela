"""Entrypoint do servidor MCP (stdio) — docs/01-arquitetura.md §1.2, docs/02.

So ferramentas de leitura Meta/GA4 + escrita no banco local (Grupo C). NUNCA
ferramentas de escrita na Meta (G3, doc 07 §7.3) — este processo nem importa
um cliente HTTP capaz de POST.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), stream=sys.stderr)
logger = logging.getLogger("sentinela.mcp_server")

from mcp.server.mcpserver import MCPServer  # noqa: E402

from meta.client import MetaReadOnlyClient  # noqa: E402
from mcp_server import tools_ga4, tools_read, tools_registry  # noqa: E402

mcp = MCPServer(name="sentinela-mcp", version="0.1.0", title="Sentinela — Auditoria Meta Ads (somente leitura)")

tools_read.register(mcp)
tools_registry.register(mcp)
tools_ga4.register(mcp)


def _boot_check_g2() -> None:
    """G2 (doc 07 §7.3): recusa iniciar se o token tiver ads_management."""
    token = os.environ.get("META_SYSTEM_USER_TOKEN")
    if not token or token == "__PENDENTE_HUMANO__":
        logger.warning("META_SYSTEM_USER_TOKEN nao configurado — ferramentas de leitura Meta falharao ate credencial real existir.")
        return
    try:
        MetaReadOnlyClient(token=token).check_boot_permissions()
        logger.info("G2 OK: token nao tem ads_management.")
    except RuntimeError:
        logger.error("G2 VIOLADO: token com ads_management detectado — encerrando.")
        raise
    except Exception as exc:  # rede/token invalido: nao trava o boot, so avisa
        logger.warning("Nao foi possivel verificar permissoes do token no boot: %s", exc)


def main() -> None:
    _boot_check_g2()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

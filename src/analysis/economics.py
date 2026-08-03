"""Economia da conta: break-even de ROAS a partir da margem liquida do cliente
(Docs/16-extensibilidade.md SS16.5). Sem CRM -- margem e informada manualmente
pelo operador (clients.margem_liquida_pct); quando ausente, toda leitura
declara explicitamente que o break-even nao pode ser calculado, nunca
silencia a limitacao (doc 16 SS16.5 item 3, guardrail GR-12 do documento de
origem citado em doc 16 SS16.12).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class BreakEvenAssessment:
    margem_liquida_pct: Optional[float]
    break_even_roas: Optional[float]
    roas_reportado: Optional[float]
    acima_da_meta_mas_abaixo_do_breakeven: Optional[bool]
    reason: str


def break_even_roas(margem_liquida_pct: Optional[float]) -> Optional[float]:
    """break_even_roas = 1 / margem_liquida_pct (doc 16 SS16.5 item 2).

    None se margem nao informada ou fora do intervalo valido (0, 1].
    """
    if margem_liquida_pct is None or margem_liquida_pct <= 0 or margem_liquida_pct > 1:
        return None
    return 1 / margem_liquida_pct


def assess_roas_vs_breakeven(
    roas_reportado: Optional[float],
    margem_liquida_pct: Optional[float],
    meta_valor_alvo: Optional[float] = None,
) -> BreakEvenAssessment:
    """Declara explicitamente quando o ROAS reportado esta acima da meta mas
    abaixo do break-even real -- nunca deixa essa limitacao implicita (doc 16
    SS16.5 item 3).
    """
    be = break_even_roas(margem_liquida_pct)
    if be is None:
        return BreakEvenAssessment(
            margem_liquida_pct, None, roas_reportado, None,
            "break-even nao calculavel -- margem_liquida_pct nao informada para este cliente",
        )
    if roas_reportado is None:
        return BreakEvenAssessment(
            margem_liquida_pct, be, None, None,
            f"break_even_roas={be:.2f}x calculado, mas roas_reportado nao informado",
        )

    abaixo_do_breakeven = roas_reportado < be
    acima_da_meta_mas_abaixo = bool(
        abaixo_do_breakeven and meta_valor_alvo is not None and roas_reportado >= meta_valor_alvo
    )

    if acima_da_meta_mas_abaixo:
        reason = (
            f"ROAS reportado {roas_reportado:.2f}x atinge a meta ({meta_valor_alvo:.2f}x) "
            f"mas fica ABAIXO do break-even real ({be:.2f}x, margem {margem_liquida_pct:.0%}) "
            "-- resultado e prejuizo apesar de bater a meta"
        )
    elif abaixo_do_breakeven:
        reason = f"ROAS reportado {roas_reportado:.2f}x abaixo do break-even ({be:.2f}x) -- prejuizo"
    else:
        reason = f"ROAS reportado {roas_reportado:.2f}x acima do break-even ({be:.2f}x) -- margem positiva"

    return BreakEvenAssessment(margem_liquida_pct, be, roas_reportado, acima_da_meta_mas_abaixo, reason)

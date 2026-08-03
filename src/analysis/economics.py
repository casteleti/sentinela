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


# ── ROAS marginal e saturacao (doc 16 SS16.9 itens 2-3) ─────────────────────
# ROAS_marginal = Δreceita / Δgasto entre dois periodos (nao teste de
# incrementalidade real com grupo de controle -- isso exigiria execucao,
# fora do escopo nivel 1-4). Aproximacao sobre a serie historica ja
# coletada (metrics_daily), comparando periodos de spend conhecido.

@dataclass
class SaturationAssessment:
    marginal_roas: Optional[float]
    break_even_roas: Optional[float]
    saturado: bool
    reason: str


def marginal_roas(spend_a: float, revenue_a: float, spend_b: float, revenue_b: float) -> Optional[float]:
    """ROAS marginal entre dois periodos (b apos a). None se nao houve
    variacao de spend entre os periodos -- nao ha incremento para medir."""
    delta_spend = spend_b - spend_a
    if delta_spend == 0:
        return None
    return (revenue_b - revenue_a) / delta_spend


def assess_saturation(
    spend_a: float, revenue_a: float, spend_b: float, revenue_b: float, margem_liquida_pct: Optional[float]
) -> SaturationAssessment:
    """Doc 16 SS16.9 item 2: saturacao e quando o ROAS MARGINAL cai abaixo do
    break-even, nao quando o ROAS total esta bom. Uma comparacao isolada nao
    e suficiente para declarar "otimizacao esgotada" -- ver
    assess_saturation_persistent para exigir persistencia."""
    m_roas = marginal_roas(spend_a, revenue_a, spend_b, revenue_b)
    be = break_even_roas(margem_liquida_pct)

    if m_roas is None:
        return SaturationAssessment(
            None, be, False,
            "sem variacao de spend entre os periodos -- ROAS marginal nao calculavel",
        )
    if be is None:
        return SaturationAssessment(
            m_roas, None, False,
            f"ROAS marginal={m_roas:.2f}x calculado, mas break-even nao calculavel (margem_liquida_pct nao informada) -- nao e possivel avaliar saturacao com seguranca",
        )

    saturado = m_roas < be
    if saturado:
        reason = f"ROAS marginal {m_roas:.2f}x abaixo do break-even {be:.2f}x -- incremento de spend gerou retorno menor que o necessario"
    else:
        reason = f"ROAS marginal {m_roas:.2f}x acima do break-even {be:.2f}x -- incremento de spend ainda compensa"
    return SaturationAssessment(m_roas, be, saturado, reason)


def assess_saturation_persistent(
    comparisons: list[tuple[float, float, float, float]],
    margem_liquida_pct: Optional[float],
    min_periods: int = 3,
) -> SaturationAssessment:
    """Doc 16 SS16.9 item 3: "otimizacao local esgotada" so e declarada
    quando o ROAS marginal fica abaixo do break-even em `min_periods`
    comparacoes CONSECUTIVAS (as mais recentes de `comparisons`, em ordem
    cronologica) -- uma queda isolada e ruido, nao sinal de estrutura
    esgotada. `comparisons`: lista de (spend_a, revenue_a, spend_b, revenue_b),
    uma por par de periodos comparados, ordem cronologica ascendente.
    """
    if len(comparisons) < min_periods:
        return SaturationAssessment(
            None, break_even_roas(margem_liquida_pct), False,
            f"apenas {len(comparisons)} comparacao(oes) disponivel(is), minimo {min_periods} para declarar otimizacao esgotada",
        )

    recent = comparisons[-min_periods:]
    assessments = [assess_saturation(*c, margem_liquida_pct) for c in recent]

    if any(a.break_even_roas is None for a in assessments):
        return SaturationAssessment(
            assessments[-1].marginal_roas, None, False,
            "break-even nao calculavel -- margem_liquida_pct nao informada",
        )
    if any(a.marginal_roas is None for a in assessments):
        return SaturationAssessment(
            None, assessments[-1].break_even_roas, False,
            "uma ou mais comparacoes recentes sem variacao de spend -- serie insuficiente para declarar persistencia",
        )

    persistente = all(a.saturado for a in assessments)
    ultimo = assessments[-1]
    if persistente:
        reason = (
            f"ROAS marginal abaixo do break-even ({ultimo.break_even_roas:.2f}x) em "
            f"{min_periods} comparacoes consecutivas -- otimizacao local esgotada, proxima acao "
            "precisa ser estrutural (nova oferta, novo publico, nova etapa de funil), nao ajuste fino"
        )
    else:
        reason = f"saturacao nao persistente nas ultimas {min_periods} comparacoes -- ainda pode ser ruido, nao declarar otimizacao esgotada"
    return SaturationAssessment(ultimo.marginal_roas, ultimo.break_even_roas, persistente, reason)

"""Avalia significancia estatistica de testes A/B ja rodados pelo operador
(Docs/16-extensibilidade.md SS16.6). O agente nunca cria o teste nem faz o
split de trafego -- so julga, com dado que ja existe em metrics_daily/GA4,
se um teste e conclusivo. Anti-peeking: nunca declara vencedor sem volume
minimo por braco (mesmo gate min_conversions_cpa de checklists/auditoria_v1.yaml).

Divergencia deliberada da especificacao de origem (registrada em doc 16
SS16.6): a spec pedia Bayesian A/B ou Sequential Testing (permite checar o
resultado a qualquer momento sem inflar falso-positivo). Implementado como
z-test de proporcoes agrupado (frequentista, ponto fixo) em vez disso --
mais simples, sem dependencia nova (scipy/numpy), e a garantia contra
peeking vem do gate de volume minimo por braco, nao do metodo estatistico
em si. Trade-off real: o agente NAO deve reavaliar o mesmo teste em
execucao repetidas vezes esperando o p-valor cair (isso reintroduziria o
problema que Sequential Testing resolve de forma propria) -- avaliar uma
vez, com volume suficiente, e tratar o resultado como definitivo para
aquele ciclo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal, Optional

Resultado = Literal["vencedor_a", "vencedor_b", "inconclusivo"]

# Mesmo gate de checklists/auditoria_v1.yaml (gates.min_conversions_cpa) -- nao
# inventar um novo minimo, reaproveitar o que ja existe (doc 16 SS16.6 item 3).
DEFAULT_MIN_CONVERSIONS_PER_ARM = 8
DEFAULT_CONFIDENCE = 0.95


@dataclass
class SignificanceResult:
    resultado: Resultado
    rate_a: Optional[float]
    rate_b: Optional[float]
    delta_pct: Optional[float]
    z_score: Optional[float]
    p_value: Optional[float]
    confidence: float
    reason: str


def _normal_cdf(z: float) -> float:
    """CDF da normal padrao via math.erf -- sem dependencia de scipy/numpy."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2)))


def two_proportion_z_test(
    conversions_a: int,
    trials_a: int,
    conversions_b: int,
    trials_b: int,
    confidence: float = DEFAULT_CONFIDENCE,
    min_conversions_per_arm: int = DEFAULT_MIN_CONVERSIONS_PER_ARM,
) -> SignificanceResult:
    """Compara duas variantes (dois criativos, duas LPs, etc.) que o operador
    ja rodou -- teste de proporcao de duas amostras (z-test agrupado).

    `conversions_a/b`: contagem de conversoes no braco. `trials_a/b`: contagem
    de tentativas (cliques, visitas, o que for a unidade do teste). Retorna
    sempre `inconclusivo` se o volume minimo por braco nao for atingido --
    nunca "quase vencedor" (anti-peeking, doc 16 SS16.6 item 4).
    """
    if trials_a <= 0 or trials_b <= 0:
        return SignificanceResult(
            "inconclusivo", None, None, None, None, None, confidence,
            "trials_a ou trials_b <= 0 -- sem base para calcular taxa",
        )

    rate_a = conversions_a / trials_a
    rate_b = conversions_b / trials_b

    if conversions_a < min_conversions_per_arm or conversions_b < min_conversions_per_arm:
        return SignificanceResult(
            "inconclusivo", rate_a, rate_b, None, None, None, confidence,
            f"volume insuficiente: {conversions_a}/{conversions_b} conversoes "
            f"(minimo {min_conversions_per_arm} por braco, mesmo gate de auditoria_v1.yaml)",
        )

    pooled = (conversions_a + conversions_b) / (trials_a + trials_b)
    se = math.sqrt(pooled * (1 - pooled) * (1 / trials_a + 1 / trials_b))

    if se == 0:
        return SignificanceResult(
            "inconclusivo", rate_a, rate_b, None, None, None, confidence,
            "erro padrao zero (sem variancia) -- dado degenerado, nao avaliavel",
        )

    z = (rate_b - rate_a) / se
    p_value = 2 * (1 - _normal_cdf(abs(z)))
    alpha = 1 - confidence
    delta_pct = (rate_b - rate_a) / rate_a if rate_a else None

    if p_value >= alpha:
        resultado: Resultado = "inconclusivo"
        reason = (
            f"p-valor {p_value:.4f} >= alpha {alpha:.4f} -- diferenca nao "
            f"significativa no nivel de confianca {confidence:.0%}"
        )
    elif rate_b > rate_a:
        resultado = "vencedor_b"
        reason = f"p-valor {p_value:.4f} < alpha {alpha:.4f} -- variante B supera A ({rate_b:.4f} vs {rate_a:.4f})"
    else:
        resultado = "vencedor_a"
        reason = f"p-valor {p_value:.4f} < alpha {alpha:.4f} -- variante A supera B ({rate_a:.4f} vs {rate_b:.4f})"

    return SignificanceResult(resultado, rate_a, rate_b, delta_pct, z, p_value, confidence, reason)

"""Vocabulario controlado para tags de aprendizado (Docs/16-extensibilidade.md
SS16.7). Sem taxonomia, `learnings.statement` fica em texto livre e o
aprendizado cumulativo entre auditorias fica mais dificil de cruzar (ex.:
"quais aprendizados sao sobre angulo de copy vs. sobre oferta?"). Este modulo
so valida -- nao decide sozinho qual tag usar, isso e leitura do agente sobre
o achado real.
"""
from __future__ import annotations

ANGULOS = frozenset({"dor", "curiosidade", "autoridade", "prova_social", "urgencia", "beneficio"})
FORMATOS = frozenset({"imagem", "video_curto", "video_longo", "carrossel", "estatico", "stories", "reel"})
FUNNEL_STAGES = frozenset({"topo", "meio", "fundo"})
GATILHOS = frozenset({"scarcity", "social_proof", "authority", "reciprocity", "commitment"})
OFERTAS = frozenset({"desconto", "bonus", "garantia", "trial", "webinar", "consulta"})
CTAS = frozenset({"agendar", "comprar", "baixar", "falar_whatsapp", "saber_mais"})
LAYOUTS_LP = frozenset({"lp_longa", "lp_curta", "checkout", "formulario_unico", "multi_step"})
PROVAS = frozenset({"depoimento", "numero", "logo", "midia", "caso"})

VOCABULARIO: dict[str, frozenset[str]] = {
    "angulo": ANGULOS,
    "formato": FORMATOS,
    "funnel_stage": FUNNEL_STAGES,
    "gatilho": GATILHOS,
    "oferta": OFERTAS,
    "cta": CTAS,
    "layout_lp": LAYOUTS_LP,
    "prova": PROVAS,
}


def validate_tags(tags: dict[str, str] | None) -> list[str]:
    """Retorna lista de erros (vazia = valido). Chave desconhecida ou valor
    fora do vocabulario fechado da chave sao erros -- nao falha silenciosa,
    nao aceita valor livre disfarcado de tag."""
    if not tags:
        return []
    errors: list[str] = []
    for key, value in tags.items():
        if key not in VOCABULARIO:
            errors.append(f"chave de tag desconhecida: {key!r} (validas: {sorted(VOCABULARIO)})")
            continue
        allowed = VOCABULARIO[key]
        if value not in allowed:
            errors.append(f"valor invalido para tag {key!r}: {value!r} (validos: {sorted(allowed)})")
    return errors

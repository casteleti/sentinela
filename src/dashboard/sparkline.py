"""Sparkline SVG gerado no servidor, sem lib de grafico (docs/11-dashboard.md §11.3,
rota /clients/{slug}/metrics). Modulo de renderizacao pura — nao acessa banco (a regra
de doc 11 §11.4 e sobre acesso a DADOS, nao sobre helpers de apresentacao)."""
from __future__ import annotations

from typing import Optional


def render_sparkline(
    values: list[Optional[float]], width: int = 160, height: int = 36, stroke: str = "#3987e5"
) -> str:
    """Renderiza uma polyline SVG simples a partir de uma serie de valores (None vira
    lacuna). Retorna markup <svg>...</svg> pronto para {{ ... | safe }} no template.

    Especificacao de marca (skill dataviz, references/marks-and-anatomy.md): linha
    2px, marcador final >=8px de diametro (r=4) com anel de superficie, area fill
    a ~10% de opacidade da mesma cor da linha (nunca um bloco saturado). Cor default
    e o slot categorico 1 (azul), passo dark da paleta validada — mesma cor usada
    para --accent em base.html.
    """
    points = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(points) < 2:
        return f'<svg width="{width}" height="{height}" class="sparkline sparkline-empty"></svg>'

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    x_span = (x_max - x_min) or 1
    y_span = (y_max - y_min) or 1

    pad = 2
    coords = []
    for x, y in points:
        px = pad + (x - x_min) / x_span * (width - 2 * pad)
        py = height - pad - (y - y_min) / y_span * (height - 2 * pad)
        coords.append(f"{px:.1f},{py:.1f}")

    polyline = " ".join(coords)
    first_x = coords[0].split(",")[0]
    last_x, last_y = coords[-1].split(",")
    area_points = f"{first_x},{height - pad} {polyline} {last_x},{height - pad}"

    return (
        f'<svg width="{width}" height="{height}" class="sparkline" viewBox="0 0 {width} {height}">'
        f'<polygon points="{area_points}" fill="{stroke}" opacity="0.10" stroke="none" />'
        f'<polyline points="{polyline}" fill="none" stroke="{stroke}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />'
        f'<circle cx="{last_x}" cy="{last_y}" r="4" fill="{stroke}" stroke="var(--surface, #1a1a19)" stroke-width="2" />'
        f"</svg>"
    )

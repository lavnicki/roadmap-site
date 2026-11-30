"""Deterministic inline SVG line chart of cumulative study hours per week."""

from __future__ import annotations

from roadmap.i18n import fmt_day_month, fmt_hours, id_for
from roadmap.models import WeeklyPoint

_MARGIN = 32
_TITLES = {"en": "Cumulative study hours per week", "pt": "Horas de estudo acumuladas por semana"}


def render_weekly_svg(
    points: list[WeeklyPoint], width: int = 640, height: int = 200, lang: str = "en"
) -> str:
    """Render the weekly cumulative hours as an SVG string ("" when there are no points).

    Labels follow ``lang`` without relying on the locale; the title id gets the language
    suffix so both language blocks of a page keep unique ids (ADR-18).
    """
    if not points:
        return ""
    title_id = id_for("chart-title", lang)

    plot_w = width - 2 * _MARGIN
    plot_h = height - 2 * _MARGIN
    max_hours = max(p.hours_done_cum for p in points) or 1.0
    last_index = len(points) - 1

    coords: list[tuple[float, float]] = []
    for i, p in enumerate(points):
        x = _MARGIN + plot_w / 2 if last_index == 0 else _MARGIN + plot_w * i / last_index
        y = _MARGIN + plot_h * (1 - p.hours_done_cum / max_hours)
        coords.append((x, y))

    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    label_y = height - _MARGIN / 2
    last_x, last_y = coords[-1]

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-labelledby="{title_id}" '
        'xmlns="http://www.w3.org/2000/svg">',
        f'<title id="{title_id}">{_TITLES[lang]}</title>',
        f'<polyline class="line" fill="none" stroke="currentColor" stroke-width="2" '
        f'points="{poly}"/>',
    ]
    parts.extend(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="currentColor"/>' for x, y in coords
    )

    first_x = coords[0][0]
    parts.append(
        f'<text x="{first_x:.1f}" y="{label_y:.1f}" text-anchor="middle" fill="currentColor">'
        f"{fmt_day_month(points[0].week_start, lang)}</text>"
    )
    if last_index > 0:
        parts.append(
            f'<text x="{last_x:.1f}" y="{label_y:.1f}" text-anchor="middle" fill="currentColor">'
            f"{fmt_day_month(points[-1].week_start, lang)}</text>"
        )
    parts.append(
        f'<text x="{last_x:.1f}" y="{max(last_y - 8, 12):.1f}" text-anchor="middle" '
        f'fill="currentColor">{fmt_hours(points[-1].hours_done_cum, lang)} h</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)

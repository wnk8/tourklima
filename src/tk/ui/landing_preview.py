"""Vorschau des Dashboards auf der Startseite: echte Zahlen der Beispieldaten, gezeichnet als leichtes SVG.

Alle Werte kommen aus dem Rechenkern (``tk``) über die Funktionen des Dashboards. Der Browser wechselt nur zwischen den
drei fertig gerechneten Plänen.
"""

from __future__ import annotations

import html
import json
import math
from typing import Any

from tk.models import Result
from tk.ui import dashboard
from tk.ui import format as fmt
from tk.ui.landing_scene import CENTER, KM_PER_DEGREE, _rings
from tk.ui.map_view import short_name

W, H = 620, 400
SCALE = H / 880  # Germany is 846 km high, its middle lies 12 km south of CENTER
SHIFT = 12
LABELS = ("Mannheim", "Karlsruhe", "Stuttgart", "Hamburg", "Berlin", "Dresden", "Dortmund", "München")
_cache: dict[int, str] = {}


def _project(lat: float, lon: float) -> tuple[float, float]:
    """km um die Mitte Deutschlands, eingepasst in das Bild."""
    kx = KM_PER_DEGREE * math.cos(math.radians(CENTER[1]))
    return W / 2 + (lon - CENTER[0]) * kx * SCALE, H / 2 - ((lat - CENTER[1]) * KM_PER_DEGREE + SHIFT) * SCALE


def _path(points: list[tuple[float, float]], gap: float = 2.5) -> str:
    """Linienzug, auf sichtbare Schritte ausgedünnt."""
    kept = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, kept[-1]) >= gap:
            kept.append(p)
    kept.append(points[-1])
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in kept)


def markup(result: Result) -> str:
    """Fenster mit Umschalter, Kacheln, Karte, Vergleich und Monaten."""
    if id(result) not in _cache:
        _cache.clear()
        _cache[id(result)] = _markup(result)
    return _cache[id(result)]


def _markup(result: Result) -> str:
    plans: list[dict[str, Any]] = []
    paths: dict[tuple[str, int], tuple[str, list[float]]] = {}
    ist = result.kpis["Ist"]
    peak = dashboard.nice_top(max(dashboard.month_values(result, "Ist")))
    points = {}
    for n, (key, name) in enumerate(dashboard.PLANS):
        k = result.kpis[key]
        scene = dashboard.overview_scene(result, key, None)
        for p in scene.points:
            points[p.name] = p
        for line in scene.lines:
            way = scene.geometry.get(line.geometry)
            if not way:
                continue
            entry = paths.setdefault(
                (line.geometry, line.pattern), (_path([_project(a, b) for a, b in way]), [0.0, 0.0, 0.0])
            )
            entry[1][n] = round(max(entry[1][n], line.width * 0.62), 2)
        plans.append({
            "name": name,
            "values": [get(k) for _, get, _ in dashboard.METRICS],
            "delta": ["Vergleichsbasis" if key == "Ist" else dashboard.delta_text(label, get(k), get(ist)) for label, get, _ in dashboard.METRICS],
            "tone": ["" if key == "Ist" else dashboard.tone(label, get(k), get(ist)) for label, get, _ in dashboard.METRICS],
            "months": [round(100 - 100 * v / peak, 2) for v in dashboard.month_values(result, key)],
        })  # fmt: skip
    outline = "".join(
        f'<path d="M{"L".join(f"{W / 2 + x * SCALE:.1f} {H / 2 - (y + SHIFT) * SCALE:.1f}" for x, y in ring[::2])}Z"/>'
        for german, ring in _rings() if german and len(ring) > 12
    )  # fmt: skip
    lines = "".join(
        f'<path class="{"is-rail" if pattern else ""}" d="{d}" data-w="{",".join(map(str, w))}"/>'
        for (_, pattern), (d, w) in sorted(paths.items(), key=lambda p: bool(p[0][1]))
    )
    dots = ""
    for p in points.values():
        x, y = _project(p.lat, p.lon)
        name = short_name(p.name)
        dots += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{4.5 if p.start else 2.6}"/>'
        if name in LABELS:
            left = name == "Karlsruhe" or name == "Dortmund"
            dots += f'<text x="{x + (-9 if left else 9):.1f}" y="{y + 4:.1f}"{' text-anchor="end"' if left else ""}>{html.escape(name)}</text>'
    buttons = "".join(
        f'<button type="button" aria-pressed="{"true" if n == 0 else "false"}">{name}</button>'
        for n, (_, name) in enumerate(dashboard.PLANS)
    )
    tiles = "".join(
        f'<div class="lw-card lw-tile"><span>{label}</span><b>{show(get(ist))}</b><em>Vergleichsbasis</em></div>'
        for label, get, show in dashboard.METRICS
    )
    base = ist.co2_fzgkm_kg or 1
    bars = "".join(
        f'<li style="--w:{100 * result.kpis[key].co2_fzgkm_kg / base:.1f}%"><span>{name}</span><b>{fmt.percent(result.kpis[key].co2_fzgkm_kg / base, 0, False)}</b><i></i></li>'
        for key, name in dashboard.PLANS
    )
    data = html.escape(json.dumps(plans, ensure_ascii=False, separators=(",", ":")), quote=True)
    return (
        f'<div class="lp-win" data-plans="{data}"><div class="lw-head"><strong>Ergebnis</strong>'
        f'<span class="lw-basis">Beispieldaten, {fmt.number(result.n_valid)} Sendungen</span>'
        f'<div class="lw-plans" role="group" aria-label="Plan in der Vorschau">{buttons}</div></div>'
        f'<div class="lw-tiles">{tiles}</div><div class="lw-row"><div class="lw-card lw-map"><h3>Transportwege</h3>'
        f'<svg viewBox="0 0 {W} {H}" aria-hidden="true"><g class="lw-land">{outline}</g><g class="lw-lines">{lines}</g><g class="lw-dots">{dots}</g></svg></div>'
        f'<div class="lw-side"><div class="lw-card"><h3>CO₂e im Vergleich</h3><ul class="lw-bars">{bars}</ul></div>'
        '<div class="lw-card lw-months"><h3>CO₂e je Monat</h3><svg viewBox="0 0 220 100" preserveAspectRatio="none" aria-hidden="true">'
        '<path class="lw-grid" d="M0 0H220M0 50H220M0 100H220"/><polyline class="lw-ist"/><polyline class="lw-now"/></svg></div></div></div></div>'
    )

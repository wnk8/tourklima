"""Kartenlinien und Szenen aus dem Ergebnis (Gesamtpaket Abschnitt 9), ohne Browser testbar.

Jede Relation ist eine Linie zwischen Ortsschwerpunkten. Lkw-Linien folgen der Straße, wenn eine Route von
OpenRouteService im Cache liegt, Bahnlinien einem möglichen Weg im Schienennetz (``tk.rail_network``). Fehlt der
Verlauf, bleibt ein schematischer Bogen. Kodierung: Farbe plus Linienstärke plus Muster. ``svg_network`` zeichnet dieselben Linien als
Knoten-Kanten-Ansicht für Browser ohne WebGL.
"""

from __future__ import annotations

import html
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tk.compare import relation_detail, relation_rows, shipment_values
from tk.excelfn import fold
from tk.models import Result
from tk.stops import StopLoad
from tk.ui import format as fmt
from tk.ui.map_canvas import DASHED, DOTTED, SOLID, Line, Point, Scene
from tk.ui.theme import MAP_LINES, MAP_PALETTE, START_COLORS, TOKENS, Themed

ROAD_BULGE = 0.12
"""Bogenhöhe der Lkw-Linie (Anteil der Linienlänge); Bögen trennen Linien aus demselben Startort."""
RAIL_BULGE = 0.24
"""Bogenhöhe der Bahnlinie: weiter außen als Lkw, damit beide Linien einer Relation sichtbar bleiben."""
ARC_POINTS = 16
DIMMED_OPACITY = 0.4
"""Deckkraft nicht ausgewählter Linien, solange Routen ausgewählt sind."""


@dataclass(slots=True)
class RelationView:
    key: str
    start: str
    ziel: str
    lat1: float
    lon1: float
    lat2: float
    lon2: float
    sendungen: int
    gewicht_t: float
    distanz_km: float
    quelle: str
    tkm_lkw: float
    tkm_bahn: float
    n_bahn: int
    co2_ist: float
    co2_plan: float
    kosten_ist: float
    kosten_plan: float
    lkw_km_ist: float
    lkw_km_plan: float
    lkw_km_bahn: float
    """Ist-Lkw-km der Sendungen, die im Plan auf die Bahn gehen (Breite der Bahnlinie)."""
    fahrten_ist: float
    fahrten_plan: float


def relations(result: Result, scenario: str) -> list[RelationView]:
    """Kennzahlen je Relation (Blatt Routen) für das gewählte Szenario; einmal je Ergebnis gerechnet."""
    known: list[RelationView] | None = result.memo.get(("relations", scenario))
    if known is not None:
        return known
    out = []
    for route in result.routes:
        if None in (route.start_lat, route.start_lon, route.ziel_lat, route.ziel_lon):
            continue
        members = relation_rows(result, route.key)
        rail = [r for r in members if r.bahn == "Ja"] if scenario == "M3" else []
        road = [r for r in members if r.bahn != "Ja"] if scenario == "M3" else members
        plans = [shipment_values(r, scenario) for r in members]
        detail = relation_detail(result, route.key, scenario)
        out.append(
            RelationView(
                key=route.key,
                start=route.start,
                ziel=route.ziel,
                lat1=route.start_lat or 0.0,
                lon1=route.start_lon or 0.0,
                lat2=route.ziel_lat or 0.0,
                lon2=route.ziel_lon or 0.0,
                sendungen=route.sendungen,
                gewicht_t=route.gewicht_t,
                distanz_km=route.distanz_km,
                quelle=route.distanz_quelle,
                tkm_lkw=math.fsum(r.tkm or 0.0 for r in road),
                tkm_bahn=math.fsum(r.tkm or 0.0 for r in rail),
                n_bahn=len(rail),
                co2_ist=route.co2_ist,
                co2_plan=math.fsum(p[0] for p in plans),
                kosten_ist=route.kosten_ist,
                kosten_plan=math.fsum(p[1] for p in plans),
                lkw_km_ist=detail.ist.lkw_km,
                lkw_km_plan=detail.plan.lkw_km,
                lkw_km_bahn=math.fsum(r.lkw_km_ist or 0.0 for r in rail),
                fahrten_ist=detail.ist.fahrten,
                fahrten_plan=detail.plan.fahrten,
            )
        )
    result.memo[("relations", scenario)] = out
    return out


def _width(value: float, maximum: float) -> float:
    return 1.5 + 6 * math.sqrt(value / maximum) if maximum > 0 else 1.5


def change(ist: float, plan: float) -> float | None:
    """Relative Änderung gegen Ist; ``None``, wenn es keinen Bezugswert gibt."""
    return plan / ist - 1 if ist else None


def _popup(rel: RelationView, scenario: str) -> str:
    """Kurztext beim Überfahren; die vollständigen Werte stehen im Relationsdetail."""

    def pair(ist: float, plan: float, unit: str) -> str:
        if scenario == "Ist":
            return fmt.with_unit(ist, unit)
        delta = change(ist, plan)
        text = f"{fmt.number(ist)} auf {fmt.with_unit(plan, unit)}"
        return text if delta is None else f"{text} ({fmt.percent(delta, 0)})"

    rows = [
        ("Sendungen", fmt.number(rel.sendungen)),
        ("Lkw-km", pair(rel.lkw_km_ist, rel.lkw_km_plan, "km")),
        ("CO₂e", pair(rel.co2_ist, rel.co2_plan, "kg")),
        ("Kosten", pair(rel.kosten_ist, rel.kosten_plan, "€")),
    ]
    if rel.n_bahn:
        rows.append(("Per Bahn", fmt.count(rel.n_bahn, "Sendung", "Sendungen")))
    body = "".join(f"<tr><td>{html.escape(k)}</td><td>{html.escape(v)}</td></tr>" for k, v in rows)
    title = html.escape(f"{short_name(rel.start)} > {short_name(rel.ziel)}")
    return f"<b>{title}</b><table>{body}</table>"


def arc(lat1: float, lon1: float, lat2: float, lon2: float, bulge: float) -> list[list[float]]:
    r"""Quadratischer Bézier-Bogen von A nach B (schematisch, keine Route).

    .. math:: P(t) = (1-t)^2 A + 2t(1-t) C + t^2 B, \quad C = M + b\,(-\Delta\varphi, \Delta\lambda)

    mit Mittelpunkt :math:`M` und Bogenhöhe :math:`b`; die Ausbuchtung liegt immer links der Fahrtrichtung.
    """
    dlat, dlon = lat2 - lat1, lon2 - lon1
    c_lat = (lat1 + lat2) / 2 + bulge * dlon
    c_lon = (lon1 + lon2) / 2 - bulge * dlat
    points = []
    for i in range(ARC_POINTS + 1):
        t = i / ARC_POINTS
        a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t**2
        points.append([a * lat1 + b * c_lat + c * lat2, a * lon1 + b * c_lon + c * lon2])
    return points


Spec = tuple[list[list[float]], dict[str, object], str, str]
"""Linie: Koordinaten, Darstellung (color, weight, opacity, dashArray), Tooltip-HTML, Relationsschlüssel."""


def start_colors(rels: list[RelationView]) -> dict[str, str]:
    """Farbe je Startort; Startorte alphabetisch, damit eine Farbe bei jeder Rechnung gleich bleibt."""
    starts = sorted({r.start for r in rels})
    return {s: START_COLORS[i % len(START_COLORS)] for i, s in enumerate(starts)}


def short_name(label: str) -> str:
    """ "70173 Stuttgart" wird "Stuttgart"."""
    return label.split(" ", 1)[-1]


def line_specs(
    result: Result,
    scenario: str,
    side: str,
    color_by: str = "start",
    start: str | None = None,
    highlight: dict[str, str] | None = None,
) -> list[Spec]:
    """Linien einer Karte: (Koordinaten, Darstellung, Tooltip-HTML, Relationsschlüssel).

    Breite links und rechts aus derselben Größe (Lkw-km je Relation) mit gemeinsamem
    Maximum, damit eine dünnere Linie rechts tatsächlich weniger Lkw-km bedeutet. Die
    Bahnlinie zeigt die Lkw-km, die von der Straße verlagert werden. Bei Szenario Ist
    gibt es kein Nachher.

    ``color_by``: ``"start"`` färbt nach Startort (Bahn gestrichelt), ``"szenario"`` nach
    Ist, Lkw und Bahn wie bisher. ``start`` beschränkt auf einen Startort. ``highlight``
    ordnet ausgewählten Relationen eine Farbe zu; alle anderen Linien treten zurück.
    """
    if side == "nachher" and scenario == "Ist":
        return []
    rels = relations(result, scenario)
    km_max = max((max(r.lkw_km_ist, r.lkw_km_plan) for r in rels), default=0.0)
    by_start = start_colors(rels)
    picked = {fold(k): c for k, c in (highlight or {}).items()}
    _, dash = MAP_LINES["bahn"]
    specs: list[Spec] = []
    for rel in rels:
        if start is not None and rel.start != start:
            continue
        chosen = picked.get(fold(rel.key))
        opacity = 0.9 if not picked or chosen else DIMMED_OPACITY

        def color(kind: str, rel: RelationView = rel, chosen: str | None = chosen) -> str:
            if chosen:
                return chosen
            if picked:
                return MAP_PALETTE["dim"]  # one light grey: overlapping lines never add up to a selected look
            return by_start[rel.start] if color_by == "start" else MAP_LINES[kind][0]

        popup = _popup(rel, scenario)
        extra = 1.5 if chosen else 0.0
        if side == "vorher":
            opts: dict[str, object] = {
                "color": color("ist"),
                "weight": _width(rel.lkw_km_ist, km_max) + extra,
                "opacity": opacity,
            }
            specs.append((arc(rel.lat1, rel.lon1, rel.lat2, rel.lon2, ROAD_BULGE), opts, popup, rel.key))
            continue
        if rel.lkw_km_plan > 0:
            opts = {
                "color": color("lkw"),
                "weight": _width(rel.lkw_km_plan, km_max) + extra,
                "opacity": opacity,
            }
            specs.append((arc(rel.lat1, rel.lon1, rel.lat2, rel.lon2, ROAD_BULGE), opts, popup, rel.key))
        if rel.n_bahn > 0:
            opts = {
                "color": color("bahn"),
                "weight": _width(rel.lkw_km_bahn, km_max) + extra,
                "dashArray": dash,
                "opacity": opacity,
            }
            specs.append((arc(rel.lat1, rel.lon1, rel.lat2, rel.lon2, RAIL_BULGE), opts, popup, rel.key))
    return specs


CHANGE_TOLERANCE = 0.005
"""Unter 0,5 % Änderung der Lkw-km gilt eine Relation als unverändert (nur Darstellung)."""

CHANGE_STYLES: Themed[tuple[str, str, str]] = Themed(
    lambda: {
        "weniger": (TOKENS["good"], "", "Lkw, weniger km"),
        "gleich": (TOKENS["muted"], "2 6", "Lkw, unverändert, gepunktet"),
        "mehr": (MAP_LINES["auswahl"][0], "", "Lkw, mehr km"),
    }
)
"""Differenzansicht: Farbe, Muster und Text je Veränderungsklasse der Lkw-km."""


def change_class(ist: float, plan: float) -> str:
    if ist <= 0 or abs(plan / ist - 1) < CHANGE_TOLERANCE:
        return "gleich"
    return "weniger" if plan < ist else "mehr"


def diff_specs(
    result: Result, scenario: str, start: str | None = None, highlight: dict[str, str] | None = None
) -> list[Spec]:
    """Differenzansicht: je Relation heller Ist-Bogen, darüber Plan-Bogen und Bahnbogen.

    Breiten wie in :func:`line_specs` (Lkw-km, gemeinsames Maximum); die Farbe zeigt die
    Veränderungsklasse, nicht den Startort. Ausgewählte Relationen bleiben kräftig.
    """
    if scenario == "Ist":
        return []
    rels = relations(result, scenario)
    km_max = max((max(r.lkw_km_ist, r.lkw_km_plan) for r in rels), default=0.0)
    picked = {fold(k) for k in (highlight or {})}
    bahn, dash = MAP_LINES["bahn"]
    specs: list[Spec] = []
    for rel in rels:
        if start is not None and rel.start != start:
            continue
        dim = bool(picked) and fold(rel.key) not in picked
        popup = _popup(rel, scenario)
        road = arc(rel.lat1, rel.lon1, rel.lat2, rel.lon2, ROAD_BULGE)
        ghost = {
            "color": MAP_PALETTE["dim"] if dim else TOKENS["muted"],
            "weight": _width(rel.lkw_km_ist, km_max),
            "opacity": DIMMED_OPACITY / 2 if dim else 0.22,
        }
        specs.append((road, ghost, popup, rel.key))
        opacity = DIMMED_OPACITY if dim else 0.95
        if rel.lkw_km_plan > 0:
            color, pattern, _ = CHANGE_STYLES[change_class(rel.lkw_km_ist, rel.lkw_km_plan)]
            opts: dict[str, object] = {
                "color": MAP_PALETTE["dim"] if dim else color,
                "weight": _width(rel.lkw_km_plan, km_max),
                "dashArray": pattern,
                "opacity": opacity,
            }
            specs.append((road, opts, popup, rel.key))
        if rel.n_bahn > 0:
            opts = {
                "color": MAP_PALETTE["dim"] if dim else bahn,
                "weight": _width(rel.lkw_km_bahn, km_max),
                "dashArray": dash,
                "opacity": opacity,
            }
            specs.append((arc(rel.lat1, rel.lon1, rel.lat2, rel.lon2, RAIL_BULGE), opts, popup, rel.key))
    return specs


Node = tuple[str, float, float, str]
"""Knoten: Name, Breite, Länge, Farbe (Startort) oder leer (Ziel)."""


def nodes(result: Result, start: str | None = None) -> list[Node]:
    """Startorte (farbig) und Ziele der sichtbaren Relationen."""
    rels = [r for r in relations(result, "Ist") if start is None or r.start == start]
    colors = start_colors(relations(result, "Ist"))
    out: dict[str, Node] = {}
    for r in rels:
        out.setdefault(r.start, (r.start, r.lat1, r.lon1, colors[r.start]))
    for r in rels:
        out.setdefault(r.ziel, (r.ziel, r.lat2, r.lon2, ""))
    return list(out.values())


def svg_network(
    result: Result,
    scenario: str,
    side: str,
    width: int = 520,
    height: int = 420,
    color_by: str = "start",
    start: str | None = None,
    highlight: dict[str, str] | None = None,
) -> str:
    """Knoten-Kanten-Ansicht für Browser ohne WebGL, gleiche Linien wie die Karte."""
    rels = relations(result, scenario)
    if not rels:
        return ""
    lats = [v for r in rels for v in (r.lat1, r.lat2)]
    lons = [v for r in rels for v in (r.lon1, r.lon2)]
    pad = 40
    lat_min, lat_max, lon_min, lon_max = min(lats), max(lats), min(lons), max(lons)
    kx = math.cos(math.radians((lat_min + lat_max) / 2))
    span = max((lon_max - lon_min) * kx, lat_max - lat_min) or 1.0
    scale = min(width, height) - 2 * pad
    # Center the drawing in the free axis instead of pinning it to the top left corner.
    off_x = (width - (lon_max - lon_min) * kx / span * scale) / 2
    off_y = (height - (lat_max - lat_min) / span * scale) / 2

    def xy(lat: float, lon: float) -> tuple[float, float]:
        return off_x + (lon - lon_min) * kx / span * scale, off_y + (lat_max - lat) / span * scale

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Knoten-Kanten-Ansicht">'
    ]
    parts.append(f'<rect width="{width}" height="{height}" fill="{MAP_PALETTE["paper"]}"/>')
    for coords, opts, popup, _key in line_specs(result, scenario, side, color_by, start, highlight):
        points = " ".join(f"{x:.1f},{y:.1f}" for x, y in (xy(lat, lon) for lat, lon in coords))
        dash = opts.get("dashArray", "")
        title = popup.split("</b>")[0].replace("<b>", "")  # already escaped in _popup
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{opts["color"]}" '
            f'stroke-opacity="{opts["opacity"]}" stroke-width="{float(str(opts["weight"])):.1f}" '
            f'stroke-dasharray="{dash}" stroke-linecap="round"><title>{title}</title></polyline>'
        )
    for name, lat, lon, color in nodes(result, start):
        x, y = xy(lat, lon)
        r = 6 if color else 4
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color or TOKENS["text"]}"/>')
        weight = "600" if color else "400"
        parts.append(
            f'<text x="{x + 7:.1f}" y="{y - 6:.1f}" font-size="11" font-weight="{weight}" '
            f'fill="{TOKENS["text"]}">{html.escape(short_name(name))}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


# ---------- Szenen für das Kartenelement ----------

Roads = Mapping[str, Sequence[Sequence[float]]]
"""Straßenverlauf je Relation: gefalteter Schlüssel zu ``[[Breite, Länge], ...]``."""

LANE_PX = 3.5
"""Versatz je Startort auf gemeinsamen Straßen, damit parallele Relationen nebeneinander liegen."""

MODES = {"nachher": "Plan", "diff": "Unterschied zum Einzelversand"}
"""Ansichten der Vergleichskarte."""


def _pattern(dash: object) -> int:
    if not dash:
        return SOLID
    return DASHED if dash == MAP_LINES["bahn"][1] else DOTTED


def _points(result: Result, start: str | None) -> list[Point]:
    return [
        Point(short_name(name), lat, lon, color or TOKENS["text"], 7.0 if color else 4.5, bool(color))
        for name, lat, lon, color in nodes(result, start)
    ]


def relation_scene(
    result: Result,
    scenario: str,
    mode: str,
    roads: Roads | None = None,
    color_by: str = "start",
    start: str | None = None,
    highlight: dict[str, str] | None = None,
    rails: Roads | None = None,
) -> Scene:
    """Szene der Vergleichskarte: ``mode`` ist ``vorher``, ``nachher`` oder ``diff`` (Schlüssel von MODES)."""
    if scenario == "Ist":
        mode = "vorher"
    specs = (
        diff_specs(result, scenario, start, highlight)
        if mode == "diff"
        else line_specs(result, scenario, mode, color_by, start, highlight)
    )
    rels = {r.key: r for r in relations(result, scenario)}
    lanes = {
        s: i - (len(starts) - 1) / 2
        for starts in [start_colors(list(rels.values()))]
        for i, s in enumerate(starts)
    }
    picked = {fold(k) for k in (highlight or {})}  # chosen relations lie on top, otherwise thin above wide
    scene = Scene(name=mode, points=_points(result, start))
    for coords, opts, tip, key in specs:
        rel = rels[key]
        rail = opts.get("dashArray") == MAP_LINES["bahn"][1]
        road = ((rails if rail else roads) or {}).get(fold(key))
        gid = f"{'bahn' if rail else 'strasse' if road else 'luft'}:{key}"
        scene.geometry[gid] = [list(p) for p in road] if road else coords
        weight = float(str(opts["weight"]))
        scene.lines.append(
            Line(
                key=key,
                title=f"{short_name(rel.start)} > {short_name(rel.ziel)}",
                geometry=gid,
                color=str(opts["color"]),
                width=weight,
                opacity=float(str(opts["opacity"])),
                pattern=_pattern(opts.get("dashArray")),
                offset=LANE_PX * lanes[rel.start] if road else 0.0,
                order=(100 if fold(key) in picked else 0) - weight,
                tip=tip,
            )
        )
    return scene


def road_scene(result: Result, roads: Roads, tips: Mapping[str, str]) -> Scene:
    """Straßenrouten neben der Luftlinie; ``tips`` ist der Kurztext je Relation."""
    air, dash = MAP_LINES["luft"]
    street, _ = MAP_LINES["strasse"]
    scene = Scene(name="strasse", points=_points(result, None))
    for rel in relations(result, "Ist"):
        title, tip = f"{short_name(rel.start)} > {short_name(rel.ziel)}", tips.get(fold(rel.key), "")
        scene.geometry[f"direkt:{rel.key}"] = [[rel.lat1, rel.lon1], [rel.lat2, rel.lon2]]
        scene.lines.append(Line(rel.key, title, f"direkt:{rel.key}", air, 1.8, 0.8, _pattern(dash), tip=tip))
        road = roads.get(fold(rel.key))
        if road:
            scene.geometry[f"strasse:{rel.key}"] = [list(p) for p in road]
            scene.lines.append(
                Line(rel.key, title, f"strasse:{rel.key}", street, 2.6, 0.85, tip=tip, order=1)
            )
    return scene


def tour_scene(
    start: tuple[str, float | None, float | None],
    stops: Sequence[StopLoad],
    road: Sequence[Sequence[float]] | None,
    name: str = "tour",
) -> Scene:
    """Einzelfahrten als Stern vom Start (Breite: Sendungen je Ziel), darüber die Tour mit nummerierten Stopps.

    Reihenfolge und Nummern kommen aus ``stops`` (Excel v13) und stehen genauso in der Tabelle "Ladung je Stopp".
    ``road`` ist die Straßenroute der Tour oder ``None`` (dann verbindet die Tour die Stopps schematisch).
    Ein zweimal angefahrener Ort ist ein Punkt mit beiden Nummern; Stopps ohne Koordinaten fehlen auf der Karte,
    ohne Koordinaten des Startorts bleibt sie leer.
    Die Rückfahrt gehört nicht zur Systemgrenze.
    """
    scene = Scene(name=name, clickable=False)
    ist, lkw = MAP_LINES["ist"][0], MAP_LINES["lkw"][0]
    label, lat, lon = start
    if lat is None or lon is None:
        return scene
    origin = [lat, lon]
    path = [origin]
    places: dict[str, tuple[StopLoad, list[float], list[str], int]] = {}
    for stop in stops:
        if stop.lat is None or stop.lon is None:
            continue
        at = [stop.lat, stop.lon]
        path.append(at)
        _, _, numbers, n = places.get(fold(stop.place), (stop, at, [], 0))
        places[fold(stop.place)] = (stop, at, [*numbers, str(stop.seq)], n + len(stop.shipment_ids))
    scene.points.append(Point(short_name(label), lat, lon, TOKENS["text"], 8.0, True))
    for i, (stop, at, numbers, n) in enumerate(places.values(), start=1):
        gid = f"{name}:einzel:{i}"
        scene.geometry[gid] = [origin, at]
        tip = f"<b>{html.escape(short_name(stop.place))}</b><p>{n} Sendung{'' if n == 1 else 'en'} im Einzelversand</p>"
        scene.lines.append(Line(f"einzel:{i}", stop.place, gid, ist, 1.5 + 1.5 * min(n, 5), 0.55, tip=tip))
        scene.points.append(
            Point(short_name(stop.place), at[0], at[1], TOKENS["text"], 10.0, number=", ".join(numbers))
        )
    if len(path) > 1:
        gid = f"{name}:tour"
        scene.geometry[gid] = [list(p) for p in (road or path)]
        style = SOLID if road else DOTTED
        scene.lines.append(Line("tour", "Tour", gid, lkw, 4.0, 0.95, style, order=1, tip="<b>Sammeltour</b>"))
    return scene

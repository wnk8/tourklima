"""Übersicht der Seite Ergebnis: Kacheln, Karte, Diagramme und der Vergleich mit dem eigenen Plan.

Aufbau nach dem Main Dashboard von Horizon UI: vier Kacheln, Hauptreihe (Karte, Plänevergleich), zweite Reihe (CO₂e je
Monat, Anteil Bahn und Lkw, größte Einsparungen), darunter alle Pläne als Liste und zwei Regler für einen eigenen Plan.
Alle Zahlen kommen aus ``tk``; der eigene Plan rechnet mit :meth:`tk.ui.state.Session.variant` und ändert den Planer nicht.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from functools import partial
from typing import Any

from nicegui import ui

from tk.analysis import MONTHS
from tk.compare import shipment_values
from tk.excelfn import fold
from tk.models import Result, ScenarioKpis
from tk.rail_network import rail_geometry, shared_network
from tk.routing import road_geometry, shared_cache
from tk.ui import components
from tk.ui import format as fmt
from tk.ui.map_area import legend
from tk.ui.map_canvas import MapCanvas, Scene
from tk.ui.map_view import RelationView, change, relation_scene, relations, short_name, svg_network
from tk.ui.state import Session
from tk.ui.theme import FONT_BODY, MAP_LINES, TOKENS

PLANS = (("Ist", "Einzelversand"), ("M2", "Bündelung"), ("M3", "Bahn und Bündelung"))
"""Die drei Pläne: Schlüssel und Name."""

SAME = 0.0005
"""Änderungen unter 0,05 % erscheinen gerundet als null und gelten in Worten als gleich."""

METRICS: tuple[tuple[str, Callable[[ScenarioKpis], float], Callable[[float], str]], ...] = (
    ("CO₂e", lambda k: k.co2_fzgkm_kg, lambda v: fmt.with_unit(v, "kg")),
    ("Kosten", lambda k: k.kosten_eur, lambda v: fmt.with_unit(v, "€")),
    ("Lkw-km", lambda k: k.lkw_km, lambda v: fmt.number(v)),
    ("Servicegrad", lambda k: k.servicegrad, lambda v: fmt.percent(v, 1, False)),
)
"""Kennzahlen: Beschriftung, Wert, Darstellung."""

TOP = 6
"""Relationen in der Kurzliste; alle stehen im Bereich Karte."""

LINE_SCALE = 0.65
"""Die Karte der Übersicht ist kleiner als die im Bereich Karte, die Linien sind es auch."""

RAIL_RULE, LOAD_RULE = "a01_bahn_grenze_km", "a09_schwelle"
"""Die beiden Regeln des eigenen Plans; alle weiteren stehen im Planer."""

MAX_KEPT = 3


def delta_text(label: str, value: float, ist: float) -> str:
    """Änderung gegen den Einzelversand mit Vorzeichen; beim Servicegrad in Prozentpunkten."""
    points = label == "Servicegrad"
    delta = value - ist if points else change(ist, value)
    if delta is None:
        return ""
    if abs(delta) < SAME:
        return "unverändert"
    return f"{fmt.percent(delta).removesuffix('%').rstrip()} Pp." if points else fmt.percent(delta)


def tone(label: str, value: float, ist: float) -> str:
    """Klasse der Änderung: weniger CO₂e, Kosten und km ist besser, weniger Servicegrad schlechter."""
    delta = value - ist if label == "Servicegrad" else (change(ist, value) or 0.0)
    if abs(delta) < SAME:
        return ""
    return "is-good" if (delta > 0) == (label == "Servicegrad") else "is-bad"


def month_values(result: Result, scenario: str) -> list[float]:
    """CO₂e in kg je Kalendermonat; die Summe ist die Kennzahl des Plans."""
    parts: list[list[float]] = [[] for _ in MONTHS]
    for row in result.valid_rows:
        if row.monat:
            parts[row.monat - 1].append(shipment_values(row, scenario)[0])
    return [math.fsum(p) for p in parts]


def rail_share(result: Result, scenario: str) -> float | None:
    """Anteil der Bahn an den Tonnenkilometern; ``None`` ohne Tonnenkilometer."""
    rows = result.valid_rows
    total = math.fsum(r.tkm or 0.0 for r in rows)
    rail = math.fsum(r.tkm or 0.0 for r in rows if r.bahn == "Ja") if scenario == "M3" else 0.0
    return rail / total if total else None


def top_relations(result: Result, scenario: str) -> list[tuple[RelationView, float]]:
    """Relationen mit der größten Einsparung (negativ, kg CO₂e), im Einzelversand mit dem größten Ausstoß."""
    if scenario == "Ist":
        ranked = sorted(((r, r.co2_ist) for r in relations(result, scenario)), key=lambda p: -p[1])
    else:
        ranked = sorted(
            ((r, r.co2_plan - r.co2_ist) for r in relations(result, scenario)), key=lambda p: p[1]
        )
        ranked = [p for p in ranked if p[1] < 0]
    return ranked[:TOP]


# ---------- Diagramme ----------


def plan_colors(chosen: str) -> dict[str, str]:
    """Der gewählte Plan ist weiß, die anderen treten in zwei Grautönen zurück."""
    greys = iter((TOKENS["plan-1"], TOKENS["plan-2"]))
    return {key: TOKENS["act"] if key == chosen else next(greys) for key, _ in PLANS}


def _base() -> dict[str, Any]:
    label = {"color": TOKENS["text-soft"], "fontSize": 13}
    return {
        "animationDuration": 300,
        "animationDurationUpdate": 300,
        "textStyle": {"fontFamily": FONT_BODY, "color": TOKENS["text"]},
        "legend": {
            "left": 0, "top": 0, "itemWidth": 12, "itemHeight": 12, "itemGap": 16, "icon": "roundRect",
            "selectedMode": False, "textStyle": label,
        },
        "tooltip": {
            "confine": True, "backgroundColor": TOKENS["surface"], "borderColor": TOKENS["line-strong"],
            "textStyle": {"color": TOKENS["text"], "fontSize": 13},
        },
    }  # fmt: skip


def _axes(categories: list[str], top: float, unit: str, **label: Any) -> dict[str, Any]:
    text = {"color": TOKENS["text-soft"], "fontSize": 13}
    return {
        "xAxis": {
            "type": "category", "data": categories, "axisTick": {"show": False},
            "axisLine": {"lineStyle": {"color": TOKENS["line"]}}, "axisLabel": {**text, **label},
        },
        "yAxis": {
            "type": "value", "min": 0, "max": top, "interval": top / 2, "splitLine": {"lineStyle": {"color": TOKENS["line"]}},
            "axisLabel": {**text, ":formatter": f"v => v.toLocaleString('de-DE') + (v === {top} ? ' {unit}' : '')"},
        },
    }  # fmt: skip


def plans_chart(result: Result, chosen: str) -> dict[str, Any]:
    """Vier Kennzahlen je Plan, Einzelversand = 100 %; die Werte selbst stehen im Tooltip."""
    colors, ist = plan_colors(chosen), result.kpis["Ist"]
    series, peak = [], 100.0
    for key, name in PLANS:
        data = []
        for label, get, show in METRICS:
            value, base = get(result.kpis[key]), get(ist)
            share = 100 * value / base if base else None
            peak = max(peak, share or 0.0)
            data.append({"value": share, "text": f"{name}<br>{label}: <b>{show(value)}</b>"})
        series.append({
            "name": name, "type": "bar", "data": data, "barMaxWidth": 20, "barGap": "15%",
            "itemStyle": {"color": colors[key], "borderRadius": [3, 3, 0, 0]},
        })  # fmt: skip
    base_option = _base()
    base_option["tooltip"][":formatter"] = "p => p.data.text"
    top = 100 if peak <= 100.5 else 50 * math.ceil(peak / 50)
    labels = [label for label, _, _ in METRICS]
    narrow = [label.replace("Servicegrad", "Service-\ngrad") for label in labels]
    return {
        **base_option,
        **_axes(labels, top, "%", interval=0),
        "grid": {"left": 48, "right": 0, "top": 64, "bottom": 24},
        "series": series,
        "media": [
            {
                "query": {"minWidth": 440},
                "option": {"grid": {"top": 44, "bottom": 24}, "xAxis": {"data": labels}},
            },
            {
                "query": {"maxWidth": 325},
                "option": {"grid": {"top": 64, "bottom": 42}, "xAxis": {"data": narrow}},
            },
            {"option": {"grid": {"top": 64, "bottom": 24}, "xAxis": {"data": labels}}},
        ],
    }


def nice_top(value: float) -> float:
    """Achsenende: nächste 1, 2, 4 oder 10 mal Zehnerpotenz über dem größten Wert."""
    if value <= 0:
        return 1.0
    step = 10.0 ** math.floor(math.log10(value))
    return next(m * step for m in (1, 2, 4, 6, 8, 10) if m * step >= value)


def months_chart(result: Result, chosen: str) -> dict[str, Any]:
    """CO₂e je Monat: der gewählte Plan gegen den Einzelversand."""
    shown = [(k, n) for k, n in PLANS if k in ("Ist", chosen)]
    values = {k: month_values(result, k) for k, _ in shown}
    peak = max(max(v) for v in values.values())
    unit, factor = ("t", 1000.0) if peak >= 1000 else ("kg", 1.0)
    colors = plan_colors(chosen)
    base_option = _base()
    base_option["tooltip"] |= {
        "trigger": "axis",
        ":valueFormatter": f"v => v.toLocaleString('de-DE', {{maximumFractionDigits: 1}}) + ' {unit}'",
    }
    base_option["legend"] |= {"itemWidth": 20, "itemHeight": 3}
    return {
        **base_option,
        **_axes([m[:3] for m in MONTHS], nice_top(peak / factor), unit, hideOverlap=True),
        "grid": {"left": 48, "right": 12, "top": 40, "bottom": 24},
        "series": [
            {
                "name": name, "type": "line", "data": [v / factor for v in values[key]], "symbol": "circle", "symbolSize": 7,
                "lineStyle": {"width": 2.5}, "itemStyle": {"color": colors[key]},
            }
            for key, name in shown
        ],
    }  # fmt: skip


def overview_scene(result: Result, scenario: str, picked: str | None) -> Scene:
    """Karte der Übersicht: Lkw weiß, Bahn hellblau und gestrichelt; die gewählte Relation bleibt kräftig."""
    truck, rail = MAP_LINES["lkw"][0], MAP_LINES["bahn"][0]
    rels = {r.key: r for r in relations(result, scenario)}
    chosen = next((r for k, r in rels.items() if picked and fold(k) == fold(picked)), None)
    marked = None
    if chosen is not None:
        marked = {chosen.key: rail if scenario == "M3" and chosen.lkw_km_plan < 0.5 else truck}
    scene = relation_scene(
        result, scenario, "nachher", road_geometry(result, shared_cache()), "szenario", None, marked,
        rail_geometry(result, shared_network()),
    )  # fmt: skip
    for line in scene.lines:
        if line.color == MAP_LINES["ist"][0]:
            line.color = truck
        line.width *= LINE_SCALE
        line.offset *= LINE_SCALE
    for point in scene.points:
        point.color = TOKENS["text"]
    scene.name = "uebersicht"
    return scene


# ---------- Seite ----------


def card(title: str, classes: str = "") -> ui.element:
    """Karte mit kurzem Titel; der Inhalt entsteht im Kontext des zurückgegebenen Elements."""
    box = ui.element("section").classes(f"db-card {classes}")
    with box:
        ui.html(title, tag="h2").classes("db-title")
    return box


class Overview:
    """Kacheln, Karte und Diagramme zum gewählten Plan, darunter der Vergleich mit dem eigenen Plan."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self.picked: str | None = None
        self.rows: dict[str, ui.element] = {}
        self.tiles: list[tuple[ui.label, ui.label, ui.label]] = []
        with ui.element("div").classes("db-tiles"):
            for label, _, _ in METRICS:
                with ui.element("div").classes("db-card db-tile"):
                    ui.label(label).classes("db-tile-l")
                    basis = ui.label("zum Einzelversand").classes("db-tile-b")
                    value = ui.label("").classes("db-tile-v")
                    delta = ui.label("").classes("db-tile-d")
                self.tiles.append((value, delta, basis))
        with ui.element("div").classes("db-row is-main"):
            with card("Transportwege", "db-map"):
                self.legend = ui.element("div").classes("db-legend")
                with ui.element("div").classes("tk-map-frame"):
                    self.map = MapCanvas(
                        "Karte der Transportwege. Die größten Relationen stehen in der Liste darunter.",
                        on_relation=self.pick,
                        on_unsupported=self._use_svg,
                    )
                    self.svg = ui.html("", sanitize=False).classes("db-svg")
                    self.svg.set_visibility(False)
            with card("Pläne im Vergleich"):
                self.plans = ui.echart({}).classes("db-chart").props('role="img"')
        with ui.element("div").classes("db-row is-second"):
            with card("CO₂e je Monat"):
                self.months = ui.echart({}).classes("db-chart").props('role="img"')
            with ui.element("section").classes("db-card"):
                self.top_title = ui.html("", tag="h2").classes("db-title")
                self.top = ui.element("div").classes("db-top")
        self.model = OwnPlan(session)

    def update(self, result: Result, scenario: str) -> None:
        self.result, self.scenario = result, scenario
        k, ist = result.kpis[scenario], result.kpis["Ist"]
        for (label, get, show), (value, delta, basis) in zip(METRICS, self.tiles, strict=True):
            value.set_text(show(get(k)))
            text = "Vergleichsbasis" if scenario == "Ist" else delta_text(label, get(k), get(ist))
            delta.set_text(text)
            quiet = text in ("Vergleichsbasis", "unverändert")
            delta.classes(add="is-quiet" if quiet else "", remove="" if quiet else "is-quiet")
            kind = "" if scenario == "Ist" else tone(label, get(k), get(ist))
            delta.classes(add=kind, remove=" ".join({"is-good", "is-bad"} - {kind}))
            basis.set_visibility(scenario != "Ist")
        name = dict(PLANS)[scenario]
        share = rail_share(result, scenario) or 0.0
        for chart, options, text in (
            (self.plans, plans_chart(result, scenario), "Vier Kennzahlen der drei Pläne, Einzelversand gleich 100 Prozent"),
            (self.months, months_chart(result, scenario), f"CO₂e je Monat, {name}"),
        ):  # fmt: skip
            chart.options.clear()
            chart.options.update(options)
            chart._props["aria-label"] = text
            chart.update()
        self._list()
        self._draw()
        self.legend.clear()
        with self.legend:
            items = [(*MAP_LINES["lkw"], "Lkw")]
            if scenario == "M3" and share > 0:
                found = bool(rail_geometry(result, shared_network()))
                items.append(
                    (*MAP_LINES["bahn"], "Bahn, möglicher Verlauf" if found else "Bahn, schematisch")
                )
            legend(items)

    def _list(self) -> None:
        ranked = top_relations(self.result, self.scenario)
        self.top_title.set_content(
            "Größter CO₂e-Ausstoß" if self.scenario == "Ist" else "Größte CO₂e-Einsparung"
        )
        self.top.classes(
            add="is-ist" if self.scenario == "Ist" else "", remove="" if self.scenario == "Ist" else "is-ist"
        )
        self.top.clear()
        self.rows = {}
        with self.top:
            if not ranked:
                ui.label("Keine Relation spart CO₂e.").classes("tk-help")
            peak = max((abs(v) for _, v in ranked), default=1.0) or 1.0
            for rel, value in ranked:
                name = f"{short_name(rel.start)} > {short_name(rel.ziel)}"
                row = ui.element("button").classes("db-rel").props('type="button"')
                row._props["title"] = name
                with row:
                    ui.label(name).classes("db-rel-n")
                    ui.element("span").classes("db-rel-bar").style(f"--w:{100 * abs(value) / peak:.1f}%")
                    ui.label(fmt.with_unit(value, "kg")).classes("db-rel-v")
                row.on("click", lambda _e, key=rel.key: self.pick(key))
                self.map.link_hover(row, rel.key)
                self.rows[rel.key] = row
        self._mark()

    def _mark(self) -> None:
        for key, row in self.rows.items():
            row.props(f'aria-pressed="{str(key == self.picked).lower()}"')

    def pick(self, key: str) -> None:
        """Relation hervorheben; ein zweiter Klick zeigt wieder alle."""
        self.picked = None if key == self.picked else key
        self._mark()
        self._draw()

    def _draw(self) -> None:
        if self.map.supported:
            self.map.show(overview_scene(self.result, self.scenario, self.picked))
        else:
            marked = {self.picked: MAP_LINES["lkw"][0]} if self.picked else None
            side = "vorher" if self.scenario == "Ist" else "nachher"
            self.svg.set_content(
                svg_network(self.result, self.scenario, side, 760, 400, "szenario", None, marked)
            )

    def _use_svg(self) -> None:
        self.map.set_visibility(False)
        self.svg.set_visibility(True)
        self._draw()


class OwnPlan:
    """Alle Pläne als Liste und zwei Regler für einen eigenen Plan (Bahn und Bündelung mit anderen Grenzen)."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self._ticket = 0
        rail, load = self._standard()
        if session.own is None:
            session.own = (max(100.0, rail - 100), load)
        with ui.element("div").classes("db-row is-model").props('id="vergleich"'):
            with card("Eigener Plan"):
                self.rail = self._slider("Bahn ab", 100, max(1000.0, rail), 10, session.own[0], "{} km")
                self.load = self._slider("Bündeln bei Auslastung unter", 0, 100, 5, session.own[1], "{} %")
                with ui.element("div").classes("db-model-btns"):
                    ui.button("Zurücksetzen", on_click=self.reset).props("outline no-caps color=dark")
                    self.keep_btn = ui.button("Plan merken", on_click=self.keep).props(
                        "outline no-caps color=dark"
                    )
            with card("Alle Pläne im Vergleich"):
                self.table = ui.element("div").classes("db-scroll")

    def _standard(self) -> tuple[float, float]:
        """Die Regeln aus dem Planer: Bahn ab in km, Auslastungsgrenze in Prozent."""
        p = self.s.params
        return float(p.a01_bahn_grenze_km), round(100 * float(p.a09_schwelle), 6)

    def _slider(self, label: str, low: float, high: float, step: float, value: float, unit: str) -> ui.slider:
        with ui.element("div").classes("db-rule"):
            ui.label(label)
            out = ui.label("").classes("db-rule-v")
            slider = ui.slider(min=low, max=high, step=step, value=value).props(
                f'color=act aria-label="{label}"'
            )

            def show(v: float) -> str:
                return "nie" if v == 0 else unit.format(fmt.number(v))

            out.bind_text_from(slider, "value", show)
            slider.on("change", self.refresh)
        return slider

    async def reset(self) -> None:
        """Regler auf die Regeln des Planers stellen."""
        rail, load = self._standard()
        self.rail.set_value(rail)
        self.load.set_value(load)
        await self.refresh()

    async def keep(self) -> None:
        own = (float(self.rail.value), float(self.load.value))
        if own not in self.s.kept and len(self.s.kept) < MAX_KEPT:
            self.s.kept.append(own)
            await self.refresh()

    async def drop(self, plan: tuple[float, float]) -> None:
        if plan in self.s.kept:
            self.s.kept.remove(plan)
        await self.refresh()

    async def refresh(self) -> None:
        """Eigene Pläne mit dem Rechenkern rechnen; nur das neueste Ergebnis erscheint."""
        result = self.s.result
        if result is None:
            return
        self._ticket += 1
        ticket = self._ticket
        self.s.own = own = (float(self.rail.value), float(self.load.value))
        self.table.props('aria-busy="true"')
        plans = [*self.s.kept, own]
        figures = [await self.s.variant({RAIL_RULE: a, LOAD_RULE: b / 100}) for a, b in plans]
        if ticket != self._ticket or self.table.is_deleted:
            return
        self.keep_btn.set_enabled(own not in self.s.kept and len(self.s.kept) < MAX_KEPT)
        self.table.props(remove="aria-busy")
        self.table.clear()
        with self.table, ui.element("table").classes("db-plans"):
            with ui.element("thead"), ui.element("tr"):
                for text in ("Plan", *(label for label, _, _ in METRICS)):
                    ui.html(text, tag="th").props('scope="col"')
            with ui.element("tbody"):
                for key, name in PLANS:
                    self._row(name, result.kpis[key], result.kpis["Ist"] if key != "Ist" else None)
                for n, (plan, k) in enumerate(zip(plans, figures, strict=True), start=1):
                    if k is None:  # only while the server shuts down
                        continue
                    if n <= len(self.s.kept):
                        self._row(f"Gemerkter Plan {n}", k, result.kpis["Ist"], plan, own=False)
                    else:
                        self._row("Eigener Plan", k, result.kpis["Ist"], plan, own=True)

    def _row(
        self,
        name: str,
        k: ScenarioKpis,
        ist: ScenarioKpis | None,
        plan: tuple[float, float] | None = None,
        own: bool = False,
    ) -> None:
        with ui.element("tr").classes("is-own" if own else ""):
            with ui.element("th").props('scope="row"'):
                ui.label(name)
                if plan is not None and not own:
                    load = f"Bündeln unter {fmt.number(plan[1])} %" if plan[1] else "ohne Bündelung"
                    ui.label(f"Bahn ab {fmt.number(plan[0])} km, {load}").classes("db-sub")
                    components.icon_button("x", f"{name} entfernen", partial(self.drop, plan)).classes(
                        "db-drop"
                    )
            for label, get, show in METRICS:
                with ui.element("td").props(f'data-l="{label}"'):
                    ui.label(show(get(k)))
                    if ist is not None:
                        ui.label(delta_text(label, get(k), get(ist))).classes(
                            f"db-sub {tone(label, get(k), get(ist))}"
                        )


CSS = """
.db-view { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--gap); width: 100%; }
.db-card { display: flex; flex-direction: column; min-width: 0; min-height: 0; padding: var(--pad); box-sizing: border-box; border-radius: var(--radius-md); background: var(--bg); }
.db-title { margin: 0 0 14px; font-family: var(--font-body); font-size: var(--text-base); font-weight: 600; line-height: 1.4; letter-spacing: -0.01em; }
.db-tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: clamp(16px, 1.67vw, 36px); }
.db-tile { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: baseline; gap: 6px 8px; padding: calc(var(--pad) - 4px); }
.db-tile-l { font-size: var(--text-sm); font-weight: 500; color: var(--text-soft); white-space: nowrap; }
.db-tile-b { grid-column: 2 / -1; font-size: var(--text-sm); color: var(--muted); text-align: right; white-space: nowrap; }
.db-tile-v { grid-column: 1 / 3; font-size: clamp(22px, 1.65vw, 30px); font-weight: 600; letter-spacing: -0.03em; line-height: 1.25; font-variant-numeric: tabular-nums; white-space: nowrap; }
.db-tile-d { grid-column: 3; text-align: right; font-size: var(--text-lg); font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
.db-tile-d.is-quiet { font-size: var(--text-sm); font-weight: 400; color: var(--muted); }
.db-view .db-card .is-good { color: var(--good); } .db-view .db-card .is-bad { color: var(--bad); }
.db-row { display: grid; gap: var(--gap); }
.db-row.is-main { grid-template-columns: minmax(0, 1.75fr) minmax(0, 1fr); grid-template-rows: clamp(350px, 39dvh, 470px); }
.db-row.is-second { grid-template-columns: minmax(0, 1.75fr) minmax(0, 1fr); grid-template-rows: clamp(256px, 26dvh, 310px); }
.db-row.is-model { grid-template-columns: minmax(260px, 1fr) minmax(0, 2.6fr); scroll-margin-top: calc(var(--nav-h) + 8px); }
.db-chart { flex: 1; width: 100%; height: auto; min-height: 0; }
.db-map { position: relative; padding: 0; overflow: hidden; }
.db-map > .db-title { position: absolute; z-index: 2; left: var(--pad); top: calc(var(--pad) - 4px); pointer-events: none; }
.db-map .tk-map-frame { flex: 1; height: auto; min-height: 0; }
.db-map .maplibregl-ctrl-top-right { display: none; }
.db-legend { position: absolute; z-index: 2; left: calc(var(--pad) + 152px); top: calc(var(--pad) - 2px); pointer-events: none; }
.db-svg, .db-svg svg { width: 100%; height: 100%; }
.db-top { flex: 1; display: flex; flex-direction: column; min-height: 0; margin: 0 -10px; }
.db-rel { flex: 1; max-height: 44px; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) clamp(48px, 5vw, 120px) 6em; align-items: center; gap: 12px;
  padding: 0 10px; border: 0; border-radius: var(--radius-sm); background: none; color: var(--text); font: 500 var(--text-sm)/1.3 var(--font-body); text-align: left; cursor: pointer; }
.db-rel:is(:hover, .is-hover) { background: var(--surface); }
.db-rel[aria-pressed="true"] { box-shadow: inset 0 0 0 1.5px var(--text); }
.db-rel:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.db-rel-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.db-rel-bar { height: 8px; border-radius: 2px; background: var(--line); overflow: hidden; }
.db-rel-bar::before { content: ""; display: block; width: var(--w); height: 100%; border-radius: 2px; background: var(--good-fill); }
.db-top.is-ist .db-rel-bar::before { background: var(--plan-2); }
.db-rel-v { text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
.db-rule { display: grid; grid-template-columns: 1fr auto; gap: 0 12px; padding: 10px 0; font-size: var(--text-sm); font-weight: 500; color: var(--text-soft); }
.db-rule .q-slider { grid-column: 1 / -1; }
.db-rule-v { color: var(--text); font-weight: 600; font-variant-numeric: tabular-nums; }
.db-model-btns { display: flex; gap: 8px; margin-top: auto; padding-top: 12px; }
.db-model-btns .q-btn { flex: 1; }
.db-scroll { overflow-x: auto; transition: opacity var(--motion-fast); }
.db-scroll[aria-busy] { opacity: 0.6; }
.db-plans { width: 100%; border-collapse: collapse; font-size: var(--text-sm); font-variant-numeric: tabular-nums; }
.db-plans :is(th, td) { padding: 8px 12px; text-align: right; white-space: nowrap; line-height: 1.35; font-weight: 600; }
.db-plans :is(th, td):first-child { padding-left: 0; text-align: left; }
.db-plans :is(th, td):last-child { padding-right: 0; }
.db-plans thead th { padding-top: 0; font-weight: 500; color: var(--muted); }
.db-plans tbody tr { height: 56px; border-top: 1px solid var(--line); }
.db-plans tbody th { position: relative; }
.db-plans tbody th:has(.db-drop) { padding-right: 48px; }
.db-plans .is-own th:first-child { padding-left: 14px; box-shadow: inset 3px 0 0 var(--text); }
.db-plans .db-sub { font-weight: 500; color: var(--text-soft); }
.db-plans .db-drop { position: absolute; right: 0; top: 50%; transform: translateY(-50%); }
@media (max-width: 1359px) { .db-tile-b { display: none; } }
@media (max-width: 1279px) {
  .db-tile { grid-template-columns: minmax(0, 1fr); }
  .db-tile > * { grid-column: 1; text-align: left; }
  .db-row.is-main { grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); }
  .db-row.is-second { grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); }
  .db-row.is-model { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 899px) {
  .db-tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .db-tile { padding: 12px 14px; }
  .db-row:is(.is-main, .is-second) { grid-template-columns: minmax(0, 1fr); grid-template-rows: none; }
  .db-map { height: 440px; } .db-legend { left: 16px; top: 42px; }
  .db-row:not(.is-model) > .db-card:not(.db-map) { height: 320px; }
  .db-plans thead { display: none; }
  .db-plans tbody tr { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 12px; height: auto; padding: 14px 0; }
  .db-plans tbody :is(th, td) { padding: 0; text-align: left; }
  .db-plans tbody th { grid-column: 1 / -1; white-space: normal; }
  .db-plans td::before { content: attr(data-l); display: block; font-weight: 500; color: var(--muted); }
}
"""

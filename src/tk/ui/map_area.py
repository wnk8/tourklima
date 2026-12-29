"""Kartenbereich der Ergebnisseite: Vergleichskarte mit Relationsliste, Straßenrouten und Touren.

1. Karte: eine Karte mit den Ansichten Vorher, Nachher und Differenz, daneben die Liste aller Relationen. Ein Klick auf
   Linie oder Eintrag öffnet das Detail in derselben Spalte.
2. Straße: Straßenrouten (OpenRouteService, Cache) neben der Luftlinie, mit km-Tabelle.
3. Touren: Einzelfahrten als Stern vom Start, die Sammeltour mit nummerierten Stopps.

Alle Zahlen kommen aus ``tk`` (``compare``, ``routing``); Vergleichsrechnungen sind beschriftet.
"""

from __future__ import annotations

import html
import os
from collections.abc import Callable
from typing import Any

from nicegui import run, ui

from tk.compare import (
    COMPARISON_NOTE,
    RelationDetail,
    VehicleOption,
    relation_detail,
    relation_rows,
    road_vs_air,
    tour_comparison,
    vehicle_options,
)
from tk.excelfn import fold, to_number
from tk.models import Assumptions, Result
from tk.rail_network import ATTRIBUTION as RAIL_ATTRIBUTION
from tk.rail_network import rail_geometry, shared_network
from tk.routing import (
    ATTRIBUTION,
    ORSClient,
    RoutingUnavailable,
    relation_stops,
    road_distances,
    road_geometry,
    shared_cache,
    tour_waypoints,
)
from tk.stops import tour_stops
from tk.ui import components
from tk.ui import format as fmt
from tk.ui.icons import icon
from tk.ui.layout import SCENARIO_LABEL
from tk.ui.map_canvas import MapCanvas
from tk.ui.map_view import (
    CHANGE_STYLES,
    MODES,
    RelationView,
    change,
    relation_scene,
    relations,
    road_scene,
    short_name,
    start_colors,
    svg_network,
    tour_scene,
)
from tk.ui.route_compare import RouteCompare
from tk.ui.stop_table import stop_table_html
from tk.ui.theme import MAP_LINES, TOKENS

SORTS = {
    "name": ("Relation", "Nach Name"),
    "n": ("Sendungen", "Meiste Sendungen zuerst"),
    "km": ("Lkw-km", "Meiste Lkw-km zuerst"),
    "co2": ("CO₂e kg", "Größte Einsparung zuerst, im Einzelversand größter Ausstoß"),
}
"""Spalten der Relationsliste: Beschriftung und Reihenfolge nach einem Klick."""


def ors_client() -> ORSClient | None:
    if not os.environ.get("ORS_API_KEY"):
        return None
    try:
        return ORSClient()
    except RoutingUnavailable:
        return None


def legend(items: list[tuple[str, str, str]]) -> None:
    """Legende: (Farbe, Strichmuster, Text); das Muster steht zusätzlich zur Farbe."""
    parts = "".join(
        f'<span><svg width="32" height="8" aria-hidden="true"><line x1="0" y1="4" x2="32" y2="4" stroke="{color}" '
        f'stroke-width="4" stroke-dasharray="{dash}"/></svg>{html.escape(text)}</span>'
        for color, dash, text in items
    )
    ui.html(f'<div class="tk-legend">{parts}</div>', sanitize=False).classes("w-full")


def options_table(options: list[VehicleOption]) -> None:
    rows = [
        {
            "f": ("gewählt: " if o.gewaehlt else "") + o.fahrzeug,
            "n": o.anzahl,
            "u": fmt.percent(o.auslastung, 0, False),
            "km": fmt.number(o.lkw_km, 1),
            "co2": fmt.number(o.co2_kg, 1),
            "k": fmt.number(o.kosten_eur, 2),
            "b": o.begruendung,
        }
        for o in options
    ]
    cols = [
        ("f", "Fahrzeug"), ("n", "Anzahl"), ("u", "Auslastung"), ("km", "Lkw-km"),
        ("co2", "CO₂e kg"), ("k", "Kosten €"), ("b", "Begründung"),
    ]  # fmt: skip
    table = (
        ui.table(
            columns=[
                {"name": c, "label": lab, "field": c, "align": "left" if c in ("f", "b") else "right"}
                for c, lab in cols
            ],
            rows=rows,
            row_key="f",
        )
        .props("dense flat hide-bottom wrap-cells")
        .classes("w-full")
    )
    table.add_slot(
        "body-cell-f",
        "<q-td :props=\"props\" :style=\"props.value.startsWith('gewählt') ? 'font-weight:600;color:var(--accent)' : ''\">"
        "{{ props.value }}</q-td>",
    )


def compare_table(rows: list[tuple[str, float, float, int, str]], plan_label: str) -> None:
    """Kennzahl, Ist, Plan und Änderung als schlichtes Raster (passt auch in die schmale Spalte)."""
    cells = [
        "<span>Kennzahl</span>",
        "<span>Ist</span>",
        f"<span>{html.escape(plan_label)}</span>",
        "<span>Δ</span>",
    ]
    for name, ist, plan, decimals, unit in rows:
        delta = change(ist, plan)
        label = f"{name}, {unit}" if unit else name
        cells += [
            f"<span>{html.escape(label)}</span>",
            f"<span>{fmt.number(ist, decimals)}</span>",
            f"<span>{fmt.number(plan, decimals)}</span>",
            f"<span>{fmt.percent(delta, 0) if delta is not None else ''}</span>",
        ]
    ui.html(f'<div class="tk-facts">{"".join(cells)}</div>', sanitize=False).classes("w-full")


class RelationPanel:
    """Relationsliste neben der Karte und das Detail Ist gegen Plan, das über der Karte aufgeht.

    Die Liste bleibt beim Auswählen stehen: So lassen sich Relationen nacheinander durchgehen und vergleichen.
    """

    def __init__(self, area: MapArea, canvas: MapCanvas, frame: ui.element) -> None:
        self.area = area
        self.canvas = canvas
        self.sort = "co2"
        self.query = ""
        self.items: list[tuple[str, str, ui.element]] = []
        """Je Eintrag Suchtext, Relationsschlüssel und Element, in der Reihenfolge der Liste."""
        self.shown = ""
        self.heads: dict[str, ui.element] = {}
        self.root = ui.element("aside").classes("tk-side tk-list").props('aria-label="Relationen"')
        with self.root:
            with ui.element("div").classes("tk-side-head"):
                self.title = ui.label("Relationen").classes("tk-side-title").props('aria-live="polite"')
                self.search = (
                    ui.input(
                        placeholder="Ort oder PLZ suchen", on_change=lambda e: self._filter(e.value or "")
                    )
                    .props('dense outlined clearable aria-label="Relation suchen" aria-keyshortcuts="/"')
                    .classes("tk-list-search")
                    .on("keydown.enter", self._open_first)
                )
                with self.search.add_slot("append"):
                    ui.html('<kbd class="tk-kbd" aria-hidden="true">/</kbd>', sanitize=False)
            with ui.element("div").classes("tk-rel-cols").props('role="group" aria-label="Sortieren nach"'):
                for key, (text, hint) in SORTS.items():
                    head = ui.element("button").props(f'type="button" title="{hint}"')
                    with head:
                        ui.label(text)
                    head.on("click", lambda _e, k=key: self._sorted_by(k))
                    self.heads[key] = head
            self.body = ui.element("div").classes("tk-side-body")
        with frame:
            self.detail = ui.element("section").classes("tk-detail").props('aria-label="Gewählte Relation"')
        # The head stays while the body changes, so the focus stays on "next" when stepping through relations.
        with self.detail:
            with ui.element("div").classes("tk-side-head"):
                with ui.element("div").classes("tk-detail-nav"):
                    self.detail_title = ui.label("").classes("tk-side-title").props('aria-live="polite"')
                    components.icon_button("chevron-left", "Vorige Relation", lambda: self._step(-1))
                    components.icon_button("chevron-right", "Nächste Relation", lambda: self._step(1))
                    components.icon_button(
                        "x", "Auswahl aufheben, alle Relationen zeigen", self.area.clear_relation
                    ).classes("tk-detail-close")
                self.detail_meta = ui.label("").classes("tk-help")
            self.detail_body = ui.element("div").classes("tk-side-body is-detail")
        self.detail.set_visibility(False)

    def _sorted_by(self, key: str) -> None:
        self.sort = key
        self.show_list()

    def _matches(self, haystack: str) -> bool:
        return all(word in haystack for word in self.query.split())

    def _filter(self, text: str) -> None:
        """Einträge nur aus- und einblenden: die Liste bleibt beim Tippen stehen."""
        self.query = text.strip().casefold()
        shown = 0
        for haystack, _, item in self.items:
            hit = self._matches(haystack)
            shown += hit
            item.set_visibility(hit)
        self.title.set_text(self._count(shown))
        self.empty.set_visibility(shown == 0)

    def _visible(self) -> list[str]:
        return [key for haystack, key, _ in self.items if self._matches(haystack)]

    def _open_first(self) -> None:
        keys = self._visible()
        if self.query and keys:
            self.area.select_relation(keys[0])

    def _step(self, by: int) -> None:
        """Zur vorigen oder nächsten Relation der sichtbaren Liste; am Ende geht es vorn weiter."""
        keys = self._visible()
        if keys:
            at = keys.index(self.shown) + by if self.shown in keys else 0
            self.area.select_relation(keys[at % len(keys)])

    def _count(self, shown: int) -> str:
        total = len(self.items)
        return (
            fmt.count(total, "Relation", "Relationen")
            if shown == total
            else f"{shown} von {total} Relationen"
        )

    def show_list(self) -> None:
        result, scenario = self.area.result, self.area.scenario
        ist = scenario == "Ist"
        rels = [r for r in relations(result, scenario) if self.area.view.start in (None, r.start)]
        order: dict[str, Callable[[RelationView], tuple[Any, ...]]] = {
            "co2": lambda r: (r.co2_plan - r.co2_ist, -r.co2_ist),
            "km": lambda r: (-(r.lkw_km_ist if ist else r.lkw_km_plan),),
            "n": lambda r: (-r.sendungen, short_name(r.start), short_name(r.ziel)),
            "name": lambda r: (short_name(r.start), short_name(r.ziel)),
        }
        rels.sort(key=order[self.sort])
        for key, head in self.heads.items():
            head.props(f'aria-pressed="{str(key == self.sort).lower()}"')
        self.root.classes(add="is-ist" if ist else "", remove="" if ist else "is-ist")
        colors = start_colors(relations(result, "Ist"))
        self.body.clear()
        self.items = []
        with self.body:
            for rel in rels:
                km = rel.lkw_km_ist if ist else rel.lkw_km_plan
                delta = None if ist else change(rel.co2_ist, rel.co2_plan)
                way = "Bahn" if km < 0.5 and scenario == "M3" else fmt.number(km)
                name = f"{short_name(rel.start)} > {short_name(rel.ziel)}"
                item = ui.element("button").classes("tk-rel").props('type="button"')
                item._props["data-rel"] = rel.key
                item._props["title"] = name
                by_start = self.area.view.color_by.value == "start"
                carrier = MAP_LINES["bahn" if way == "Bahn" else "lkw"][0]
                item.style(f"--c:{colors[rel.start] if by_start else carrier}")
                kg = rel.co2_ist if ist else rel.co2_plan - rel.co2_ist
                cells = [
                    "<i aria-hidden='true'></i>",
                    f"<b>{html.escape(name)}</b>",
                    f"<span>{fmt.number(rel.sendungen)}<small> Sendungen, </small></span>",
                    f"<span>{way}<small> Lkw-km, CO₂e </small></span>",
                    f"<em>{fmt.number(kg)}<small> kg</small></em>",
                ]
                if not ist:
                    mood = "" if delta is None or abs(delta) < 0.0005 else "is-good" if delta < 0 else "is-bad"
                    cells.append(f"<span class='{mood}'>{fmt.percent(delta, 0) if delta is not None else ''}</span>")
                with item:
                    ui.html("".join(cells), sanitize=False).classes("tk-rel-row")
                item.on("click", lambda _e, key=rel.key: self.area.select_relation(key))
                self.canvas.link_hover(item, rel.key)
                self.items.append((f"{rel.start} {rel.ziel}".casefold(), rel.key, item))
            self.empty = ui.label("Keine Relation passt zur Suche.").classes("tk-help p-3")
        # Search and order only help when there is something to look through.
        self.search.set_visibility(len(rels) > 5 or bool(self.query))
        self._filter(self.search.value or "")
        self.mark(self.shown)

    def mark(self, key: str) -> None:
        """Gewählten Eintrag hervorheben und in den sichtbaren Teil der Liste holen (nie die Seite scrollen)."""
        self.shown = key
        for _, item_key, item in self.items:
            on = fold(item_key) == fold(key) if key else False
            item.classes(add="is-on" if on else "", remove="" if on else "is-on")
            item.props(f'aria-pressed="{str(on).lower()}"')
        if key:
            ui.run_javascript("setTimeout(() => window.tkReveal?.(), 30)")

    def hide_detail(self) -> None:
        self.mark("")
        if self.detail.visible:
            self.detail.set_visibility(False)
            self.canvas.refit()

    def show_detail(self, d: RelationDetail) -> None:
        params, scenario = self.area.page.s.params, self.area.scenario
        self.mark(d.key)
        self.detail_title.set_text(f"{short_name(d.start)} > {short_name(d.ziel)}")
        self.detail_meta.set_text(
            f"{fmt.count(d.sendungen, 'Sendung', 'Sendungen')}, {fmt.with_unit(d.gewicht_t, 't', 1)}, "
            f"{fmt.with_unit(d.distanz_km, 'km')} ({d.distanzquelle})"
        )
        self.detail_body.clear()
        with self.detail_body:
            self._fill_detail(d, params, scenario)
        if not self.detail.visible:
            self.detail.set_visibility(True)
            self.canvas.refit()

    def _fill_detail(self, d: RelationDetail, params: Assumptions, scenario: str) -> None:
        ui.label(d.zusammenfassung)
        if scenario != "Ist":
            compare_table(
                [
                    ("Lkw-Fahrten", d.ist.fahrten, d.plan.fahrten, 1, ""),
                    ("Lkw-km", d.ist.lkw_km, d.plan.lkw_km, 0, ""),
                    ("CO₂e", d.ist.co2_kg, d.plan.co2_kg, 0, "kg"),
                    ("Kosten", d.ist.kosten_eur, d.plan.kosten_eur, 0, "€"),
                ],
                scenario,
            )
        else:
            ui.label(
                f"{fmt.with_unit(d.ist.lkw_km, 'Lkw-km')}, {fmt.with_unit(d.ist.co2_kg, 'kg')} CO₂e, "
                f"{fmt.with_unit(d.ist.kosten_eur, '€')}"
            )
        if scenario == "M3" and d.bahn:
            ui.label(
                f"{fmt.count(d.bahn, 'Sendung liegt', 'Sendungen liegen')} über der Bahn-Mindestdistanz von "
                f"{fmt.with_unit(params.a01_bahn_grenze_km, 'km')} innerhalb der Kosten- und Laufzeitgrenze. Der Lkw "
                f"fährt nur Vor- und Nachlauf ({fmt.with_unit(params.a02_vnl_km, 'km')}), die Laufzeit steigt um "
                f"{fmt.count(params.a05_zusatz_tage, 'Tag', 'Tage')}."
            ).classes("tk-help")
        if d.in_touren:
            ui.label("Sendungen in Sammeltouren zählen anteilig nach Tonnenkilometern.").classes("tk-help")
        chosen = d.key in self.area.routes.keys
        ui.button(
            "Im Vergleich, entfernen" if chosen else "Zum Vergleich hinzufügen",
            on_click=lambda: self.area.toggle_compare(d.key),
        ).props("outline no-caps color=dark").classes("self-start")
        if d.touren or d.beispiel_sendung is not None:
            ui.button(
                "Touren und Fahrzeugwahl",
                on_click=lambda: ui.run_javascript(
                    "document.getElementById('relation-mehr')?.scrollIntoView({block: 'start', behavior: "
                    "matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'})"
                ),
            ).props("flat no-caps").classes("tk-link self-start")


class MapView:
    """Die Vergleichskarte mit Ansichten, Filtern und Legende."""

    def __init__(self, on_start: Callable[[], Any], on_road: Callable[[], Any]) -> None:
        self.result: Result | None = None
        self.scenario = "M3"
        self.highlight: dict[str, str] = {}
        """Relationen des Vergleichs und ihre Farbe."""
        self.focus: str | None = None
        """Geöffnete Relation; alle anderen Linien treten zurück."""
        self._on_start = on_start
        self._updating = False
        with ui.element("div").classes("tk-map-bar"):
            self.mode = components.Segment(
                dict(MODES), "nachher", lambda _: self.render(), "Ansicht der Karte"
            )
            self.start_filter = ui.select(
                {"": "Alle Startorte"}, value="", on_change=lambda _: self._start_changed()
            ).props('dense outlined aria-label="Startort"')
            with (
                ui.element("div").classes("tk-map-bar-end"),
                ui.button("Darstellung").props('outline no-caps color=dark aria-haspopup="menu"'),
                ui.menu().props('anchor="bottom right" self="top right"'),
                ui.column().classes("gap-3 p-4"),
            ):
                ui.label("Verlauf der Linien").classes("tk-label")
                self.geometry = components.Segment(
                    {"strasse": "Straße und Schiene", "luft": "Schematisch"},
                    "strasse",
                    lambda _: self.render(),
                    "Verlauf der Linien",
                )
                ui.label("Farbe nach").classes("tk-label")
                self.color_by = components.Segment(
                    {"start": "Startort", "szenario": "Verkehrsträger"},
                    "szenario",
                    lambda _: self.recolor(),
                    "Farbe nach",
                )
                ui.button("Straße gegen Luftlinie", on_click=on_road).props("flat no-caps").classes("tk-link")

    def build_canvas(self, on_relation: Callable[[str], Any]) -> MapCanvas:
        with ui.element("div").classes("tk-map-frame") as self.frame:
            self.canvas = MapCanvas(
                "Karte der Relationen. Dieselben Werte stehen in der Liste daneben.",
                on_relation=on_relation,
                on_unsupported=self._use_svg,
                on_tiles=self._tiles,
            )
            self.svg = ui.html("", sanitize=False).classes("w-full")
            self.svg.set_visibility(False)
        return self.canvas

    def build_legend(self) -> None:
        self.legend_box = ui.element("div").classes("tk-map-foot")
        self.notice = ui.label("").classes("tk-note")
        self.notice.set_visibility(False)

    @property
    def start(self) -> str | None:
        return str(self.start_filter.value or "") or None

    def _start_changed(self) -> None:
        if not self._updating:
            self.render(fit=True)
            self._on_start()

    def _use_svg(self) -> None:
        self.canvas.set_visibility(False)
        self.svg.set_visibility(True)
        self.notice.set_text(
            "Dieser Browser zeigt keine interaktive Karte (WebGL fehlt). Stattdessen: Linien ohne Grundkarte."
        )
        self.notice.set_visibility(True)
        self.render()

    def _tiles(self, ok: bool) -> None:
        self.notice.set_text(
            "Grundkarte nicht erreichbar: Umrisse aus der App, Linien und Werte sind vollständig."
        )
        self.notice.set_visibility(not ok)

    def update(self, result: Result, scenario: str) -> None:
        self.result, self.scenario = result, scenario
        self._updating = True
        starts = sorted({r.start for r in relations(result, "Ist")})
        options = {"": "Alle Startorte"} | {s: short_name(s) for s in starts}
        if options != self.start_filter.options:
            value = self.start_filter.value if self.start_filter.value in options else ""
            self.start_filter.set_options(options, value=value)
        self._updating = False
        self.mode.set_visibility(scenario != "Ist")
        self.render()

    def set_highlight(self, highlight: dict[str, str]) -> None:
        if highlight != self.highlight:
            self.highlight = dict(highlight)
            self.render()

    def set_focus(self, key: str | None) -> None:
        if key != self.focus:
            self.focus = key
            self.render()

    def _marked(self, result: Result) -> dict[str, str]:
        if self.focus is None:
            return self.highlight
        rel = next((r for r in relations(result, "Ist") if fold(r.key) == fold(self.focus or "")), None)
        if rel is None:
            return self.highlight
        if self.color_by.value == "start":
            own = start_colors(relations(result, "Ist"))[rel.start]
        else:
            now = next((r for r in relations(result, self.scenario) if r.key == rel.key), rel)
            own = MAP_LINES["bahn" if self.scenario == "M3" and now.lkw_km_plan < 0.5 else "lkw"][0]
        return {rel.key: self.highlight.get(rel.key) or own}

    def recolor(self) -> None:
        self.render()
        self._on_start()

    def render(self, fit: bool = False) -> None:
        if self.result is None:
            return
        result, mode = self.result, "vorher" if self.scenario == "Ist" else str(self.mode.value)
        real = self.geometry.value == "strasse"
        roads = road_geometry(result, shared_cache()) if real else None
        rails = rail_geometry(result, shared_network()) if real else {}
        color_by, marked = str(self.color_by.value), self._marked(result)
        scene = relation_scene(result, self.scenario, mode, roads, color_by, self.start, marked, rails)
        if color_by != "start":
            for point in scene.points:
                point.color = TOKENS["text"]
        if self.canvas.supported:
            self.canvas.show(scene, fit)
        else:
            side = "vorher" if mode == "vorher" else "nachher"
            self.svg.set_content(
                svg_network(result, self.scenario, side, 760, 560, color_by, self.start, marked)
            )
        n_lines = {line.key for line in scene.lines if not line.geometry.startswith("bahn:")}
        n_road = {line.key for line in scene.lines if line.geometry.startswith("strasse:")}
        on_rail = {fold(line.key) for line in scene.lines if line.geometry.startswith("bahn:")}
        self._legend(mode, color_by, len(n_road), len(n_lines), len(on_rail & rails.keys()), len(on_rail))

    def _legend(
        self, mode: str, color_by: str, n_road: int, n_lines: int, n_track: int, n_rail: int
    ) -> None:
        assert self.result is not None
        bahn, dash = MAP_LINES["bahn"]
        items: list[tuple[str, str, str]] = []
        if mode == "diff":
            items = [(TOKENS["line-strong"], "", "Ist"), *CHANGE_STYLES.values()]
        elif color_by == "start":
            items = [
                (c, "", f"ab {short_name(s)}") for s, c in start_colors(relations(self.result, "Ist")).items()
            ]
        else:
            items = [(MAP_LINES["ist" if mode == "vorher" else "lkw"][0], "", "Lkw")]
        rail = (
            self.scenario == "M3" and mode != "vorher" and any(row.bahn == "Ja" for row in self.result.rows)
        )
        if rail:
            items.append(
                (
                    TOKENS["muted"] if color_by == "start" and mode != "diff" else bahn,
                    dash,
                    "Bahn, möglicher Verlauf" if n_track else "Bahn, schematisch",
                )
            )
        title = "Einzelversand" if mode == "vorher" else SCENARIO_LABEL[self.scenario].removeprefix(f"{self.scenario} ")
        text = f"{title}. Je breiter die Linie, desto mehr Lkw-km"
        text += "; bei der Bahn die eingesparten." if rail else "."
        if n_road and n_road < n_lines:
            text += f" {n_lines - n_road} Lkw-Linien schematisch, weil keine Straßenroute vorliegt."
        elif not n_road:
            text += " Lkw-Linien schematisch, keine Fahrstrecke."
        if n_track and n_track < n_rail:
            text += f" {n_rail - n_track} Bahnlinien schematisch, weil keine Strecke gefunden wurde."
        credits = [ATTRIBUTION] * bool(n_road) + [RAIL_ATTRIBUTION] * bool(n_track)
        self.legend_box.clear()
        with self.legend_box:
            legend(items)
            ui.label(text).classes("tk-help")
            if credits:
                ui.label(" · ".join(credits)).classes("tk-help")


class DetailPanel:
    """Unter der Karte zur gewählten Relation: beteiligte Sammeltouren und Begründung der Fahrzeugwahl."""

    def __init__(self, on_tour: Callable[[int], None]) -> None:
        self.on_tour = on_tour
        self.box = ui.column().classes("w-full gap-3 tk-below").props('id="relation-mehr"')
        self.box.set_visibility(False)

    def hide(self) -> None:
        self.box.set_visibility(False)

    def show(self, result: Result, d: RelationDetail, params: Assumptions) -> None:
        ex = d.beispiel_sendung
        self.box.set_visibility(True)
        self.box.clear()
        with self.box:
            if d.touren:
                ui.label(f"Sammeltouren mit Sendungen dieser Relation ({len(d.touren)})").classes(
                    "tk-section"
                )
                tour_buttons(d.touren, self.on_tour)
            if ex is not None and ex.paletten is not None and ex.distanz_km is not None:
                kg = to_number(ex.shipment.gewicht_kg)
                ui.label("Warum dieses Fahrzeug?").classes("tk-section")
                ui.label(
                    f"Schwerste Sendung der Relation ({ex.shipment.sendungs_id or 'Zeile ' + str(ex.excel_row)}: "
                    f"{fmt.with_unit(kg, 'kg', 1)}, {fmt.number(ex.paletten)} Paletten) im Einzelversand. "
                    "Die Rangregel wählt das kleinste Fahrzeug, in das Gewicht und Paletten passen; mehrere kleine "
                    "Fahrzeuge fahren dieselbe Strecke mehrfach. Einen Pkw enthält die Flotte (Assumptions B1) nicht."
                ).classes("tk-prose")
                options_table(vehicle_options(kg, ex.paletten, ex.distanz_km, params, result.c04))
                ui.label(COMPARISON_NOTE + "; gewählt ist die Variante der Excel.").classes("tk-help")


def tour_buttons(tours: list[Any], on_tour: Callable[[int], None], limit: int = 8) -> None:
    """Touren als Schaltflächen; was über ``limit`` hinausgeht, liegt zugeklappt darunter."""

    def row(items: list[Any]) -> None:
        with ui.row().classes("gap-2 flex-wrap"):
            for t in items:
                ui.button(
                    f"Tour {t.tour_nr}: {fmt.count(t.sendungen, 'Sendung', 'Sendungen')}, {t.fahrzeug}",
                    on_click=lambda _e, n=t.tour_nr: on_tour(n),
                ).props("outline dense no-caps color=dark")

    row(tours[:limit])
    if len(tours) > limit:
        with ui.expansion(f"{len(tours) - limit} weitere Touren").props("dense").classes("w-full"):
            row(tours[limit:])


class RoadView:
    """Straße gegen Luftlinie: eine Karte, beide Linienarten, km-Tabelle und empirischer Faktor."""

    def __init__(self, page: Any) -> None:
        self.page = page
        self.result: Result | None = None
        self.busy = False
        with ui.element("div").classes("tk-map-bar"):
            ui.button("Zurück zur Karte", on_click=lambda: page.show_tab("karte")).props("outline no-caps color=dark")
        with ui.element("div").classes("tk-mapgrid is-road"):
            with ui.element("div").classes("tk-map-frame"):
                self.map = MapCanvas("Karte: Straßenrouten und Luftlinien")
            with ui.element("aside").classes("tk-side").props('aria-label="Straße gegen Luftlinie"'):
                self.summary = ui.element("div").classes("tk-side-head")
                self.table_box = ui.element("div").classes("tk-side-table")
        with ui.element("div").classes("tk-map-foot"):
            legend([(*MAP_LINES["strasse"], "Straßenroute Lkw"), (*MAP_LINES["luft"], "Luftlinie")])
            ui.label(ATTRIBUTION).classes("tk-help")

    def update(self, result: Result) -> None:
        self.result = result
        cache = shared_cache()
        params = self.page.s.params
        tips: dict[str, str] = {}
        for stop in relation_stops(result):
            route = cache.get(stop.waypoints)
            start, _, ziel = stop.key.partition(" > ")
            tip = f"<b>{html.escape(short_name(start))} > {html.escape(short_name(ziel))}</b>"
            if route is not None:
                hours = fmt.with_unit(route.duration_h, "h", 1)
                tip += f"<p>Straße {fmt.with_unit(route.distance_km, 'km', 1)}, Fahrzeit {hours}</p>"
                if route.profile != "driving-hgv":
                    tip += "<p>Pkw-Profil: ORS kennt hier keine Lkw-Route</p>"
            else:
                tip += "<p>keine Straßenroute im Cache</p>"
            tips[fold(stop.key)] = tip
        scene = road_scene(result, road_geometry(result, cache), tips)
        scene.clickable = False
        self.map.show(scene)
        rows, total, median = road_vs_air(result, road_distances(result, cache), params)
        self.summary.clear()
        with self.summary:
            routed = sum(1 for r in rows if r.strasse_km is not None)
            if routed == 0:
                components.note(
                    "Noch keine Straßenrouten vorhanden. Mit einem kostenlosen Schlüssel von openrouteservice.org "
                    "(ORS_API_KEY in der Datei .env) lassen sie sich hier abrufen."
                )
            else:
                ui.label(
                    f"Die Straße ist im Mittel {fmt.number(total, 2)}-mal so lang wie die Luftlinie"
                ).classes("tk-side-title")
                ui.label(
                    f"Verhältnis der Summen über {routed} von {len(rows)} Relationen, Median {fmt.number(median, 2)}. Die Rechnung "
                    f"nimmt den Straßenfaktor I01 = {fmt.number(params.i01_strassenfaktor, 2)} an. Im Planer unter Weitere "
                    "Regeln lässt sich stattdessen mit diesen Straßen-km rechnen."
                ).classes("tk-help")
            if routed < len(rows):
                has_key = ors_client() is not None
                self.fetch_btn = ui.button("Fehlende Routen abrufen", on_click=self.fetch_missing).props(
                    "outline no-caps color=dark"
                )
                self.fetch_btn.set_enabled(has_key and not self.busy)
        self.table_box.clear()
        with self.table_box:
            components.data_table(
                [
                    components.Col("r", "Relation"),
                    components.Col("l", "Luft km", 1),
                    components.Col("n", "× I01 km", 1),
                    components.Col("s", "Straße km", 1),
                    components.Col("f", "Faktor", 2),
                ],
                [
                    {"r": r.key, "l": r.luftlinie_km, "n": r.naeherung_km, "s": r.strasse_km, "f": r.faktor}
                    for r in rows
                ],
                key="r",
                per_page=0,
                label="Straße gegen Luftlinie",
            )

    async def fetch_missing(self) -> None:
        client, result = ors_client(), self.result
        if client is None or result is None or self.busy:
            return
        cache = shared_cache()
        todo = [s for s in relation_stops(result) if cache.get(s.waypoints) is None]
        self.busy = True
        self.fetch_btn.disable()
        status = ui.notification(
            f"Rufe {len(todo)} Routen ab, etwa {len(todo) * 2} s", spinner=True, timeout=None
        )

        def work() -> int:
            for s in todo:
                cache.get_or_fetch(s.waypoints, client, [s.key])
            return len(todo)

        try:
            count = await run.io_bound(work)
            ui.notify(f"{count} Routen gespeichert", type="positive")
        except RoutingUnavailable as exc:
            ui.notify(f"Abruf abgebrochen: {exc}", type="negative")
        except OSError:
            ui.notify("Routen abgerufen, aber nicht speicherbar (Ordner data/routes prüfen)", type="negative")
        finally:
            self.busy = False
            status.dismiss()
        await self.page.refresh_routes()


class TourView:
    """Tourvergleich: Einzelfahrten (Stern) gegen die Sammeltour mit Stopps."""

    def __init__(self, page: Any) -> None:
        self.page = page
        self.result: Result | None = None
        self.shown: int | None = None
        with ui.element("div").classes("tk-map-bar"):
            self.select = (
                ui.select({}, label="Tour", with_input=True, on_change=lambda e: self.show(e.value))
                .props("dense outlined options-dense")
                .classes("tk-tour-select")
            )
            self.steps = ui.element("div").classes("tk-steps-btn")
            with self.steps:
                components.icon_button("chevron-left", "Vorige Tour", lambda: self._step(-1))
                components.icon_button("chevron-right", "Nächste Tour", lambda: self._step(1))
        with ui.element("div").classes("tk-mapgrid") as self.grid:
            with ui.element("div").classes("tk-map-frame"):
                self.map = MapCanvas("Karte: Einzelfahrten und Sammeltour")
            with ui.element("aside").classes("tk-side").props('aria-label="Gewählte Tour"'):
                self.side = ui.element("div").classes("tk-side-body is-detail")
        self.legend_box = ui.element("div").classes("tk-map-foot")
        self.below = ui.column().classes("w-full gap-2 tk-below")

    def update(self, result: Result) -> None:
        self.result = result
        tours = sorted(result.tours, key=lambda t: (-t.gebuendelt, t.tour_nr))
        options = {
            t.tour_nr: f"Tour {t.tour_nr}: {short_name(t.start)}, {t.sendungen} Sendung{'' if t.sendungen == 1 else 'en'}, "
            f"{t.fahrzeug if t.gebuendelt else 'nicht gebündelt'}"
            for t in tours
        }
        current = self.select.value if self.select.value in options else next(iter(options), None)
        self.shown = None
        for part in (self.grid, self.select, self.steps, self.legend_box):
            part.set_visibility(bool(options))
        self.below.clear()
        self.select.set_options(options, value=current)
        self.show(current)

    def _step(self, by: int) -> None:
        """Zur vorigen oder nächsten Tour in der Reihenfolge der Tour-Nummern."""
        numbers = sorted(self.select.options)
        if self.shown in numbers:
            self.page.open_tour(numbers[(numbers.index(self.shown) + by) % len(numbers)])

    def show(self, tour_nr: int | None) -> None:
        result = self.result
        if tour_nr is None or result is None or tour_nr == self.shown:
            return
        tour = next((t for t in result.tours if t.tour_nr == tour_nr), None)
        if tour is None:
            return
        params = self.page.s.params
        comp = tour_comparison(result, tour, params)
        stops = tour_stops(result, tour_nr, params)
        points, _ = tour_waypoints(result, tour_nr)
        start = (tour.start, *(points[0] if points else (None, None)))
        route = shared_cache().get(points) if len(points) >= 2 else None
        self.shown = tour_nr
        self.page.tour_shown(tour_nr)
        road = route.geometry if route is not None else None
        self.map.show(tour_scene(start, stops, road, f"tour{tour_nr}"), fit=True)
        self.legend_box.clear()
        with self.legend_box:
            plan = (
                (MAP_LINES["lkw"][0], "", "Sammeltour")
                if road
                else (*MAP_LINES["lkw"][:1], "3 5", "Sammeltour, schematisch")
            )
            legend([(*MAP_LINES["ist"], "Einzelfahrten"), plan])
            if road:
                ui.label(ATTRIBUTION).classes("tk-help")
        self.side.clear()
        with self.side:
            ui.label(f"Tour {tour.tour_nr} ab {short_name(tour.start)}").classes("tk-side-title")
            ui.label(comp.ergebnis)
            plan_km_label = "Tour" if tour.gebuendelt else "bleibt einzeln"
            values = (
                (tour.lkw_km, tour.co2, tour.kosten, 1.0)
                if tour.gebuendelt
                else (comp.einzel_km, comp.einzel_co2, comp.einzel_kosten, float(comp.einzel_fahrzeuge))
            )
            compare_table(
                [
                    ("Fahrten", float(comp.einzel_fahrzeuge), values[3], 0, ""),
                    ("Lkw-km", comp.einzel_km, values[0], 1, ""),
                    ("CO₂e", comp.einzel_co2, values[1], 1, "kg"),
                    ("Kosten", comp.einzel_kosten, values[2], 2, "€"),
                ],
                plan_km_label,
            )
            ui.label(
                "Ladung je Stopp"
                if tour.gebuendelt or tour.sendungen == 1
                else "Ladung je Stopp, falls gebündelt"
            ).classes("tk-section")
            ui.html(stop_table_html(tour.start, stops), sanitize=False).classes("w-full")
            model_km = (
                f"Modell-Tourstrecke: Summe der Teilstrecken über {fmt.count(len(stops), 'Stopp', 'Stopps')} = "
                f"{fmt.with_unit(tour.lkw_km, 'km', 1)}."
            )
            ui.label(model_km).classes("tk-help")
            if route is not None:
                ui.label(
                    f"Straßenroute über alle Stopps: {fmt.with_unit(route.distance_km, 'km', 1)} "
                    f"({fmt.percent(route.distance_km / tour.lkw_km - 1)} gegen Modell; Darstellung, nicht Rechengrundlage)."
                ).classes("tk-help")
            elif ors_client() is not None:
                ui.button("Straßenroute dieser Tour abrufen", on_click=lambda: self.fetch(tour_nr)).props(
                    "outline dense no-caps color=dark"
                )
            ui.label("Wann gebündelt wird").classes("tk-section")
            ui.html(
                "".join(
                    f'<li class="{"" if c.erfuellt else "is-bad"}">{icon("check" if c.erfuellt else "x", "sm", "erfüllt" if c.erfuellt else "nicht erfüllt")}'
                    f"<div>{html.escape(c.name)}<small>{html.escape(c.wert)}</small></div></li>"
                    for c in comp.bedingungen
                ),
                sanitize=False,
                tag="ul",
            ).classes("tk-conds")
        self.below.clear()
        with self.below:
            ui.label("Warum dieses Fahrzeug für die Tour?").classes("tk-section")
            ui.label(
                f"Tourladung {fmt.with_unit(tour.gewicht_kg, 'kg', 1)} und {fmt.number(tour.paletten)} Paletten. "
                "Kleinere Fahrzeuge müssten die Tour mehrfach fahren."
            ).classes("tk-label")
            options_table(comp.optionen)
            ui.label(COMPARISON_NOTE + "; gewählt ist die Variante der Excel.").classes("tk-label")

    async def fetch(self, tour_nr: int) -> None:
        client, result = ors_client(), self.result
        if client is None or result is None:
            return
        points, labels = tour_waypoints(result, tour_nr)
        if len(points) < 2:
            return
        try:
            await run.io_bound(shared_cache().get_or_fetch, points, client, labels)
        except RoutingUnavailable as exc:
            ui.notify(f"Abruf nicht möglich: {exc}", type="negative")
            return
        except OSError:
            ui.notify("Route abgerufen, aber nicht speicherbar (Ordner data/routes prüfen)", type="warning")
        if self.select.value == tour_nr:
            self.shown = None
            self.show(tour_nr)


class MapArea:
    """Karte mit Relationsliste und Routenvergleich, Straße und Touren.

    Die Ergebnisseite legt je Ansicht einen Tab an und übergibt die Container; es gibt keine eigene Tab-Ebene.
    """

    def __init__(
        self,
        page: Any,
        result: Result,
        map_box: ui.element,
        road_box: ui.element,
        tour_box: ui.element,
    ) -> None:
        self.page = page
        self.result = result
        self.scenario = page.s.scenario
        self.selected: str | None = None
        with map_box:
            self.view = MapView(self._start_changed, lambda: page.show_tab("strasse"))
            with ui.element("div").classes("tk-mapgrid"):
                canvas = self.view.build_canvas(self.select_relation)
                self.panel = RelationPanel(self, canvas, self.view.frame)
            self.view.build_legend()
            self.detail = DetailPanel(self.open_tour)
            # Route comparison and the flow chart are extra depth: folded away so the map reads first.
            self.more = ui.expansion("Routen vergleichen und Verbleib der Sendungen").classes(
                "w-full tk-more"
            )
            with self.more:
                self.routes = RouteCompare(self.view.set_highlight, page.set_route_param, self.open_tour)
        with road_box:
            self.road = RoadView(page)
        with tour_box:
            self.tours = TourView(page)

    def update(self, result: Result, scenario: str) -> None:
        """Karte, Liste und Vergleich; Straße und Touren füllt die Seite beim Öffnen des Tabs."""
        self.result, self.scenario = result, scenario
        self.view.update(self.result, scenario)
        self.routes.update(self.result, scenario, self.page.s.params)
        self.panel.show_list()
        if self.selected and relation_rows(self.result, self.selected):
            self._show_relation(self.selected)
        else:
            self.clear_relation()

    def _start_changed(self) -> None:
        self.panel.show_list()

    def _show_relation(self, key: str) -> None:
        d = relation_detail(self.result, key, self.scenario)
        self.panel.show_detail(d)
        self.detail.show(self.result, d, self.page.s.params)

    def select_relation(self, key: str) -> None:
        if not relation_rows(self.result, key):
            return
        self.selected = key
        self.view.set_focus(key)
        self._show_relation(key)

    def clear_relation(self) -> None:
        self.selected = None
        self.view.set_focus(None)
        self.detail.hide()
        self.panel.hide_detail()

    def toggle_compare(self, key: str) -> None:
        self.routes.toggle(key)
        if key in self.routes.keys:
            self.more.open()
            ui.notify("Zum Vergleich hinzugefügt, siehe unter der Karte")
        if self.selected:
            self._show_relation(self.selected)

    def open_tour(self, tour_nr: int) -> None:
        self.page.open_tour(tour_nr)

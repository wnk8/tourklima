"""Seite Ergebnis im Stil der Startseite: Kernaussage, die drei Pläne nebeneinander, Details in einer Tab-Ebene.

Oben steht in einem Satz, was der gewählte Plan bringt; darunter vergleichen drei Spalten Einzelversand, Bündelung und
Bahn mit CO₂e, Kosten, Lkw-km und Servicegrad als Zahl und Balken. Ein Klick auf eine Spalte wählt den Plan für
Kernaussage und Karte. Details (Karte, Touren, Straße, Sendungen) per ``?tab=``, Tour per ``?tour=N``.
Alle Zahlen aus ``tk``.
"""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from tk.analysis import input_figures
from tk.excelfn import general_text, serial_to_date
from tk.models import Result, ScenarioKpis
from tk.ui import components
from tk.ui import format as fmt
from tk.ui.export_panel import build_export
from tk.ui.layout import end, nav
from tk.ui.map_area import MapArea
from tk.ui.map_view import RELATION_EVENT
from tk.ui.route_compare import keys_from_param
from tk.ui.state import Session
from tk.ui.theme import apply_theme, status_chip

TABS = {"karte": "Karte", "touren": "Touren", "strasse": "Straße", "sendungen": "Sendungen"}
"""Tabs der Details (eine Ebene); der Schlüssel ist der Wert für ``?tab=``. Szenarien stehen im Vergleich oben."""

CO2E = 'CO<span class="tk-sub2">2</span>e'
"""CO₂e mit gesetzter Tiefstellung: Jost hat kein ₂, die Ersatzschrift fiele im Titel auf."""

PLANS = (
    ("Ist", "Einzelversand", "Jede Sendung fährt allein."),
    ("M2", "Bündelung", "Sendungen gleicher Tage und Startorte fahren zusammen."),
    ("M3", "Bahn und Bündelung", "Lange Strecken per Bahn, der Rest gebündelt."),
)
"""Die drei Pläne: Schlüssel, Name, ein Satz."""


class ResultsPage:
    """Eine Sitzung der Seite Ergebnis."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self._routes = ""

    def build(self, tab: str | None, tour: int | None, routen: str | None = None) -> None:
        apply_theme()
        nav("/ergebnis")
        r = self.s.result
        assert r is not None
        ui.add_css(CSS)
        with ui.column().classes("tk-page w-full rs"):
            with ui.element("section").classes("rs-head tk-reveal"):
                self.big = ui.html("", tag="h1").classes("rs-h1")
                self.sub = ui.label("").classes("rs-lead")
                self.status_box = ui.element("div").classes("rs-status")
            with ui.element("section").classes("rs-sec tk-reveal").style("--delay:80ms"):
                ui.html("Drei Pläne im Vergleich", tag="h2").classes("rs-h2")
                ui.label(
                    "Kürzere Balken sind besser, beim Servicegrad längere. Einen Plan antippen, um Kernaussage "
                    "und Karte darauf umzustellen."
                ).classes("rs-note")
                self.plan_box = (
                    ui.element("div").classes("rs-plans").props('role="group" aria-label="Plan wählen"')
                )
            with ui.element("section").classes("rs-sec tk-reveal").style("--delay:160ms"):
                ui.html("Details", tag="h2").classes("rs-h2")
                with ui.tabs().props("dense no-caps align=left").classes("rs-tabs") as tabs:
                    self.handles = {key: ui.tab(key, label) for key, label in TABS.items()}
                start = self.handles.get(tab or "", self.handles["karte"])
                self.panels = (
                    ui.tab_panels(tabs, value=start, on_change=self._tab_changed)
                    .classes("w-full bg-transparent")
                    .props("animated=false keep-alive")
                )
                with self.panels:
                    with ui.tab_panel(self.handles["karte"]):
                        map_box = ui.column().classes("w-full gap-4")
                    with ui.tab_panel(self.handles["touren"]):
                        tour_map_box = ui.column().classes("w-full gap-4")
                        self.tour_box = ui.column().classes("w-full gap-2")
                    with ui.tab_panel(self.handles["strasse"]):
                        road_box = ui.column().classes("w-full gap-4")
                    with ui.tab_panel(self.handles["sendungen"]):
                        self.ship_box = ui.column().classes("w-full gap-2")
                self.map = MapArea(self, r, map_box, road_box, tour_map_box, self.show_tab)
            with ui.element("div").classes("rs-actions"):
                ui.button("Regeln ändern", on_click=lambda: ui.navigate.to("/rechnen?schritt=3")).props(
                    "outline no-caps color=dark"
                ).classes("tk-back")
                export_box = ui.row().classes("gap-2 flex-wrap items-center")
                build_export(self, export_box)
            end(self.s)
        ui.on(RELATION_EVENT, lambda e: self.map.select_relation(str(e.args)))
        self.map.routes.keys = keys_from_param(routen, r)
        if self.map.routes.keys:
            self.map.more.open()
        self.refresh_all()
        ui.timer(0.5, self.map.probe_tiles, once=True)
        if tour is not None and any(t.tour_nr == tour for t in r.tours):
            ui.timer(0.6, lambda: self.open_tour(tour), once=True)

    def _key(self) -> str:
        value = self.panels.value
        for key, handle in self.handles.items():
            if value in (handle, key):
                return key
        return "karte"

    async def _tab_changed(self, _e: object) -> None:
        self._replace_url()
        await self.map.settle(self._key())

    def _replace_url(self) -> None:
        """Tab und Routenauswahl in der Adresse halten (teilen, neu laden), ohne die Seite neu zu laden."""
        query = f"tab={self._key()}" + (f"&routen={self._routes}" if self._routes else "")
        ui.navigate.history.replace(f"/ergebnis?{query}")

    def show_tab(self, key: str) -> None:
        self.panels.set_value(self.handles[key])

    def open_tour(self, tour_nr: int) -> None:
        """Tour im Tab Touren zeigen."""
        self.map.open_tour(tour_nr)

    def set_route_param(self, value: str) -> None:
        self._routes = value
        self._replace_url()

    def refresh_road_toggle(self) -> None:
        """Von der Straßenansicht nach dem Abruf neuer Routen aufgerufen; der Schalter liegt im Planer."""
        if self.s.result is not None:
            self.map.update(self.s.result, self.s.scenario)

    def set_scenario(self, key: str) -> None:
        self.s.scenario = key
        self.refresh_all()

    def refresh_all(self) -> None:
        r = self.s.result
        if r is None:
            return
        self._head(r)
        self._plans(r)
        self.map.update(r, self.s.scenario)
        self._shipments_table(r)
        self._tours_table(r)

    def _head(self, r: Result) -> None:
        k, ist = r.kpis[self.s.scenario], r.kpis["Ist"]
        name = {key: label for key, label, _ in PLANS}[self.s.scenario]
        if r.n_valid == 0:
            self.big.set_content("Noch keine Sendungen")
            self.sub.set_text("Im Planer Sendungen laden, dann erscheint hier der Vergleich.")
        elif self.s.scenario == "Ist":
            self.big.set_content(f"{fmt.with_unit(ist.co2_fzgkm_kg, 'kg')} {CO2E}")
            self.sub.set_text(
                "So viel verursacht der Einzelversand. Wähle unten einen Plan, um die Einsparung zu sehen."
            )
        else:
            self.big.set_content(f"{fmt.percent(k.delta_co2_fzgkm, 1).lstrip('−')} weniger {CO2E}")
            cost = k.delta_kosten or 0.0
            change = (
                f"Die Kosten sinken um {fmt.percent(-cost, 1, False)}."
                if cost < 0
                else f"Die Kosten steigen um {fmt.percent(cost, 1, False)}."
                if cost > 0
                else "Die Kosten bleiben gleich."
            )
            self.sub.set_text(f"mit {name} statt Einzelversand. {change}")
        self.status_box.clear()
        with self.status_box:
            status_chip(r.status)

    def _plans(self, r: Result) -> None:
        """Drei Spalten mit Zahl und Balken je Kennzahl; der Balken misst gegen den größten Wert der Zeile."""
        metrics: tuple[tuple[str, Callable[[ScenarioKpis], float], Callable[[float], str]], ...] = (
            ("CO₂e", lambda k: k.co2_fzgkm_kg, lambda v: fmt.with_unit(v, "kg")),
            ("Kosten", lambda k: k.kosten_eur, lambda v: fmt.with_unit(v, "€")),
            ("Lkw-km", lambda k: k.lkw_km, lambda v: fmt.number(v)),
            ("Servicegrad", lambda k: k.servicegrad, lambda v: fmt.percent(v, 1, False)),
        )
        tops = {label: max(get(r.kpis[key]) for key, _, _ in PLANS) or 1.0 for label, get, _ in metrics}
        self.plan_box.clear()
        with self.plan_box:
            for key, name, text in PLANS:
                k = r.kpis[key]
                on = key == self.s.scenario
                card = (
                    ui.element("button")
                    .classes("rs-plan" + (" is-on" if on else ""))
                    .props(f'type="button" aria-pressed="{str(on).lower()}"')
                )
                card.on("click", lambda _e, key=key: self.set_scenario(key))
                with card:
                    ui.label(name).classes("rs-plan-h")
                    ui.label(text).classes("rs-plan-t")
                    for label, get, show in metrics:
                        value = get(k)
                        with ui.element("div").classes("rs-row"):
                            ui.label(label).classes("rs-row-l")
                            ui.label(show(value)).classes("rs-row-v")
                            ui.html(
                                f'<span class="rs-bar"><i style="width:{100 * value / tops[label]:.1f}%"></i></span>'
                            ).classes("rs-bar-box")

    def _shipments_table(self, r: Result) -> None:
        self.ship_box.clear()
        with self.ship_box:
            if not r.rows:
                components.empty_state(
                    "Noch keine Sendungen.", "Zur Seite Rechnen", lambda: ui.navigate.to("/rechnen")
                )
                return
            rows = []
            for row in r.rows:
                s = row.shipment
                mode = (
                    "Bahn"
                    if row.bahn == "Ja"
                    else "Sammeltour"
                    if row.tour_gebuendelt == 1 and row.buendelbar == 1
                    else "Lkw einzeln"
                )
                rows.append({
                    "zeile": row.excel_row,
                    "datum": serial_to_date(row.datum_serial).isoformat() if row.datum_serial else general_text(s.datum),
                    "start": row.start_label or general_text(s.start),
                    "ziel": row.ziel_label or general_text(s.ziel),
                    "kg": fmt.number(s.gewicht_kg if isinstance(s.gewicht_kg, int | float) else None, 1),
                    "km": fmt.number(row.distanz_km, 1) if row.distanz_km is not None else "",
                    "quelle": row.distanz_quelle or "",
                    "pruefung": row.pruefung or "",
                    "modus": mode if row.ok else "",
                    "tour": row.tour_nr or "",
                    "ergebnis": row.ergebnis or "",
                    "co2_ist": fmt.number(row.co2_ist_fzgkm, 1) if row.ok else "",
                    "co2_plan": fmt.number(row.co2_plan_fzgkm, 1) if row.ok else "",
                    "kosten_plan": fmt.number(row.kosten_plan, 2) if row.ok else "",
                })  # fmt: skip
            cols = [
                ("zeile", "Zeile", "right"), ("datum", "Datum", "left"), ("start", "Start", "left"),
                ("ziel", "Ziel", "left"), ("kg", "Gewicht kg", "right"), ("km", "Distanz km", "right"),
                ("quelle", "Quelle", "left"), ("pruefung", "Prüfung", "left"), ("modus", "Verkehrsträger", "left"),
                ("tour", "Tour", "right"), ("ergebnis", "Ergebnis", "left"), ("co2_ist", "CO₂e Ist kg", "right"),
                ("co2_plan", "CO₂e M3 kg", "right"), ("kosten_plan", "Kosten M3 €", "right"),
            ]  # fmt: skip
            with ui.row().classes("items-center gap-2"):
                mode_filter = (
                    ui.select(
                        ["Alle", "Bahn", "Sammeltour", "Lkw einzeln", "mit Hinweis"],
                        value="Alle",
                        label="Verkehrsträger",
                    )
                    .props("dense outlined")
                    .style("width:180px")
                )
                tour_filter = ui.number("Tour-Nr").props("dense outlined clearable").style("width:120px")
            table = ui.table(
                columns=[{"name": c, "label": lab, "field": c, "align": al, "sortable": True} for c, lab, al in cols],
                rows=rows, row_key="zeile", pagination={"rowsPerPage": 15},
            ).props("dense flat sticky-header").classes("w-full")  # fmt: skip

            def apply() -> None:
                sel = mode_filter.value
                tour = tour_filter.value
                table.rows = [
                    x for x in rows
                    if (sel == "Alle" or (sel == "mit Hinweis" and x["pruefung"] not in ("", "OK")) or x["modus"] == sel)
                    and (tour in (None, "") or x["tour"] == int(tour))
                ]  # fmt: skip
                table.update()

            mode_filter.on_value_change(lambda _: apply())
            tour_filter.on_value_change(lambda _: apply())

    def _tours_table(self, r: Result) -> None:
        self.tour_box.clear()
        with self.tour_box:
            if not r.tours:
                components.empty_state("Keine bündelbaren Sendungen.")
                return
            fig = input_figures(r, self.s.params)
            ui.label(
                f"{fmt.number(len(r.tours))} Touren (Next-Fit je Tag und Startort), davon "
                f"{fmt.number(fig['touren_gebuendelt'])} gebündelt mit {fmt.number(fig['sendungen_in_gebuendelten_touren'])} Sendungen."
            ).classes("tk-label")
            rows = [{
                "nr": t.tour_nr, "start": t.start, "datum": serial_to_date(t.gruppe // 10000).isoformat(),
                "n": t.sendungen, "stopps": t.stopps, "kg": fmt.number(t.gewicht_kg, 1),
                "pal": fmt.number(t.paletten, 0), "fzg": t.fahrzeug, "km": fmt.number(t.lkw_km, 1),
                "co2": fmt.number(t.co2, 1), "co2e": fmt.number(t.co2_einzel, 1),
                "kosten": fmt.number(t.kosten, 2), "kostene": fmt.number(t.kosten_einzel, 2),
                "umin": fmt.percent(t.min_auslastung, 0, False), "b": "gebündelt" if t.gebuendelt else "einzeln",
            } for t in r.tours]  # fmt: skip
            cols = [
                ("nr", "Tour"), ("datum", "Datum"), ("start", "Start"), ("n", "Sendungen"), ("stopps", "Stopps"),
                ("kg", "Gewicht kg"), ("pal", "Paletten"), ("fzg", "Fahrzeug"), ("km", "Tour-km"),
                ("umin", "min. Auslastung"), ("co2", "CO₂e Tour kg"), ("co2e", "Σ CO₂e einzeln kg"),
                ("kosten", "Kosten Tour €"), ("kostene", "Σ Kosten einzeln €"), ("b", "Entscheidung"),
            ]  # fmt: skip
            table = ui.table(
                columns=[{"name": c, "label": lab, "field": c, "sortable": True,
                          "align": "left" if c in ("start", "fzg", "b", "datum") else "right"} for c, lab in cols],
                rows=rows, row_key="nr", pagination={"rowsPerPage": 15},
            ).props("dense flat sticky-header").classes("w-full cursor-pointer")  # fmt: skip
            table.on("rowClick", lambda e: self._tour_row(int(e.args[1]["nr"])))

    def _tour_row(self, tour_nr: int) -> None:
        self.open_tour(tour_nr)
        ui.run_javascript("window.scrollTo({top: document.querySelector('.q-tab-panels').offsetTop - 80})")


CSS = """
/* Ergebnis im Stil der Startseite: Jost, Navy auf Weiß, Flächen nur über einen Tonschritt, eine Tab-Ebene. */
.rs { gap: 0; }
.rs-head { display: flex; flex-direction: column; align-items: flex-start; gap: 16px; padding: 72px 0 24px; width: 100%; }
.rs-h1 { font-family: var(--font-display); font-weight: 500; font-size: clamp(40px, 4.6vw, 64px); line-height: 1.05;
  letter-spacing: -0.02em; margin: 0; }
.rs-lead { font-size: 24px; line-height: 1.35; max-width: 40ch; }
.rs-sec { width: 100%; padding-top: 72px; }
.rs-h2 { font-family: var(--font-display); font-weight: 500; font-size: 32px; letter-spacing: -0.01em; line-height: 1.2;
  margin: 0 0 8px; display: block; }
.rs-note { font-size: 18px; color: var(--text-soft); margin-bottom: 32px; display: block; max-width: 60ch; }
.rs-plans { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px; }
.rs-plan { display: flex; flex-direction: column; gap: 16px; padding: 28px; text-align: left; cursor: pointer; border: 0;
  border-radius: 10px; background: var(--bg); color: var(--text); font-family: var(--font-body);
  box-shadow: inset 0 0 0 1px var(--line); transition: background-color 200ms ease-out, box-shadow 200ms ease-out; }
.rs-plan:hover { background: var(--surface); }
.rs-plan.is-on { background: var(--surface); box-shadow: inset 0 0 0 2px var(--text); }
.rs-plan:focus-visible { outline: 2px solid var(--text); outline-offset: 3px; }
.rs-plan-h { font-size: 24px; font-weight: 500; letter-spacing: -0.01em; }
.rs-plan-t { font-size: 16px; color: var(--text-soft); margin-top: -8px; min-height: 2.6em; }
.rs-row { display: grid; grid-template-columns: auto 1fr; align-items: baseline; gap: 4px 12px; }
.rs-row-l { font-size: 14px; color: var(--text-soft); }
.rs-row-v { font-size: 18px; font-weight: 500; text-align: right; font-variant-numeric: tabular-nums; }
.rs-bar-box { grid-column: 1 / -1; }
.rs-bar { display: block; height: 8px; border-radius: 4px; background: var(--line); overflow: hidden; }
.rs-bar i { display: block; height: 100%; border-radius: 4px; background: var(--text); transition: width 400ms ease-out; }
.rs-plan:not(.is-on) .rs-bar i { background: var(--line-strong); }
.rs-tabs.q-tabs { border-bottom: 1px solid var(--line); margin-top: 16px; }
.rs-tabs .q-tab { font-size: 18px; padding: 0 20px 0 0; min-height: 48px; }
.rs-tabs .q-tab__label { font-size: 18px; font-weight: 400; }
.rs-tabs .q-tab--active .q-tab__label { font-weight: 500; }
.tk-more { margin-top: 24px; background: var(--surface); border-radius: 10px; }
.tk-more .q-item__label { font-size: 18px; font-weight: 500; }
.rs-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; width: 100%;
  margin-top: 72px; padding: 24px; box-sizing: border-box; background: var(--surface); border-radius: 10px; }
@media (max-width: 899px) {
  .rs-plans { grid-template-columns: 1fr; }
  .rs-head { padding-top: 40px; }
  .rs-lead { font-size: 18px; }
}
"""

"""Seite Ergebnis: Dashboard mit Bereichen in einer Seitenleiste.

Kopfzeile mit Plan-Umschalter für alle Bereiche. Die Übersicht (``ui/dashboard.py``) zeigt Kacheln, Karte und Diagramme,
darunter den Vergleich aller Pläne mit einem eigenen Plan. Karte, Touren und Sendungen im Detail liegen je in
einem eigenen Bereich (``?tab=``, Tour per ``?tour=N``) und entstehen erst beim Öffnen. Alle Zahlen aus ``tk``.
"""

from __future__ import annotations

from nicegui import ui

from tk.analysis import input_figures
from tk.compare import shipment_mode, shipment_values
from tk.excelfn import general_text, serial_to_date
from tk.models import Result
from tk.ui import components, dashboard
from tk.ui import format as fmt
from tk.ui.components import Col
from tk.ui.dashboard import PLANS, SAME, Overview
from tk.ui.export_panel import export_menu
from tk.ui.icons import icon
from tk.ui.landing_page import scheme
from tk.ui.layout import end, main_area, nav
from tk.ui.map_area import MapArea
from tk.ui.map_view import short_name
from tk.ui.route_compare import keys_from_param
from tk.ui.state import Session
from tk.ui.theme import apply_theme

AREAS = {
    "uebersicht": ("Übersicht", "chart"),
    "karte": ("Karte", "map"),
    "touren": ("Touren", "route"),
    "sendungen": ("Sendungen", "package"),
}
"""Bereiche der Seitenleiste: Schlüssel (Wert für ``?tab=``), Name, Icon."""

INSIDE = {"vergleich": "uebersicht", "strasse": "karte"}
"""Ansichten ohne eigenen Eintrag: Der Vergleich liegt unten auf der Übersicht, die Straßenprüfung hinter der Karte."""

PANELS = (*AREAS, "strasse")

WITHOUT_PLAN = ("touren", "strasse")
"""Hier ändert der gewählte Plan nichts, deshalb fehlt der Umschalter."""

CO2E = 'CO<span class="tk-sub2">2</span>e'
"""CO₂e mit gesetzter Tiefstellung: Die Schriftdatei hat kein ₂, die Ersatzschrift fiele im Titel auf."""


def headline(scenario: str, result: Result) -> tuple[str, str]:
    """Kernaussage (HTML) und Satz darunter; Richtung und Vorzeichen folgen den Zahlen."""
    k, ist = result.kpis[scenario], result.kpis["Ist"]
    if result.n_valid == 0:
        return "Noch keine Sendungen", "Im Planer Sendungen laden, dann erscheint hier der Vergleich."
    if scenario == "Ist":
        return (
            f"{fmt.with_unit(ist.co2_fzgkm_kg, 'kg')} {CO2E}",
            "im Einzelversand, der Vergleichsbasis",
        )
    co2 = k.delta_co2_fzgkm or 0.0
    big = f"{direction(co2, 'weniger', 'mehr', 'Gleich viel')} {CO2E}"
    return big, f"mit {dict(PLANS)[scenario]} statt Einzelversand"


def direction(delta: float, less: str, more: str, same: str) -> str:
    """``-0.533`` wird ``53,3 % weniger``."""
    if abs(delta) < SAME:
        return same
    return f"{fmt.percent(abs(delta), 1, False)} {less if delta < 0 else more}"


class ResultsPage:
    """Eine Sitzung der Seite Ergebnis."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self._routes = ""
        self._area = "uebersicht"
        self._stale: set[str] = set(PANELS)
        """Bereiche, deren Inhalt nicht zum aktuellen Ergebnis und Plan passt; sie entstehen beim Öffnen."""
        self.tour_table: ui.table | None = None

    def build(self, tab: str | None, tour: int | None, routen: str | None = None) -> None:
        apply_theme()
        ui.add_head_html(KEYS)
        nav("/rechnen")
        r = self.s.result
        assert r is not None
        ui.add_css(CSS + dashboard.CSS)
        with ui.column().classes("tk-page w-full rs"):
            with main_area():
                if r.n_valid == 0:
                    self._head(r)
                    components.empty_state(
                        "Ohne gültige Sendungen gibt es nichts zu vergleichen.",
                        "Sendungen laden",
                        lambda: ui.navigate.to("/rechnen"),
                    )
                else:
                    with ui.element("div").classes("rs-frame"):
                        self._side()
                        with ui.element("div").classes("rs-body"):
                            self._head(r)
                            self._panels(r)
            end(self.s)
        if r.n_valid == 0:
            return
        self.map.routes.keys = keys_from_param(routen, r)
        if self.map.routes.keys:
            self.map.more.open()
        self._status(r)
        if tour is not None and any(t.tour_nr == tour for t in r.tours):
            self.open_tour(tour)
        else:
            self.show_tab(
                tab if tab in AREAS or tab in INSIDE else "karte" if self.map.routes.keys else "uebersicht"
            )
        ui.timer(0, self.overview.model.refresh, once=True)

    # ---------- Rahmen ----------
    def _side(self) -> None:
        """Seitenleiste mit den Bereichen; auf schmalen Bildschirmen eine Zeile über dem Inhalt."""
        self.links: dict[str, ui.element] = {}
        with ui.element("nav").classes("rs-side").props('aria-label="Bereiche im Ergebnis"'):
            for key, (name, symbol) in AREAS.items():
                link = ui.element("button").props(f'type="button" data-area="{key}"')
                with link:
                    ui.html(icon(symbol, "sm"), sanitize=False)
                    ui.label(name)
                link.on("click", lambda _e, key=key: self.show_tab(key))
                self.links[key] = link

    def _head(self, r: Result) -> None:
        """Kopfzeile: Titel mit Stand, die drei Pläne, zwei Aktionen."""
        self.cards: dict[str, ui.element] = {}
        with ui.element("header").classes("rs-head"):
            with ui.element("div").classes("rs-head-text"):
                ui.html("Ergebnis", tag="h1").classes("rs-h1")
                self.status = ui.label("").classes("rs-status").props('role="status"')
                self.spoken = ui.html("", tag="p").classes("tk-sr").props('aria-live="polite"')
            if r.n_valid:
                self.plan_box = ui.element("div").classes("rs-plans")
                with self.plan_box.props('role="group" aria-label="Plan wählen"'):
                    for key, name in PLANS:
                        button = ui.element("button").classes("rs-plan").props('type="button"')
                        button.on("click", lambda _e, key=key: self.set_scenario(key), js_handler=PICK)
                        with button:
                            ui.html(scheme(key.lower()), sanitize=False).classes("rs-plan-s")
                            ui.label(name)
                        self.cards[key] = button
            with ui.element("div").classes("rs-actions"):
                ui.button("Regeln ändern", on_click=lambda: ui.navigate.to("/rechnen?schritt=2")).props(
                    "outline no-caps color=dark"
                )
                export_menu(self)

    def _panels(self, r: Result) -> None:
        self.panels = (
            ui.tab_panels(value="uebersicht")
            .classes("w-full bg-transparent rs-panels")
            .props("animated=false keep-alive")
        )
        with self.panels:
            with ui.tab_panel("uebersicht"), ui.element("div").classes("db-view"):
                self.overview = Overview(self.s)
            with ui.tab_panel("karte"):
                map_box = ui.column().classes("w-full gap-4")
            with ui.tab_panel("touren"):
                tour_map_box = ui.column().classes("w-full gap-4")
                self.tour_box = ui.column().classes("w-full gap-2")
            with ui.tab_panel("strasse"):
                road_box = ui.column().classes("w-full gap-4")
            with ui.tab_panel("sendungen"):
                self.ship_box = ui.column().classes("w-full gap-3")
        self.map = MapArea(self, r, map_box, road_box, tour_map_box)

    def _status(self, r: Result) -> None:
        """Stand der Rechnung, gewählter Plan und die Kernaussage für Screenreader."""
        bad = sum(1 for row in r.rows if not row.ok and not row.shipment.is_empty())
        n = len(self.s.changes)
        basis = [r.status, fmt.count(r.n_valid, "Sendung", "Sendungen")]
        if bad:
            basis.append(f"{fmt.number(bad)} mit Fehler, nicht gerechnet")
        if n:
            basis.append("1 Regel geändert" if n == 1 else f"{n} Regeln geändert")
        if self.s.road_km:
            basis.append("mit Straßen-km")
        self.status.set_text(", ".join(basis))
        self.spoken.set_content(" ".join(headline(self.s.scenario, r)))
        for key, button in self.cards.items():
            on = key == self.s.scenario
            button.classes(add="is-on" if on else "", remove="" if on else "is-on")
            button.props(f'aria-pressed="{str(on).lower()}"')

    # ---------- Bereiche ----------
    def _key(self) -> str:
        return "uebersicht" if self._area == "vergleich" else self._area

    def _replace_url(self) -> None:
        """Bereich, Tour und Routenauswahl in der Adresse halten (teilen, neu laden), ohne die Seite neu zu laden."""
        query = [] if self._area == "uebersicht" else [f"tab={self._area}"]
        if self._area == "touren" and self.map.tours.shown is not None:
            query.append(f"tour={self.map.tours.shown}")
        if self._routes:
            query.append(f"routen={self._routes}")
        ui.navigate.history.replace("/ergebnis" + ("?" + "&".join(query) if query else ""))

    def show_tab(self, key: str) -> None:
        self._area = key
        for area, link in self.links.items():
            link.props(f'aria-current="{str(area == INSIDE.get(key, key)).lower()}"')
        self.plan_box.set_visibility(key not in WITHOUT_PLAN)
        self.panels.set_value(self._key())
        self._fill(self._key())
        if key == "karte" and self.overview.picked and self.map.selected is None:
            self.map.select_relation(self.overview.picked)
        self._replace_url()
        # Wait for the panel: the comparison sits below the overview, every other area starts at the top.
        target = (
            "document.getElementById('vergleich')?.scrollIntoView()"
            if key == "vergleich"
            else "scrollTo(0, 0)"
        )
        ui.run_javascript(f"setTimeout(() => {{ {target}; }}, 60)")

    def open_tour(self, tour_nr: int) -> None:
        """Tour im Bereich Touren zeigen."""
        if self._area != "touren":
            self.show_tab("touren")
        self.map.tours.select.set_value(tour_nr)

    def tour_shown(self, tour_nr: int) -> None:
        """Die Karte zeigt eine andere Tour: Adresse und markierte Zeile der Tabelle folgen."""
        self.map.tours.shown = tour_nr
        self._mark_tour()
        if self._area == "touren":
            self._replace_url()

    def _mark_tour(self) -> None:
        nr = self.map.tours.shown
        if self.tour_table is not None and nr is not None:
            self.tour_table.props[":table-row-class-fn"] = f"r => r.nr === {nr} ? 'is-on' : ''"
            self.tour_table.update()

    def set_route_param(self, value: str) -> None:
        if value != self._routes:
            self._routes = value
            self._replace_url()

    async def refresh_routes(self) -> None:
        """Nach dem Abruf neuer Straßenrouten: alle Karten neu, bei Straßen-km auch die Rechnung."""
        if self.s.road_km:
            await self.s.refresh()
        self.refresh_all()
        await self.overview.model.refresh()

    def set_scenario(self, key: str) -> None:
        r = self.s.result
        if key == self.s.scenario or r is None:
            return
        self.s.scenario = key
        self._status(r)
        self._stale |= {"uebersicht", "karte", "sendungen"}
        self._fill(self._key())

    def refresh_all(self) -> None:
        r = self.s.result
        if r is None:
            return
        self._status(r)
        self._stale = set(PANELS)
        self.map.result = r
        self._fill(self._key())

    def _fill(self, key: str) -> None:
        """Inhalt eines Bereichs erzeugen, wenn er fehlt oder veraltet ist."""
        r = self.s.result
        if r is None or key not in self._stale:
            return
        self._stale.discard(key)
        if key == "uebersicht":
            self.overview.update(r, self.s.scenario)
        elif key == "karte":
            self.map.update(r, self.s.scenario)
        elif key == "strasse":
            self.map.road.update(r)
        elif key == "touren":
            self.map.tours.update(r)
            self._tours_table(r)
        else:
            self._shipments_table(r)

    def _shipments_table(self, r: Result) -> None:
        scenario = self.s.scenario
        self.ship_box.clear()
        rows = []
        for row in r.rows:
            s = row.shipment
            if s.is_empty():
                continue
            co2, kosten = shipment_values(row, scenario)
            rows.append({
                "zeile": row.excel_row,
                "datum": serial_to_date(row.datum_serial).isoformat() if row.datum_serial else general_text(s.datum),
                "start": row.start_label or general_text(s.start),
                "ziel": row.ziel_label or general_text(s.ziel),
                "kg": s.gewicht_kg if isinstance(s.gewicht_kg, int | float) else None,
                "km": row.distanz_km,
                "quelle": row.distanz_quelle or "",
                "pruefung": row.pruefung or "",
                "modus": shipment_mode(row, scenario) if row.ok else "",
                "tour": row.tour_nr or None,
                "co2_ist": row.co2_ist_fzgkm if row.ok else None,
                "co2": co2 if row.ok else None,
                "kosten": kosten if row.ok else None,
            })  # fmt: skip
        plan = "" if scenario == "Ist" else " Plan"
        cols = [
            Col("zeile", "Zeile", 0), Col("datum", "Datum", date=True), Col("start", "Start"), Col("ziel", "Ziel"),
            Col("kg", "kg", 1), Col("km", "km", 1),
            Col("modus", "Transport"), Col("tour", "Tour", 0), Col("co2_ist", "CO₂e einzeln kg", 1),
        ]  # fmt: skip
        if scenario == "Ist":
            cols = [c for c in cols if c.name != "tour"]
        else:
            cols.append(Col("co2", f"CO₂e{plan} kg", 1))
        cols.append(Col("kosten", f"Kosten{plan} €", 2))
        # Source and check only earn a column when they tell rows apart; the export always holds both.
        if len({x["quelle"] for x in rows if x["quelle"]}) > 1:
            cols.append(Col("quelle", "Quelle"))
        if any(x["pruefung"] not in ("", "OK") for x in rows):
            cols.append(Col("pruefung", "Prüfung"))
        modes = ["Alle", *dict.fromkeys(x["modus"] for x in rows if x["modus"])]
        if any(x["pruefung"] not in ("", "OK") for x in rows):
            modes.append("Mit Fehler")
        with self.ship_box:
            with ui.element("div").classes("tk-map-bar"):
                search = (
                    ui.input(placeholder="Ort, PLZ, Zeile")
                    .props('dense outlined clearable debounce=250 aria-label="Sendungen suchen"')
                    .style("width:min(330px, 100%)")
                )
                mode_filter = (
                    ui.select(modes, value="Alle", label="Transport")
                    .props("dense outlined")
                    .style("width:180px")
                )
                tour_filter = (
                    ui.number("Tour-Nr", format="%d").props("dense outlined clearable").style("width:120px")
                )
                tour_filter.set_visibility(scenario != "Ist")
                count = ui.label("").classes("tk-help whitespace-nowrap")
            table = components.data_table(cols, rows, "zeile", 50, "Sendungen").classes("is-tall")
            haystack = {x["zeile"]: f"{x['zeile']} {x['start']} {x['ziel']}".casefold() for x in rows}

            def apply() -> None:
                sel, tour, text = (
                    mode_filter.value,
                    tour_filter.value,
                    (search.value or "").strip().casefold(),
                )
                found = [
                    x for x in rows
                    if (sel == "Alle" or (sel == "Mit Fehler" and x["pruefung"] not in ("", "OK")) or x["modus"] == sel)
                    and (tour in (None, "") or x["tour"] == int(tour))
                    and text in haystack[x["zeile"]]
                ]  # fmt: skip
                table.rows = found
                count.set_text(f"{fmt.number(len(found))} von {fmt.number(len(rows))} Sendungen")

            for control in (search, mode_filter, tour_filter):
                control.on_value_change(lambda _: apply())
            count.set_text(fmt.count(len(rows), "Sendung", "Sendungen"))

    def _tours_table(self, r: Result) -> None:
        self.tour_box.clear()
        self.tour_table = None
        with self.tour_box:
            if not r.tours:
                components.empty_state("Keine Touren: Es gibt keine Sendungen, die sich bündeln lassen.")
                return
            fig = input_figures(r, self.s.params)
            ui.label("Alle Touren").classes("tk-side-title")
            ui.label(
                f"{fmt.number(len(r.tours))} Touren je Tag und Startort, davon {fmt.number(fig['touren_gebuendelt'])} "
                f"gebündelt mit {fmt.number(fig['sendungen_in_gebuendelten_touren'])} Sendungen. Eine Zeile anklicken, um die "
                "Tour auf der Karte zu sehen."
            ).classes("tk-help")
            rows = [{
                "nr": t.tour_nr, "start": short_name(t.start), "datum": serial_to_date(t.gruppe // 10000).isoformat(),
                "n": t.sendungen, "kg": t.gewicht_kg, "fzg": t.fahrzeug,
                "km": t.lkw_km, "co2e": t.co2_einzel, "co2": t.co2,
                "kostene": t.kosten_einzel, "kosten": t.kosten, "b": "gebündelt" if t.gebuendelt else "einzeln",
            } for t in r.tours]  # fmt: skip
            table = components.data_table(
                [
                    Col("nr", "Tour", 0), Col("datum", "Datum", date=True), Col("start", "Start"), Col("b", "Entscheidung"),
                    Col("n", "Sendungen", 0), Col("kg", "Gewicht kg", 0), Col("fzg", "Fahrzeug"), Col("km", "Tour-km", 1), Col("co2e", "CO₂e einzeln, kg", 1),
                    Col("co2", "CO₂e Tour kg", 1), Col("kostene", "Kosten einzeln €", 2), Col("kosten", "Kosten Tour €", 2),
                ],
                rows, "nr", 15, "Touren",
            ).classes("cursor-pointer tk-row-open")  # fmt: skip
            table.on("rowClick", lambda e: self._tour_row(int(e.args[1]["nr"])))
            self.tour_table = table
            self._mark_tour()

    def _tour_row(self, tour_nr: int) -> None:
        self.open_tour(tour_nr)
        ui.run_javascript("window.scrollTo({top: 0})")


PICK = (
    "(e) => { for (const b of e.currentTarget.parentElement.children) "
    "{ b.classList.toggle('is-on', b === e.currentTarget); b.setAttribute('aria-pressed', String(b === e.currentTarget)); } emit(); }"
)
"""Plan sofort markieren; Zahlen, Diagramme und Karte folgen aus Python."""

KEYS = """<script>
(() => {
  const shown = (el) => el && el.offsetParent !== null;
  const rows = () => [...document.querySelectorAll('.tk-list .tk-rel')].filter(shown);
  // Bring the chosen relation into view inside the list, without scrolling the page.
  window.tkReveal = () => {
    const el = document.querySelector('.tk-list .tk-rel.is-on'), box = el?.closest('.tk-side-body');
    if (!shown(el) || !box) return;
    const a = el.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (a.top < b.top) box.scrollTop -= b.top - a.top + 8;
    else if (a.bottom > b.bottom) box.scrollTop += a.bottom - b.bottom + 8;
  };
  document.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const search = document.querySelector('.tk-list-search input');
    const typing = e.target.closest?.('input, textarea, select, [contenteditable]');
    if (e.key === '/' && !typing && shown(search)) { e.preventDefault(); search.focus(); search.select(); return; }
    if (e.key === 'Escape' && !document.fullscreenElement && !document.querySelector('.q-menu')) {
      const close = document.querySelector('.tk-detail-close');
      if (shown(close)) close.click();
      return;
    }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const row = e.target.closest?.('.tk-list .tk-rel');
    if (!row && e.target !== search) return;
    const list = rows(), at = row ? list.indexOf(row) : -1, next = at + (e.key === 'ArrowDown' ? 1 : -1);
    e.preventDefault();
    if (next < 0) search?.focus(); else list[next]?.focus();
  });
})();
</script>"""
"""Tastatur der Karte: / sucht, Pfeile gehen durch die Liste, Enter öffnet, Esc schließt das Detail."""


CSS = """
/* Results as a dashboard, one step smaller than the other pages and without orange (deviation 9). */
.rs { --brand: var(--text); --note-text: var(--text-soft); --note-tint: var(--canvas); --gap: clamp(16px, 2.2vw, 36px); --pad: clamp(16px, 1.67vw, 28px);
  --text-sm: clamp(13px, 10px + 0.2084vw, 14px); --text-md: clamp(14px, 11px + 0.2084vw, 15px); --text-base: clamp(14px, 8px + 0.4167vw, 16px);
  --text-lg: clamp(15px, 9px + 0.4167vw, 17px); --text-xl: clamp(20px, 11px + 0.625vw, 23px);
  --detail-w: clamp(304px, 21vw, 420px); --pane-h: clamp(340px, calc(100dvh - var(--nav-h) - 264px), 940px); font-size: var(--text-base); }
.rs-frame { display: grid; grid-template-columns: clamp(176px, 13vw, 232px) minmax(0, 1fr); gap: clamp(24px, 2.8vw, 60px); width: 100%; }
.rs-side { position: sticky; top: var(--nav-h); align-self: start; height: calc(100dvh - var(--nav-h) - 20px); box-sizing: border-box; padding: 16px 0;
  display: flex; flex-direction: column; gap: 4px; border-radius: var(--radius-md); background: var(--bg); }
.rs-side button { position: relative; flex: none; display: flex; align-items: center; gap: 14px; height: 44px; padding: 0 20px; border: 0; background: none;
  color: var(--text-soft); font: 500 var(--text-sm)/1 var(--font-body); text-align: left; white-space: nowrap; cursor: pointer; transition: color var(--motion-fast); }
.rs-side button:hover { color: var(--text); background: var(--surface); }
.rs-side button[aria-current="true"] { color: var(--text); font-weight: 600; }
.rs-side button[aria-current="true"]::after { content: ""; position: absolute; right: 0; top: 8px; bottom: 8px; width: 3px; background: var(--text); }
.rs-side button:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.rs-side .tk-icon { display: block; } .rs .tk-rel .is-good { color: var(--good); } .rs .tk-rel .is-bad { color: var(--bad); }
.rs-body { display: flex; flex-direction: column; gap: var(--gap); min-width: 0; }
.rs-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 20px; width: 100%; }
.rs-head-text { flex: 1 1 150px; min-width: 0; }
.rs-h1 { margin: 0; font-family: var(--font-display); font-size: var(--text-xl); font-weight: 500; line-height: 1.2; letter-spacing: -0.02em; }
.rs-status { font-size: var(--text-sm); line-height: 1.4; color: var(--muted); }
.rs-actions { display: flex; gap: 8px; }
.rs-actions .q-btn { padding-inline: 14px; font-size: var(--text-sm); }
.rs-plans { display: flex; gap: 4px; padding: 4px; border-radius: var(--radius-md); background: var(--bg); }
.rs-plan { display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 12px 0 8px; border: 0; border-radius: var(--radius-sm); background: none;
  color: var(--text-soft); font: 600 var(--text-sm)/1 var(--font-body); white-space: nowrap; cursor: pointer; transition: color var(--motion-fast); }
.rs-plan:hover { background: var(--surface); }
.rs-plan.is-on { color: var(--text); box-shadow: inset 0 0 0 1.5px var(--text); }
.rs-plan:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
.rs-plan-s { flex: none; line-height: 0; opacity: 0.6; }
.rs-plan.is-on .rs-plan-s { opacity: 1; }
.rs-plan-s .lp-scheme { width: clamp(30px, 2.1vw, 38px); height: 24px; margin: 0; }
.rs-plan-s .lp-scheme * { vector-effect: non-scaling-stroke; stroke-width: 2; }
.rs-plan-s .lp-scheme .is-rail { stroke-dasharray: 4 4; }
.rs-plan-s .lp-scheme circle { r: 10px; }
.rs-panels.q-tab-panels, .rs-panels .q-panel { overflow: visible; }
.rs-panels .q-tab-panel { padding: 0; } .rs-panels .q-tab-panel > .gap-4 { gap: clamp(16px, 1.67vw, 28px); }
.rs .tk-mapgrid { gap: clamp(16px, 1.67vw, 28px); }
.tk-more { margin-top: 8px; background: var(--bg); border-radius: var(--radius-md); }
.tk-more > .q-expansion-item__container > .q-item { min-height: 56px; padding: 0 20px; border-radius: var(--radius-md); }
.tk-more .q-expansion-item__content { padding: 4px 20px 20px; }
.tk-more .q-item__label { font-size: var(--text-base); font-weight: 600; }
.tk-below { padding-top: 16px; scroll-margin-top: calc(var(--nav-h) + 8px); }
/* The side bar takes width: the list beside the map gives some back. */
.rs .tk-mapgrid { grid-template-columns: minmax(0, 1fr) clamp(430px, 33vw, 600px); }
.rs .tk-mapgrid.is-road { grid-template-columns: minmax(0, 1fr) clamp(460px, 38vw, 680px); }
@media (max-width: 1279px) { .rs-plans { order: 3; width: 100%; box-sizing: border-box; } .rs-plan { flex: 1; justify-content: center; } }
@media (max-width: 1199px) { .rs .tk-mapgrid, .rs .tk-mapgrid.is-road { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 899px) {
  .rs-frame { grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .rs-side { position: static; height: auto; flex-direction: row; gap: 0; padding: 4px; overflow-x: auto; }
  .rs-side button { padding: 0 14px; } .rs-side .tk-icon { display: none; }
  .rs-side button[aria-current="true"]::after { left: 14px; right: 14px; top: auto; bottom: 4px; width: auto; height: 2px; }
}
@media (max-width: 599px) {
  .rs-plans { flex-direction: column; } .rs-plan { flex: none; height: 44px; justify-content: flex-start; }
  .rs-actions { width: 100%; } .rs-actions .q-btn { flex: 1; padding-inline: 6px; }
}
"""

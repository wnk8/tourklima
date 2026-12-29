"""Seite Planer (/rechnen): Sendungen (mit Prüfung) und Regeln nebeneinander, darunter der Weg zum Ergebnis.

Die Startseite steht auf ``/``, Ergebnisse und Karte auf ``/ergebnis``, Erklärungen und Prüfungen auf
``/info``. Alle Zahlen kommen aus ``tk`` (Rechenkern). Beim Start sind die Beispieldaten der Excel-Mappe
geladen. Start: ``make run`` (http://127.0.0.1:8080).
"""

from __future__ import annotations

import datetime as dt
import html
import logging
import os
import secrets
from collections import Counter
from collections.abc import Sequence
from typing import Any

from nicegui import app, events, run, ui

from tk.analysis import MONTHS
from tk.excelfn import serial_to_date, to_number
from tk.geo import resolve_place
from tk.inputs import MAX_BYTES, ImportProblem, parse_csv_bytes, parse_text, parse_xlsx
from tk.models import Assumptions, Result, Shipment
from tk.routing import relation_table_csv, shared_cache
from tk.scenarios import calculate
from tk.ui import components, dashboard, results_page
from tk.ui import format as fmt
from tk.ui.brand import BRAND, FAVICON
from tk.ui.icons import icon
from tk.ui.info_page import InfoPage
from tk.ui.landing_page import LandingPage
from tk.ui.layout import end, main_area, missing_workbook, nav
from tk.ui.map_view import short_name
from tk.ui.preview import preview_page
from tk.ui.results_page import ResultsPage
from tk.ui.state import BaseData, Session, base_data, session_for
from tk.ui.theme import TOKENS, apply_theme

log = logging.getLogger(__name__)

PARAM_GROUPS: list[tuple[str, list[tuple[str, float]]]] = [
    (
        "Bahnverlagerung (M3)",
        [("a01_bahn_grenze_km", 1.0), ("a06_max_tage", 1.0), ("a05_zusatz_tage", 1.0), ("a02_vnl_km", 1.0)],
    ),
    ("Bündelung (M2)", [("a09_schwelle", 1.0)]),
    ("Kosten", [("a08_kosten_tol", 1.0), ("a07_bahn_aufschlag", 1.0)]),
    ("Distanz", [("i01_strassenfaktor", 0.01)]),
]
"""Parameter des Planers: Gruppe, dann Feld und Schrittweite (in Anzeigeeinheit).
Name, Einheit und Standardwert kommen aus Assumptions; Erklärungen stehen auf /info?tab=annahmen."""

MAIN_RULES: list[tuple[str, float, float]] = [
    ("a01_bahn_grenze_km", 10.0, 1000.0),
    ("a08_kosten_tol", 1.0, 50.0),
    ("a06_max_tage", 1.0, 7.0),
]
"""Die drei Regeln, die der Planer offen zeigt: Feld, Schrittweite und Ende des Reglers (in Anzeigeeinheit).
Das Zahlenfeld nimmt auch Werte jenseits des Reglers; der Rest liegt unter "Weitere Regeln"."""

RULE_LABELS = {
    "a01_bahn_grenze_km": "Bahn ab",
    "a08_kosten_tol": "Mehrkosten höchstens",
    "a06_max_tage": "Bahn darf länger brauchen",
    "a05_zusatz_tage": "Bahn braucht länger",
    "a07_bahn_aufschlag": "Kostenaufschlag der Bahn",
    "a02_vnl_km": "Vor- und Nachlauf per Lkw",
    "a09_schwelle": "Bündeln bei Auslastung unter",
    "i01_strassenfaktor": "Straßenfaktor",
}
"""Kurze Beschriftungen der Regeln; die vollen Namen aus Assumptions stehen auf /info?tab=annahmen."""

AREAS = {1: ("Sendungen", "package"), 2: ("Regeln", "sliders")}
"""Die beiden Schritte in der Seitenleiste; ``?schritt=`` öffnet sie. Erst nach den Regeln geht es zum Ergebnis."""

SOURCES = (
    ("beispiel", "Beispieldaten", "database"),
    ("datei", "Datei oder Excel", "table"),
    ("formular", "Einzeln eingeben", "pencil"),
)

MIN_VALUE = {"i01_strassenfaktor": 1.0}
"""Untergrenzen der Eingabe außer 0: Straßenentfernung ist nie kürzer als die Luftlinie."""

SCHEMA = [("A", "Datum"), ("B", "Start"), ("C", "Ziel"), ("D", "Gewicht kg"), ("E", "Sendungs-ID"),
          ("F", "Entfernung km"), ("G", "Paletten"), ("H", "Fracht €")]  # fmt: skip
"""Spalten des Blatts Input."""


def _cell_number(value: object) -> str:
    """Zahl aus einer Eingabezelle im deutschen Format; Text bleibt, wie er eingegeben wurde."""
    return _num(value) if isinstance(value, int | float) else str(value or "")


def _num(value: float) -> str:
    return fmt.number(value, 0 if float(value).is_integer() else 2)


def peek(ships: Sequence[Shipment], rows: int = 11) -> str:
    """Die ersten Zeilen der Liste als HTML, damit klar ist, womit gerechnet wird."""

    def day(value: object) -> str:
        try:
            return dt.date.fromisoformat(str(value)[:10]).strftime("%d.%m.%Y")
        except ValueError:
            return str(value or "")

    lines = "".join(
        "<tr>" + "".join(f"<td>{html.escape(v)}</td>" for v in (day(s.datum), str(s.start or ""), str(s.ziel or "")))
        + f"<td>{html.escape(_cell_number(s.gewicht_kg))}</td></tr>"
        for s in ships[:rows]
    )  # fmt: skip
    return (
        '<table class="tk-peek"><thead><tr><th>Datum</th><th>Von</th><th>Nach</th><th>Gewicht kg</th></tr></thead>'
        f"<tbody>{lines}</tbody></table>"
    )


def period(serials: Sequence[int]) -> tuple[str, str]:
    """Zeitraum in Monaten und das Jahr: ``Jan bis Dez``, ``2025``."""
    if not serials:
        return "offen", ""
    a, b = serial_to_date(min(serials)), serial_to_date(max(serials))
    first, last = MONTHS[a.month - 1][:3], MONTHS[b.month - 1][:3]
    if (a.year, a.month) == (b.year, b.month):
        return last, str(b.year)
    return (f"{first} bis {last}", str(b.year)) if a.year == b.year else (f"{a:%m.%y} bis {b:%m.%y}", "")


def months_chart(counts: list[int]) -> dict[str, Any]:
    """Sendungen je Kalendermonat."""
    base = dashboard._base()
    base["tooltip"] |= {
        ":formatter": "p => p.name + ': <b>' + p.value.toLocaleString('de-DE') + '</b> Sendungen'"
    }
    return {
        **base, "legend": {"show": False},
        **dashboard._axes([m[:3] for m in MONTHS], dashboard.nice_top(max(counts)), "", hideOverlap=True),
        "grid": {"left": 44, "right": 4, "top": 14, "bottom": 24},
        "series": [{"type": "bar", "data": counts, "barMaxWidth": 18, "itemStyle": {"color": TOKENS["act"], "borderRadius": [3, 3, 0, 0]}}],
    }  # fmt: skip


BIN_KM = 50


def rail_block(params: Assumptions) -> str:
    """Grund, aus dem die Regeln die Bahn für jede Sendung ausschließen, sonst leer."""
    if params.c03_laufzeit_ok != 1:
        late, limit = (fmt.count(v, "Tag", "Tage") for v in (params.a05_zusatz_tage, params.a06_max_tage))
        return f", keine per Bahn: {late} länger, erlaubt {limit}"
    if params.a07_bahn_aufschlag > params.a08_kosten_tol:
        return ", keine per Bahn: Aufschlag über der Kostengrenze"
    return ""


def distance_chart(distances: list[float], limit: float) -> dict[str, Any]:
    """Sendungen je 50 km Distanz; hellblau sind die Distanzen, ab denen die Regel die Bahn zulässt."""
    n = max((int(d // BIN_KM) for d in distances), default=0) + 1
    near, far = [0] * n, [0] * n
    for d in distances:
        (far if d > limit else near)[int(d // BIN_KM)] += 1
    top = dashboard.nice_top(max(a + b for a, b in zip(near, far, strict=True)))
    base = dashboard._base()
    base["tooltip"] |= {
        ":formatter": f"p => p.name + ' bis ' + (Number(p.name) + {BIN_KM}) + ' km: <b>' + p.value.toLocaleString('de-DE') + '</b> Sendungen'"
    }
    return {
        **base,
        **dashboard._axes([str(i * BIN_KM) for i in range(n)], top, "", hideOverlap=True),
        "grid": {"left": 44, "right": 4, "top": 40, "bottom": 24},
        "series": [
            {"name": f"bis {fmt.number(limit)} km", "type": "bar", "stack": "a", "data": near, "barWidth": "78%", "itemStyle": {"color": TOKENS["line-strong"]}},
            {"name": f"über {fmt.number(limit)} km", "type": "bar", "stack": "a", "data": far, "barWidth": "78%", "itemStyle": {"color": TOKENS["info"]}},
        ],
    }  # fmt: skip


class Page:
    """Eine Sitzung des Planers: Sendungen und Regeln auf einem Bildschirm, die Aktionszeile unten führt weiter."""

    def __init__(self, session: Session, step: int = 1, source: str | None = None) -> None:
        self.s = session
        self.busy = False
        self.running = 0
        self.step = step if step in AREAS else 1
        self.choice = (
            source
            if source in dict((k, n) for k, n, _ in SOURCES)
            else "beispiel"
            if session.is_sample
            else "datei"
        )
        self.param_fields: dict[str, tuple[ui.element, ui.number, ui.label]] = {}
        self.sliders: dict[str, ui.slider] = {}

    # ---------- Aufbau ----------
    def build(self) -> None:
        apply_theme()
        ui.add_css(results_page.CSS + dashboard.CSS + CSS)
        nav("/rechnen")
        with ui.column().classes("tk-page w-full rs pl"):
            with main_area():
                self.progress = ui.element("div").classes("tk-progress")
                with self.progress:
                    ui.element("div")
                self.progress.set_visibility(False)
                with ui.element("div").classes("rs-frame"):
                    self._side()
                    with ui.element("div").classes("rs-body"):
                        self._head()
                        self.input_msg = ui.column().classes("w-full")
                        self.areas = {
                            1: ui.element("div").classes("db-view"),
                            2: ui.element("div").classes("db-view"),
                        }
                        with self.areas[1]:
                            self._input()
                        with self.areas[2]:
                            self._rules()
            end(self.s)
        self.go(self.step)
        self.refresh_all()

    def _side(self) -> None:
        self.links: dict[int, ui.element] = {}
        with ui.element("nav").classes("rs-side").props('aria-label="Schritte im Planer"'):
            for n, (name, symbol) in AREAS.items():
                link = ui.element("button").props('type="button"')
                with link:
                    ui.html(icon(symbol, "sm"), sanitize=False)
                    ui.label(name)
                link.on("click", lambda _e, n=n: self.go(n))
                self.links[n] = link

    def _head(self) -> None:
        with ui.element("header").classes("rs-head"):
            with ui.element("div").classes("rs-head-text"):
                ui.html("Planer", tag="h1").classes("rs-h1")
                self.status = ui.label("").classes("rs-status").props('role="status"')
            self.choice_box = (
                ui.element("div").classes("rs-plans").props('role="group" aria-label="Sendungen laden"')
            )
            with ui.element("div").classes("rs-actions"):
                self.next_btn = (
                    ui.button("Weiter zu den Regeln", on_click=lambda: self.go(2))
                    .props("unelevated no-caps color=act text-color=ink")
                    .classes("tk-cta")
                )
                self.result_btn = (
                    ui.button("Ergebnis zeigen", on_click=self.go_results)
                    .props("unelevated no-caps color=act text-color=ink")
                    .classes("tk-cta")
                )

    def go(self, n: int) -> None:
        """Schritt öffnen; der andere bleibt mit allen Eingaben erhalten."""
        self.step = n
        for k, area in self.areas.items():
            area.set_visibility(k == n)
            self.links[k].props(f'aria-current="{str(k == n).lower()}"')
        self.choice_box.set_visibility(n == 1)
        self.next_btn.set_visibility(n == 1)
        self.result_btn.set_visibility(n == 2)
        ui.navigate.history.replace("/rechnen" + ("?schritt=2" if n == 2 else ""))
        ui.run_javascript("scrollTo({top: 0, behavior: 'instant'}); dispatchEvent(new Event('resize'))")

    # ---------- Sendungen ----------
    def _input(self) -> None:
        self.tiles: dict[str, tuple[ui.label, ui.label]] = {}
        with ui.element("div").classes("db-tiles"):
            for name in ("Sendungen", "Zeitraum", "Relationen", "Gewicht"):
                with ui.element("div").classes("db-card db-tile"):
                    ui.label(name).classes("db-tile-l")
                    value = ui.label("").classes("db-tile-v")
                    extra = ui.label("").classes("db-tile-d is-quiet")
                self.tiles[name] = (value, extra)
        self.check_box = ui.element("div").classes("w-full")
        self.panels: dict[str, ui.element] = {}
        with ui.element("div").classes("db-row pl-main"):
            with ui.element("section").classes("db-card pl-source"):
                self.source_title = ui.html("", tag="h2").classes("db-title")
                with ui.element("div").classes("pl-panel") as box:
                    self.panels["beispiel"] = box
                    ui.html(peek(self.s.base.shipments), sanitize=False).classes("w-full pl-peek")
                    with ui.row().classes("gap-3 items-center flex-wrap pl-foot"):
                        self.sample_btn = ui.button("Beispieldaten laden", on_click=self.load_sample).props(
                            "outline no-caps color=dark"
                        )
                        self.sample_note = ui.label("Bereits geladen").classes("tk-help")
                        ui.button("Alle Sendungen entfernen", on_click=self.clear_all).props(
                            "flat no-caps color=dark"
                        )
                with ui.element("div").classes("pl-panel") as box:
                    self.panels["datei"] = box
                    self._paste()
                with ui.element("div").classes("pl-panel") as box:
                    self.panels["formular"] = box
                    self._form()
            with ui.element("div").classes("pl-right"):
                with dashboard.card("Sendungen je Monat"):
                    self.months = (
                        ui.echart({}).classes("db-chart").props('role="img" aria-label="Sendungen je Monat"')
                    )
                with dashboard.card("Startorte"):
                    self.starts = ui.element("div").classes("db-top")
        self._choices()

    def _choices(self) -> None:
        self.choice_box.clear()
        with self.choice_box:
            for key, title, symbol in SOURCES:
                on = key == self.choice
                button = (
                    ui.element("button")
                    .classes("rs-plan" + (" is-on" if on else ""))
                    .props(f'type="button" aria-pressed="{str(on).lower()}"')
                )
                with button:
                    ui.html(icon(symbol, "sm"), sanitize=False).classes("pl-src")
                    ui.label(title)
                button.on("click", lambda _e, key=key: self.pick(key))
        self.source_title.set_content(dict((k, n) for k, n, _ in SOURCES)[self.choice])
        for key, panel in self.panels.items():
            panel.set_visibility(key == self.choice)

    def pick(self, key: str) -> None:
        self.choice = key
        self.input_msg.clear()
        self._choices()

    def _form(self) -> None:
        p = self.s.params
        with ui.element("div").classes("tk-form-row"):
            with ui.element("div").classes("tk-field"):
                ui.label("Datum").classes("tk-field-label")
                self.f_datum = (
                    ui.input(value=dt.date.today().isoformat())
                    .props('outlined dense type=date aria-label="Datum"')
                    .classes("w-full")
                )
            with ui.element("div").classes("tk-field"):
                ui.label("Von").classes("tk-field-label")
                self.f_start = (
                    ui.input(placeholder="PLZ oder Ort, z. B. 68159")
                    .props('outlined dense aria-label="Start"')
                    .classes("w-full")
                )
                self.f_start_hint = ui.label("").classes("tk-help")
            with ui.element("div").classes("tk-field"):
                ui.label("Nach").classes("tk-field-label")
                self.f_ziel = (
                    ui.input(placeholder="PLZ oder Ort, z. B. Hamburg")
                    .props('outlined dense aria-label="Ziel"')
                    .classes("w-full")
                )
                self.f_ziel_hint = ui.label("").classes("tk-help")
            _, self.f_kg, _ = components.number_field("Gewicht", "kg", "", minimum=0, placeholder="z. B. 800")
        with (
            ui.expansion("Weitere Angaben").props("dense").classes("w-full pt-2"),
            ui.element("div").classes("tk-grid-2 pt-2"),
        ):
            with ui.element("div").classes("tk-field"):
                ui.label("Sendungs-ID").classes("tk-field-label")
                self.f_id = ui.input().props('outlined dense aria-label="Sendungs-ID"').classes("w-full")
            _, self.f_km, _ = components.number_field(
                "Entfernung", "km", "", minimum=0, placeholder="automatisch"
            )
            _, self.f_pal, _ = components.number_field(
                "Paletten", "Pal.", "", minimum=0,
                placeholder=f"automatisch, {_num(p.a14_kg_je_palette)} kg je Palette",
            )  # fmt: skip
            _, self.f_fr, _ = components.number_field(
                "Frachtkosten", "€", "", minimum=0, placeholder="automatisch"
            )
        self.f_start.on("blur", lambda: self._hint(self.f_start, self.f_start_hint))
        self.f_ziel.on("blur", lambda: self._hint(self.f_ziel, self.f_ziel_hint))
        # Enter adds the shipment from any field: typing a list needs no mouse.
        fields = (
            self.f_datum,
            self.f_start,
            self.f_ziel,
            self.f_kg,
            self.f_id,
            self.f_km,
            self.f_pal,
            self.f_fr,
        )
        for cell in fields:
            cell.on("keydown.enter", self.add_from_form)
        ui.button("Sendung hinzufügen", on_click=self.add_from_form).props(
            "outline no-caps color=dark"
        ).classes("self-start q-mt-md")

    def _hint(self, field: ui.input, hint: ui.label) -> None:
        text = (field.value or "").strip()
        if not text:
            hint.set_text("")
            return
        place = resolve_place(text, self.s.model.db, self.s.params)
        if place.lat is not None:
            hint.set_text(f"Erkannt: {place.label}")
        else:
            hint.set_text(f"Nicht gefunden: {place.art}. PLZ angeben oder Entfernung eintragen.")

    def _paste(self) -> None:
        with ui.column().classes("w-full gap-3"):
            self.uploader = (
                ui.upload(
                    label="CSV oder XLSX hierher ziehen oder mit + auswählen",
                    auto_upload=True,
                    max_file_size=MAX_BYTES,
                    on_upload=self.upload,
                    on_rejected=lambda: self._message(
                        "error",
                        f"Datei nicht angenommen. Erlaubt sind CSV und XLSX bis {MAX_BYTES // 2**20} MB.",
                        "Andere Datei wählen oder die Daten aufteilen.",
                    ),
                )
                .props('accept=".csv,.txt,.xlsx" flat bordered color=transparent text-color=dark')
                .classes("w-full")
            )
            self.paste_area = (
                ui.textarea(placeholder="Oder Zeilen aus Excel einfügen (Spalten A bis H)")
                .props('outlined rows=5 aria-label="Aus Excel einfügen"')
                .classes("w-full")
            )
            with ui.element("div").classes("tk-schema w-full").props('aria-label="Spalten"'):
                for col, name in SCHEMA:
                    ui.html(f"<b>{col}</b>{name}")
            with ui.row().classes("gap-3 items-center flex-wrap"):
                self.paste_mode = ui.toggle(
                    {"replace": "Liste ersetzen", "append": "An Liste anhängen"}, value="replace"
                ).props("no-caps unelevated toggle-color=dark toggle-text-color=ink text-color=dark")
                ui.button("Zeilen übernehmen", on_click=self.add_from_paste).props(
                    "outline no-caps color=dark"
                )

    def _check_state(self, r: Result) -> None:
        """Die Prüfung läuft beim Laden mit: Ohne Fehler steht hier nichts, sonst die fehlerhaften Zeilen."""
        bad = [row for row in r.rows if not row.ok and not row.shipment.is_empty()]
        self.check_box.clear()
        self.check_box.set_visibility(bool(bad))
        if not bad:
            return
        with self.check_box, ui.element("div").classes("db-card flex flex-col gap-4"):
            with ui.element("div").classes("w-full flex flex-wrap items-center justify-between gap-3"):
                ui.label(f"{fmt.count(len(bad), 'Zeile', 'Zeilen')} mit Fehler").classes("db-title")
                ui.button("Fehlerhafte entfernen", on_click=self.drop_invalid).props(
                    "outline no-caps color=dark"
                )
            rows = [
                {"zeile": row.excel_row, "start": str(row.shipment.start or ""), "ziel": str(row.shipment.ziel or ""),
                 "kg": _cell_number(row.shipment.gewicht_kg), "fehler": row.pruefung or ""}
                for row in bad[:200]
            ]  # fmt: skip
            ui.table(
                columns=[
                    {"name": "zeile", "label": "Zeile", "field": "zeile", "align": "left"},
                    {"name": "start", "label": "Von", "field": "start", "align": "left"},
                    {"name": "ziel", "label": "Nach", "field": "ziel", "align": "left"},
                    {"name": "kg", "label": "kg", "field": "kg", "align": "right"},
                    {"name": "fehler", "label": "Fehler", "field": "fehler", "align": "left"},
                ],
                rows=rows,
                row_key="zeile",
                pagination=10,
            ).props("flat dense wrap-cells" + (" hide-bottom" if len(rows) <= 10 else "")).classes("w-full")

    async def drop_invalid(self) -> None:
        r = self.s.result
        if r is None:
            return
        kept = [row.shipment for row in r.rows if row.ok]
        removed = sum(1 for row in r.rows if not row.ok and not row.shipment.is_empty())
        self.s.replace_shipments(kept)
        await self.recalculate()
        self._undo_note(f"{fmt.number(removed)} fehlerhafte Zeile{'' if removed == 1 else 'n'} entfernt.")

    # ---------- Regeln ----------
    def _rules(self) -> None:
        base = self.s.base.model.params
        current = self.s.params

        def changed(name: str, value: float | None) -> None:
            if name in self.sliders and value is not None:
                self.sliders[name].set_value(min(value, self.sliders[name].props["max"]))
            self.set_param(name, value)

        def field(name: str, step: float) -> ui.element:
            meta = base.meta[name]
            unit = fmt.display_unit(meta.unit)
            box, num, hint = components.number_field(
                RULE_LABELS.get(name, meta.name), unit, "",
                value=fmt.to_display(getattr(current, name), meta.unit), step=step,
                minimum=MIN_VALUE.get(name, 0.0), maximum=100.0 if unit == "%" else None,
                on_change=lambda e, f=name: changed(f, e.value),
            )  # fmt: skip
            num.props("debounce=400")
            self.param_fields[name] = (box, num, hint)
            return box

        def rule(name: str, step: float, top: float) -> None:
            """Regel in einer Zeile: Zahl zum Tippen, darunter der Regler zum Ziehen. Gerechnet wird erst beim Loslassen."""
            box = field(name, step).classes(add="tk-rule")
            num, hint = self.param_fields[name][1:]
            unit = fmt.display_unit(base.meta[name].unit)
            with box:
                slider = ui.slider(min=0, max=top, step=step, value=min(num.value or 0, top)).props(
                    f'label color=act label-text-color=ink aria-label="{RULE_LABELS[name]}, Regler in {unit}"'
                )
                slider.on("change", lambda e: num.set_value(float(e.args)))
            hint.move(box)
            self.sliders[name] = slider

        with ui.element("div").classes("db-row pl-rules"):
            with dashboard.card("Wann lohnt sich die Bahn?"):
                for name, step, top in MAIN_RULES:
                    rule(name, step, top)
            with dashboard.card("Distanz der Sendungen"):
                self.far = ui.html("", sanitize=False).classes("pl-far")
                self.distances = (
                    ui.echart({}).classes("db-chart").props('role="img" aria-label="Sendungen nach Distanz"')
                )
        with dashboard.card("Weitere Regeln"):
            with ui.element("div").classes("pl-more"):
                for _, fields in PARAM_GROUPS:
                    for name, step in fields:
                        if name not in {rule_name for rule_name, _, _ in MAIN_RULES}:
                            field(name, step)
                self._traction()
            with ui.element("div").classes("pl-road"):
                self._road()
                self.reset_btn = ui.button("Auf Standard zurücksetzen", on_click=self.reset_params).props(
                    "outline no-caps color=dark"
                )

    def _traction(self) -> None:
        meta = self.s.base.model.params.meta["a04_traktion"]
        with ui.element("div").classes("tk-field"):
            ui.label(meta.name).classes("tk-field-label")
            self.traction = (
                ui.select(
                    {"elektrisch": "elektrisch", "Diesel": "Diesel"},
                    value=self.s.params.a04_traktion,
                    on_change=lambda e: self.set_param("a04_traktion", e.value),
                )
                .props(f'outlined aria-label="{meta.name}"')
                .classes("w-full")
            )
            self.c01_label = ui.label("").classes("tk-help")

    def _road(self) -> None:
        with ui.row().classes("items-center gap-4"):
            self.road_switch = ui.switch(
                "Straßen-km statt Luftlinie",
                value=self.s.road_km,
                on_change=lambda e: self.set_road_km(bool(e.value)),
            ).props("color=primary")
            self.road_hint = ui.label("").classes("tk-help")
            ui.button(
                "Relationstabelle herunterladen",
                on_click=lambda: (
                    ui.download.content(
                        relation_table_csv(self.s.result, shared_cache()).encode("utf-8-sig"),
                        "relationstabelle_plz_orte.csv",
                    )
                    if self.s.result is not None
                    else None
                ),
            ).props("flat no-caps").classes("tk-link self-center")

    # ---------- Weiter zum Ergebnis ----------
    async def go_results(self) -> None:
        """Offene Neuberechnung abwarten, dann das Ergebnis mit der Karte öffnen."""
        self.result_btn.classes(add="is-loading").props("aria-busy=true")
        if self.busy:
            await self.recalculate()
        self.s.planned = True
        ui.navigate.to("/ergebnis")

    # ---------- Aktionen ----------
    def set_param(self, field: str, value: Any) -> None:
        if value is None or value == "":
            return
        if field in self.param_fields:
            num = self.param_fields[field][1]
            if not num.min <= value <= num.max:
                return
            value = fmt.from_display(value, self.s.base.model.params.meta[field].unit)
        base = getattr(self.s.base.model.params, field)
        if value == self.s.changes.get(field, base):
            return
        if value == base:
            self.s.changes.pop(field, None)
        else:
            self.s.changes[field] = value
        ui.timer(0, self.recalculate, once=True)

    def set_road_km(self, on: bool) -> None:
        if on == self.s.road_km:
            return
        self.s.road_km = on
        ui.timer(0, self.recalculate, once=True)

    def refresh_road_toggle(self) -> None:
        n = len(shared_cache())
        self.road_switch.set_enabled(n > 0)
        if n == 0:
            self.road_hint.set_text(
                "Keine Straßenrouten vorhanden. Abrufen im Ergebnis unter Karte, Darstellung."
            )
        elif self.s.road_km and self.s.result is not None:
            used = sum(1 for r in self.s.result.valid_rows if r.distanz_quelle == "Relationstabelle")
            self.road_hint.set_text(f"{fmt.number(used)} Sendungen mit Straßen-km")
        else:
            self.road_hint.set_text(f"{fmt.number(n)} Straßenrouten verfügbar")

    def reset_params(self) -> None:
        if not self.s.changes:
            return
        self.s.changes.clear()
        p = self.s.base.model.params
        for field, (_, num, _) in self.param_fields.items():
            num.set_value(fmt.to_display(getattr(p, field), p.meta[field].unit))
        self.traction.set_value(p.a04_traktion)
        ui.timer(0, self.recalculate, once=True)

    async def recalculate(self) -> None:
        self.busy = True
        self.progress.set_visibility(True)
        self.running += 1
        try:
            await self.s.refresh()
        except Exception:
            log.exception("Rechnung abgebrochen")
            self._message(
                "error",
                "Die Rechnung ist mit diesen Werten nicht möglich. Angezeigt bleibt das letzte Ergebnis.",
                "Regeln auf Standard zurücksetzen oder die Eingabe prüfen.",
            )
        finally:
            self.running -= 1
            self.busy = self.running > 0
            self.progress.set_visibility(self.busy)
        self.refresh_all()

    def _message(self, kind: str, text: str, next_step: str = "") -> None:
        self.input_msg.clear()
        with self.input_msg:
            if kind == "error":
                components.error_state(text, next_step)
            elif kind == "note":
                components.note(text)
            else:
                components.success_state(text)

    def _undo_note(self, text: str) -> None:
        """Bestätigung mit einem Schritt zurück: Listen ersetzen oder leeren fragt nicht nach, lässt sich aber umkehren."""
        self.input_msg.clear()
        with self.input_msg:
            if self.s.undo:
                components.success_state(text, "Rückgängig", self.undo)
            else:
                components.success_state(text)

    async def undo(self) -> None:
        if self.s.undo is None:
            return
        self.s.shipments, self.s.undo = self.s.undo, None
        self.choice = "beispiel" if self.s.is_sample else self.choice
        await self.recalculate()
        self._choices()
        self._message("success", f"Wieder da: {fmt.number(len(self.s.shipments))} Sendungen.")

    async def set_shipments(self, shipments: list[Shipment], replace: bool, origin: str) -> None:
        before = len(self.s.shipments)
        self.s.replace_shipments(list(shipments) if replace else [*self.s.shipments, *shipments])
        await self.recalculate()
        result = self.s.result
        assert result is not None
        bad = (
            [r for r in result.rows[-len(shipments) :] if r.pruefung and r.pruefung != "OK"]
            if shipments
            else []
        )
        if bad:
            first = bad[0]
            self.input_msg.clear()
            with self.input_msg:
                components.error_state(
                    f"{origin}: {fmt.count(len(shipments), 'Zeile', 'Zeilen')} übernommen, davon {fmt.number(len(bad))} "
                    f"mit Fehler. Zuerst Zeile {first.excel_row}: {first.pruefung}",
                    "Darunter stehen alle Zeilen mit Fehler. " + self._next_step(first.pruefung or ""),
                    "Rückgängig",
                    self.undo,
                )
        else:
            n = len(shipments)
            text = f"{origin}: {fmt.number(n)} Sendung{'' if n == 1 else 'en'} übernommen."
            if replace and before:
                text += f" Die bisherige Liste ({fmt.number(before)}) ist ersetzt."
            self._undo_note(text)

    async def add_from_form(self) -> None:
        def val(x: Any) -> Any:
            return None if x in (None, "") else x

        ship = Shipment(
            datum=val(self.f_datum.value), start=val(self.f_start.value), ziel=val(self.f_ziel.value),
            gewicht_kg=val(self.f_kg.value), sendungs_id=val(self.f_id.value), km=val(self.f_km.value),
            paletten=val(self.f_pal.value), fracht_eur=val(self.f_fr.value),
        )  # fmt: skip
        check = calculate([ship], self.s.model).rows[0]
        if check.pruefung != "OK":
            self._message("error", f"Eingabe prüfen: {check.pruefung}", self._next_step(check.pruefung or ""))
            return
        await self.set_shipments([ship], replace=False, origin="Formular")
        for cell in (self.f_start, self.f_ziel, self.f_id):
            cell.set_value("")
        for number in (self.f_kg, self.f_km, self.f_pal, self.f_fr):
            number.set_value(None)
        for hint in (self.f_start_hint, self.f_ziel_hint):
            hint.set_text("")
        self.f_start.run_method("focus")

    @staticmethod
    def _next_step(message: str) -> str:
        if "fehlt" in message:
            return "Pflichtfeld ausfüllen (Datum, Start, Ziel oder Entfernung, Gewicht)."
        if "nicht gefunden" in message or "mehrdeutig" in message or "unsicher" in message:
            return "PLZ angeben (fünfstellig) oder Entfernung in km eintragen."
        if "Datum" in message:
            return "Datum als JJJJ-MM-TT oder TT.MM.JJJJ eingeben (Jahr 2000 bis 2099)."
        if "gleich" in message:
            return "Entfernung in km eintragen."
        return "Wert als Zahl größer 0 eingeben."

    async def add_from_paste(self) -> None:
        try:
            ships = parse_text(self.paste_area.value or "")
        except ImportProblem as exc:
            self._message("error", str(exc), "Spalten A bis H markieren, kopieren und erneut einfügen.")
            return
        if not ships:
            self._message(
                "error", "Keine Zeilen erkannt.", "Zeilen aus Excel kopieren (Spalten A bis H) und einfügen."
            )
            return
        await self.set_shipments(ships, replace=self.paste_mode.value == "replace", origin="Einfügen")
        self.paste_area.set_value("")

    async def upload(self, e: events.UploadEventArguments) -> None:
        data = await e.file.read()
        name = e.file.name.lower()
        schema = "CSV mit Semikolon oder XLSX verwenden, Spalten A bis H wie im Blatt Input."
        try:
            ships = await run.io_bound(parse_xlsx if name.endswith(".xlsx") else parse_csv_bytes, data)
        except ImportProblem as exc:
            self._message("error", str(exc), schema)
            return
        except Exception:
            log.exception("Import abgebrochen")
            self._message("error", "Die Datei lässt sich nicht lesen.", schema)
            return
        finally:
            self.uploader.reset()
        if not ships:
            self._message("error", "Die Datei enthält keine Sendungen.", schema)
            return
        await self.set_shipments(ships, replace=self.paste_mode.value == "replace", origin=e.file.name)

    async def load_sample(self) -> None:
        await self.set_shipments(self.s.base.shipments, replace=True, origin="Beispieldaten")

    async def clear_all(self) -> None:
        n = len(self.s.shipments)
        if n == 0:
            return
        self.s.replace_shipments([])
        await self.recalculate()
        self._undo_note(f"{fmt.number(n)} Sendungen entfernt. Die Excel-Mappe bleibt unverändert.")

    # ---------- Darstellung ----------
    def refresh_all(self) -> None:
        r = self.s.result
        if r is None:
            return
        n_rows = sum(1 for s in self.s.shipments if not s.is_empty())
        bad = n_rows - r.n_valid
        n = len(self.s.changes)
        self.status.set_text(
            "Noch keine Sendungen"
            if n_rows == 0
            else f"{fmt.number(r.n_valid)} gültig, "
            + (f"{fmt.number(bad)} mit Fehler" if bad else "keine Fehler")
            + (", 1 Regel geändert" if n == 1 else f", {n} Regeln geändert" if n else "")
        )
        self._overview(r, bad)
        self.sample_btn.set_visibility(not self.s.is_sample)
        self.sample_note.set_visibility(self.s.is_sample)
        self._check_state(r)
        self._param_state()
        self.refresh_road_toggle()
        self.result_btn.set_enabled(r.n_valid > 0)
        self.next_btn.set_enabled(r.n_valid > 0)

    def _overview(self, r: Result, bad: int) -> None:
        """Kacheln und Diagramme zur geladenen Liste; gezählt werden gültige Sendungen."""
        rows = r.valid_rows
        kg = sum(to_number(x.shipment.gewicht_kg) for x in rows)
        relations = {(x.start_label, x.ziel_label) for x in rows}
        starts = Counter(short_name(x.start_label or "") for x in rows)
        values = {
            "Sendungen": (fmt.number(len(rows)), f"{fmt.number(bad)} mit Fehler" if bad else "keine Fehler"),
            "Zeitraum": period([x.datum_serial for x in rows if x.datum_serial]),
            "Relationen": (fmt.number(len(relations)), fmt.count(len({b for _, b in relations}), "Zielort", "Zielorte")),
            "Gewicht": (fmt.with_unit(kg / 1000, "t"), f"{fmt.with_unit(kg / len(rows), 'kg')} im Mittel" if rows else ""),
        }  # fmt: skip
        for name, (value, extra) in values.items():
            self.tiles[name][0].set_text(value)
            self.tiles[name][1].set_text(extra)
        by_month = Counter(x.monat for x in rows)
        km = [x.distanz_km for x in rows if x.distanz_km is not None]
        limit = float(self.s.params.a01_bahn_grenze_km)
        for chart, options in (
            (self.months, months_chart([by_month.get(m, 0) for m in range(1, 13)])),
            (self.distances, distance_chart(km, limit)),
        ):
            chart.options.clear()
            chart.options.update(options)
            chart.update()
        self.far.set_content(
            f"<b>{fmt.number(sum(1 for d in km if d > limit))}</b> von {fmt.number(len(km))} Sendungen über {fmt.number(limit)} km{rail_block(self.s.params)}"
        )
        self.starts.clear()
        with self.starts:
            for name, n in starts.most_common(5):
                with ui.element("div").classes("db-rel pl-start"):
                    ui.label(name).classes("db-rel-n")
                    ui.element("span").classes("db-rel-bar").style(
                        f"--w:{100 * n / max(starts.values()):.1f}%"
                    )
                    ui.label(fmt.number(n)).classes("db-rel-v")

    def _param_state(self) -> None:
        p, base = self.s.params, self.s.base.model.params
        self.c01_label.set_text(f"Bahn-Emissionsfaktor: {fmt.number(p.c01_bahn_faktor, 1)} g/tkm")
        for field, (box, _, hint) in self.param_fields.items():
            meta = base.meta[field]
            default = fmt.with_unit(
                fmt.to_display(getattr(base, field), meta.unit), fmt.display_unit(meta.unit), 2
            )
            default = default.replace(",00", "")
            if meta.unit == "Tage" and getattr(base, field) == 1:
                default = default.removesuffix("e")  # 1 Tag
            changed = field in self.s.changes
            if changed:
                box.classes(add="tk-field--changed")
            else:
                box.classes(remove="tk-field--changed")
            hint.set_text(f"Geändert, Standard: {default}" if changed else f"Standard: {default}")
        n = len(self.s.changes)
        self.reset_btn.set_visibility(n > 0)


CSS = """
/* Planner in the dashboard frame (results_page.CSS, dashboard.CSS): only its own parts here. */
.pl .tk-progress { position: sticky; top: var(--nav-h); z-index: 30; margin-bottom: -2px; width: 100%; }
.pl .nicegui-column:empty { display: none; }
.pl .rs-actions .q-btn { min-height: 44px; padding-inline: 20px; font-weight: 600; }
.pl .rs-head { min-height: 48px; }
.pl-src { line-height: 0; margin: 0 2px 0 6px; }
.pl-main { grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); min-height: clamp(420px, calc(100dvh - var(--nav-h) - 210px), 748px); }
.pl-right { display: grid; grid-template-rows: minmax(210px, 1.35fr) minmax(170px, 1fr); gap: var(--gap); min-width: 0; }
.pl-panel { flex: 1; display: flex; flex-direction: column; gap: 14px; min-height: 0; width: 100%; }
.pl-foot { margin-top: auto; }
.pl-peek .tk-peek :is(th, td) { padding-block: clamp(6px, 1vh, 11px); }
.pl-peek .tk-peek tbody tr { border-top: 1px solid var(--line); }
.pl .tk-form-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.pl-start { cursor: default; } .pl-start .db-rel-bar::before { background: var(--plan-2); } .pl-start:hover { background: none; }
.pl-rules { grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); }
.pl-rules .tk-rule { padding: 14px 0 6px; margin: 0; }
.pl-far { margin: 2px 0 6px; font-size: var(--text-sm); color: var(--text-soft); } .pl-far b { color: var(--text); font-size: var(--text-xl); font-weight: 600; letter-spacing: -0.03em; margin-right: 4px; }
.pl-more { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px var(--gap); width: 100%; }
.pl-road { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 24px; margin-top: 24px; }
.pl :is(.tk-segment, .q-btn-toggle) { background: var(--canvas); }
@media (max-width: 1099px) { .pl-main, .pl-rules { grid-template-columns: minmax(0, 1fr); } .pl-rules .db-chart { min-height: 260px; } .pl-more { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 899px) { .pl .db-row:not(.is-model) > .db-card:not(.db-map) { height: auto; } }
@media (max-width: 699px) { .pl .tk-form-row, .pl-more { grid-template-columns: minmax(0, 1fr); } .pl-peek .tk-peek { display: table; } .pl-peek .tk-peek :is(th, td):first-child { display: none; } }
"""


async def _base() -> BaseData | None:
    """Grundlage laden, ohne andere Anfragen aufzuhalten; fehlt sie, erklärt die Seite, was zu tun ist."""
    try:
        base = await run.io_bound(base_data)
    except Exception:
        log.exception("Excel-Mappe nicht lesbar")
        missing_workbook(readable=False)
        return None
    if base is None:
        missing_workbook()
    return base


@ui.page("/")
async def index() -> None:
    base = await _base()
    if base is None:
        return
    LandingPage(session_for(app.storage.browser["id"], base)).build()


@ui.page("/rechnen")
async def rechnen(schritt: int = 1, quelle: str | None = None) -> None:
    base = await _base()
    if base is None:
        return
    session = session_for(app.storage.browser["id"], base)
    if schritt > len(AREAS) and session.planned and session.result is not None and session.result.n_valid:
        ui.navigate.to("/ergebnis")
        return
    page = Page(session, min(schritt, len(AREAS)), quelle)
    app.storage.client["page"] = page
    page.build()


@ui.page("/ergebnis")
async def ergebnis(tab: str | None = None, tour: int | None = None, routen: str | None = None) -> None:
    base = await _base()
    if base is None:
        return
    session = session_for(app.storage.browser["id"], base)
    if not session.planned:  # the result opens only after the planner
        ui.navigate.to("/rechnen")
        return
    ResultsPage(session).build(tab, tour, routen)


@ui.page("/info")
async def info(tab: str | None = None, k: str | None = None) -> None:
    base = await _base()
    if base is None:
        return
    InfoPage(session_for(app.storage.browser["id"], base)).build(tab, k)


@ui.page("/analyse")
def analyse() -> None:
    """Frühere Seite Analyse: leitet auf Ergebnis weiter (Links in README und Präsentation)."""
    ui.navigate.to("/ergebnis")


@ui.page("/vorschau")
def vorschau() -> None:
    preview_page()


async def _preload() -> None:
    """Mappe beim Start im Hintergrund laden, damit der erste Seitenaufruf nicht darauf wartet."""
    try:
        await run.io_bound(base_data)
    except Exception:
        log.exception("Excel-Mappe beim Start nicht lesbar")


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv()  # ORS_API_KEY only from the local .env file
    app.on_startup(_preload)
    ui.run(
        title=f"{BRAND} · Transportplanung",
        favicon=FAVICON,
        host=os.environ.get("TK_HOST", "127.0.0.1"),
        port=int(os.environ.get("TK_PORT", "8080")),
        reload=False,
        show=False,
        language="de",
        dark=True,
        # Signs the browser id cookie only; sessions live in memory, so a fresh secret per start is enough.
        storage_secret=os.environ.get("TK_STORAGE_SECRET") or secrets.token_hex(16),
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()

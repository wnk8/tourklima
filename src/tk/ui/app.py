"""Seite Planer (/rechnen): eine Seite mit Begleitweg durch Sendungen, Prüfen, Regeln und Ergebnis im Überblick.

Die Startseite steht auf ``/``, Ergebnisse und Karte auf ``/ergebnis``, Erklärungen und Prüfungen auf
``/info``. Alle Zahlen kommen aus ``tk`` (Rechenkern). Beim Start sind die Beispieldaten der Excel-Mappe
geladen. Start: ``make run`` (http://127.0.0.1:8080).
"""

from __future__ import annotations

import datetime as dt
import functools
import os
import secrets
from typing import Any

from nicegui import app, events, run, ui

from tk.geo import resolve_place
from tk.inputs import parse_csv_bytes, parse_text, parse_xlsx
from tk.models import Result, Shipment
from tk.routing import relation_table_csv
from tk.scenarios import calculate
from tk.ui import components
from tk.ui import format as fmt
from tk.ui.brand import FAVICON
from tk.ui.info_page import InfoPage
from tk.ui.journey import DONE, Journey, stage_states
from tk.ui.landing_page import LandingPage
from tk.ui.layout import BRAND, end, missing_workbook, nav, page_head
from tk.ui.map_area import route_cache
from tk.ui.preview import preview_page
from tk.ui.results_page import ResultsPage
from tk.ui.state import Session, base_data, session_for
from tk.ui.theme import apply_theme

PARAM_GROUPS: list[tuple[str, list[tuple[str, float]]]] = [
    ("Bahnverlagerung (M3)", [("a01_bahn_grenze_km", 1.0), ("a02_vnl_km", 1.0), ("a05_zusatz_tage", 1.0)]),
    ("Bündelung (M2)", [("a10_umweg", 1.0), ("a09_schwelle", 1.0)]),
    ("Kosten", [("a08_kosten_tol", 1.0)]),
    ("Distanz", [("i01_strassenfaktor", 0.01)]),
]
"""Parameter des Planers: Gruppe, dann Feld und Schrittweite (in Anzeigeeinheit).
Name, Einheit und Standardwert kommen aus Assumptions; Erklärungen stehen auf /info?tab=annahmen."""

MAIN_RULES: list[tuple[str, float]] = [
    ("a01_bahn_grenze_km", 1.0),
    ("a08_kosten_tol", 1.0),
    ("a05_zusatz_tage", 1.0),
]
"""Die drei Regeln, die Schritt 3 offen zeigt; der Rest liegt unter "Weitere Regeln"."""

RULE_LABELS = {
    "a01_bahn_grenze_km": "Bahn ab",
    "a08_kosten_tol": "Mehrkosten höchstens",
    "a05_zusatz_tage": "Bahn darf länger brauchen",
}
"""Kurze Beschriftungen der Hauptregeln; sonst gilt der Name aus Assumptions."""

STEP_TITLES = {1: "Woher kommen deine Sendungen?", 2: "Passt alles?", 3: "Regeln festlegen"}
"""Titel der Abschnitte auf dem Begleitweg; das Ergebnis steht nur auf /ergebnis (keine Doppelung im Planer)."""

NEXT_LABELS = {1: "Weiter", 2: "Weiter", 3: "Ergebnis zeigen"}
"""Aktion am Ende der Abschnitte; die letzte öffnet das Ergebnis (/ergebnis)."""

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


class Page:
    """Eine Sitzung des Planers: Abschnitte untereinander, der Begleitweg führt zum nächsten offenen Schritt."""

    def __init__(self, session: Session, step: int = 1) -> None:
        self.s = session
        self.busy = False
        r = session.result
        valid = r is not None and r.n_valid > 0
        self.start = step if step in STEP_TITLES and valid else 1
        # A deep link (?schritt=n) counts the steps before it as done, so the section is reachable.
        self.done: set[int] = set(range(1, self.start))
        self.choice: str | None = "beispiel" if session.shipments == session.base.shipments else None
        self.param_fields: dict[str, tuple[ui.element, ui.number, ui.label]] = {}
        self.next_btns: dict[int, ui.button] = {}

    # ---------- Aufbau ----------
    def build(self) -> None:
        apply_theme()
        nav("/rechnen")
        with ui.column().classes("tk-page w-full"):
            page_head("In drei Schritten zum Transportplan")
            self.journey = Journey()
            builders = {1: self._step_input, 2: self._step_check, 3: self._step_rules}
            for n, title in STEP_TITLES.items():
                body, actions = self.journey.stage(n, title)
                with body:
                    builders[n]()
                with actions:
                    self.next_btns[n] = (
                        ui.button(NEXT_LABELS[n], on_click=functools.partial(self.complete, n))
                        .props("unelevated no-caps color=primary")
                        .classes("tk-cta tk-btn-lg")
                    )
                    if n == len(STEP_TITLES):
                        self.progress = ui.element("div").classes("tk-progress").style("width:96px")
                        with self.progress:
                            ui.element("div")
                        self.progress.set_visibility(False)
            end(self.s)
        self.refresh_all()
        if self.start > 1:
            ui.timer(0.4, lambda: self.journey.scroll_to(self.start), once=True)

    # ---------- Schritt 1: Sendungen ----------
    def _step_input(self) -> None:
        self.count_label = ui.label("").classes("tk-wiz-count")
        self.choice_box = ui.element("div").classes("tk-choices")
        self.panels: dict[str, ui.element] = {}
        with ui.element("div").classes("tk-wiz-panel tk-card") as card:
            self.panel_card = card
            with ui.element("div").classes("w-full flex flex-col gap-4") as box:
                self.panels["beispiel"] = box
                ui.label(
                    f"{fmt.number(len(self.s.base.shipments))} Sendungen aus der Excel-Mappe v11"
                ).classes("tk-section")
                with ui.row().classes("gap-3 items-center flex-wrap"):
                    ui.button("Beispieldaten laden", on_click=self.load_sample).props(
                        "outline no-caps color=dark"
                    )
                    ui.button("Alle Sendungen entfernen", on_click=self.clear_all).props(
                        "flat no-caps color=negative"
                    )
            with ui.element("div").classes("w-full") as box:
                self.panels["datei"] = box
                self._paste()
            with ui.element("div").classes("w-full") as box:
                self.panels["formular"] = box
                self._form()
            with ui.element("div").classes("w-full") as box:
                self.panels["freitext"] = box
                self.agent_box = ui.column().classes("w-full gap-2")
                self.build_agent_input(self.agent_box)
        self.input_msg = ui.column().classes("w-full")
        self._choices()

    def _choices(self) -> None:
        n_sample = fmt.number(len(self.s.base.shipments))
        options = (
            ("beispiel", "Beispieldaten", f"{n_sample} Sendungen, sofort startklar"),
            ("datei", "Datei oder Excel", "CSV, XLSX oder Zeilen einfügen"),
            ("formular", "Einzeln eingeben", "Eine Sendung nach der anderen"),
            ("freitext", "In Worten", "Sendung beschreiben, der Assistent legt sie an"),
        )
        self.choice_box.clear()
        with self.choice_box:
            for key, title, meta in options:
                components.choice_card(title, meta, key == self.choice, functools.partial(self.pick, key))
        self.panel_card.set_visibility(self.choice is not None)
        for key, panel in self.panels.items():
            panel.set_visibility(key == self.choice)

    def pick(self, key: str) -> None:
        self.choice = key
        self.input_msg.clear()
        self._choices()

    def _form(self) -> None:
        p = self.s.params
        with ui.element("div").classes("tk-grid-2"):
            with ui.element("div").classes("tk-field"):
                ui.label("Datum").classes("tk-field-label")
                self.f_datum = (
                    ui.input(value=dt.date.today().isoformat())
                    .props('outlined aria-label="Datum"')
                    .classes("w-full")
                )
            _, self.f_kg, _ = components.number_field("Gewicht", "kg", "", minimum=0, placeholder="z. B. 800")
            with ui.element("div").classes("tk-field"):
                ui.label("Von").classes("tk-field-label")
                self.f_start = (
                    ui.input(placeholder="PLZ oder Ort, z. B. 68159")
                    .props('outlined aria-label="Start"')
                    .classes("w-full")
                )
                self.f_start_hint = ui.label("").classes("tk-help")
            with ui.element("div").classes("tk-field"):
                ui.label("Nach").classes("tk-field-label")
                self.f_ziel = (
                    ui.input(placeholder="PLZ oder Ort, z. B. Hamburg")
                    .props('outlined aria-label="Ziel"')
                    .classes("w-full")
                )
                self.f_ziel_hint = ui.label("").classes("tk-help")
        with (
            ui.expansion("Weitere Angaben").props("dense").classes("w-full pt-2"),
            ui.element("div").classes("tk-grid-2 pt-2"),
        ):
            with ui.element("div").classes("tk-field"):
                ui.label("Sendungs-ID").classes("tk-field-label")
                self.f_id = ui.input().props('outlined aria-label="Sendungs-ID"').classes("w-full")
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
            ui.upload(label="CSV oder XLSX hierher ziehen", auto_upload=True, on_upload=self.upload).props(
                'accept=".csv,.txt,.xlsx" flat bordered color=white text-color=dark'
            ).classes("w-full")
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
                    {"append": "Anhängen", "replace": "Ersetzen"}, value="replace"
                ).props("no-caps unelevated toggle-color=dark")
                ui.button("Übernehmen", on_click=self.add_from_paste).props("outline no-caps color=dark")

    # ---------- Schritt 2: Prüfen ----------
    def _step_check(self) -> None:
        self.check_box = ui.element("div").classes("w-full flex flex-col gap-6")

    def _check_state(self, r: Result) -> None:
        bad = [row for row in r.rows if not row.ok and not row.shipment.is_empty()]
        self.check_box.clear()
        with self.check_box:
            with ui.element("div").classes("tk-checks"):
                with ui.element("div").classes("tk-check is-ok"):
                    ui.label(fmt.number(r.n_valid)).classes("tk-check-value")
                    ui.label("gültig").classes("tk-label")
                with ui.element("div").classes("tk-check" + (" is-bad" if bad else "")):
                    ui.label(fmt.number(len(bad))).classes("tk-check-value")
                    ui.label("mit Fehler").classes("tk-label")
            if not bad:
                components.success_state(f"Alle {fmt.number(r.n_valid)} Sendungen sind gültig.")
                return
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
            with ui.row().classes("gap-3 flex-wrap"):
                ui.button("Fehlerhafte entfernen", on_click=self.drop_invalid).props(
                    "outline no-caps color=dark"
                )
                ui.button("Zurück und korrigieren", on_click=lambda: self.journey.scroll_to(1)).props(
                    "outline no-caps color=dark"
                )

    async def drop_invalid(self) -> None:
        r = self.s.result
        if r is None:
            return
        self.s.shipments = [row.shipment for row in r.rows if row.ok]
        await self.recalculate()

    # ---------- Schritt 3: Regeln ----------
    def _step_rules(self) -> None:
        base = self.s.base.model.params
        current = self.s.params
        self.param_status = ui.label("").classes("tk-wiz-count")

        def field(name: str, step: float, big: bool) -> None:
            meta = base.meta[name]
            unit = fmt.display_unit(meta.unit)
            box, num, hint = components.number_field(
                RULE_LABELS.get(name, meta.name), unit, "",
                value=fmt.to_display(getattr(current, name), meta.unit), step=step,
                minimum=MIN_VALUE.get(name, 0.0), maximum=100.0 if unit == "%" else None,
                on_change=lambda e, f=name: self.set_param(f, e.value),
            )  # fmt: skip
            if big:
                box.classes(add="tk-rule-big")
            num.props("debounce=400")
            self.param_fields[name] = (box, num, hint)

        with ui.element("div").classes("tk-card w-full"), ui.element("div").classes("tk-grid-3"):
            for name, step in MAIN_RULES:
                field(name, step, big=True)
        with ui.expansion("Weitere Regeln").props("dense").classes("w-full"):
            for group, fields in PARAM_GROUPS:
                rest = [(f, st) for f, st in fields if f not in dict(MAIN_RULES)]
                if not rest and not group.startswith(("Bahn", "Distanz")):
                    continue
                ui.label(group).classes("tk-group")
                with ui.element("div").classes("tk-grid-3"):
                    for name, step in rest:
                        field(name, step, big=False)
                    if group.startswith("Bahn"):
                        self._traction()
                if group == "Distanz":
                    self._road()
        with ui.row().classes("items-center gap-4 flex-wrap"):
            ui.button("Auf Standard zurücksetzen", on_click=self.reset_params).props("flat no-caps").classes(
                "tk-link"
            )
        self.param_note = ui.label("").classes("tk-note")
        self.param_note.set_visibility(False)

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
        with ui.column().classes("w-full gap-1"):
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
                        relation_table_csv(self.s.result, route_cache()).encode("utf-8-sig"),
                        "relationstabelle_plz_orte.csv",
                    )
                    if self.s.result is not None
                    else None
                ),
            ).props("flat no-caps").classes("tk-link self-start")

    # ---------- Begleitweg ----------
    def _journey_state(self) -> None:
        r = self.s.result
        n_valid = r.n_valid if r is not None else 0
        if n_valid == 0:
            self.done.clear()
        states = stage_states(n_valid, self.done, steps=len(STEP_TITLES))
        self.journey.apply(states)
        for n, btn in self.next_btns.items():
            btn.set_visibility(states[n] != DONE)
        self.next_btns[1].set_enabled(n_valid > 0)
        bad = (
            len([row for row in r.rows if not row.ok and not row.shipment.is_empty()]) if r is not None else 0
        )
        changed = len(self.s.changes)
        status = {
            1: f"{fmt.number(n_valid)} Sendung" + ("" if n_valid == 1 else "en") if n_valid else "",
            2: (f"{fmt.number(bad)} mit Fehler, rechnen nicht mit" if bad else "alle gültig")
            if n_valid
            else "",
            3: ("Standard" if changed == 0 else f"{changed} geändert") if n_valid else "",
        }
        for n, text in status.items():
            self.journey.status[n].set_text(text if states[n] != "locked" else "")

    async def complete(self, n: int) -> None:
        """Abschnitt n abschließen und sanft zum nächsten scrollen; nach dem letzten öffnet sich das Ergebnis."""
        r = self.s.result
        if r is None or r.n_valid == 0:
            return
        if n == len(STEP_TITLES):
            await self.go_results()
            return
        self.done.add(n)
        self._journey_state()
        ui.navigate.history.replace(f"/rechnen?schritt={n + 1}")
        self.journey.scroll_to(n + 1)

    async def go_results(self) -> None:
        """Offene Neuberechnung abwarten, dann das Ergebnis mit der Karte öffnen."""
        self.next_btns[len(STEP_TITLES)].classes(add="is-loading").props("aria-busy=true")
        if self.busy:
            await self.recalculate()
        ui.navigate.to("/ergebnis?tab=karte")

    # ---------- Erweiterungspunkte (Agent S15, Export S16) ----------
    def build_agent_input(self, box: ui.column) -> None:
        from tk.ui.agent_panel import build_agent_input

        build_agent_input(self, box)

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
        n = len(route_cache())
        self.road_switch.set_enabled(n > 0)
        if n == 0:
            self.road_hint.set_text("Keine Straßenrouten verfügbar (make routes)")
        elif self.s.road_km and self.s.result is not None:
            used = sum(1 for r in self.s.result.valid_rows if r.distanz_quelle == "Relationstabelle")
            self.road_hint.set_text(f"{fmt.number(used)} Sendungen mit Straßen-km")
        else:
            self.road_hint.set_text(f"{fmt.number(n)} Straßenrouten verfügbar")

    def reset_params(self) -> None:
        self.s.changes.clear()
        p = self.s.base.model.params
        for field, (_, num, _) in self.param_fields.items():
            num.set_value(fmt.to_display(getattr(p, field), p.meta[field].unit))
        self.traction.set_value(p.a04_traktion)
        ui.timer(0, self.recalculate, once=True)

    async def recalculate(self) -> None:
        self.busy = True
        self.progress.set_visibility(True)
        try:
            await run.io_bound(self.s.recalculate)
        except Exception as exc:
            self._message(
                "error", f"Rechnung nicht möglich: {exc}", "Parameter zurücksetzen oder Eingabe prüfen."
            )
        finally:
            self.busy = False
            self.progress.set_visibility(False)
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

    async def set_shipments(self, shipments: list[Shipment], replace: bool, origin: str) -> None:
        self.s.shipments = list(shipments) if replace else [*self.s.shipments, *shipments]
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
            self._message(
                "error",
                f"{origin}: {len(bad)} Zeile(n) mit Hinweis, zuerst Zeile {first.excel_row}: {first.pruefung}",
                "Hinweis in Spalte I beheben: Pflichtfeld ergänzen, PLZ angeben oder Entfernung eintragen.",
            )
        else:
            n = len(shipments)
            self._message(
                "success",
                f"{origin}: {fmt.number(n)} Sendung{'' if n == 1 else 'en'} übernommen und gerechnet.",
            )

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
        ships = parse_text(self.paste_area.value or "")
        if not ships:
            self._message(
                "error", "Keine Zeilen erkannt.", "Zeilen aus Excel kopieren (Spalten A bis H) und einfügen."
            )
            return
        await self.set_shipments(ships, replace=self.paste_mode.value == "replace", origin="Einfügen")

    async def upload(self, e: events.UploadEventArguments) -> None:
        data = await e.file.read()
        name = e.file.name.lower()
        try:
            ships = parse_xlsx(data) if name.endswith(".xlsx") else parse_csv_bytes(data)
        except Exception as exc:
            self._message(
                "error",
                f"Datei nicht lesbar: {exc}",
                "CSV (Semikolon) oder XLSX im Schema Input!A:H verwenden.",
            )
            return
        await self.set_shipments(ships, replace=self.paste_mode.value == "replace", origin=e.file.name)

    async def load_sample(self) -> None:
        await self.set_shipments(self.s.base.shipments, replace=True, origin="Beispieldaten")

    async def clear_all(self) -> None:
        self.s.shipments = []
        await self.recalculate()
        self._message("note", "Alle Sendungen entfernt. Die Excel-Mappe bleibt unverändert.")

    # ---------- Darstellung ----------
    def refresh_all(self) -> None:
        r = self.s.result
        if r is None:
            return
        n_rows = len(self.s.shipments)
        self.count_label.set_text(
            "Noch keine Sendungen"
            if n_rows == 0
            else f"{fmt.number(n_rows)} Sendungen erfasst, davon {fmt.number(r.n_valid)} gültig"
        )
        self._check_state(r)
        self._param_state()
        self.refresh_road_toggle()
        self._journey_state()

    def _param_state(self) -> None:
        p, base = self.s.params, self.s.base.model.params
        self.c01_label.set_text(f"Bahn-Emissionsfaktor: {fmt.number(p.c01_bahn_faktor, 1)} g/tkm")
        for field, (box, _, hint) in self.param_fields.items():
            meta = base.meta[field]
            default = fmt.with_unit(
                fmt.to_display(getattr(base, field), meta.unit), fmt.display_unit(meta.unit), 2
            )
            default = default.replace(",00", "")
            changed = field in self.s.changes
            if changed:
                box.classes(add="tk-field--changed")
            else:
                box.classes(remove="tk-field--changed")
            hint.set_text(f"Geändert, Standard: {default}" if changed else f"Standard: {default}")
        n = len(self.s.changes)
        self.param_status.set_text(
            "Alle Regeln auf Standard" if n == 0 else "1 Regel geändert" if n == 1 else f"{n} Regeln geändert"
        )
        self.param_note.set_visibility(False)


@ui.page("/")
async def index() -> None:
    base = base_data()
    if base is None:
        missing_workbook()
        return
    LandingPage(session_for(app.storage.browser["id"], base)).build()


@ui.page("/rechnen")
async def rechnen(schritt: int = 1) -> None:
    base = base_data()
    if base is None:
        missing_workbook()
        return
    session = session_for(app.storage.browser["id"], base)
    if schritt > len(STEP_TITLES) and session.result is not None and session.result.n_valid:
        ui.navigate.to("/ergebnis?tab=karte")
        return
    page = Page(session, schritt)
    app.storage.client["page"] = page
    page.build()


@ui.page("/ergebnis")
async def ergebnis(tab: str | None = None, tour: int | None = None, routen: str | None = None) -> None:
    base = base_data()
    if base is None:
        missing_workbook()
        return
    ResultsPage(session_for(app.storage.browser["id"], base)).build(tab, tour, routen)


@ui.page("/info")
async def info(tab: str | None = None, k: str | None = None) -> None:
    base = base_data()
    if base is None:
        missing_workbook()
        return
    InfoPage(session_for(app.storage.browser["id"], base)).build(tab, k)


@ui.page("/analyse")
def analyse() -> None:
    """Frühere Seite Analyse: leitet auf Ergebnis weiter (Links in README und Präsentation)."""
    ui.navigate.to("/ergebnis")


@ui.page("/vorschau")
def vorschau() -> None:
    preview_page()


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv()  # GEMINI_API_KEY only from the local .env file
    ui.run(
        title=f"{BRAND.lower()} · Transportplanung",
        favicon=FAVICON,
        host=os.environ.get("TK_HOST", "127.0.0.1"),
        port=int(os.environ.get("TK_PORT", "8080")),
        reload=False,
        show=False,
        language="de",
        # Signs the browser id cookie only; sessions live in memory, so a fresh secret per start is enough.
        storage_secret=os.environ.get("TK_STORAGE_SECRET") or secrets.token_hex(16),
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()

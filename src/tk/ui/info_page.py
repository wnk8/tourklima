"""Seite So funktioniert's (/info): alle Erklärungen. Ablauf, Funktionen, Methodik mit Fragen, Kennzahlen,
Annahmen und Quellen, Prüfungen, Sensitivität, Assistent-Protokoll.

Zeigt denselben Stand wie Rechnen und Ergebnis (Sitzung je Browser). Tab per
``?tab=ablauf|funktionen|methodik|erklaerung|annahmen|pruefungen|sensitivitaet|agent``, Kennzahl per ``?k=``.
"""

from __future__ import annotations

from typing import Any

from nicegui import run, ui

from tk.excelfn import general_text
from tk.explain import SPEC, explain
from tk.models import Result
from tk.scenarios import calculate, parse_change, sensitivity_row, with_changes
from tk.ui import components
from tk.ui import format as fmt
from tk.ui.agent_panel import render_trace
from tk.ui.landing_page import credits
from tk.ui.layout import end, nav, page_head
from tk.ui.morris_panel import MorrisPanel
from tk.ui.state import Session, reference, snapshot
from tk.ui.theme import apply_theme

TABS = {
    "ablauf": "Ablauf",
    "funktionen": "Funktionen",
    "methodik": "Methodik und Fragen",
    "erklaerung": "Kennzahlen erklärt",
    "annahmen": "Annahmen und Quellen",
    "pruefungen": "Prüfungen",
    "sensitivitaet": "Sensitivität",
    "agent": "Assistent-Protokoll",
}
"""Tabs der Seite So funktioniert's; der Schlüssel ist der Wert für ``?tab=``."""

STEPS = (
    ("Sendungen erfassen", "Der Planer ist eine Seite mit vier Abschnitten; die Linie links zeigt, wie weit du bist, "
     "und der nächste offene Abschnitt ist hervorgehoben. Im ersten Abschnitt Beispieldaten laden, eine CSV- oder "
     "XLSX-Datei hochladen, Zeilen aus Excel einfügen, eine Sendung im Formular eingeben oder sie in eigenen Worten "
     "beschreiben. Jede Zeile wird sofort geprüft.",
     "Planer öffnen", "/rechnen?schritt=1"),
    ("Prüfen", "Der Planer zeigt, wie viele Sendungen gültig sind, und listet fehlerhafte Zeilen mit der Meldung "
     "aus Spalte I der Excel. Fehlerhafte Zeilen rechnen nicht mit; sie lassen sich entfernen oder korrigieren.",
     "Zur Prüfung", "/rechnen?schritt=2"),
    ("Regeln festlegen", "Bahn-Mindestdistanz, Kostentoleranz und Zusatzlaufzeit der Bahn stehen vorne, die übrigen "
     "Parameter unter Weitere Regeln. Jeder Wert startet mit dem Standard aus Assumptions.",
     "Regeln ansehen", "/rechnen?schritt=3"),
    ("Ergebnis vergleichen", "Nach den Regeln öffnet der Planer das Ergebnis: Kernzahl, Kennzahlen gegen den Einzelversand, "
     "Karte, Touren, Straßenrouten, Szenarien und die Tabelle je Sendung; von dort geht der Export zurück in die Excel.", "Ergebnis ansehen",
     "/ergebnis"),
)  # fmt: skip
"""Ablauf: Titel, Text, Linktext, Ziel."""

FEATURES = (
    ("M2 Bündelung", "Next-Fit je Tag und Startort fasst Sendungen zu Sammeltouren. Es fährt das kleinste "
     "Fahrzeug, in das Gewicht und Paletten passen.", "Touren ansehen", "/ergebnis?tab=touren"),
    ("M3 Bahnverlagerung", "Ab der Mindestdistanz A01 prüft M3 die Bahn mit Vor- und Nachlauf. Verlagert wird "
     "nur, was Laufzeit und Kostengrenze einhält.", "Szenarien vergleichen", "/ergebnis?tab=szenarien"),
    ("Karte und Routenvergleich", "Vorher und Nachher auf einer Karte, je Relation mit Fahrzeugwahl. Eigene "
     "Bündel nach Tag oder Zeitfenster bilden.", "Karte öffnen", "/ergebnis?tab=karte"),
    ("Nachvollziehbar", "Jede Kennzahl mit Formel, Annahmen, Datenquelle und Systemgrenze. Prüfungen "
     "gleichen jede Zahl mit der Excel v11 ab.", "Prüfungen ansehen", "/info?tab=pruefungen"),
    ("Sensitivität", "Das Morris-Screening zeigt, welche Annahme CO₂e, Kosten und Servicegrad am "
     "stärksten bewegt.", "Sensitivität ansehen", "/info?tab=sensitivitaet"),
    ("Freitext-Assistent", "Sendungen in eigenen Worten beschreiben. Der Assistent legt sie an, gerechnet "
     "wird ausschließlich im Rechenkern.", "Assistent nutzen", "/rechnen?schritt=1"),
)  # fmt: skip
"""Funktionen: Titel, Text, Linktext, Ziel."""

METHOD = (
    "Emissionen nach GLEC Framework, ISO 14083 und DIN EN 16258. Distanz aus Eingabe, Relationstabelle oder "
    "Luftlinie × Straßenfaktor I01. Fehlende Daten erscheinen als nicht berechenbar, nie als geschätzter Wert."
)

FAQ = (
    ("Was bedeutet die Linienbreite auf der Karte?",
     "Die Breite zeigt die Lkw-km je Relation, links und rechts auf derselben Skala. Bahnlinien sind gestrichelt; "
     "ihre Breite zeigt die verlagerten Lkw-km. Alle Linien sind Luftlinien zwischen PLZ-Schwerpunkten, also schematisch."),
    ("Warum rechnet die App mit Luftlinie statt Straßen-km?",
     "Wie die Excel: Luftlinie × I01 (Straßenfaktor). Der Tab Straße zeigt echte Lkw-Routen von OpenRouteService "
     "daneben. Im Planer unter Weitere Regeln lässt sich die Variante Straßen-km einschalten; die Referenzwerte "
     "der Excel gelten dann nicht."),
    ("In welcher Reihenfolge fährt eine Sammeltour ihre Stopps?",
     "Die Reihenfolge auf der Karte dient nur der Darstellung (nächster Nachbar). Gerechnet wird mit der längsten "
     "Distanz der Tour und dem Umwegzuschlag A10 je zusätzlichem Stopp. Gebündelte Touren stehen in der Liste vorne."),
    ("Warum kosten M2 und M3 gleich viel?",
     "Mit A07 = 0 kostet die Bahn so viel wie der Lkw-Einzelversand der Sendung, und M2 führt die Bahn-Sendungen "
     "mit genau diesen Einzelkosten. Dann sind die Gesamtkosten beider Szenarien gleich."),
    ("Was macht der Assistent mit meiner Beschreibung?",
     "Er übernimmt nur Werte, die in der Beschreibung genannt sind, ruft den Rechenkern auf und nennt nur Zahlen "
     "aus dessen Ausgaben. Jede andere Zahl wird verworfen; eine Aufforderung zum Schätzen lehnt er ab. Jeder "
     "Werkzeugaufruf steht im Assistent-Protokoll."),
    ("Welche Spalten braucht eine Datei?",
     "Die Spalten A bis H wie im Blatt Input: Datum, Start, Ziel, Gewicht kg, Sendungs-ID, Entfernung km, "
     "Paletten, Fracht €. Die Kopfzeile ist optional, CSV mit Semikolon."),
    ("Was heißt Servicegrad?",
     "Servicegrad = 1 − Anteil der Bahn-Sendungen mit Zusatzlaufzeit. Die Bahn braucht länger, deshalb sinkt der "
     "Servicegrad, wenn M3 mehr verlagert."),
)  # fmt: skip
"""Fragen und Antworten (Muster typeui faq): Erklärungen, die auf Planer und Ergebnis nicht stehen."""


class InfoPage:
    """Eine Sitzung der Seite So funktioniert's."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self.explain_key = "co2_fzgkm"

    def build(self, tab: str | None, key: str | None) -> None:
        apply_theme()
        nav("/info")
        if key in SPEC:
            self.explain_key = key
        with ui.column().classes("tk-page w-full"):
            page_head("So rechnet TourKlima")
            with ui.element("div").classes("tk-docs tk-reveal").style("--delay:100ms"):
                with ui.tabs().props('vertical dense no-caps aria-label="Themen"') as tabs:
                    handles = {k: ui.tab(k, label) for k, label in TABS.items()}
                start = handles.get(tab or "", handles["ablauf"])
                with (
                    ui.tab_panels(tabs, value=start).classes("w-full bg-transparent").props("animated=false")
                ):
                    with ui.tab_panel(handles["ablauf"]):
                        self._cards(STEPS, numbered=True)
                    with ui.tab_panel(handles["funktionen"]):
                        self._cards(FEATURES, numbered=False)
                    with ui.tab_panel(handles["methodik"]):
                        self._method()
                    with ui.tab_panel(handles["erklaerung"]):
                        self.explain_box = ui.column().classes("w-full gap-2")
                    with ui.tab_panel(handles["annahmen"]):
                        self.assumption_box = ui.column().classes("w-full gap-2")
                        if credits():
                            with (
                                ui.column()
                                .classes("w-full gap-2")
                                .props('id="bildnachweise"')
                                .style("margin-top:48px")
                            ):
                                ui.label("Bildnachweise").classes("tk-title")
                                for line in credits():
                                    ui.label(line).classes("tk-help")
                    with ui.tab_panel(handles["pruefungen"]):
                        self.check_box = ui.column().classes("w-full gap-2")
                    with ui.tab_panel(handles["sensitivitaet"]):
                        self.sens_box = ui.column().classes("w-full gap-3")
                    with ui.tab_panel(handles["agent"]):
                        self.trace_box = ui.column().classes("w-full gap-2")
            end(self.s)
        self.refresh_all()

    @staticmethod
    def _cards(items: tuple[tuple[str, str, str, str], ...], numbered: bool) -> None:
        # Order shows by position; an ordered list carries it for assistive tech, no 01/02 labels.
        with ui.element("ol" if numbered else "div").classes("tk-cols"):
            for title, text, link, href in items:
                with ui.element("li" if numbered else "div").classes("tk-col"):
                    ui.label(title).classes("tk-col-title")
                    ui.label(text).classes("tk-col-text")
                    ui.link(link, href).classes("tk-link")

    @staticmethod
    def _method() -> None:
        with ui.column().classes("w-full gap-6"):
            ui.label(METHOD).classes("tk-prose")
            ui.link("Annahmen und Quellen ansehen", "/info?tab=annahmen").classes("tk-link")
            ui.label("Häufige Fragen").classes("tk-title")
            with ui.column().classes("w-full gap-0"):
                for question, answer in FAQ:
                    with (
                        ui.expansion(question).classes("w-full").style("border-bottom:1px solid var(--line)")
                    ):
                        ui.label(answer).classes("tk-prose").style("padding:0 4px 16px")

    def refresh_all(self) -> None:
        r = self.s.result
        if r is None:
            return
        self._explanation(r)
        self._assumptions()
        self._checks(r)
        self.sens_box.clear()
        with self.sens_box:
            self._sensitivity()
        render_trace(self.s, self.trace_box)

    def _assumptions(self) -> None:
        """Alle Parameter aus Assumptions mit aktuellem Wert, Einheit, Typ, Quelle und Zelle."""
        p = self.s.params
        rows: list[dict[str, Any]] = []
        for field, meta in p.meta.items():
            if "[" in field:
                name, idx = field[:-1].split("[")
                vehicle = p.vehicles[int(idx)]
                wert: Any = getattr(vehicle, name)
                label = f"{meta.name} ({vehicle.name})"
            else:
                wert, label = getattr(p, field), meta.name
            rows.append({
                "id": meta.id, "name": label,
                "wert": wert if isinstance(wert, str) else general_text(wert).replace(".", ","),
                "einheit": meta.unit, "typ": meta.typ, "quelle": meta.quelle, "zelle": meta.zelle,
                "key": field,
            })  # fmt: skip
        self.assumption_box.clear()
        with self.assumption_box:
            changed = len(self.s.changes)
            ui.label(
                "Werte der aktuellen Rechnung. Abweichend von Assumptions: "
                + (f"{changed} Wert(e), geändert auf der Seite Rechnen." if changed else "keine.")
            ).classes("tk-label")
            ui.table(
                columns=[{"name": c, "label": lab, "field": c, "align": "left"} for c, lab in
                         [("id", "ID"), ("name", "Parameter"), ("wert", "Wert"), ("einheit", "Einheit"),
                          ("typ", "Typ"), ("quelle", "Quelle"), ("zelle", "Zelle")]],
                rows=rows, row_key="key", pagination={"rowsPerPage": 25},
            ).props("dense flat wrap-cells").classes("w-full")  # fmt: skip

    def _explanation(self, r: Result) -> None:
        self.explain_box.clear()
        with self.explain_box:
            options = {k: v["titel"] for k, v in SPEC.items()}
            content = ui.column().classes("w-full gap-2")

            def show(key: str) -> None:
                self.explain_key = key
                content.clear()
                with content:
                    explain_content(key, self.s, r)

            ui.select(
                options, value=self.explain_key, label="Kennzahl", on_change=lambda e: show(e.value)
            ).props("dense outlined").style("width:320px")
            show(self.explain_key)

    def _checks(self, r: Result) -> None:
        self.check_box.clear()
        with self.check_box:
            ok = r.gesamtstatus == "Alle Prüfungen bestanden"
            ui.label(f"Gesamtstatus: {r.gesamtstatus}").classes("tk-success" if ok else "tk-error")
            rows = [{"nr": c.nr, "name": c.name, "soll": fmt.number(c.soll, 2), "ist": fmt.number(c.ist, 2),
                     "diff": fmt.number(c.differenz, 6), "status": c.status, "text": c.beschreibung} for c in r.checks]  # fmt: skip
            ui.table(
                columns=[{"name": c, "label": lab, "field": c, "align": "right" if c in ("nr", "soll", "ist", "diff") else "left"}
                         for c, lab in [("nr", "Nr"), ("name", "Prüfung"), ("soll", "Soll"), ("ist", "Ist"),
                                        ("diff", "Differenz"), ("status", "Status"), ("text", "Was geprüft wird")]],
                rows=rows, row_key="nr", pagination={"rowsPerPage": 20},
            ).props("dense flat wrap-cells hide-bottom").classes("w-full")  # fmt: skip
            self._reference_compare(r)

    def _reference_compare(self, r: Result) -> None:
        ref = reference()
        ui.label("Referenzabgleich Python gegen Excel v11").classes("tk-section")
        if ref is None:
            components.empty_state("Referenz fehlt: make reference ausführen.")
            return
        if self.s.shipments != self.s.base.shipments or self.s.changes or self.s.road_km:
            components.note(
                "Abgleich nur für die Beispieldaten mit Parametern aus Assumptions. Beispieldaten laden und Parameter zurücksetzen."
            )
            return
        rows = []
        for name in ("Ist", "M2", "M3"):
            got = r.kpis[name].model_dump()
            for key, want in ref["kennzahlen"][name].items():
                if want is None:
                    continue
                dev = 0.0 if want == got[key] else abs(got[key] / want - 1) if want else abs(got[key])
                rows.append({"k": f"{name} {key}", "excel": general_text(want), "py": general_text(got[key]),
                             "dev": f"{dev:.1e}", "ok": "bestanden" if dev <= 1e-9 else "Abweichung"})  # fmt: skip
        ui.table(
            columns=[{"name": c, "label": lab, "field": c, "align": "left" if c in ("k", "ok") else "right"}
                     for c, lab in [("k", "Kennzahl"), ("excel", "Excel"), ("py", "Python"), ("dev", "rel. Abweichung"), ("ok", "Ergebnis (≤ 1e-9)")]],
            rows=rows, row_key="k", pagination={"rowsPerPage": 30},
        ).props("dense flat hide-bottom").classes("w-full")  # fmt: skip

    def _sensitivity(self) -> None:
        snap = snapshot()
        ui.label("Sensitivität").classes("tk-section")
        if snap is None:
            components.empty_state("Snapshot fehlt: make reference ausführen.")
            return
        ui.label(
            "Momentaufnahme der Excel für die Beispieldaten, je Zeile ein Parameter. "
            "Python rechnet jede Zeile mit dem Kern nach."
        ).classes("tk-label")
        box = ui.column().classes("w-full")

        def render(py: dict[int, dict[str, float | int]] | None) -> None:
            box.clear()
            rows = []
            for scen in snap["szenarien"]:
                row = {
                    "s": scen["szenario"], "p": scen["parameter"],
                    "m2": fmt.percent(scen["delta_co2_m2"], 1), "m3": fmt.percent(scen["delta_co2_m3_fzgkm"], 1),
                    "k": fmt.percent(scen["delta_kosten_m3"], 1), "b": scen["bahn_sendungen"],
                    "t": scen["touren_gebuendelt"], "km": fmt.percent(scen["delta_lkw_km_m3"], 1), "py": "",
                }  # fmt: skip
                if py is not None:
                    got = py[scen["zeile"]]
                    worst = max(abs(float(got[k]) - float(scen[k])) for k in got)
                    row["py"] = f"{worst:.1e}"
                rows.append(row)
            cols = [("s", "Szenario"), ("p", "Parameter"), ("m2", "Δ CO₂e M2"), ("m3", "Δ CO₂e M3"),
                    ("k", "Δ Kosten M3"), ("b", "Bahn"), ("t", "gebündelte Touren"), ("km", "Δ Lkw-km M3"),
                    ("py", "max. Abweichung Python")]  # fmt: skip
            with box:
                ui.table(
                    columns=[{"name": c, "label": lab, "field": c, "align": "left" if c in ("s", "p") else "right"}
                             for c, lab in cols],
                    rows=rows, row_key="s",
                ).props("dense flat hide-bottom").classes("w-full")  # fmt: skip

        async def recompute() -> None:
            if self.s.shipments != self.s.base.shipments:
                ui.notify("Nachrechnung nur mit den Beispieldaten der Excel möglich.", type="warning")
                return

            def work() -> dict[int, dict[str, float | int]]:
                base = self.s.base.model
                return {
                    scen["zeile"]: sensitivity_row(calculate(self.s.base.shipments, with_changes(base, parse_change(scen["parameter"]))))
                    for scen in snap["szenarien"]
                }  # fmt: skip

            render(await run.io_bound(work))

        ui.button("Mit Python nachrechnen", on_click=recompute).props("outline no-caps color=dark")
        render(None)
        ui.separator().classes("my-4")
        MorrisPanel(self.s)


def explain_content(key: str, s: Session, r: Result) -> None:
    """Erklärung einer Kennzahl: Formel, Werte, Parameter, Quelle, Systemgrenze, Verifikation."""
    ref = reference() if s.shipments == s.base.shipments and not s.changes and not s.road_km else None
    e = explain(key, s.params, r, ref)  # type: ignore[arg-type]
    ui.label(f"{e.kennzahl} ({e.einheit})").classes("tk-section")
    ui.markdown(f"$$ {e.formel} $$", extras=["latex"])
    ui.label(e.beschreibung)
    ui.label(
        "Werte: "
        + ", ".join(f"{n}: {fmt.number(v, 2) if isinstance(v, float) else v}" for n, v in e.werte.items())
    ).classes("tk-num")
    ui.label(f"Formelregister: {e.formelregister} (Assumptions K2)").classes("tk-label")
    ui.label(f"Datenquelle: {e.datenquelle}").classes("tk-label")
    ui.label(f"Systemgrenze: {e.systemgrenze}").classes("tk-label")
    ui.label(f"Verifikation: {e.verifikation}").classes("tk-note")
    if e.parameter:
        ui.table(
            columns=[{"name": c, "label": lab, "field": c, "align": "left"} for c, lab in
                     [("id", "ID"), ("name", "Parameter"), ("wert", "Wert"), ("einheit", "Einheit"), ("typ", "Typ"), ("quelle", "Quelle")]],
            rows=[{**p.model_dump(), "wert": p.wert if isinstance(p.wert, str) else general_text(p.wert).replace(".", ",")} for p in e.parameter], row_key="name",
        ).props("dense flat hide-bottom wrap-cells").classes("w-full")  # fmt: skip

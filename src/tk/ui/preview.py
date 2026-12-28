"""Vorschauseite des Design-Systems (/vorschau): Tokens, Schrift, Komponenten und Zustände.

Gegenstück zu ``docs/design-system/preview`` (open-design warm-editorial) im NiceGUI-Kontext. Zahlen
stammen aus dem Rechenkern mit den Beispieldaten der Excel-Mappe. Fehlt die Mappe, zeigt die Seite den
leeren Zustand statt erfundener Werte.
"""

from __future__ import annotations

from nicegui import ui

from tk.ui import components
from tk.ui import format as fmt
from tk.ui.brand import BRAND
from tk.ui.journey import Journey, stage_states
from tk.ui.layout import WIZARD_STEPS, nav, page_head
from tk.ui.state import base_data
from tk.ui.theme import MAP_LINES, STATUS_STYLES, TOKENS, ScenarioToggle, apply_theme, status_chip


def _heading(text: str) -> None:
    ui.label(text).classes("tk-group").style("margin-top:32px")


def preview_page() -> None:
    apply_theme()
    nav("/vorschau")
    with ui.column().classes("tk-page w-full gap-4"):
        page_head(f"Design-System {BRAND}")

        _heading("Farbtokens")
        with ui.row().classes("gap-3 flex-wrap"):
            for name, value in TOKENS.items():
                with (
                    ui.element("div").classes("tk-card flex flex-col gap-1").style("width:150px;padding:12px")
                ):
                    ui.element("div").style(
                        f"height:36px;border-radius:var(--radius-sm);background:{value};box-shadow:var(--elev-ring)"
                    )
                    ui.label(f"--{name}").classes("tk-label")
                    ui.label(value).classes("tk-num").style("font-size:var(--text-xs)")

        _heading("Kartenlinien")
        with ui.row().classes("gap-6 flex-wrap"):
            labels = {
                "ist": "Ist, Einzelversand", "lkw": "Plan, Lkw", "bahn": "Plan, Bahn", "luft": "Luftlinie",
                "strasse": "Straßenroute", "auswahl": "Auswahl",
            }  # fmt: skip
            for key, (color, dash) in MAP_LINES.items():
                with ui.row().classes("items-center gap-2"):
                    ui.html(
                        f'<svg width="48" height="10" aria-hidden="true"><line x1="0" y1="5" x2="48" y2="5" '
                        f'stroke="{color}" stroke-width="4" stroke-dasharray="{dash}"/></svg>'
                    )
                    ui.label(labels[key])

        _heading("Schrift")
        with ui.element("div").classes("tk-card flex flex-col gap-3"):
            ui.label("Weniger Fahrten.").classes("tk-land-title")
            ui.label("Woher kommen deine Sendungen?").classes("tk-stage-title")
            ui.label("Kartentitel").classes("tk-col-title")
            ui.label("Fließtext 17 px in Inter, Zeilenhöhe 1,62.").classes("tk-prose")
            ui.label("Beschriftung 13 px").classes("tk-label")
            ui.label("306.924 kg").classes("tk-stat-value")

        _heading("Schaltflächen")
        with ui.row().classes("items-center gap-3 flex-wrap"):
            ui.button("Weiter", on_click=lambda: None).props(
                "unelevated no-caps color=primary text-color=ink"
            ).classes("tk-cta tk-btn-lg")
            ui.button("Zurück", on_click=lambda: None).props("outline no-caps color=dark").classes("tk-back")
            ui.button("Gesperrt", on_click=lambda: None).props(
                "unelevated no-caps color=primary text-color=ink"
            ).set_enabled(False)
            ui.button("Rechnet", on_click=lambda: None).props(
                "unelevated no-caps color=primary text-color=ink aria-busy=true"
            ).classes("tk-cta is-loading")
            ui.link("Textlink", "/vorschau").classes("tk-link")

        _heading("Auswahlkarten")
        with ui.element("div").classes("tk-choices"):
            components.choice_card("Beispieldaten", "Ausgewählt", True, lambda: None)
            components.choice_card("Datei oder Excel", "Nicht ausgewählt", False, lambda: None)

        _heading("Umschalter und Status")
        with ui.row().classes("items-center gap-4 flex-wrap"):
            choice = ui.label("Auswahl: M3").classes("tk-label")
            ScenarioToggle("M3", lambda k: choice.set_text(f"Auswahl: {k}"))
            for status in STATUS_STYLES:
                status_chip(status)

        _heading("Felder")
        with ui.element("div").classes("tk-grid-3"):
            box, _, _ = components.number_field("Bahn ab", "km", "Standard: 500 km", value=500)
            box.classes("tk-rule")
            box, _, _ = components.number_field(
                "Auslastungsschwelle", "%", "Geändert, Standard: 50 %", value=40, maximum=100
            )
            box.classes("tk-field--changed")
            _, num, _ = components.number_field("Gewicht", "kg", "", minimum=0, placeholder="z. B. 800")
            num.set_value(-5)
            num.validate()

        _heading("Kennzahlen")
        sample = base_data()
        if sample is None:
            components.empty_state("Keine Beispieldaten: Die Excel-Mappe liegt nicht in data/excel.")
        else:
            m3, ist = sample.result.kpis["M3"], sample.result.kpis["Ist"]
            with ui.element("div").classes("tk-stats"):
                components.kpi_stat(
                    "CO₂e", fmt.with_unit(m3.co2_fzgkm_kg, "kg"), m3.delta_co2_fzgkm,
                    f"Ist: {fmt.with_unit(ist.co2_fzgkm_kg, 'kg')}", "mint", "/info?tab=erklaerung&k=co2_fzgkm",
                )  # fmt: skip
                components.kpi_stat("Kosten", fmt.with_unit(m3.kosten_eur, "€"), m3.delta_kosten, None, "sky")
                components.kpi_stat("Lkw-km", fmt.with_unit(m3.lkw_km, "km"), m3.delta_lkw_km, None, "peach")
                components.kpi_stat(
                    "Servicegrad", fmt.percent(m3.servicegrad, 1, False), None, None, "lavender"
                )

        _heading("Ablauf des Planers")
        journey = Journey([(n, label) for n, label, _ in WIZARD_STEPS], lambda n: None, level=2)
        journey.root.style("min-height:0")
        body, actions = journey.stage(2, "Titel des offenen Schritts")
        with body:
            ui.label("Inhalt des Schritts")
        with actions:
            ui.button("Weiter", on_click=lambda: None).props(
                "unelevated no-caps color=primary text-color=ink"
            ).classes("tk-cta tk-btn-lg")
        journey.meta[1].set_text("2.266 Sendungen")
        journey.apply(stage_states(1, {1}, steps=len(WIZARD_STEPS)), open_all=True)

        _heading("Zustände")
        with ui.element("div").classes("tk-grid-2"):
            components.empty_state("Noch keine Sendungen.", "Beispieldaten laden", lambda: None)
            components.loading_state("Rechnet Szenarien")
            components.error_state(
                "Zeile 3: Ziel nicht gefunden",
                "PLZ des Ziels eintragen oder Entfernung in km angeben.",
            )
            components.success_state("2.266 Sendungen gerechnet, alle Prüfungen bestanden.")
            components.note("A01 Bahn-Mindestdistanz ist eine Setzung der Gruppe ohne Quelle.")

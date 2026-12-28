"""Ergebnis im Überblick: Kernzahl mit Szenario-Umschalter und Status, darunter die vier Kennzahlkarten.

Gemeinsam genutzt vom Planer (Schritt 04) und der Seite Ergebnis. Alle Zahlen aus ``tk``.
"""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from tk.models import Result
from tk.ui import components
from tk.ui import format as fmt
from tk.ui.layout import scenario_controls
from tk.ui.state import Session
from tk.ui.theme import status_chip

CO2E = ' CO<span class="tk-sub2">2</span>e'


class ResultHead:
    """Kernzahl (CO₂e gegen Ist), Nachsatz, Szenario-Umschalter und Status-Chip."""

    def __init__(
        self,
        session: Session,
        on_scenario: Callable[[str], object],
        kicker: str | None = None,
        tag: str = "h1",
    ) -> None:
        self.s = session
        with ui.element("div").classes("tk-result-head"):
            with ui.element("div"):
                if kicker:
                    ui.label(kicker).classes("tk-kicker")
                with ui.element(tag).classes("tk-result-big").style("margin-top:12px" if kicker else ""):
                    self.value = ui.label("").classes("inline tk-mark")
                    self.unit = ui.html("").classes("inline")
                self.sub = ui.label("").classes("tk-result-sub")
            with ui.element("div").classes("tk-toolbar").props('role="toolbar" aria-label="Szenario"'):
                self.status_box = scenario_controls(session, on_scenario)

    def update(self, r: Result) -> None:
        self.status_box.clear()
        with self.status_box:
            status_chip(r.status)
        k, ist = r.kpis[self.s.scenario], r.kpis["Ist"]
        if r.n_valid == 0:
            self.value.set_text("Keine Sendungen")
            self.unit.set_content("")
            self.sub.set_text("")
        elif self.s.scenario != "Ist":
            self.value.set_text(fmt.percent(k.delta_co2_fzgkm, 1))
            self.unit.set_content(CO2E)
            self.sub.set_text(
                f"{fmt.with_unit(k.co2_fzgkm_kg, 'kg')} statt {fmt.with_unit(ist.co2_fzgkm_kg, 'kg')}"
            )
        else:
            self.value.set_text(fmt.with_unit(ist.co2_fzgkm_kg, "kg"))
            self.unit.set_content(CO2E)
            self.sub.set_text(f"{fmt.number(r.n_valid)} Sendungen einzeln gefahren")


def kpi_cards(box: ui.element, session: Session, r: Result) -> None:
    """Vier Kennzahlkarten mit Delta gegen Ist und Link zur Herleitung; ohne Sendung ein leerer Zustand."""
    plan = session.scenario != "Ist"
    k, ist = r.kpis[session.scenario], r.kpis["Ist"]
    box.clear()
    with box:
        if r.n_valid == 0:
            with ui.element("div").classes("tk-empty").style("grid-column:1 / -1"):
                ui.label("Noch keine gültigen Sendungen.").classes("tk-section")
                ui.button("Sendungen erfassen", on_click=lambda: ui.navigate.to("/rechnen?schritt=1")).props(
                    "unelevated no-caps color=primary text-color=ink"
                ).classes("tk-cta")
            return
        tiles = [
            ("CO₂e", k.co2_fzgkm_kg, k.delta_co2_fzgkm, "kg", "co2_fzgkm", ist.co2_fzgkm_kg, "mint"),
            ("Kosten", k.kosten_eur, k.delta_kosten, "€", "kosten", ist.kosten_eur, "sky"),
            ("Lkw-km", k.lkw_km, k.delta_lkw_km, "km", "lkw_km", ist.lkw_km, "peach"),
        ]
        for label, value, delta, unit, key, base, tone in tiles:
            components.kpi_stat(
                label, fmt.with_unit(value, unit), delta if plan else None,
                f"Ist: {fmt.with_unit(base, unit)}" if plan else None, tone,
                explain_href=f"/info?tab=erklaerung&k={key}",
            )  # fmt: skip
        components.kpi_stat(
            "Servicegrad", fmt.percent(k.servicegrad, 1, False), None,
            f"{fmt.number(k.bahn_sendungen)} per Bahn", "lavender",
            explain_href="/info?tab=erklaerung&k=servicegrad",
        )  # fmt: skip

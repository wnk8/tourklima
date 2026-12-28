"""Wiederverwendbare Bausteine der Oberfläche: Kennzahlenkachel und Zustände."""

from __future__ import annotations

import html
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from nicegui import ui

from tk.ui import format as fmt
from tk.ui.icons import icon


def kpi_tile(
    label: str,
    plan: float | None,
    ist: float | None,
    delta: float | None,
    unit: str,
    decimals: int = 0,
    on_explain: Callable[[], Any] | None = None,
    extra: str | None = None,
    delta_is_level: bool = False,
    delta_label: str = "gegen Ist",
    tone: str | None = None,
) -> None:
    """Kennzahlenkachel: Label, Wert Plan (28 px), darunter Delta als Chip und Ist-Wert.

    Reduktion in Akzentfarbe, Zunahme in der Farbe der Vergleichsbasis. Das Delta steht
    immer als Text mit Vorzeichen, Farbe ist nie die einzige Information.
    """
    surface = f"tk-kpi-tile tk-tone-{tone}" if tone else "tk-card"
    with ui.element("div").classes(f"{surface} flex flex-col gap-1 min-w-0"):
        ui.label(label).classes("tk-kpi-label" if tone else "tk-label")
        ui.label(fmt.with_unit(plan, unit, decimals) if unit != "%" else fmt.percent(plan, 1, False)).classes(
            "tk-kpi"
        )
        with ui.row().classes("items-center gap-2 flex-wrap"):
            if delta is not None:
                css = "down" if delta < 0 else "up" if delta > 0 else "flat"
                text = fmt.percent(delta) if not delta_is_level else fmt.percent(delta, 1, False)
                ui.label(f"{text} {delta_label}").classes(f"tk-delta-chip {css}")
            if ist is not None:
                ist_text = fmt.with_unit(ist, unit, decimals) if unit != "%" else fmt.percent(ist, 1, False)
                ui.label(f"Ist: {ist_text}").classes("tk-label")
        if extra:
            ui.label(extra).classes("tk-label")
        if on_explain:
            ui.button("Wie berechnet?", on_click=on_explain).props("flat dense no-caps").classes(
                "tk-link self-start"
            )


def empty_state(
    text: str, action_label: str | None = None, on_action: Callable[[], Any] | None = None
) -> None:
    """Leerer Zustand: eine klare Aktion."""
    with ui.element("div").classes("tk-card flex flex-col items-start gap-2"):
        ui.label(text)
        if action_label and on_action:
            ui.button(action_label, on_click=on_action).props(
                "unelevated no-caps color=primary text-color=ink"
            )


def loading_state(text: str) -> None:
    """Lädt: dezenter Fortschritt ohne Spinner."""
    with ui.element("div").classes("tk-card flex flex-col gap-2"):
        ui.label(text).classes("tk-label")
        with ui.element("div").classes("tk-progress"):
            ui.element("div")


def error_state(
    cause: str, next_step: str, action_label: str | None = None, on_action: Callable[[], Any] | None = None
) -> None:
    """Fehler: Ursache und nächster Schritt, auf Wunsch mit einer Aktion (etwa Rückgängig)."""
    with ui.element("div").classes("tk-error flex flex-col").props('role="alert"'):
        ui.label(cause).style("font-weight:600")
        ui.label(next_step)
        if action_label and on_action:
            ui.button(action_label, on_click=on_action).props("flat dense no-caps color=dark").classes(
                "self-start"
            )


def success_state(
    text: str, action_label: str | None = None, on_action: Callable[[], Any] | None = None
) -> None:
    """Erfolg: knappe Bestätigung, auf Wunsch mit einer Aktion (etwa Rückgängig)."""
    if not (action_label and on_action):
        ui.label(text).classes("tk-success").props('role="status"')
        return
    with (
        ui.element("div").classes("tk-success flex items-center justify-between gap-3").props('role="status"')
    ):
        ui.label(text)
        ui.button(action_label, on_click=on_action).props("flat dense no-caps color=dark")


def note(text: str) -> None:
    """Hinweis zu Annahmen."""
    ui.label(text).classes("tk-note")


def number_field(
    label: str,
    unit: str,
    help_text: str,
    tooltip: str | None = None,
    value: float | None = None,
    step: float = 1.0,
    minimum: float | None = None,
    maximum: float | None = None,
    on_change: Callable[..., Any] | None = None,
    field_id: str | None = None,
    placeholder: str = "",
) -> tuple[ui.element, ui.number, ui.label]:
    """Zahlenfeld: Beschriftung oben, Einheit im Feld, Hilfetext darunter.

    Gibt Container, Feld und Hilfelabel zurück, damit der Aufrufer Zustand und Text setzen kann.
    """
    with ui.element("div").classes("tk-field") as box:
        with ui.row().classes("tk-field-label gap-0 no-wrap items-baseline"):
            if field_id:
                ui.label(field_id).classes("tk-id")
            ui.label(label)
            if tooltip:
                ui.tooltip(tooltip).style("max-width:360px;font-size:var(--text-sm);white-space:pre-line")
        num = ui.number(
            value=value,
            step=step,
            min=minimum,
            max=maximum,
            format="%.6g",
            on_change=on_change,
            validation={bounds_text(minimum, maximum, unit): lambda v: in_bounds(v, minimum, maximum)},
        ).props(
            f'dense outlined hide-bottom-space suffix="{html.escape(unit)}" aria-label="{html.escape(label)}"'
        )
        num.classes("w-full")
        if placeholder:
            num.props(f'placeholder="{html.escape(placeholder)}"')
        hint = ui.label(help_text).classes("tk-help")
    return box, num, hint


def in_bounds(value: float | None, minimum: float | None, maximum: float | None) -> bool:
    """Leeres Feld gilt als gültig; sonst innerhalb der Grenzen."""
    if value is None:
        return True
    return (minimum is None or value >= minimum) and (maximum is None or value <= maximum)


def bounds_text(minimum: float | None, maximum: float | None, unit: str) -> str:
    """Fehlertext zur Feldgrenze, mit Ursache und erlaubtem Bereich."""

    def show(v: float) -> str:
        return fmt.with_unit(v, unit, 0 if float(v).is_integer() else 2)

    if minimum is not None and maximum is not None:
        return f"Wert zwischen {show(minimum)} und {show(maximum)} eingeben"
    if minimum is not None:
        return f"Wert ab {show(minimum)} eingeben"
    if maximum is not None:
        return f"Wert bis {show(maximum)} eingeben"
    return "Zahl eingeben"


def section(nr: int, title: str, anchor: str | None = None, delay: int = 0) -> tuple[ui.label, ui.element]:
    """Nummerierter Abschnitt: Haarlinie, links Nummer, Titel und kurzer Status, rechts der Inhalt.

    Gibt das Statuslabel (leer ausgeblendet) und die Inhaltsspalte zurück.
    """
    sec = ui.element("section").classes("tk-sec tk-reveal").style(f"--delay:{delay}ms")
    if anchor:
        sec.props(f'id="{anchor}"')
    with sec:
        with ui.element("div").classes("tk-sec-head"):
            with ui.element("h2").classes("tk-sec-title"):
                ui.label(f"{nr:02d}").classes("tk-sec-num")
                ui.label(title)
            status = ui.label("").classes("tk-step-status")
        body = ui.element("div").classes("tk-sec-body")
    return status, body


def kpi_stat(
    label: str,
    value: str,
    delta: float | None = None,
    meta: str | None = None,
    tone: str = "mint",
    explain_href: str | None = None,
    delta_label: str = "gegen Ist",
) -> None:
    """Kennzahlkarte: Label mit Tonpunkt, Zahl in Serif, Delta-Pille mit Vorzeichen, Zusatz, Link zur Herleitung."""
    with ui.element("div").classes(f"tk-stat tk-tone-{tone}"):
        ui.label(label).classes("tk-stat-label")
        ui.label(value).classes("tk-stat-value")
        if delta is not None or meta:
            with ui.element("div").classes("tk-stat-meta"):
                if delta is not None:
                    css = "down" if delta < 0 else "up" if delta > 0 else "flat"
                    ui.label(f"{fmt.percent(delta)} {delta_label}").classes(f"tk-delta-chip {css}")
                if meta:
                    ui.label(meta)
        if explain_href:
            ui.link("Herleitung", explain_href).classes("tk-link").props(f'aria-label="Herleitung {label}"')


def choice_card(
    title: str, meta: str, selected: bool, on_click: Callable[[], Any], symbol: str = "check"
) -> ui.element:
    """Auswahlkarte: ganze Fläche klickbar, Auswahl per aria-pressed (Navy-Fläche und Haken)."""
    card = (
        ui.element("button")
        .classes("tk-choice")
        .props(f'type="button" aria-pressed="{str(selected).lower()}"')
    )
    with card:
        ui.html(icon(symbol, "lg"), sanitize=False).classes("tk-choice-icon")
        ui.label(title).classes("tk-choice-title")
        if meta:
            ui.label(meta).classes("tk-choice-meta")
        ui.html(icon("check", "md"), sanitize=False).classes("tk-choice-on")
    card.on("click", lambda _e: on_click())
    return card


class Segment(ui.element):
    """Umschalter mit sich ausschließenden Optionen (``aria-pressed``).

    Der Browser markiert die gewählte Option sofort; Python zieht den Zustand danach nach.
    """

    PRESS = (
        "(e) => { for (const b of e.currentTarget.parentElement.children) "
        "b.setAttribute('aria-pressed', String(b === e.currentTarget)); emit(); }"
    )

    def __init__(
        self, options: dict[str, str], value: str, on_change: Callable[[str], Any], label: str
    ) -> None:
        super().__init__("div")
        self.classes("tk-segment").props(f'role="group" aria-label="{html.escape(label)}"')
        self.value = value
        self._on_change = on_change
        self._buttons: dict[str, ui.element] = {}
        with self:
            for key, text in options.items():
                button = ui.element("button").props(
                    f'type="button" aria-pressed="{str(key == value).lower()}"'
                )
                with button:
                    ui.label(text)
                button.on("click", lambda _e, k=key: self.set_value(k), js_handler=self.PRESS)
                self._buttons[key] = button

    def set_value(self, value: str) -> None:
        changed, self.value = value != self.value, value
        for key, button in self._buttons.items():
            button.props(f'aria-pressed="{str(key == value).lower()}"')
        if changed:
            self._on_change(value)


def icon_button(name: str, label: str, on_click: Callable[[], Any]) -> ui.element:
    """Kleine Schaltfläche nur mit Icon; die Beschriftung steht als Name und Kurzhinweis bereit."""
    button = ui.element("button").classes("tk-iconbtn")
    button.props(f'type="button" aria-label="{html.escape(label)}" title="{html.escape(label)}"')
    with button:
        ui.html(icon(name), sanitize=False)
    button.on("click", lambda _e: on_click())
    return button


@dataclass(frozen=True, slots=True)
class Col:
    """Tabellenspalte. ``decimals`` gesetzt: Zahl, rechtsbündig, nach Wert sortiert und deutsch formatiert."""

    name: str
    label: str
    decimals: int | None = None
    percent: bool = False
    date: bool = False


def data_table(
    cols: list[Col], rows: list[dict[str, Any]], key: str, per_page: int = 15, label: str = ""
) -> ui.table:
    """Sortierbare Tabelle auf Rohwerten: Zahlen und Daten (ISO) sortieren nach Wert, nicht nach ihrem Text.

    ``per_page=0`` zeigt alle Zeilen. Lange Tabellen scrollen im eigenen Rahmen, die Kopfzeile bleibt stehen.
    """

    def column(c: Col) -> dict[str, Any]:
        out: dict[str, Any] = {
            "name": c.name,
            "label": c.label,
            "field": c.name,
            "sortable": True,
            "align": "left" if c.decimals is None else "right",
        }
        if c.decimals is not None:
            digits = f"{{minimumFractionDigits: {c.decimals}, maximumFractionDigits: {c.decimals}}}"
            value, unit = ("v * 100", " + '\\u202f%'") if c.percent else ("v", "")
            out[":format"] = (
                f"v => v == null ? '' : ({value}).toLocaleString('de-DE', {digits}).replace('-', '\u2212'){unit}"
            )
        elif c.date:
            out[":format"] = "v => /^\\d{4}-\\d\\d-\\d\\d$/.test(v) ? v.split('-').reverse().join('.') : v"
        return out

    table = ui.table(
        columns=[column(c) for c in cols], rows=rows, row_key=key, pagination={"rowsPerPage": per_page}
    )
    hide = " hide-pagination" if per_page == 0 or len(rows) <= per_page else ""
    table.props(f"dense flat{hide}" + (f' aria-label="{html.escape(label)}"' if label else ""))
    return table.classes("w-full tk-table")

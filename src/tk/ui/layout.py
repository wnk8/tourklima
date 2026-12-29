"""Gemeinsame Teile aller Seiten: Marke, Kopfzeile, Stepper, Seitenkopf, Footer mit Attribution."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from nicegui import ui

from tk.ui import components
from tk.ui import format as fmt
from tk.ui.brand import BRAND, logo
from tk.ui.icons import icon
from tk.ui.state import Session
from tk.ui.theme import MODE_COOKIE, ScenarioToggle, apply_theme, mode
from tk.workbook import DEFAULT_WORKBOOK, MODEL_VERSION

CLAIM = "Transportplanung mit CO₂e-Bilanz"

SCENARIO_LABEL = {"Ist": "Ist (Einzelversand)", "M2": "M2 Bündelung", "M3": "M3 Bahn + Bündelung"}

ATTRIBUTION = (
    "© OpenStreetMap contributors (Kartendaten, ODbL)",
    "Postleitzahl- und Ortsdaten: GeoNames, geonames.org, CC BY 4.0",
    "Design: open-design warm-editorial (Apache 2.0), typeui (MIT)",
)

PAGES = (("/", "Start"), ("/rechnen", "Planer"), ("/info", "So funktioniert's"))
SHORT = {"/info": "Info"}
PAGE_ICONS = {"/": "house", "/rechnen": "route", "/info": "book"}
"""Kurze Beschriftung für schmale Bildschirme, damit alle Seiten in die Kopfzeile passen."""

"""Seiten in der Navigation: Pfad und Beschriftung."""

WIZARD_STEPS = (
    (1, "Sendungen", "/rechnen?schritt=1"),
    (2, "Regeln", "/rechnen?schritt=2"),
    (3, "Ergebnis", "/ergebnis"),
)
"""Ablauf: Nummer, Beschriftung, Ziel."""


def nav(active: str) -> None:
    """Kopfzeile aller Seiten: Sprunglink, Logo links, Seiten rechts; aktive Seite per aria-current.

    Unter 700 px steht die Seitenauswahl mit Icons am unteren Rand (nur CSS, dasselbe Element).
    """
    with ui.element("header").classes("tk-nav"), ui.element("div").classes("tk-nav-inner"):
        ui.link("Zum Inhalt springen", "#inhalt").classes("tk-skip")
        with ui.link(target="/").classes("tk-brand").props(f'aria-label="{BRAND}, Startseite"'):
            ui.html(logo())
        with ui.element("nav").classes("tk-pagenav").props('aria-label="Seiten"'):
            for href, text in PAGES:
                link = ui.link(target=href)
                if href == active:
                    link.props('aria-current="page"')
                with link:
                    ui.html(icon(PAGE_ICONS[href], "md"), sanitize=False).classes("tk-nav-icon")
                    ui.label(text).classes("tk-long" if href in SHORT else "")
                    if href in SHORT:
                        ui.label(SHORT[href]).classes("tk-short")
        # The server draws charts and maps in the chosen colours, so the switch reloads the page; inputs live in the session.
        light = mode() == "light"
        name = "Dunkle Ansicht" if light else "Helle Ansicht"
        ui.html(
            f'<button type="button" class="tk-mode" aria-label="{name}" title="{name}" onclick="document.cookie='
            f"'{MODE_COOKIE}={'dark' if light else 'light'};path=/;max-age=31536000;samesite=lax';location.reload()\">"
            f"{icon('moon' if light else 'sun', 'md')}</button>",
            sanitize=False,
        )


@contextmanager
def main_area() -> Iterator[None]:
    """Hauptinhalt und Ziel des Sprunglinks; die Fußzeile steht daneben, nicht darin."""
    # A plain box: NiceGUI already wraps every page in Quasar's <main>, a second one would be a duplicate landmark.
    with ui.element("div").classes("tk-main").props('id="inhalt" tabindex="-1"'):
        yield


class Stepper:
    """Stepper des Ablaufs: Sendungen, Regeln, Ergebnis.

    Steht auf der Seite Ergebnis. Erledigte Schritte tragen einen Haken und führen zum Abschnitt im Planer;
    ohne gültige Sendung sind die folgenden gesperrt.
    """

    def __init__(self, session: Session, active: int) -> None:
        self.s = session
        self.box = ui.element("nav").classes("tk-steps").props('aria-label="Ablauf"')
        self.update(active)

    def update(self, active: int) -> None:
        r = self.s.result
        n_valid = r.n_valid if r is not None else 0
        n_changed = len(self.s.changes)
        meta = {
            1: f"{fmt.number(n_valid)} gültig" if n_valid else "offen",
            2: "Standard" if n_changed == 0 else f"{n_changed} geändert",
            3: r.status if r is not None and n_valid and active == 3 else "",
        }
        self.box.clear()
        with self.box:
            for no, label, href in WIZARD_STEPS:
                if no > 1:
                    ui.element("span").classes("tk-step-sep").props('aria-hidden="true"')
                locked = no > 1 and n_valid == 0
                done = no < active and n_valid > 0
                classes = "tk-step" + (" is-done" if done else "")
                if locked:
                    item = ui.element("span").classes(classes).props('aria-disabled="true"')
                else:
                    item = ui.link(target=href).classes(classes)
                if no == active:
                    item.props('aria-current="step"')
                with item:
                    ui.html(icon("check", "sm", "erledigt") if done else str(no)).classes("tk-step-no")
                    ui.label(label).classes("tk-step-label")
                    if meta[no]:
                        ui.label(meta[no]).classes("tk-step-meta")


def page_head(title: str) -> ui.label:
    """Seitenkopf der Arbeitsseiten: ein Titel, ohne Kicker und ohne Erklärsatz. Gibt den Titel zurück."""
    with ui.element("div").classes("tk-head tk-reveal"), ui.element("h1").classes("tk-head-title"):
        label = ui.label(title)
    return label


def scenario_controls(session: Session, on_scenario: Callable[[str], object]) -> ui.element:
    """Szenario-Umschalter und Status. Gibt den Container des Status-Chips zurück."""
    ScenarioToggle(session.scenario, on_scenario)
    return ui.row().classes("items-center")


def end(session: Session, credits: bool = False) -> None:
    """Footer als eine ruhige Zeile: was das ist, Seiten, Datenstand; darunter Attribution und Link zu den Bildnachweisen."""
    with ui.element("footer").classes("tk-foot"):
        ui.label(CLAIM)
        with ui.element("nav").classes("tk-foot-links").props('aria-label="Fußzeile"'):
            for href, text in PAGES:
                ui.link(text, href)
            ui.link("Prüfungen", "/info?tab=pruefungen")
        ui.label(f"Rechenmodell Excel {MODEL_VERSION}, Seminar BLO513/WPML733").classes("tk-foot-end")
        with ui.element("div").classes("tk-foot-credits"):
            ui.label(" · ".join(ATTRIBUTION))
            if credits:
                ui.link("Bildnachweise", "/info?tab=annahmen#bildnachweise")


def missing_workbook(readable: bool = True) -> None:
    """Ohne Mappe rechnet nichts: Ursache und nächster Schritt statt einer leeren Seite."""
    apply_theme()
    if not readable:
        cause = f"Die Excel-Mappe lässt sich nicht lesen: data/excel/{DEFAULT_WORKBOOK.name}"
        with ui.column().classes("tk-page"):
            ui.html(logo()).classes("tk-title")
            components.error_state(cause, "Mappe aus der Abgabe neu kopieren und die Seite neu laden.")
        return
    with ui.column().classes("tk-page"):
        ui.html(logo()).classes("tk-title")
        components.error_state(
            f"Excel-Mappe nicht gefunden: data/excel/{DEFAULT_WORKBOOK.name}",
            "Mappe in den Ordner data/excel kopieren und die Seite neu laden (siehe README).",
        )

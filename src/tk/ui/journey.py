"""Ablauf des Planers: oben der Weg (Sendungen, Regeln, Ergebnis), darunter genau ein Schritt.

Zustände je Schritt: ``done`` (Haken, anklickbar), ``active`` (gerade offen) und ``locked`` (kommt noch). Ein Schritt
hat Titel, Inhalt und eine Aktionszeile, die am unteren Rand stehen bleibt. Beim Wechsel wandert der Fokus auf den
Titel. ``prefers-reduced-motion`` schaltet die Einblendung ab.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from nicegui import ui

from tk.ui.icons import icon

LOCKED, ACTIVE, DONE = "locked", "active", "done"


def stage_states(n_valid: int, done: set[int], steps: int = 4) -> dict[int, str]:
    """Zustand je Schritt: ohne gültige Sendung nur Schritt 1 offen; sonst ist der erste nicht erledigte aktiv."""
    if n_valid <= 0:
        return {n: ACTIVE if n == 1 else LOCKED for n in range(1, steps + 1)}
    states: dict[int, str] = {}
    active_seen = False
    for n in range(1, steps + 1):
        if active_seen:
            states[n] = LOCKED
        elif n in done:
            states[n] = DONE
        else:
            states[n] = ACTIVE
            active_seen = True
    return states


def reached(states: dict[int, str]) -> int:
    """Höchster offener Schritt: der, der gerade auf dem Bildschirm steht."""
    return max(n for n, state in states.items() if state != LOCKED)


class Journey:
    """Weg und Schritte. ``stage`` legt einen Schritt an, ``apply`` setzt Zustände und zeigt den aktiven."""

    def __init__(
        self, labels: Sequence[tuple[int, str]], on_pick: Callable[[int], object], level: int = 1
    ) -> None:
        self.level = level
        self.items: dict[int, ui.element] = {}
        self.numbers: dict[int, ui.html] = {}
        self.meta: dict[int, ui.label] = {}
        self.stages: dict[int, ui.element] = {}
        self.root = ui.element("div").classes("tk-journey")
        with self.root, ui.element("ol").classes("tk-way").props('aria-label="Ablauf"'):
            for n, label in labels:
                with ui.element("li"):
                    item = ui.element("button").props('type="button"')
                    item.on("click", lambda _, n=n: on_pick(n))
                    self.items[n] = item
                    with item:
                        self.numbers[n] = ui.html(str(n)).classes("tk-way-no")
                        ui.label(label)
                        self.meta[n] = ui.label("").classes("tk-way-meta")

    def stage(self, n: int, title: str) -> tuple[ui.element, ui.element]:
        """Schritt n mit Titel. Gibt Inhalt und Aktionszeile zurück."""
        with self.root:
            stage = ui.element("section").classes("tk-stage").props(f'aria-labelledby="schritt-{n}"')
            with stage:
                with (
                    ui.element("div").classes("tk-stage-head"),
                    ui.element(f"h{self.level}")
                    .classes("tk-stage-title")
                    .props(f'id="schritt-{n}" tabindex="-1"'),
                ):
                    ui.label(title)
                body = ui.element("div").classes("tk-stage-body")
                actions = ui.element("div").classes("tk-stage-actions")
        self.stages[n] = stage
        return body, actions

    def apply(self, states: dict[int, str], open_all: bool) -> None:
        """Zustände setzen; ``open_all`` macht auch kommende Schritte anklickbar (gültige Sendungen liegen vor)."""
        current = reached(states)
        for n, item in self.items.items():
            state = states.get(n, LOCKED)
            item.classes(remove="is-locked is-active is-done", add=f"is-{state}")
            item.props(
                'aria-current="step"' if n == current else "", remove="" if n == current else "aria-current"
            )
            item.props(
                "disabled" if n > current and not open_all else "",
                remove="disabled" if n <= current or open_all else "",
            )
            self.numbers[n].set_content(icon("check", "sm", "erledigt") if state == DONE else str(n))
        for n, stage in self.stages.items():
            stage.set_visibility(n == current)

    @staticmethod
    def focus(n: int) -> None:
        """Nach dem Wechsel: Seite nach oben, Fokus auf den Titel (Tastatur und Vorleseprogramme)."""
        ui.run_javascript(
            f"requestAnimationFrame(() => {{ window.scrollTo(0, 0); "
            f"document.getElementById('schritt-{n}')?.focus({{preventScroll: true}}); }})"
        )

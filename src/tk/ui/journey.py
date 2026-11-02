"""Begleitweg des Planers: nummerierte Abschnitte untereinander, links eine Linie, die sich beim Scrollen zeichnet.

Zustände je Abschnitt: ``locked`` (nur Nummer und Titel, Inhalt zugeklappt), ``active`` (der nächste offene Schritt) und
``done`` (Haken, bleibt bearbeitbar). Die Linie wächst mit der Scrollposition bis zur Bildschirmmitte, höchstens
bis zum Knoten des erreichten Schritts (``data-reached``). ``prefers-reduced-motion`` schaltet Übergang und
Puls ab, die Linie bleibt dann statisch.
"""

from __future__ import annotations

from nicegui import ui

from tk.ui.icons import icon

LOCKED, ACTIVE, DONE = "locked", "active", "done"

SCRIPT = """<script>
(() => {
  const update = () => document.querySelectorAll('.tk-journey').forEach((j) => {
    const rail = j.querySelector('.tk-rail'), fill = j.querySelector('.tk-rail-fill');
    const nodes = [...j.querySelectorAll('.tk-node')];
    if (!rail || !fill || nodes.length < 2) return;
    const box = j.getBoundingClientRect();
    const mid = (n) => { const r = n.getBoundingClientRect(); return r.top + r.height / 2 - box.top; };
    const top = mid(nodes[0]), bottom = mid(nodes[nodes.length - 1]);
    rail.style.top = top + 'px';
    rail.style.height = Math.max(0, bottom - top) + 'px';
    const reached = Math.min(Math.max(+(rail.dataset.reached || 1), 1), nodes.length);
    const limit = mid(nodes[reached - 1]) - top;
    const target = window.innerHeight * 0.55 - (box.top + top);
    fill.style.height = Math.max(0, Math.min(limit, target)) + 'px';
  });
  let queued = false;
  const tick = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; update(); }); } };
  window.addEventListener('scroll', tick, {passive: true});
  window.addEventListener('resize', tick);
  new MutationObserver(tick).observe(document.documentElement,
    {subtree: true, childList: true, attributes: true, attributeFilter: ['data-reached', 'class', 'style']});
  tick();
})();
</script>"""
"""Scroll, Größe und Zustandswechsel setzen Lage der Linie und Höhe der Füllung (je Frame höchstens einmal)."""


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
    """Höchster erreichbarer Schritt (bis dorthin zeichnet sich die Linie)."""
    return max(n for n, state in states.items() if state != LOCKED)


class Journey:
    """Abschnitte mit Knoten und Linie. ``stage`` legt einen Abschnitt an, ``apply`` setzt die Zustände."""

    def __init__(self) -> None:
        ui.add_head_html(SCRIPT)
        self.root = ui.element("div").classes("tk-journey")
        with self.root:
            self.rail = ui.element("div").classes("tk-rail").props('aria-hidden="true" data-reached="1"')
            with self.rail:
                ui.element("div").classes("tk-rail-fill")
            self.list = ui.element("ol").classes("tk-stages")
        self.stages: dict[int, ui.element] = {}
        self.nodes: dict[int, ui.html] = {}
        self.status: dict[int, ui.label] = {}

    def stage(self, n: int, title: str) -> tuple[ui.element, ui.element]:
        """Abschnitt n mit Knoten, Titel und Statuszeile. Gibt Inhalt und Aktionszeile zurück."""
        with self.list:
            item = ui.element("li").classes("tk-stage").props(f'id="schritt-{n}" data-step="{n}"')
            with item:
                with ui.element("span").classes("tk-node").props('aria-hidden="true"'):
                    self.nodes[n] = ui.html(str(n))
                with ui.element("div").classes("tk-stage-head"):
                    with ui.element("h2").classes("tk-stage-title"):
                        ui.label(title)
                    self.status[n] = ui.label("").classes("tk-stage-status")
                body = ui.element("div").classes("tk-stage-body")
                actions = ui.element("div").classes("tk-stage-actions")
        self.stages[n] = item
        return body, actions

    def apply(self, states: dict[int, str]) -> None:
        for n, item in self.stages.items():
            state = states.get(n, LOCKED)
            item.classes(remove="is-locked is-active is-done", add=f"is-{state}")
            # Locked steps collapse to number and title (CSS); they open once the previous step is done.
            if state == LOCKED:
                item.props('inert aria-disabled="true"')
            else:
                item.props(remove="inert aria-disabled")
            self.nodes[n].set_content(icon("check", "md", "erledigt") if state == DONE else str(n))
        self.rail.props(f'data-reached="{reached(states)}"')

    @staticmethod
    def scroll_to(n: int) -> None:
        ui.run_javascript(
            f"document.getElementById('schritt-{n}')?.scrollIntoView({{block: 'start', behavior: "
            "matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'})"
        )

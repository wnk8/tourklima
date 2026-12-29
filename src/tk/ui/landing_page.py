"""Startseite, bildschirmfüllend (Anregung: quantum-systems.com).

Aufbau: Kopfzeile auf dem Hero; Hero mit Titel, einem Satz, einer Aktion und der Szene aus ``landing_scene``; ein
Satz, der beim Scrollen aufleuchtet, mit den drei Szenarien nebeneinander; drei Schritte auf Weiß; eine Aktion für
eigene Sendungen; Fußzeile. Die Texte erklären das Vorgehen allgemein, nicht anhand der Beispieldaten; die Szene
zeigt ein ausgedachtes Netz. Ausführliche Erklärungen stehen auf /info.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from nicegui import ui

from tk.ui import landing_preview, landing_scene
from tk.ui.brand import BRAND
from tk.ui.icons import icon
from tk.ui.layout import end, main_area, nav
from tk.ui.state import Session
from tk.ui.theme import apply_theme
from tk.workbook import MODEL_VERSION

PHOTOS = Path(__file__).resolve().parents[1] / "assets" / "photos"

STANDARDS = ("GLEC Framework", "ISO 14083", "DIN EN 16258", f"Excel-Modell {MODEL_VERSION}")

STATEMENT = "Dieselben Sendungen, drei Pläne."

SCENARIOS = (
    ("Einzelversand", "Jede Sendung fährt allein. Das ist der Vergleichswert.", "Sechs Sendungen, sechs Fahrten"),
    ("Bündelung", "Gleicher Startort, gleicher Tag: eine gemeinsame Tour.", "Sechs Sendungen, eine Tour"),
    ("Bahn und Bündelung", "Lange Strecken übernimmt die Bahn, wenn Kosten und Laufzeit passen.",
     "Zwei per Bahn, vier in einer Tour"),
)  # fmt: skip
"""Die drei Szenarien: Name, Erklärung, kurzer allgemeiner Fall."""

PLACES = {
    "hub": ("Karlsruhe", 8.40, 49.01, "left"),
    "n0": ("Köln", 6.96, 50.94, "left"),
    "n1": ("Münster", 7.63, 51.96, "left"),
    "f0": ("Hamburg", 9.99, 53.55, "right"),
    "f1": ("Berlin", 13.40, 52.52, "right"),
    "n2": ("Leipzig", 12.37, 51.34, "right"),
    "n3": ("München", 11.58, 48.14, "right"),
    "term": ("Hannover", 9.73, 52.37, "left"),
}
"""Beispielorte der Bildfolge: Name, Länge, Breite, Seite der Beschriftung. Die sechs Sendungen sind ausgedacht."""

STEPS = (
    ("Sendungen laden", "Datei hochladen, Zeilen einfügen oder einzeln eingeben. Jede Zeile wird geprüft."),
    (
        "Regeln setzen",
        "Bahn ab welcher Distanz, wie viel Mehrkosten, wie viel Laufzeit. Standards sind gesetzt.",
    ),
    ("Ergebnis vergleichen", "CO₂e, Kosten, Lkw-Kilometer und Servicegrad je Plan, dazu Karte und Touren."),
)

E = html.escape


def credits() -> list[str]:
    """Bildnachweise der Fotos, die die Startseite zeigt; seit der Umstellung auf gezeichnete Grafik keine."""
    used: set[str] = set()
    path = PHOTOS / "credits.json"
    if not used or not path.is_file():
        return []
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [r["credit"] for r in rows if Path(r["file"]).name in used]


def scheme(kind: str) -> str:
    """Kleines Schema je Szenario: ein Startort, vier Ziele; Lkw durchgezogen, Bahn gestrichelt. Farben im CSS."""
    hub, dests = (34, 90), [(176, 30), (222, 68), (228, 116), (184, 152)]
    if kind == "ist":
        lines = "".join(
            f'<path class="is-trip" pathLength="1" d="M{hub[0]} {hub[1]} Q{(hub[0] + x) / 2} {(hub[1] + y) / 2 - 16} {x} {y}"/>'
            for x, y in dests
        )
    elif kind == "m2":
        points = " ".join(f"L{x} {y}" for x, y in dests)
        lines = f'<path class="is-tour" pathLength="1" d="M{hub[0]} {hub[1]} {points} Z"/>'
    else:
        dests = [(262, 48), (262, 132), (112, 34), (128, 150)]
        lines = (
            '<path class="is-rail" d="M34 90 H226"/>'
            '<path class="is-last" pathLength="1" d="M226 90 L262 48"/><path class="is-last" pathLength="1" d="M226 90 L262 132"/>'
            '<path class="is-tour" pathLength="1" d="M34 90 L112 34 L128 150 Z"/><circle class="is-stop" cx="226" cy="90" r="6"/>'
        )
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="4"/>' for x, y in dests)
    return (
        f'<svg class="lp-scheme" viewBox="0 0 296 180" aria-hidden="true">{lines}'
        f'<circle cx="{hub[0]}" cy="{hub[1]}" r="7"/>{dots}</svg>'
    )


class LandingPage:
    """Eine Sitzung der Startseite."""

    def __init__(self, session: Session) -> None:
        self.s = session

    def build(self) -> None:
        apply_theme()
        ui.add_css(CSS)
        ui.add_body_html(landing_scene.SCRIPT)
        ui.add_body_html(FLOW)
        nav("/")
        with ui.element("div").classes("lp"):
            with main_area():
                self._hero()
                ui.html(self._scenarios(), sanitize=False).classes("w-full")
                ui.html(self._preview(), sanitize=False).classes("w-full")
                ui.html(self._steps(), sanitize=False).classes("w-full")
                self._cta()
            with ui.element("div").classes("lp-edge"):
                end(self.s, credits=bool(credits()))

    # ---------- Erster Bildschirm ----------
    def _hero(self) -> None:
        with ui.element("section").classes("lp-frame lp-hero"):
            ui.html(landing_scene.markup(), sanitize=False).classes("lp-scene-box")
            with ui.element("div").classes("lp-hero-text"):
                ui.html(
                    '<span class="lp-line"><span>Muss das</span></span> '
                    '<span class="lp-line"><span>einzeln fahren?</span></span>',
                    tag="h1",
                    sanitize=False,
                ).classes("lp-h1")
                ui.html(
                    f"{BRAND} packt Sendungen zusammen, setzt lange Strecken auf die Bahn "
                    "und zeigt, was das spart und was es kostet.",
                    tag="p",
                    sanitize=False,
                ).classes("lp-lead tk-reveal").style("--delay:350ms")
                self.sample_btn = (
                    ui.button("Jetzt testen", on_click=self.start_sample)
                    .props("unelevated no-caps color=act text-color=ink")
                    .classes("lp-action is-plain tk-cta tk-reveal")
                    .style("--delay:480ms")
                )
            ui.html(
                '<button type="button" class="lp-pause" aria-label="Animation anhalten">'
                f"{icon('pause', 'md')}{icon('play', 'md')}</button>",
                sanitize=False,
            ).classes("lp-pause-box")

    # ---------- Die drei Szenarien: eine Karte, die sich beim Scrollen umbaut ----------
    @staticmethod
    def _scenarios() -> str:
        words = " ".join(f"<span>{E(word)}</span>" for word in STATEMENT.split())
        items = "".join(
            f'<li class="lp-plan"><h3 class="lp-h3">{E(name)}</h3><div class="lp-plan-more"><div><p>{E(text)}</p>'
            f'<p class="lp-plan-ex">{E(example)}</p></div></div></li>'
            for name, text, example in SCENARIOS
        )
        places = {
            key: [name, *landing_scene.project(lon, lat), side]
            for key, (name, lon, lat, side) in PLACES.items()
        }
        data = E(json.dumps(places, ensure_ascii=False))
        return (
            '<section class="lp-story" aria-labelledby="lp-plans-h"><div class="lp-frame lp-stage"><div class="lp-story-text">'
            f'<h2 id="lp-plans-h" class="lp-h2 lp-say">{words}</h2><ol class="lp-plans">{items}</ol></div>'
            '<canvas class="lp-morph" role="img" aria-label="Ab Karlsruhe: Sechs Einzelfahrten werden zu einer Tour, '
            f'danach übernimmt die Bahn die langen Strecken nach Hamburg und Berlin" data-places="{data}"></canvas>'
            f'<button type="button" class="lp-pause lp-pause-map" aria-label="Fahrten anhalten">{icon("pause", "md")}{icon("play", "md")}</button>'
            "</div></section>"
        )

    # ---------- Vorschau des Dashboards ----------
    def _preview(self) -> str:
        return (
            '<section class="lp-frame lp-show" aria-labelledby="lp-show-h"><h2 id="lp-show-h" class="lp-h2">Das Ergebnis auf einen Blick</h2>'
            f'<div class="lp-tilt">{landing_preview.markup(self.s.base.result)}</div></section>'
        )

    # ---------- Drei Schritte ----------
    @staticmethod
    def _steps() -> str:
        items = "".join(
            f'<li class="lp-step"><span class="lp-step-no" aria-hidden="true">{n}</span><h3 class="lp-h3">{E(h)}</h3><p>{E(t)}</p></li>'
            for n, (h, t) in enumerate(STEPS, start=1)
        )
        return (
            '<section class="lp-frame lp-how" aria-labelledby="lp-how-h"><h2 id="lp-how-h" class="lp-h2">So entsteht der Plan</h2>'
            f'<ol class="lp-steps">{items}</ol><p class="lp-standards">Gerechnet nach {E(", ".join(STANDARDS))}. '
            '<a href="/info?tab=pruefungen">Prüfungen ansehen</a></p></section>'
        )

    # ---------- Eigene Sendungen ----------
    def _cta(self) -> None:
        with (
            ui.element("section").classes("lp-frame lp-cta").props('aria-labelledby="lp-cta-h"'),
            ui.element("div").classes("lp-cta-box tk-inview"),
        ):
            with ui.element("div"):
                ui.html("Mit eigenen Sendungen", tag="h2", sanitize=False).classes("lp-h2").props(
                    'id="lp-cta-h"'
                )
                ui.label("Hochladen oder einfügen. Der Planer rechnet alle drei Pläne.").classes(
                    "lp-cta-line"
                )
            ui.button(
                "Eigene Sendungen planen", color=None,
                on_click=lambda: ui.navigate.to("/rechnen?quelle=datei"),
            ).props("unelevated no-caps text-color=ink").classes("lp-action is-plain tk-cta")  # fmt: skip

    # ---------- Aktionen ----------
    async def start_sample(self) -> None:
        """Planer öffnen. Eigene Sendungen bleiben erhalten, nur ohne eigene Liste kommen die Beispieldaten."""
        if self.s.result is None or self.s.result.n_valid == 0:
            self.sample_btn.classes(add="is-loading").props("aria-busy=true")
            self.s.replace_shipments(list(self.s.base.shipments))
            await self.s.refresh()
        ui.navigate.to("/rechnen")


CSS = """
.lp { --m: max(var(--gutter), calc((100vw - var(--page-max)) / 2 + var(--gutter))); position: relative; width: 100%; color: var(--text);
  font-size: var(--text-lg); line-height: 1.55; }
.lp-frame { position: relative; width: 100%; box-sizing: border-box; padding-left: var(--m); padding-right: var(--m); }
.lp p { margin: 0; text-wrap: pretty; }
.lp-h2 { margin: 0; font-weight: 500; font-size: clamp(26px, 2.7vw, 48px); line-height: 1.14; letter-spacing: -0.03em; }
.lp-h3 { margin: 0; font-weight: 600; font-size: clamp(17px, 1.25vw, 22px); line-height: 1.3; letter-spacing: -0.015em; }

/* Header: lies on the scene, turns solid once the page moves. */
.tk-nav { background: transparent; }
.tk-nav.is-scrolled { background: var(--ground); }

/* Hero: the whole first screen. */
.lp-hero { min-height: 100svh; margin-top: calc(-1 * var(--nav-h)); display: grid; align-items: center; overflow: hidden;
  padding-top: var(--nav-h); padding-bottom: 32px; }
.lp-scene-box, .lp-scene { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.lp-hero-text { position: relative; display: flex; flex-direction: column; align-items: flex-start; pointer-events: none; }
.lp-hero-text > * { pointer-events: auto; }
.lp-h1 { margin: 0; font-weight: 500; font-size: clamp(38px, 5.2vw, 104px); line-height: 1.04; letter-spacing: -0.04em; }
.lp-line { display: block; overflow: hidden; padding-bottom: 0.14em; margin-bottom: -0.14em; }
.lp-line > span { display: block; animation: lp-up 1100ms var(--ease-out) both; }
.lp-line:nth-child(2) > span { animation-delay: 130ms; }
@keyframes lp-up { from { transform: translateY(110%); } to { transform: none; } }
.lp-lead { max-width: 34ch; margin-top: 28px !important; font-size: clamp(17px, 1.35vw, 22px); line-height: 1.5; color: var(--text-soft); }
.lp-action.q-btn { margin-top: 40px; min-height: 56px; padding: 8px 28px; border-radius: 4px; font-size: var(--text-lg); font-weight: 600; letter-spacing: 0; }
.lp-action.is-plain.q-btn { background: var(--act) !important; color: var(--ground) !important; }
.lp-action.is-plain.q-btn .q-focus-helper { background: transparent !important; }
.lp-action.is-plain.q-btn:hover { background: var(--text-soft) !important; }
.lp-pause-box { position: absolute; right: var(--m); bottom: 24px; }
.lp-pause { display: grid; place-items: center; width: 44px; height: 44px; padding: 0; border: 1px solid var(--line-strong); border-radius: 4px;
  background: transparent; color: var(--text); cursor: pointer; transition: background-color var(--motion-fast); }
.lp-pause:hover { background: var(--line); }
.lp-pause-map { position: absolute; right: var(--m); bottom: calc(var(--tabbar-h) + 24px); }
.lp-pause > :nth-child(2), .lp-pause.is-paused > :nth-child(1) { display: none; }
.lp-pause.is-paused > :nth-child(2) { display: block; }

/* Story: the stage stays while the page scrolls; the map rebuilds itself from trips to a tour to rail (FLOW). */
.lp-story { position: relative; height: 330vh; font-size: var(--text-base); }
.lp-stage { position: sticky; top: 0; height: 100svh; display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: clamp(32px, 4.17vw, 80px); align-items: center; overflow: hidden; padding-top: var(--nav-h); }
.lp-say span { color: var(--line-strong); transition: color 500ms ease-out; }
.lp-say span.is-lit { color: var(--text); }
.lp-morph { width: 100%; height: calc(100svh - var(--nav-h) - 32px); display: block; }
.lp-plans { --p: 0; position: relative; list-style: none; margin: clamp(28px, 5vh, 56px) 0 0; padding: 0 0 0 26px; }
.lp-plans::before, .lp-plans::after { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 2px; background: var(--line); }
.lp-plans::after { background: var(--text); transform-origin: top; transform: scaleY(var(--p)); }
.lp-plan { padding: 14px 0; color: var(--muted); transition: color 400ms ease-out; }
.lp-plan.is-on { color: var(--text); }
.lp-plan-more { display: grid; grid-template-rows: 0fr; opacity: 0; transition: grid-template-rows 600ms var(--ease-out), opacity 400ms ease-out; }
.lp-plan-more > div { overflow: hidden; }
.lp-plan.is-on .lp-plan-more { grid-template-rows: 1fr; opacity: 1; }
.lp-plan p { padding-top: 8px; max-width: 38ch; color: var(--text-soft); }
.lp .lp-plan-ex { color: var(--text); font-weight: 600; }

/* Preview: the window rises out of the page and turns flat while it scrolls in. */
.lp-show { padding-top: clamp(56px, 8.33vw, 150px); padding-bottom: 0; overflow-x: clip; }
.lp-tilt { --p: 1; perspective: 1500px; margin: clamp(28px, 3vw, 52px) 0 0; }
.lp-win { container-type: inline-size; padding: clamp(14px, 2.2vw, 36px); border-radius: 6px; background: var(--ground); border: 1px solid var(--line); font-size: var(--text-sm);
  transform-origin: 50% 0; transform: translateY(calc((1 - var(--p)) * 90px)) rotateX(calc((1 - var(--p)) * 26deg)) scale(calc(0.86 + 0.14 * var(--p))); opacity: calc(0.25 + 0.75 * var(--p)); }
.lw-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 14px; }
.lw-head strong { font-size: clamp(17px, 1.3vw, 21px); font-weight: 500; }
.lw-basis { color: var(--muted); }
.lw-plans { margin-left: auto; display: flex; gap: 4px; padding: 4px; border-radius: 6px; background: var(--bg); }
.lw-plans button { min-height: 36px; padding: 0 14px; border: 0; border-radius: 4px; background: none; color: var(--text-soft); font: 600 var(--text-sm)/1 var(--font-body); cursor: pointer; }
.lw-plans button:hover { background: var(--surface); }
.lw-plans button[aria-pressed="true"] { color: var(--text); box-shadow: inset 0 0 0 1.5px var(--text); }
.lw-plans button:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
.lw-card { padding: clamp(14px, 1.4vw, 24px); background: var(--bg); border-radius: 6px; min-width: 0; }
.lw-card h3 { margin: 0; font-size: var(--text-sm); font-weight: 600; line-height: 1.4; }
.lw-tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: clamp(14px, 1.67vw, 28px); margin: clamp(14px, 1.67vw, 28px) 0; }
.lw-tile { display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 2px 8px; }
.lw-tile span { grid-column: 1 / -1; color: var(--text-soft); }
.lw-tile b { font-size: clamp(18px, 1.5vw, 25px); font-weight: 600; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; white-space: nowrap; }
.lw-tile em { font-style: normal; font-weight: 600; white-space: nowrap; }
.lw-tile em.is-good { color: var(--good); } .lw-tile em.is-bad { color: var(--bad); }
.lw-tile em.is-quiet { font-weight: 400; color: var(--muted); }
.lw-row { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: clamp(14px, 1.67vw, 28px); }
.lw-side { display: grid; grid-template-rows: auto 1fr; gap: clamp(14px, 1.67vw, 28px); min-width: 0; }
.lw-map { position: relative; } .lw-map h3 { position: absolute; }
.lw-map svg { display: block; width: 100%; height: clamp(300px, 29vw, 480px); }
@container (max-width: 520px) { .lw-map { overflow: hidden; } .lw-map svg { width: 527px; height: 340px; margin: 22px 0 0 calc(50% - 263px); } }
.lw-land { fill: none; stroke: var(--line-strong); stroke-width: 1; opacity: 0.7; }
.lw-lines { fill: none; stroke-linejoin: round; }
.lw-lines path { stroke: var(--text); stroke-width: 0; opacity: 0; transition: stroke-width 900ms var(--ease-out), opacity 700ms ease-out; }
.lw-lines .is-rail { stroke: var(--info); stroke-dasharray: 7 5; }
.lw-dots circle { fill: var(--text); stroke: var(--bg); stroke-width: 1.5; }
.lw-dots text { fill: var(--text-soft); font: 500 var(--text-xs) var(--font-body); paint-order: stroke; stroke: var(--bg); stroke-width: 4px; }
.lw-bars { list-style: none; margin: 12px 0 0; padding: 0; display: grid; gap: 12px; }
.lw-bars li { display: grid; grid-template-columns: 1fr auto; gap: 6px; color: var(--text-soft); }
.lw-bars i { grid-column: 1 / -1; height: 8px; border-radius: 2px; background: var(--line); overflow: hidden; }
.lw-bars i::before { content: ""; display: block; width: var(--w); height: 100%; background: var(--line-strong); transition: background-color 500ms; }
.lw-bars li.is-on { color: var(--text); } .lw-bars li.is-on i::before { background: var(--act); }
.lw-months { display: flex; flex-direction: column; } .lw-months svg { flex: 1; width: 100%; min-height: 90px; margin-top: 14px; overflow: visible; }
.lw-months svg * { fill: none; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.lw-grid { stroke: var(--line); } .lw-ist { stroke: var(--line-strong); stroke-width: 2; } .lw-now { stroke: var(--act); stroke-width: 2.5; }

/* Three steps: one line runs through them with the scroll. */
.lp-how { padding-top: clamp(56px, 8.33vw, 150px); padding-bottom: clamp(48px, 5.55vw, 100px); font-size: var(--text-base); }
.lp-steps { --p: 0; position: relative; list-style: none; margin: clamp(28px, 3vw, 52px) 0 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: clamp(32px, 4.17vw, 80px); }
.lp-steps::before, .lp-steps::after { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 2px; background: var(--line); }
.lp-steps::after { background: var(--text); transform-origin: left; transform: scaleX(var(--p)); }
.lp-step { padding-top: 24px; opacity: 0.35; transform: translateY(14px); transition: opacity 600ms ease-out, transform 700ms var(--ease-out); }
.lp-step.is-on { opacity: 1; transform: none; }
.lp-step p { margin-top: 8px; max-width: 38ch; color: var(--text-soft); }
.lp-step-no { display: block; margin-bottom: 14px; font-size: clamp(30px, 2.6vw, 44px); line-height: 1; font-weight: 500; letter-spacing: -0.04em; }
.lp .lp-standards { margin-top: clamp(28px, 3vw, 48px); font-size: var(--text-sm); color: var(--muted); }
.lp-standards a { color: var(--text); font-weight: 600; text-underline-offset: 4px; }

/* Own shipments: one sentence, one action. */
.lp-cta { padding-top: 0; padding-bottom: clamp(56px, 8.33vw, 150px); font-size: var(--text-base); }
.lp-cta-box { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 24px 48px; padding: clamp(24px, 3vw, 56px); background: var(--bg); border-radius: 6px; }
.lp-cta-line { margin-top: 10px; color: var(--text-soft); }
.lp-cta .lp-action.q-btn { margin-top: 0; min-height: 52px; font-size: var(--text-base); }
.lp-edge { width: 100%; box-sizing: border-box; padding: 0 var(--m) var(--tabbar-h); }

/* Entrances: longer and softer than in the planner, 110 ms apart. */
.tk-js .lp .tk-inview { transition: opacity 900ms var(--ease-out), transform 900ms var(--ease-out); transition-delay: var(--delay, 0ms); }
.tk-js .lp .tk-inview:not(.is-in) { transform: translateY(40px); }

@media (max-width: 1000px) {
  .lp-hero { align-items: start; }
  .lp-hero-text { padding-top: clamp(40px, 9svh, 120px); }
  .lp-h1 { font-size: clamp(34px, 9.6vw, 88px); }
  .lp-stage { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr); gap: 12px; align-items: start; padding-top: calc(var(--nav-h) + 20px); padding-bottom: calc(var(--tabbar-h) + 12px); }
  .lp-morph { height: 100%; min-height: 0; }
  .lp-plans { margin-top: 18px; } .lp-plan { padding: 6px 0; }
  .lp-steps { grid-template-columns: minmax(0, 1fr); gap: 20px; padding-left: 24px; }
  .lp-steps::before, .lp-steps::after { right: auto; bottom: 0; width: 2px; height: auto; }
  .lp-steps::after { transform-origin: top; transform: scaleY(var(--p)); }
  .lp-step { padding-top: 0; }
  .lw-tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; } .lw-row { grid-template-columns: minmax(0, 1fr); gap: 10px; }
  .lw-tile { grid-template-columns: 1fr; }
}
@media (max-width: 699px) {
  .lp { font-size: var(--text-base); }
  .lp-hero { min-height: calc(100svh - var(--tabbar-h)); }
  .lp-hero-text { padding-top: 32px; }
  .lp-lead { margin-top: 18px !important; }
  .lp-action.q-btn { width: 100%; margin-top: 24px; }
  .lp-pause-box { bottom: 28px; }
  .lw-plans { margin: 0; width: 100%; box-sizing: border-box; flex-direction: column; } .lw-plans button { min-height: 44px; text-align: left; }
  .lw-card { padding: 12px 14px; }
}
@media (prefers-reduced-motion: reduce) {
  .tk-js .lp .tk-inview:not(.is-in) { opacity: 1; transform: none; }
  .lp-story { height: auto; } .lp-stage { position: relative; }
  .lp-pause-box, .lp-pause-map { display: none; }
}
"""

FLOW = """<script>
// Scroll flow of the start page: one loop eases the scroll position and hands every scene its progress from 0 to 1.
(() => {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), soft = (v) => { v = clamp(v); return v * v * (3 - 2 * v); };
  const mix = (a, b, t) => a + (b - a) * t, mixP = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t)];

  // A path with its running length: a vehicle keeps its speed and each of its parts follows the line.
  const gapOf = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  function track(pts) { const sum = [0]; for (let i = 1; i < pts.length; i++) sum.push(sum[i - 1] + gapOf(pts[i - 1], pts[i])); return {pts, sum, len: sum[sum.length - 1]}; }
  function spotOn(t, s) { let i = 1; while (i < t.sum.length - 1 && t.sum[i] < s) i++; return mixP(t.pts[i - 1], t.pts[i], (s - t.sum[i - 1]) / (t.sum[i] - t.sum[i - 1] || 1)); }
  const bow = (a, b, bend) => { const lift = bend * gapOf(a, b), out = []; for (let k = 0; k <= 24; k++) { const f = k / 24, q = mixP(a, b, f); out.push([q[0], q[1] + 4 * lift * f * (1 - f)]); } return out; };

  // ----- story: six made-up shipments from one depot; small vehicles show how each plan delivers them -----
  // Parts of a vehicle from front to back, seen from above: length, width, gap to the part before, colour.
  const FLEET = { lorry: [[9, 13, 0, 'cab'], [24, 14, 1.5, 'tour']], van: [[6, 11, 0, 'cab'], [13, 11, 0, 'tour']],
    train: [[20, 12, 0, 'cab'], [18, 12, 3, 'wagon'], [18, 12, 3, 'wagon'], [18, 12, 3, 'wagon']] };
  // One loop per plan: who drives which way and when, and when each stop has its goods. Never more than three at a time.
  function loops({hub, n0, n1, f0, f1, n2, n3, term}) {
    const ride = (kind, pts, from, v) => { const t = track(pts); return {kind, t, from, v, end: from + t.len / v}; };
    const loop = (rides, got) => ({rides, got, until: Math.max(...rides.map((r) => r.end)) + 1.8});
    const passed = (r, stops) => stops.map((p, i) => [p, r.from + r.t.sum[i + 1] / r.v]);
    const singles = []; [n0, f1, n3, n1, n2, f0].forEach((p, i) => singles.push(ride(['van', 'lorry', 'van', 'lorry', 'van', 'lorry'][i], bow(hub, p, 0.16), i < 3 ? 0.5 + i * 0.35 : singles[i - 3].end + 0.35, 170)));
    const round = [n0, n1, f0, f1, n2, n3], tour = ride('lorry', [hub, ...round, hub], 0.5, 230);
    const near = [n0, n1, n2, n3], rail = ride('train', [hub, term], 0.5, 160), rest = ride('lorry', [hub, ...near, hub], 1.1, 200), last = [f0, f1].map((p) => ride('van', [term, p], rail.end + 0.3, 150));
    return [loop(singles, [n0, f1, n3, n1, n2, f0].map((p, i) => [p, singles[i].end])), loop([tour], passed(tour, round)),
      loop([rail, rest, ...last], [...passed(rest, near), [f0, last[0].end], [f1, last[1].end]])];
  }
  function story(section) {
    const canvas = section.querySelector('.lp-morph'), g = canvas.getContext('2d'), list = section.querySelector('.lp-plans'), items = [...section.querySelectorAll('.lp-plan')];
    const places = JSON.parse(canvas.dataset.places), spots = Object.fromEntries(Object.entries(places).map(([key, [, x, y]]) => [key, [x, y]]));
    const {hub, n0, n1, f0, f1, n2, n3, term} = spots, plans = loops(spots), button = section.querySelector('.lp-pause-map');
    const legs = [[n0, hub, hub, hub], [n1, hub, n0, n0], [f0, hub, n1, term], [f1, hub, f0, term], [n2, hub, f1, n1], [n3, hub, n2, n2], [hub, n3, n3, n3]];
    let plan = 0, clock = 0, last = 0, paused = false;
    button.addEventListener('click', () => { paused = !paused; last = 0; button.classList.toggle('is-paused', paused); button.setAttribute('aria-label', paused ? 'Fahrten abspielen' : 'Fahrten anhalten'); dispatchEvent(new Event('scroll')); });
    const {colours: {story: c}, de} = JSON.parse(document.querySelector('.lp-scene').dataset.scene);
    let W = 0, H = 0;
    const size = () => { const r = canvas.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2); W = r.width; H = r.height; canvas.width = W * d; canvas.height = H * d; g.setTransform(d, 0, 0, d, 0, 0); };
    size();
    return { el: section, resize: size, live: () => !still && !paused, draw(top) {
      const run = section.offsetHeight - innerHeight, p = still ? 1 : clamp(-top / Math.max(run, 1)), enter = still ? 1 : soft(1 - top / innerHeight * 1.15);
      const t = soft((p - 0.18) / 0.24) + soft((p - 0.56) / 0.26), on = p < 0.3 ? 0 : p < 0.69 ? 1 : 2;
      items.forEach((it, i) => it.classList.toggle('is-on', still || i === on)); list.style.setProperty('--p', still ? 1 : p);
      if (W < 10) return;
      // The clock of the current plan; it starts again with every plan and rests while the lines rebuild themselves.
      const now = performance.now(), calm = still ? 0 : clamp(1 - Math.abs(t - Math.round(t)) * 12) * clamp(enter * 4 - 3); if (Math.round(t) !== plan || !calm) { plan = Math.round(t); clock = 0; }
      if (calm && !paused) clock += Math.min((now - (last || now)) / 1000, 0.05); last = now;
      const trip = plans[plan]; if (clock > trip.until) clock = 0;
      const s = Math.min(W / 760, H / 960), cx = W / 2, cy = H / 2, at = ([x, y]) => [cx + x * s * 1.0, cy - (y + 0) * s];
      g.clearRect(0, 0, W, H); g.fillStyle = c.dot; g.globalAlpha = 0.34 * enter;
      for (let i = 0; i < de.length; i += 2) { const [x, y] = at([de[i], de[i + 1]]); g.beginPath(); g.arc(x, y, 2.3 * s + 0.35, 0, 7); g.fill(); }
      const from = (l) => t <= 1 ? mixP(l[1], l[2], t) : mixP(l[2], l[3], t - 1), tour = clamp(t), rail = clamp(t - 1), w = Math.max(s, 0.62);
      g.lineCap = g.lineJoin = 'round';
      if (rail > 0) { const [a, b] = at(hub), [x, y] = at(mixP(hub, term, soft(rail * 1.3))); g.globalAlpha = 1; g.strokeStyle = c.rail; g.lineWidth = 4.5 * w; g.setLineDash([12 * w, 10 * w]);
        g.beginPath(); g.moveTo(a, b); g.lineTo(x, y); g.stroke(); g.setLineDash([]); }
      g.strokeStyle = c.tour; g.lineWidth = mix(2, 4.5, tour) * w;
      legs.forEach((l, i) => { const back = i === 6, part = back ? soft(tour * 1.6 - 0.6) : soft(enter * 1.7 - 0.5 - i * 0.03); if (part <= 0) return;
        const a = from(l), b = l[0], lift = (1 - tour) * 0.16 * Math.hypot(b[0] - a[0], b[1] - a[1]); g.globalAlpha = mix(0.8, 1, tour);
        g.beginPath(); for (let k = 0; k <= 24; k++) { const f = k / 24 * part, q = mixP(a, b, f), [x, y] = at([q[0], q[1] + 4 * lift * f * (1 - f)]); if (k) g.lineTo(x, y); else g.moveTo(x, y); } g.stroke(); });
      g.globalAlpha = enter; const dot = (p, r, fill, ring) => { const [x, y] = at(p); g.beginPath(); g.arc(x, y, r * w, 0, 7); g.fillStyle = fill; g.fill(); if (ring) { g.strokeStyle = ring; g.lineWidth = 4 * w; g.stroke(); } };
      // A stop is open until its goods arrive, then it is filled and rings once.
      trip.got.forEach(([p, due]) => { const since = clock - due, open = calm * (1 - clamp(since / 0.25)); dot(p, 7, c.hub);
        if (open > 0) { g.globalAlpha = enter * open; dot(p, 4.6, c.fill); g.globalAlpha = enter; }
        if (since > 0 && since < 0.9) { const [x, y] = at(p); g.globalAlpha = calm * 0.7 * (1 - since / 0.9); g.strokeStyle = c.hub; g.lineWidth = 1.5; g.beginPath(); g.arc(x, y, (8 + 16 * since) * w, 0, 7); g.stroke(); g.globalAlpha = enter; } });
      dot(hub, 13, c.hub);
      if (rail > 0) { g.globalAlpha = soft(rail * 2 - 0.6); dot(term, 10, c.fill, c.rail); }
      const big = Math.max(s, 0.55) * 1.1;
      trip.rides.forEach((r) => { const s0 = (clock - r.from) * r.v; if (s0 <= 0 || clock <= 0) return; let back = 0; const k = big / s;
        FLEET[r.kind].forEach(([len, wide, gap, colour]) => { back += gap * k; const front = s0 - back, rear = front - len * k, mid = (front + rear) / 2; back += len * k;
          const seen = clamp(mid / 12) * clamp((r.t.len - mid) / 12); if (seen <= 0) return;
          const [ax, ay] = at(spotOn(r.t, clamp(front, 0, r.t.len))), [bx, by] = at(spotOn(r.t, clamp(rear, 0, r.t.len)));
          g.save(); g.globalAlpha = calm * seen; g.translate((ax + bx) / 2, (ay + by) / 2); g.rotate(Math.atan2(ay - by, ax - bx));
          g.fillStyle = c[colour]; g.strokeStyle = c.fill; g.lineWidth = 2.5; g.beginPath(); g.roundRect(-len * big / 2, -wide * big / 2, len * big, wide * big, 2.5 * big); g.stroke(); g.fill(); g.restore(); }); });
      // Names stand beside their points, with a rim in the colour of the ground so that lines never cross the letters.
      const px = clamp(17 * s, 12, 18); g.font = `600 ${px}px ${getComputedStyle(canvas).fontFamily}`; g.textBaseline = 'middle'; g.lineWidth = 5; g.strokeStyle = c.fill; g.fillStyle = c.hub;
      Object.entries(places).forEach(([key, [name, , , side]]) => { const [x, y] = at(spots[key]), off = (key === 'hub' ? 20 : key === 'term' ? 18 : 13) * w; g.globalAlpha = key === 'term' ? soft(rail * 2 - 0.6) : enter; if (g.globalAlpha <= 0) return;
        g.textAlign = side === 'left' ? 'right' : 'left'; const tx = x + (side === 'left' ? -off : off); g.strokeText(name, tx, y); g.fillText(name, tx, y); });
      g.globalAlpha = 1;
    } };
  }

  // ----- preview of the dashboard -----
  function preview(section) {
    const win = section.querySelector('.lp-win'), tilt = section.querySelector('.lp-tilt'), plans = JSON.parse(win.dataset.plans), buttons = [...win.querySelectorAll('.lw-plans button')];
    const values = [...win.querySelectorAll('.lw-tile b')], deltas = [...win.querySelectorAll('.lw-tile em')], paths = [...win.querySelectorAll('.lw-lines path')], bars = [...win.querySelectorAll('.lw-bars li')];
    const de = (v, d = 0) => v.toLocaleString('de-DE', {minimumFractionDigits: d, maximumFractionDigits: d}), nb = String.fromCharCode(8239);
    const show = [(v) => de(v) + nb + 'kg', (v) => de(v) + nb + '€', (v) => de(v), (v) => de(v * 100, 1) + nb + '%'];
    const pts = (m) => m.map((y, i) => (i * 20).toFixed(1) + ',' + y.toFixed(2)).join(' ');
    let now = plans[0], raf = 0, touched = false, started = false;
    win.querySelector('.lw-ist').setAttribute('points', pts(plans[0].months));
    const paint = (v, m) => { v.forEach((x, i) => { values[i].textContent = show[i](x); }); win.querySelector('.lw-now').setAttribute('points', pts(m)); };
    function set(n, instant) {
      const goal = plans[n], v0 = now.values, m0 = now.months, t0 = performance.now(); cancelAnimationFrame(raf);
      buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === n))); bars.forEach((b, i) => b.classList.toggle('is-on', i === n));
      deltas.forEach((d, i) => { d.textContent = goal.delta[i]; d.classList.toggle('is-quiet', !/[0-9]/.test(goal.delta[i])); d.classList.toggle('is-good', goal.tone[i] === 'is-good'); d.classList.toggle('is-bad', goal.tone[i] === 'is-bad'); });
      paths.forEach((p) => { const w = +p.dataset.w.split(',')[n]; p.style.strokeWidth = w; p.style.opacity = w ? 0.92 : 0; });
      const step = (t) => { const f = instant || still ? 1 : 1 - Math.pow(1 - clamp((t - t0) / 900), 3);
        now = {values: v0.map((x, i) => mix(x, goal.values[i], f)), months: m0.map((x, i) => mix(x, goal.months[i], f))}; paint(now.values, now.months); if (f < 1) raf = requestAnimationFrame(step); };
      step(t0);
    }
    buttons.forEach((b, i) => b.addEventListener('click', () => { touched = true; set(i); }));
    set(still ? 2 : 0, true);
    return { el: section, draw(top) {
      const r = tilt.offsetTop + top, p = still ? 1 : soft((innerHeight - r) / (innerHeight * 0.72)); tilt.style.setProperty('--p', p.toFixed(4));
      // Once in view the plans play through a single time, unless someone picks one.
      if (p > 0.92 && !started && !still) { started = true; setTimeout(() => touched || set(1), 900); setTimeout(() => touched || set(2), 2900); }
    } };
  }

  function steps(section) {
    const list = section.querySelector('.lp-steps'), items = [...section.querySelectorAll('.lp-step')];
    return { el: section, draw(top) { const r = list.offsetTop + top, p = still ? 1 : clamp((innerHeight * 0.88 - r) / (innerHeight * 0.42));
      list.style.setProperty('--p', p.toFixed(4)); items.forEach((it, i) => it.classList.toggle('is-on', p > 0.06 + i * 0.32)); } };
  }

  function start() {
    const a = document.querySelector('.lp-story'), b = document.querySelector('.lp-show'), c = document.querySelector('.lp-how');
    if (!a || !b || !c || !document.querySelector('.lp-scene')) return setTimeout(start, 50);
    const scenes = [story(a), preview(b), steps(c)]; let y = scrollY, frame = 0;
    const paint = () => scenes.forEach((s) => { const top = s.el.getBoundingClientRect().top + scrollY - y; if (top < innerHeight * 1.2 && top + s.el.offsetHeight > -innerHeight * 0.2) s.draw(top); });
    const inView = () => { const r = a.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0; };
    const tick = () => { frame = 0; const gap = scrollY - y; y = still || Math.abs(gap) < 0.4 ? scrollY : y + gap * 0.16; paint(); if (y !== scrollY || (scenes[0].live() && inView())) go(); };
    const go = () => { if (!frame) frame = requestAnimationFrame(tick); };
    addEventListener('scroll', go, {passive: true}); addEventListener('resize', () => { scenes[0].resize(); y = scrollY; paint(); });
    new ResizeObserver(() => { scenes[0].resize(); paint(); }).observe(a.querySelector('.lp-morph')); paint();
  }
  start();
})();
</script>"""

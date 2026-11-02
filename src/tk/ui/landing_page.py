"""Startseite nach der taste-skill-Richtung "The quiet instrument" (Blatt in .taste-skill/direction.json).

Aufbau: Kopfzeile mit Logo; Hero mit Zeichen, Titel, einem Satz, einer Aktion und einer frei erfundenen Netz-Animation; die drei
Szenarien nebeneinander mit kurzem, allgemeinem Fall und Schema; drei Schritte; dunkles Feld mit dem, was der
Planer prüft und rechnet; ein Satz mit einer Aktion; eine Fußzeile. Die Texte erklären das Vorgehen allgemein, nicht
anhand der Beispieldaten; die Animation im Hero zeigt ein ausgedachtes Netz, nicht die Daten. Bildnachweise auf /info.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from nicegui import run, ui

from tk.models import Result
from tk.ui.brand import logo, logo_mark
from tk.ui.layout import BRAND, end
from tk.ui.state import Session
from tk.ui.theme import MAP_LINES, TOKENS, apply_theme

PHOTOS = Path(__file__).resolve().parents[1] / "assets" / "photos"

STANDARDS = ("GLEC Framework", "ISO 14083", "DIN EN 16258", "Excel-Modell v11")

SCENARIOS = (
    ("ist", "Einzelversand", "Jede Sendung fährt allein mit dem passenden Lkw. Das ist der Ausgangspunkt, an dem "
     "sich die beiden Pläne messen.", "Vier Sendungen, vier Fahrten."),
    ("m2", "Bündelung", "Sendungen vom selben Startort am selben Tag fahren gemeinsam, solange Gewicht, Paletten "
     "und Umweg in die Grenzen passen.", "Vier Sendungen, eine Tour mit vier Stopps."),
    ("m3", "Bahn und Bündelung", "Lange Strecken ab einer Mindestdistanz gehen auf die Bahn, wenn Kosten und "
     "Laufzeit es erlauben. Der Rest wird gebündelt.", "Zwei Sendungen per Bahn, zwei in einer Tour."),
)  # fmt: skip
"""Die drei Szenarien: Schlüssel des Schemas, Name, Erklärung, kurzer allgemeiner Fall."""

STEPS = (
    ("Sendungen laden.", "Beispieldaten, eine CSV- oder Excel-Datei, einzelne Zeilen oder ein Satz in eigenen "
     "Worten. Jede Zeile wird auf Ort, Datum und Gewicht geprüft, bevor gerechnet wird."),
    ("Regeln setzen.", "Ab welcher Distanz die Bahn geprüft wird, wie viel teurer ein Plan werden darf und wie "
     "viel länger die Bahn brauchen darf. Jeder Wert startet mit dem Standard aus der Excel-Mappe."),
    ("Ergebnis vergleichen.", "Einzelversand, Bündelung und Bahn nebeneinander, mit CO₂e, Kosten, Lkw-Kilometern "
     "und Servicegrad, dazu Karte, Touren und Export zurück in die Excel."),
)  # fmt: skip

CHECKS = (
    ("Eingabe prüfen", "Fehlende Orte, unplausible Gewichte oder doppelte Zeilen werden markiert. Fehlerhafte "
     "Zeilen rechnen nicht mit und werden nie geschätzt."),
    ("Distanz bestimmen", "Eine eingegebene Entfernung hat Vorrang, dann die Relationstabelle, sonst die Luftlinie "
     "mal Straßenfaktor."),
    ("Emissionen rechnen", "CO₂e aus Fahrzeug-Kilometern, Verbrauch je Fahrzeug und Auslastung, zur Kontrolle "
     "zusätzlich über Tonnenkilometer."),
    ("Kosten und Service", "Jeder Plan zeigt auch Kosten und Servicegrad, damit weniger CO₂e nicht unbemerkt "
     "teurer oder langsamer wird."),
)  # fmt: skip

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
    """Kleines Schema je Szenario: ein Startort, vier Ziele; Lkw durchgezogen, Bahn gestrichelt."""
    ist, lkw, bahn = MAP_LINES["ist"][0], MAP_LINES["lkw"][0], MAP_LINES["bahn"][0]
    hub, dests = (28, 70), [(150, 22), (170, 56), (176, 92), (156, 122)]
    if kind == "ist":
        lines = "".join(
            f'<path d="M{hub[0]} {hub[1]} Q{(hub[0] + x) / 2} {(hub[1] + y) / 2 - 10} {x} {y}" stroke="{ist}"/>'
            for x, y in dests
        )
    elif kind == "m2":
        pts = " ".join(f"{x},{y}" for x, y in [hub, *dests])
        lines = f'<polyline points="{pts}" stroke="{lkw}" stroke-width="2.5"/>'
    else:
        lines = (
            f'<path d="M{hub[0]} {hub[1]} L222 70" stroke="{bahn}" stroke-width="2.5" stroke-dasharray="7 5"/>'
            f'<path d="M222 70 L240 38 M222 70 L240 102" stroke="{lkw}" stroke-width="2"/>'
            f'<circle cx="222" cy="70" r="5" fill="{TOKENS["bg"]}" stroke="{bahn}" stroke-width="2"/>'
            f'<polyline points="{hub[0]},{hub[1]} 96,30 110,118" stroke="{lkw}" stroke-width="2.5"/>'
        )
        dests = [(240, 38), (240, 102), (96, 30), (110, 118)]
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="4" fill="{TOKENS["text"]}"/>' for x, y in dests)
    return (
        f'<svg class="lp-scheme" viewBox="0 0 260 144" aria-hidden="true" fill="none" stroke-width="2" '
        f'stroke-linecap="round">{lines}<circle cx="{hub[0]}" cy="{hub[1]}" r="6" fill="{TOKENS["text"]}"/>'
        f"{dots}</svg>"
    )


class LandingPage:
    """Eine Sitzung der Startseite."""

    def __init__(self, session: Session) -> None:
        self.s = session

    def build(self) -> None:
        apply_theme()
        ui.add_css(CSS)
        ui.add_body_html(DEMO)
        r = self.s.base.result
        with ui.element("div").classes("lp"):
            self._hero(r)
            ui.html(self._scenarios(), sanitize=False).classes("w-full lp-in tk-inview")
            ui.html(self._steps(), sanitize=False).classes("w-full lp-in tk-inview")
            ui.html(self._checks(), sanitize=False).classes("w-full lp-in tk-inview")
            self._cta()
            with ui.element("div").classes("lp-edge"):
                end(self.s, credits=bool(credits()))

    # ---------- Erster Bildschirm ----------
    def _hero(self, r: Result) -> None:
        with ui.element("header").classes("lp-rail"):
            with ui.link(target="/").classes("lp-brand").props(f'aria-label="{BRAND}, Startseite"'):
                ui.html(logo(28), sanitize=False).classes("contents")
            with ui.element("nav").classes("lp-links").props('aria-label="Seiten"'):
                ui.link("Planer", "/rechnen")
                ui.link("Ergebnis", "/ergebnis")
                ui.link("So funktioniert's", "/info")
        with ui.element("section").classes("lp-frame lp-hero"):
            with ui.element("div").classes("lp-hero-text tk-reveal"):
                ui.html(logo_mark(56), sanitize=False).classes("lp-hero-mark")
                with ui.element("h1").classes("lp-h1"):
                    ui.label("Transportplanung, die Fahrten bündelt.")
                ui.label(
                    "Sendungen bündeln, lange Strecken auf die Bahn prüfen und CO₂e, Kosten und Servicegrad "
                    "der Pläne vergleichen."
                ).classes("lp-lead")
                self.sample_btn = (
                    ui.button("Jetzt testen", on_click=self.start_sample)
                    .props("unelevated no-caps color=primary")
                    .classes("lp-action tk-cta")
                )
            colours = {"trip": MAP_LINES["ist"][0], "tour": MAP_LINES["lkw"][0], "rail": MAP_LINES["bahn"][0],
                       "dot": TOKENS["canvas"], "hub": TOKENS["text"], "ground": TOKENS["bg"]}  # fmt: skip
            ui.html(
                f'<div class="lp-demo" role="img" aria-label="Animation: einzelne Fahrten werden zu Touren und '
                f"Bahnstrecken gebündelt\" data-colours='{json.dumps(colours)}'></div>",
                sanitize=False,
            ).classes("lp-demo-box tk-reveal").style("--delay:120ms")

    # ---------- Die drei Szenarien nebeneinander ----------
    @staticmethod
    def _scenarios() -> str:
        cols = "".join(
            f'<li class="lp-scen">{scheme(key)}<h3 class="lp-scen-h">{E(name)}</h3><p>{E(text)}</p>'
            f'<p class="lp-scen-ex">{E(example)}</p></li>'
            for key, name, text, example in SCENARIOS
        )
        return (
            '<section class="lp-frame lp-change" aria-labelledby="lp-change-h">'
            '<h2 id="lp-change-h" class="lp-h2">Was sich ändert</h2>'
            '<p class="lp-intro-text">Der Planer rechnet für dieselben Sendungen drei Szenarien und zeigt für jedes '
            "CO₂e, Kosten, Lkw-Kilometer und Servicegrad. So wird sichtbar, was Bündeln und Bahn wirklich bringen.</p>"
            f'<ol class="lp-scens">{cols}</ol></section>'
        )

    # ---------- Drei Schritte ----------
    @staticmethod
    def _steps() -> str:
        items = "".join(
            f'<li class="lp-step"><span class="lp-step-no" aria-hidden="true">{n}</span>'
            f'<div><h3 class="lp-step-h">{E(h)}</h3><p>{E(t)}</p></div></li>'
            for n, (h, t) in enumerate(STEPS, start=1)
        )
        return (
            '<section class="lp-frame lp-how" aria-labelledby="lp-how-h">'
            '<h2 id="lp-how-h" class="lp-h2 lp-underline">So entsteht der Plan</h2>'
            f'<ol class="lp-steps">{items}</ol></section>'
        )

    # ---------- Was im Hintergrund passiert ----------
    @staticmethod
    def _checks() -> str:
        items = "".join(
            f'<li class="lp-item"><h3 class="lp-cap-name">{E(h)}</h3><p class="lp-cap-text">{E(t)}</p></li>'
            for h, t in CHECKS
        )
        names = " · ".join(E(n) for n in STANDARDS)
        return (
            '<section class="lp-dark" aria-labelledby="lp-check-h"><div class="lp-frame">'
            '<h2 id="lp-check-h" class="lp-h2">Was der Planer prüft und rechnet</h2>'
            f'<ul class="lp-list">{items}</ul>'
            f'<p class="lp-standards">Gerechnet nach {names}. '
            '<a href="/info?tab=pruefungen">Prüfungen gegen die Excel-Mappe ansehen</a></p></div></section>'
        )

    def _cta(self) -> None:
        with (
            ui.element("section")
            .classes("lp-frame lp-cta lp-in tk-inview")
            .props('aria-labelledby="lp-cta-h"')
        ):
            with ui.element("div").classes("lp-cta-text"):
                ui.label("Mit eigenen Sendungen").classes("lp-h2").props(
                    'id="lp-cta-h" role="heading" aria-level="2"'
                )
                ui.label("Einfügen oder hochladen, der Planer vergleicht alle drei Szenarien.").classes(
                    "lp-cta-line"
                )
                ui.button(
                    "Eigene Sendungen planen", on_click=lambda: ui.navigate.to("/rechnen?schritt=1")
                ).props("outline no-caps color=dark").classes("tk-cta")
            bars = "".join(
                f'<div class="lp-bar" style="--w:{w}%;--d:{d}ms"><span>{E(name)}</span><em><i></i></em></div>'
                for name, w, d in (
                    ("Einzelversand", 100, 0),
                    ("Bündelung", 74, 160),
                    ("Bahn und Bündelung", 46, 320),
                )
            )
            ui.html(
                '<div class="lp-upload" aria-hidden="true"><div class="lp-file"><b></b>sendungen.xlsx</div>'
                f'<div class="lp-drop"><p class="lp-drop-h">Drei Pläne im Vergleich</p>{bars}</div></div>',
                sanitize=False,
            ).classes("lp-upload-box")

    # ---------- Aktionen ----------
    async def start_sample(self) -> None:
        """Beispieldaten in die Sitzung laden, rechnen und das Ergebnis mit der Karte öffnen."""
        self.sample_btn.classes(add="is-loading").props("aria-busy=true")
        self.s.shipments = list(self.s.base.shipments)
        await run.io_bound(self.s.recalculate)
        ui.navigate.to("/ergebnis?tab=karte")


CSS = """
/* Landing (taste-skill: quiet instrument). Tokens only; type on five steps 14 / 18 / 24 / 32 / display. */
.lp { --m: max(24px, calc((100vw - 1120px) / 2)); position: relative; width: 100%; color: var(--text);
  font-size: 18px; line-height: 1.5; }
.lp-frame { width: 100%; box-sizing: border-box; padding-left: var(--m); padding-right: var(--m); }
.lp-h2 { font-family: var(--font-display); font-weight: 500; font-size: 32px; letter-spacing: -0.01em; line-height: 1.2;
  margin: 0 0 24px; }
.lp p { margin: 0; text-wrap: pretty; }

/* Header: logo and three links; the one action sits in the hero. */
.lp-rail { position: sticky; top: 0; z-index: 20; display: flex; align-items: center; justify-content: space-between;
  gap: 32px; height: 64px; padding: 0 24px; box-sizing: border-box; background: var(--bg); box-shadow: 0 1px 0 var(--line); }
.lp-brand { color: var(--text); text-decoration: none; }
.lp-links { display: flex; gap: 28px; font-size: 18px; }
.lp-links a { color: var(--text); text-decoration: none; }
.lp-links a:hover { text-decoration: underline; text-underline-offset: 4px; }

/* Hero: logo mark, title, one sentence, one action; an example map beside it. */
.lp-hero { display: grid; grid-template-columns: minmax(0, 6fr) minmax(0, 5fr); gap: 6%; align-items: center;
  min-height: calc(100svh - 64px); padding-top: 48px; padding-bottom: 48px; box-sizing: border-box; }
.lp-hero-text { display: flex; flex-direction: column; align-items: flex-start; }
.lp-hero-mark { color: var(--text); margin-bottom: 32px; }
.lp-h1 { margin: 0; font-family: var(--font-display); font-weight: 500; font-size: clamp(40px, 4.6vw, 64px);
  line-height: 1.05; letter-spacing: -0.02em; max-width: 14ch; }
.lp-lead { font-size: 24px; line-height: 1.35; margin-top: 32px; max-width: 32ch; }
.lp-action.q-btn { margin-top: 40px; min-height: 48px; padding: 6px 22px; font-size: 18px; }
.lp-demo-box { min-width: 0; }
.lp-demo { width: 100%; aspect-ratio: 5 / 6; max-height: 72svh; }
.lp-demo svg { display: block; width: 100%; height: 100%; overflow: visible; }

/* What changes: one sentence, then the three scenarios side by side, each with a small scheme. */
.lp-change { padding-top: 120px; }
.lp-intro-text { max-width: 60ch; margin-bottom: 56px !important; }
.lp-scens { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 48px; }
.lp-scen { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.lp-scheme { width: 100%; height: auto; padding: 16px; box-sizing: border-box; background: var(--surface);
  border-radius: 10px; margin-bottom: 12px; }
.lp-scen-h { font-size: 24px; font-weight: 500; margin: 0; letter-spacing: -0.01em; }
.lp-scen-ex { font-weight: 500; }

/* How it works: three statements in order. */
.lp-how { display: grid; grid-template-columns: minmax(0, 4fr) minmax(0, 6fr); column-gap: 8%; padding-top: 140px;
  padding-bottom: 140px; }
.lp-steps { list-style: none; margin: 0; padding: 0; display: grid; gap: 40px; }
.lp-step { display: grid; grid-template-columns: 72px minmax(0, 1fr); align-items: baseline; }
.lp-step-no { font-size: 64px; line-height: 1; font-weight: 500; letter-spacing: -0.03em; color: var(--text);
  font-variant-numeric: tabular-nums; }
.lp-step-h { font-size: 24px; font-weight: 500; margin: 0 0 8px; letter-spacing: -0.01em; }
.lp-underline { text-decoration: underline; text-decoration-color: var(--brand); text-decoration-thickness: 4px;
  text-underline-offset: 10px; align-self: start; }
.lp-step p { max-width: 52ch; }

/* What the planner checks: dark field, four statements in two columns. */
.lp-dark { background: var(--text); color: var(--bg); padding: 120px 0; }
.lp-dark .lp-h2 { color: var(--bg); margin-bottom: 56px; }
.lp-list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 48px 8%; }
.lp-cap-name { font-size: 24px; font-weight: 500; margin: 0 0 8px; }
.lp-cap-text { color: var(--canvas); max-width: 44ch; }
.lp-standards { margin-top: 64px !important; color: var(--canvas); }
.lp-standards a { color: var(--bg); text-underline-offset: 3px; }

/* CTA: a sentence and one action, beside the clip. */
.lp-cta { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 8%; align-items: center; padding-top: 16vh; }
.lp-cta > * { min-width: 0; }
.lp-cta-text { display: flex; flex-direction: column; align-items: flex-start; gap: 24px; max-width: 34ch; }
.lp-cta-text .lp-h2 { margin: 0; }
.lp-cta-line { font-size: 18px; line-height: 1.5; }
.lp-upload-box { width: 100%; }
.lp-upload { position: relative; padding: 72px 40px 40px; box-sizing: border-box; }
.lp-file { position: absolute; top: 0; left: 50%; display: inline-flex; align-items: center; gap: 10px; padding: 10px 16px;
  font-size: 14px; color: var(--text); background: var(--bg); border-radius: 8px; box-shadow: 0 8px 24px rgba(31, 43, 77, 0.14);
  transform: translateX(-50%); animation: lp-file 6s cubic-bezier(.2, 0, 0, 1) infinite; }
.lp-file b { width: 14px; height: 18px; border-radius: 2px; background: var(--text); }
.lp-drop { display: grid; gap: 18px; padding: 32px; background: var(--surface); border-radius: 10px; }
.lp-drop-h { font-size: 18px; font-weight: 500; }
.lp-bar { display: grid; grid-template-columns: 170px minmax(0, 1fr); align-items: center; gap: 16px; font-size: 14px; }
.lp-bar em { display: block; height: 14px; border-radius: 7px; background: var(--line); }
.lp-bar i { display: block; height: 100%; border-radius: 7px; background: var(--text); transform-origin: left;
  width: var(--w); animation: lp-bar 6s cubic-bezier(.2, 0, 0, 1) infinite; animation-delay: var(--d); }
.lp-bar:nth-child(3) i { background: var(--info); }
.lp-bar:nth-child(4) i { background: var(--brand); }
@keyframes lp-file { 0% { opacity: 0; transform: translate(-50%, -24px); } 8%, 18% { opacity: 1; transform: translate(-50%, 0); }
  26% { opacity: 0; transform: translate(-50%, 36px) scale(0.9); } 100% { opacity: 0; transform: translate(-50%, 36px); } }
@keyframes lp-bar { 0%, 22% { transform: scaleX(0); } 40%, 94% { transform: scaleX(1); } 100% { transform: scaleX(0); } }
.lp-edge { width: 100%; box-sizing: border-box; padding: 0 24px; }
.lp .tk-foot { padding-top: 14vh; }

/* Entrances: each section rises in once; its items follow 40 ms apart (300 ms, ease-out). */
.tk-js .lp-in :is(.lp-scen, .lp-step, .lp-item) { transition: opacity 300ms ease-out, transform 300ms ease-out; }
.tk-js .lp-in:not(.is-in) :is(.lp-scen, .lp-step, .lp-item) { opacity: 0; transform: translateY(12px); }
:is(.lp-scen, .lp-step, .lp-item):nth-child(2) { transition-delay: 40ms; }
:is(.lp-scen, .lp-step, .lp-item):nth-child(3) { transition-delay: 80ms; }
.lp-item:nth-child(4) { transition-delay: 120ms; }

@media (max-width: 1100px) {
  .lp-hero { grid-template-columns: 1fr; min-height: 0; gap: 48px; }
  .lp-scens { grid-template-columns: 1fr; gap: 40px; }
  .lp-scen { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); column-gap: 24px; row-gap: 8px; }
  .lp-scheme { grid-row: 1 / span 3; margin: 0; }
  .lp-how { grid-template-columns: 1fr; padding-top: 96px; padding-bottom: 96px; }
  .lp-cta { grid-template-columns: 1fr; }
  .lp-cta-text { max-width: none; }
}
@media (max-width: 699px) {
  .lp { --m: 20px; }
  .lp-rail, .lp-edge { padding-left: 20px; padding-right: 20px; }
  .lp-links { gap: 16px; font-size: 14px; }
  .lp-brand .tk-logo-word { display: none; }
  .lp-hero-mark svg { width: 40px; height: 40px; }
  .lp-lead { font-size: 18px; }
  .lp-scen { display: flex; }
  .lp-bar { grid-template-columns: 1fr; gap: 6px; }
  .lp-upload { padding: 64px 0 0; }
  .lp-step { grid-template-columns: 52px minmax(0, 1fr); }
  .lp-step-no { font-size: 44px; }
  .lp-list { grid-template-columns: 1fr; gap: 32px; }
  .lp-dark { padding: 72px 0; }
  .lp .tk-foot { grid-template-columns: 1fr; gap: 12px; }
  .lp .tk-foot-links { justify-content: flex-start; gap: 8px 20px; }
  .lp .tk-foot-end { justify-self: start; text-align: left; }
}
@media (prefers-reduced-motion: reduce) {
  .lp-file { animation: none; opacity: 1; }
  .lp-bar i { animation: none; transform: none; }
}
"""

DEMO = """<script>
// Hero demo: a made-up network, not the sample data. Each loop single trips shoot out from a few depots, then fold
// into bundled tours (solid) and rail legs (dashed) with packets riding along; the next loop draws a new network.
(() => {
  const NS = 'http://www.w3.org/2000/svg', W = 500, H = 600;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const rnd = (a, b) => a + Math.random() * (b - a), pick = (xs) => xs[Math.floor(Math.random() * xs.length)];
  const el = (tag, attrs, parent) => { const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); if (parent) parent.appendChild(n); return n; };
  const curve = (a, b, bend) => { const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, dx = b[0] - a[0], dy = b[1] - a[1];
    return `M${a[0]} ${a[1]} Q${mx - dy * bend} ${my + dx * bend} ${b[0]} ${b[1]}`; };
  const draw = (path, delay, dur) => { const len = path.getTotalLength();
    path.style.strokeDasharray = path.dataset.dash || `${len} ${len}`;
    if (path.dataset.dash) { path.style.opacity = 0; return path.animate([{opacity: 0}, {opacity: 1}], {duration: dur, delay, fill: 'forwards', easing: 'ease-out'}); }
    return path.animate([{strokeDashoffset: len}, {strokeDashoffset: 0}], {duration: dur, delay, fill: 'both', easing: 'cubic-bezier(.2,0,0,1)'}); };
  const ride = (svg, path, colour, delay, dur, r) => { const len = path.getTotalLength(), dot = el('circle', {r, fill: colour, opacity: 0}, svg);
    const frames = []; for (let i = 0; i <= 24; i++) { const p = path.getPointAtLength(len * i / 24); frames.push({transform: `translate(${p.x}px, ${p.y}px)`, opacity: i === 0 || i === 24 ? 0 : 1}); }
    dot.animate(frames, {duration: dur, delay, iterations: Infinity, easing: 'linear'}); };

  function cycle(box, c) {
    box.innerHTML = '';
    const svg = el('svg', {viewBox: `0 0 ${W} ${H}`, 'aria-hidden': 'true'}, box);
    // quiet dot field
    for (let x = 20; x < W; x += 32) for (let y = 20; y < H; y += 32) el('circle', {cx: x, cy: y, r: 1.6, fill: c.dot}, svg);
    const hubs = Array.from({length: pick([2, 3, 3])}, () => [rnd(110, 260), rnd(330, 480)]);
    const far = Array.from({length: pick([2, 3])}, () => [rnd(260, 470), rnd(40, 170)]);
    const near = Array.from({length: pick([7, 8, 9, 10])}, () => [rnd(40, 470), rnd(150, 560)]);
    const g = el('g', {fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}, svg);
    // phase 1: every shipment its own trip
    const home = (d) => hubs.reduce((b, h) => (Math.hypot(h[0] - d[0], h[1] - d[1]) < Math.hypot(b[0] - d[0], b[1] - d[1]) ? h : b));
    const trips = [...near, ...far].map((d) => el('path', {d: curve(home(d), d, rnd(-0.25, 0.25)), stroke: c.trip, 'stroke-width': 1.4, opacity: 0.85}, g));
    trips.forEach((t, i) => draw(t, 200 + i * 70, 700));
    if (!reduce) trips.forEach((t, i) => ride(svg, t, c.trip, 300 + i * 70, 1500, 2.6));
    // phase 2: trips fade, tours and rail appear
    const t2 = reduce ? 0 : 2800;
    const plan = el('g', {fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}, svg);
    // each depot runs one loop through its own stops in angular order, so tours never cross themselves
    const tours = hubs.map((h) => { const angle = (s) => Math.atan2(s[1] - h[1], s[0] - h[0]);
      const stops = near.filter((d) => home(d) === h).sort((a, b) => angle(a) - angle(b));
      if (!stops.length) return null;
      let d = `M${h[0]} ${h[1]}`, prev = h; [...stops, h].forEach((s) => { d += curve(prev, s, 0.1).replace(/^M[^Q]+/, ''); prev = s; });
      return el('path', {d, stroke: c.tour, 'stroke-width': 3}, plan); }).filter(Boolean);
    const rails = far.map((f) => el('path', {d: curve(home(f), f, rnd(-0.18, 0.18)), stroke: c.rail, 'stroke-width': 3, 'data-dash': '9 7'}, plan));
    if (!reduce) trips.forEach((t) => t.animate([{opacity: 0.85}, {opacity: 0.12}], {duration: 700, delay: t2, fill: 'forwards'}));
    else trips.forEach((t) => (t.style.opacity = 0.12));
    tours.forEach((t, i) => draw(t, t2 + 200 + i * 160, reduce ? 0 : 1100));
    rails.forEach((t, i) => draw(t, t2 + 500 + i * 160, reduce ? 0 : 900));
    if (!reduce) { tours.forEach((t, i) => ride(svg, t, c.tour, t2 + 1300 + i * 300, 2600, 4.5));
      rails.forEach((t, i) => ride(svg, t, c.rail, t2 + 1500 + i * 250, 2000, 4.5)); }
    // depots and stops on top, depots pulse once per loop
    [...near, ...far].forEach((d) => el('circle', {cx: d[0], cy: d[1], r: 3.5, fill: c.hub}, svg));
    hubs.forEach((h) => { el('circle', {cx: h[0], cy: h[1], r: 7, fill: c.hub}, svg);
      if (!reduce) el('circle', {cx: h[0], cy: h[1], r: 7, fill: 'none', stroke: c.hub, 'stroke-width': 1.5}, svg)
        .animate([{r: 7, opacity: 0.6}, {r: 26, opacity: 0}], {duration: 1600, delay: t2, iterations: 2, easing: 'ease-out'}); });
    if (!reduce) setTimeout(() => {
      svg.animate([{opacity: 1}, {opacity: 0}], {duration: 600, fill: 'forwards'}).onfinish = () => { if (!document.hidden) cycle(box, c); else document.addEventListener('visibilitychange', () => cycle(box, c), {once: true}); };
    }, 9000);
    if (!reduce) svg.animate([{opacity: 0}, {opacity: 1}], {duration: 400});
  }
  const start = () => { const box = document.querySelector('.lp-demo'); if (!box) return setTimeout(start, 60);
    if (box.dataset.ready) return; box.dataset.ready = '1'; cycle(box, JSON.parse(box.dataset.colours)); };
  start();
})();
</script>"""

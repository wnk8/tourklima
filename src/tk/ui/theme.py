"""Design-System: Tokens aus open-design warm-editorial, Komponentenklassen, Bewegung.

Quelle der Werte ist ``docs/design-system`` (siehe PROVENANCE.md): ``tokens.css`` aus dem Paket,
unverändert, und ``tk-overrides.css`` mit den Projektergänzungen. Dieses Modul liest beide Dateien,
löst ``var(--…)`` gegen die Paketwerte auf und erzeugt daraus die CSS-Variablen; Komponenten verwenden
nur ``var(--…)``. Regeln: ``.claude/skills/design-system-tourklima/SKILL.md``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cache
from pathlib import Path

from nicegui import app, ui

from tk.ui.icons import mask_css

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
PHOTO_DIR = Path(__file__).resolve().parents[1] / "assets" / "photos"
DESIGN_DIR = Path(__file__).resolve().parents[3] / "docs" / "design-system"
PACKAGE_TOKENS = DESIGN_DIR / "tokens.css"
OVERRIDES = DESIGN_DIR / "tk-overrides.css"

_DECL = re.compile(r"--([a-z0-9-]+)\s*:\s*([^;]+);")
_VAR = re.compile(r"^var\(--([a-z0-9-]+)\)$")
_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def _declarations(path: Path) -> dict[str, str]:
    text = _COMMENT.sub("", path.read_text(encoding="utf-8"))
    return {name: value.strip() for name, value in _DECL.findall(text)}


@cache
def design_tokens() -> dict[str, str]:
    """Alle Tokens: Paketwerte, darüber die Overrides; ``var(--x)`` in Overrides zeigt auf das Paket."""
    package = _declarations(PACKAGE_TOKENS)
    merged = dict(package)
    for name, value in _declarations(OVERRIDES).items():
        ref = _VAR.match(value)
        merged[name] = package[ref.group(1)] if ref else value
    return merged


def _hex(name: str) -> str:
    value = design_tokens()[name]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"Token --{name} ist keine Farbe: {value}")
    return value.upper()


COLOR_NAMES = (
    "bg", "surface", "canvas", "field", "line", "line-strong", "text", "text-soft", "muted", "brand", "brand-on",
    "accent", "accent-tint", "base", "base-tint", "info", "info-tint", "violet", "violet-tint",
    "note-tint", "note-text", "danger", "danger-tint",
)  # fmt: skip

TOKENS: dict[str, str] = {name: _hex(name) for name in COLOR_NAMES}
"""Farbtokens der App (Hex), aufgelöst aus tokens.css und tk-overrides.css."""

MAP_LINES: dict[str, tuple[str, str]] = {
    "ist": (_hex("map-ist"), ""),
    "lkw": (_hex("map-lkw"), ""),
    "bahn": (_hex("map-bahn"), "8 6"),
    "luft": (_hex("map-luft"), "4 6"),
    "strasse": (_hex("map-strasse"), ""),
    "auswahl": (_hex("map-auswahl"), ""),
}
"""Kartenlinien: Farbe und Strichmuster (Muster zusätzlich zur Farbe)."""

START_COLORS: tuple[str, ...] = tuple(_hex(f"start-{i}") for i in range(1, 6))
"""Linienfarbe je Startort (Reihenfolge der Startorte alphabetisch); Szenario über das Muster."""

SELECTION_COLORS: tuple[str, ...] = tuple(_hex(f"select-{i}") for i in range(1, 9))
"""Ausgewählte Routen: kategoriale Farben, überall gleich."""

CHART_M2 = _hex("chart-m2")
"""Balkenfarbe M2 neben ``accent`` für M3 im Szenarienvergleich."""

MAP_BACKGROUND = _hex("map-tile")
"""Bezugsfläche für den Linienkontrast: OSM-Kachel nach dem Sepia-Filter unten."""

FONT_BODY = "Jost, system-ui, sans-serif"
"""Schrift für Diagramme (ECharts); entspricht ``--font-body``."""

TEXT_PAIRS: list[tuple[str, str]] = [
    ("text", "bg"),
    ("text", "surface"),
    ("text", "canvas"),
    ("text-soft", "bg"),
    ("text-soft", "surface"),
    ("text-soft", "canvas"),
    ("text-soft", "accent-tint"),
    ("muted", "bg"),
    ("muted", "surface"),
    ("muted", "canvas"),
    ("text", "field"),
    ("brand-on", "brand"),
    ("accent", "bg"),
    ("accent", "surface"),
    ("accent", "canvas"),
    ("accent", "accent-tint"),
    ("surface", "accent"),
    ("surface", "text"),
    ("text", "accent-tint"),
    ("muted", "accent-tint"),
    ("base", "surface"),
    ("base", "base-tint"),
    ("text", "base-tint"),
    ("muted", "base-tint"),
    ("info", "surface"),
    ("info", "info-tint"),
    ("text", "info-tint"),
    ("muted", "info-tint"),
    ("violet", "surface"),
    ("violet", "violet-tint"),
    ("text", "violet-tint"),
    ("muted", "violet-tint"),
    ("text", "note-tint"),
    ("muted", "note-tint"),
    ("note-text", "note-tint"),
    ("danger", "surface"),
    ("danger", "danger-tint"),
    ("muted", "danger-tint"),
    ("surface", "danger"),
]
"""Alle Text-Hintergrund-Paare, die die Oberfläche verwendet (mindestens 4,5 : 1)."""

STATUS_STYLES: dict[str, tuple[str, str]] = {
    "Keine Eingabe": ("canvas", "muted"),
    "Eingabe prüfen": ("note-tint", "note-text"),
    "Plan zulässig": ("accent-tint", "accent"),
    "Plan prüfen": ("danger-tint", "danger"),
}
"""Status-Chip: Fläche und Schrift je Cockpit-Status (Input!R8)."""

TONES: dict[str, tuple[str, str]] = {
    "mint": ("accent-tint", "accent"),
    "sky": ("info-tint", "info"),
    "peach": ("base-tint", "base"),
    "lavender": ("violet-tint", "violet"),
}
"""Tönung für Kennzahlen: Fläche und Schriftfarbe (Paare in TEXT_PAIRS)."""

PACKAGE_VARS = (
    "font-display", "font-body", "font-mono", "text-xs", "text-sm", "text-base", "text-lg", "text-xl",
    "text-2xl", "text-3xl", "text-4xl", "leading-body", "leading-tight", "tracking-display", "space-1",
    "space-2", "space-3", "space-4", "space-5", "space-6", "space-8", "space-12", "section-y-desktop",
    "section-y-tablet", "section-y-phone", "radius-sm", "radius-md", "radius-lg", "radius-pill",
    "elev-ring", "elev-raised", "elev-soft", "focus-ring", "motion-fast", "motion-base", "ease-standard",
    "container-max", "container-gutter-desktop", "container-gutter-tablet", "container-gutter-phone",
)  # fmt: skip
"""Nicht-Farb-Tokens des Pakets, unverändert als CSS-Variablen ausgegeben."""

CSS = """
@font-face { font-family: 'Jost'; font-weight: 300 700; font-display: swap;
  src: url('/tk-fonts/Jost-Variable-latin.woff2') format('woff2');
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2190-2199, U+2212; }
@font-face { font-family: 'Jost'; font-weight: 300 700; font-display: swap;
  src: url('/tk-fonts/Jost-Variable-latin-ext.woff2') format('woff2');
  unicode-range: U+0100-024F, U+0259, U+1E00-1EFF, U+2020, U+20A0-20AB, U+20AD-20CF, U+2113, U+2C60-2C7F, U+A720-A7FF; }
/* Jost has no subscript two; CO₂ falls back to the system face, so it is set with .tk-sub2 in markup. */
:root {
%(tokens)s
  /* Contained width like the group's references (deviation 4 in tk-overrides.css). */
  --gutter: clamp(var(--container-gutter-phone), 4vw, 48px);
  --page-max: calc(1120px + 2 * var(--gutter));
  --nav-h: 68px;
}
%(tones)s
html { scroll-behavior: smooth; font-family: var(--font-body); }
code, kbd, samp, pre, .leaflet-container, .leaflet-control-attribution, .leaflet-tooltip,
.leaflet-control-zoom a, .leaflet-control-zoom span { font-family: var(--font-body); }
/* Quasar's own glyphs (select, expansion, tab arrows) drawn with the Lucide set: one icon family. */
.q-select__dropdown-icon.material-icons, .q-expansion-item__toggle-icon.material-icons, .q-tabs__arrow.material-icons {
  color: transparent !important; text-shadow: none !important; position: relative; }
.q-select__dropdown-icon.material-icons::before, .q-expansion-item__toggle-icon.material-icons::before,
.q-tabs__arrow.material-icons::before { content: ""; position: absolute; inset: 0; margin: auto; width: 20px; height: 20px;
  background: var(--text); -webkit-mask: var(--icon-chevron-down) center / contain no-repeat; mask: var(--icon-chevron-down) center / contain no-repeat; }
.q-tabs__arrow--left.material-icons::before { -webkit-mask-image: var(--icon-chevron-left); mask-image: var(--icon-chevron-left); }
.q-tabs__arrow--right.material-icons::before { -webkit-mask-image: var(--icon-chevron-right); mask-image: var(--icon-chevron-right); }
body { background: var(--bg); color: var(--text); font-family: var(--font-body); font-size: 16px;
  line-height: var(--leading-body); -webkit-font-smoothing: antialiased; }
.q-field, .q-btn, .q-tab, .q-table, .q-item, .q-chip, .q-menu, .q-tooltip { font-family: var(--font-body); }
.nicegui-content { padding: 0; }
.tk-page { width: 100%%; max-width: var(--page-max); margin: 0 auto; box-sizing: border-box;
  padding: 0 var(--gutter) var(--space-12); gap: 0; }
.tk-prose { color: var(--text-soft); max-width: 68ch; }
.tk-display { font-family: var(--font-display); font-weight: 500; letter-spacing: -0.025em; }

/* ---------- Typografie ---------- */
.tk-title { font-family: var(--font-display); font-size: var(--text-lg); font-weight: 400; }
.tk-section { font-size: 16px; font-weight: 500; }
.tk-label { color: var(--muted); font-size: 14px; font-weight: 400; }
.tk-kicker { color: var(--muted); font-size: 15px; font-weight: 400; }
.tk-dot { color: var(--text); }
.tk-num { font-variant-numeric: tabular-nums; }
.tk-kpi { font-family: var(--font-display); font-size: var(--text-xl); font-variant-numeric: tabular-nums; }
.tk-delta-down, .tk-delta-up { color: var(--text-soft); font-weight: 600; }
.tk-ist { color: var(--base); }

/* ---------- Navigation ---------- */
.tk-nav { position: sticky; top: 0; z-index: 1100; width: 100%%; background: var(--bg);
  border-bottom: 1px solid transparent; transition: border-color var(--motion-base) var(--ease-standard); }
.tk-nav { border-bottom-color: var(--line); }
.tk-nav-inner { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: var(--space-6);
  height: var(--nav-h); margin: 0; padding: 0 24px; box-sizing: border-box; }
.tk-brand { display: inline-flex; align-items: baseline; gap: var(--space-2); text-decoration: none;
  color: var(--text); justify-self: start; }
.tk-logo { display: inline-flex; align-items: center; gap: 10px; color: inherit; }
.tk-logo-word { font-family: var(--font-display); font-size: 22px; font-weight: 500; letter-spacing: -0.02em; line-height: 1; }
.tk-wordmark { font-family: var(--font-display); font-size: 20px; font-weight: 600; letter-spacing: -0.03em; }
.tk-brand-name { font-size: 15px; font-weight: 500; color: var(--text-soft); }
.tk-pagenav { display: flex; gap: var(--space-2); justify-self: center; }
.tk-pagenav a { color: var(--muted); font-size: 16px; font-weight: 400; text-decoration: none;
  padding: 10px 14px; border-radius: var(--radius-pill); min-height: 44px; box-sizing: border-box;
  display: inline-flex; align-items: center;
  transition: background-color var(--motion-fast) var(--ease-standard), color var(--motion-fast); }
.tk-pagenav a:hover { color: var(--text); }
.tk-pagenav a[aria-current="page"] { color: var(--text); font-weight: 500; }
.tk-nav-cta { justify-self: end; }
.tk-sub2 { font-size: 0.6em; vertical-align: -0.12em; line-height: 0; }

/* ---------- Stepper ---------- */
.tk-steps { display: flex; align-items: center; gap: var(--space-2); width: 100%%; padding: var(--space-6) 0 0;
  flex-wrap: wrap; }
.tk-step { display: inline-flex; align-items: center; gap: var(--space-3); padding: 6px 16px 6px 6px;
  min-height: 44px; box-sizing: border-box; border-radius: var(--radius-pill); color: var(--muted);
  font-size: 14px; font-weight: 500; text-decoration: none;
  transition: background-color var(--motion-fast) var(--ease-standard), color var(--motion-fast); }
a.tk-step:hover { background: var(--canvas); color: var(--text); }
.tk-step-no { display: inline-grid; place-items: center; width: 30px; height: 30px; border-radius: 999px;
  border: 1px solid var(--line-strong); font-size: 13px; font-variant-numeric: tabular-nums; color: var(--muted);
  background: var(--surface); }
.tk-step-meta { color: var(--muted); font-weight: 400; }
.tk-step[aria-current="step"] { color: var(--text); background: var(--surface); }
.tk-step[aria-current="step"] .tk-step-no { background: var(--text); border-color: var(--text); color: var(--surface); }
.tk-step.is-done .tk-step-no { background: var(--bg); border-color: var(--line-strong); color: var(--text); }
.tk-step[aria-disabled="true"] { cursor: default; }
.tk-step-sep { width: 24px; height: 1px; background: var(--line-strong); }

/* ---------- Seitenkopf (Arbeitsseiten) ---------- */
.tk-head { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-3);
  padding: var(--space-12) 0 var(--space-8);
  width: 100%%; }
.tk-head-title { font-family: var(--font-display); font-weight: 500; font-size: 28px;
  line-height: 1.1; letter-spacing: var(--tracking-display); margin: 0; color: var(--text); }

/* ---------- Karten, Kennzahlen ---------- */
.tk-panel { background: var(--surface); box-shadow: var(--elev-soft); border-radius: var(--radius-lg);
  padding: clamp(24px, 4vw, 48px); width: 100%%; box-sizing: border-box; }
.tk-card { background: var(--surface); box-shadow: var(--elev-soft); border-radius: var(--radius-md);
  padding: var(--space-6); }
.tk-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-8); width: 100%%;
  box-sizing: border-box; padding: clamp(24px, 3vw, 40px); background: var(--surface); box-shadow: var(--elev-soft);
  border-radius: var(--radius-lg); }
.tk-stat { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-2); min-width: 0; }
.tk-stat-label { color: var(--muted); font-size: 14px; font-weight: 500; }
.tk-stat-value { font-family: var(--font-display); font-weight: 500; font-size: clamp(28px, 2.4vw, 36px); line-height: 1.1;
  letter-spacing: -0.025em; font-variant-numeric: tabular-nums; color: var(--text); }
.tk-stat-meta { display: flex; align-items: baseline; justify-content: center; gap: var(--space-3); flex-wrap: wrap; color: var(--muted);
  font-size: 13px; }
.tk-stat .tk-link { align-self: center; margin-top: var(--space-2); color: var(--muted); font-size: 13px;
  text-decoration-color: color-mix(in oklab, var(--muted), transparent 60%%); }
.tk-stat .tk-link:hover { color: var(--text); text-decoration-color: var(--text); }
.tk-delta-chip { display: inline-flex; font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; }
.tk-delta-chip.down, .tk-delta-chip.up { color: var(--text-soft); }
.tk-delta-chip.flat { color: var(--muted); }

/* ---------- Abschnitte ---------- */
.tk-sec { display: flex; flex-direction: column; gap: var(--space-5); width: 100%%; padding: var(--space-8) 0;
  scroll-margin-top: 80px; }
.tk-sec-head { display: flex; flex-direction: column; gap: var(--space-2); }
.tk-sec-body { min-width: 0; display: flex; flex-direction: column; gap: var(--space-5); }
.tk-sec-title { display: flex; align-items: baseline; gap: var(--space-3); font-family: var(--font-display);
  font-size: var(--text-xl); font-weight: 400; margin: 0; }
.tk-sec-num { color: var(--muted); font-family: var(--font-body); font-size: 13px; font-weight: 500;
  font-variant-numeric: tabular-nums; }
.tk-step-status { color: var(--muted); font-size: 14px; }
.tk-step-status:empty { display: none; }
.tk-group { color: var(--text); font-size: 16px; font-weight: 500; width: 100%%; margin-top: var(--space-4); }
.tk-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-5) var(--space-6); width: 100%%; }
.tk-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-5) var(--space-6);
  width: 100%%; align-items: start; }

/* ---------- Begleitweg (Planer) ---------- */
.tk-journey { position: relative; width: 100%%; padding-bottom: var(--space-12); }
.tk-rail { position: absolute; left: 23px; top: 0; width: 2px; height: 0; background: var(--line-strong);
  border-radius: 2px; pointer-events: none; }
.tk-rail-fill { width: 100%%; height: 0; background: var(--text); border-radius: 2px;
  transition: height 260ms var(--ease-standard); }
.tk-stages { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--space-8); }
.tk-stage:not(.is-locked) + .tk-stage { margin-top: var(--space-6); }
.tk-stage { position: relative; padding-left: 80px; display: flex; flex-direction: column; gap: var(--space-5);
  scroll-margin-top: calc(var(--nav-h) + 24px); transition: opacity var(--motion-base) var(--ease-standard); }
.tk-node { position: absolute; left: 0; top: 0; z-index: 1; display: grid; place-items: center; width: 48px; height: 48px;
  border-radius: 999px; background: var(--surface); border: 2px solid var(--line-strong); color: var(--muted);
  font-size: 17px; font-weight: 500; font-variant-numeric: tabular-nums;
  transition: background-color var(--motion-base), border-color var(--motion-base), color var(--motion-base); }
.tk-stage.is-active .tk-node { background: var(--text); border-color: var(--text); color: var(--bg);
  animation: tk-pulse 2.4s var(--ease-standard) infinite; }
.tk-stage.is-done .tk-node { background: var(--bg); border-color: var(--text); color: var(--text); }
/* Locked steps collapse to number and title; the next one opens once the previous is done. */
.tk-stage.is-locked .tk-stage-body, .tk-stage.is-locked .tk-stage-actions { display: none; }
.tk-stage.is-locked .tk-stage-title { color: var(--muted); font-size: 20px; font-weight: 500; }
.tk-stage.is-active .tk-stage-body, .tk-stage.is-active .tk-stage-actions {
  animation: tk-rise 420ms var(--ease-standard) both; }
.tk-stage-head { display: flex; align-items: center; gap: var(--space-4); flex-wrap: wrap; min-height: 48px; }
.tk-stage-title { font-family: var(--font-display); font-weight: 500; font-size: 28px;
  line-height: 1.15; letter-spacing: -0.025em; margin: 0; color: var(--text); }
.tk-stage-status { color: var(--muted); font-size: 14px; font-weight: 500; }
.tk-stage-status:empty { display: none; }
.tk-stage-body { display: flex; flex-direction: column; gap: var(--space-5); min-width: 0; box-sizing: border-box;
  padding: clamp(20px, 3vw, 36px); background: var(--surface); box-shadow: var(--elev-soft); border-radius: var(--radius-lg); }
/* Panels inside the stage panel lose their own surface, so nothing is boxed twice. */
.tk-stage-body .tk-card, .tk-stage-body .tk-stats { box-shadow: none; padding: 0; border-radius: 0; }
.tk-stage-actions { display: flex; align-items: center; gap: var(--space-4); flex-wrap: wrap; }
.tk-stage-actions:empty { display: none; }
.tk-net { display: flex; flex-direction: column; gap: var(--space-3); padding: 0; background: none; }
.tk-stage .tk-result-head { padding: 0; }
@keyframes tk-pulse { 0%%, 100%% { box-shadow: 0 0 0 0 color-mix(in oklab, var(--text), transparent 70%%); }
  50%% { box-shadow: 0 0 0 10px color-mix(in oklab, var(--text), transparent 100%%); } }
.tk-wiz-count { color: var(--text-soft); font-size: var(--text-base); }
.tk-choices { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-4); width: 100%%; }
.tk-choice { display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-1); text-align: left;
  padding: var(--space-5) var(--space-6); min-height: 96px; box-sizing: border-box; cursor: pointer;
  background: var(--bg); border: 0; border-radius: var(--radius-md); box-shadow: none;
  font-family: var(--font-body); color: var(--text);
  transition: box-shadow var(--motion-fast) var(--ease-standard), transform var(--motion-fast) var(--ease-standard); }
.tk-choice:hover { box-shadow: inset 0 0 0 1px var(--line-strong); }
.tk-choice:active { transform: scale(0.99); }
.tk-choice[aria-pressed="true"] { box-shadow: inset 0 0 0 2px var(--text); }
.tk-choice-title { font-size: 16px; font-weight: 600; }
.tk-choice-meta { color: var(--muted); font-size: 14px; }
.tk-wiz-panel { width: 100%%; }
.tk-checks { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-4); width: 100%%; }
.tk-check { display: flex; flex-direction: column; gap: var(--space-1); padding-top: var(--space-4);
  border-top: 1px solid var(--line); }
.tk-check-value { font-family: var(--font-display); font-size: var(--text-2xl); line-height: 1; font-variant-numeric: tabular-nums; }
.tk-check.is-ok .tk-check-value { color: var(--accent); }
.tk-check.is-bad .tk-check-value { color: var(--danger); }

/* ---------- Ergebnis ---------- */
.tk-result-head { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-6);
  padding: var(--space-12) 0 var(--space-8); width: 100%%; }
.tk-result-big { font-family: var(--font-display); font-weight: 500; font-size: 40px;
  line-height: 1.05; letter-spacing: -0.03em; color: var(--text); margin: 0; font-variant-numeric: tabular-nums; }
.tk-result-big .tk-mark { color: var(--text); }
.tk-result-head .tk-toolbar { justify-content: center; }
.tk-result-sub { color: var(--text-soft); font-size: var(--text-base); margin-top: var(--space-3); }
.tk-toolbar { display: flex; align-items: center; gap: var(--space-4); flex-wrap: wrap; }
.tk-toolbar-end { margin-left: auto; display: flex; align-items: center; gap: var(--space-3); flex-wrap: wrap; }
.tk-endbar { display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); flex-wrap: wrap;
  width: 100%%; margin-top: var(--space-12); padding-top: var(--space-6); border-top: 1px solid var(--line); }

/* ---------- Info ---------- */
.tk-docs { display: grid; grid-template-columns: 240px minmax(0, 1fr); column-gap: var(--space-12); width: 100%%;
  align-items: start; }
.tk-docs .q-tabs--vertical { position: sticky; top: 96px; border: 0; border-left: 1px solid var(--line); height: auto; }
.tk-docs .q-tabs--vertical .q-tab--active { color: var(--text); background: var(--canvas); }
.tk-docs .q-tabs--vertical .q-tab--active .q-tab__label { font-weight: 600; }
.tk-docs .q-tabs--vertical .q-tab:hover { color: var(--text); background: var(--canvas); }
.tk-docs .q-tabs--vertical .q-tab { justify-content: flex-start; padding: 0 var(--space-4); min-height: 44px;
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0; }
.tk-docs .q-tabs--vertical .q-tab__content { justify-content: flex-start; }
.tk-docs .q-tabs--vertical .q-tab__indicator { width: 2px; left: -1px; right: auto; background: var(--text); }
.tk-docs .q-tab-panel { padding-top: 0; }
.tk-cols { list-style: none; margin: 0; padding: 0; align-items: start; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-4); width: 100%%; }
.tk-col { display: flex; flex-direction: column; gap: var(--space-2); padding-top: var(--space-5); min-width: 0;
  border-top: 1px solid var(--line); }
.tk-col-no { color: var(--muted); font-size: 13px; font-weight: 500; font-variant-numeric: tabular-nums; }
.tk-col-title { font-family: var(--font-display); font-size: var(--text-lg); color: var(--text); margin: 0; }
.tk-col-text { color: var(--text-soft); font-size: 15px; line-height: 1.6; }
.tk-col .tk-link { align-self: flex-start; margin-top: var(--space-1); }

/* ---------- Startseite ---------- */
.tk-land-hero { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-12);
  width: 100%%; padding: var(--space-12) 0 0; }
.tk-land-intro { display: flex; flex-direction: column; align-items: center; }
.tk-land-hero + .tk-stats { margin-top: var(--space-6); }
.tk-land-title { font-family: var(--font-display); font-weight: 500; font-size: clamp(40px, 5vw, 64px);
  line-height: 1.08; letter-spacing: -0.035em; margin: 0; color: var(--text); }
.tk-land-sub { color: var(--text-soft); font-size: clamp(var(--text-base), 1.3vw, var(--text-lg)); line-height: 1.55;
  max-width: 40ch; margin-top: var(--space-5); }
.tk-land-actions { display: flex; align-items: center; justify-content: center; gap: var(--space-6); flex-wrap: wrap;
  margin-top: var(--space-8); }
.tk-land-visual { display: flex; flex-direction: column; gap: var(--space-4); min-width: 0; }
.tk-land-hero .tk-land-visual { width: 100%%; box-sizing: border-box; padding: clamp(20px, 3vw, 40px);
  background: var(--surface); box-shadow: var(--elev-soft); border-radius: var(--radius-lg); }
.tk-land-visual-head { display: flex; justify-content: flex-end; align-items: center; gap: var(--space-3); }
.tk-land-svg svg { display: block; width: 100%%; height: auto; max-height: 560px; margin: 0 auto; }
.tk-land-legend { display: flex; align-items: center; gap: var(--space-5); flex-wrap: wrap; justify-content: center;
  color: var(--muted); font-size: 13px; line-height: 1.4; }
.tk-land-legend span { display: inline-flex; align-items: center; gap: var(--space-2); }
.tk-land-legend i { display: inline-block; width: 20px; height: 0; border-top: 2px solid currentColor; }
.tk-land-legend i.is-dash { border-top-style: dashed; }

/* Map story: single trips fade, bundled tours and rail draw in, the saving appears; one 12 s loop. */
.tk-story-ist { animation: tk-story-ist 12s var(--ease-standard) infinite; }
.tk-story-plan path { stroke-dasharray: 1; stroke-dashoffset: 1; animation: tk-story-draw 12s var(--ease-standard) infinite; }
.tk-story-cap { opacity: 0; animation: tk-story-cap 12s var(--ease-standard) infinite; }
.tk-story-tag { animation: tk-story-ist 12s var(--ease-standard) infinite; }
.tk-story-tag.is-plan { opacity: 0; animation-name: tk-story-cap; }
@keyframes tk-story-ist { 0%%, 22%% { opacity: 1; } 34%%, 90%% { opacity: 0; } 100%% { opacity: 1; } }
@keyframes tk-story-draw { 0%%, 30%% { stroke-dashoffset: 1; opacity: 1; } 56%%, 88%% { stroke-dashoffset: 0; opacity: 1; }
  96%% { stroke-dashoffset: 0; opacity: 0; } 100%% { stroke-dashoffset: 1; opacity: 0; } }
@keyframes tk-story-cap { 0%%, 52%% { opacity: 0; } 60%%, 88%% { opacity: 1; } 96%%, 100%% { opacity: 0; } }
/* Without motion (and inside the planner) the map shows the final Nachher state. */
.tk-story-static .tk-story-ist, .tk-story-static .tk-story-tag { animation: none; opacity: 0; }
.tk-story-static .tk-story-plan path { animation: none; stroke-dashoffset: 0; }
.tk-story-static .tk-story-cap, .tk-story-static .tk-story-tag.is-plan { animation: none; opacity: 1; }
.tk-net .tk-land-svg svg { max-height: 560px; margin: 0 auto; }
.tk-net .tk-story-tag { display: none; }
@media (prefers-reduced-motion: reduce) {
  .tk-story-ist, .tk-story-tag { opacity: 0 !important; }
  .tk-story-plan path { stroke-dashoffset: 0 !important; }
  .tk-story-cap, .tk-story-tag.is-plan { opacity: 1 !important; }
}

.tk-band { width: 100%%; padding: var(--space-12) 0 0; }
.tk-band-title { font-family: var(--font-display); font-weight: 500; font-size: clamp(28px, 3vw, 40px);
  letter-spacing: -0.025em; line-height: 1.15; margin: 0 0 var(--space-8); text-align: center; color: var(--text); }
.tk-flow { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-8); width: 100%%;
  box-sizing: border-box; padding: clamp(24px, 3vw, 40px); background: var(--surface); box-shadow: var(--elev-soft);
  border-radius: var(--radius-lg); }
.tk-flow-card { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-2);
  padding: var(--space-3); color: var(--text); text-decoration: none;
  transition: border-color var(--motion-fast) var(--ease-standard); }
.tk-flow-card:hover .tk-flow-title { color: var(--text); }
.tk-flow-no { color: var(--muted); font-size: 13px; font-weight: 500; font-variant-numeric: tabular-nums; }
.tk-flow-title { font-size: 20px; font-weight: 500; letter-spacing: -0.02em; line-height: 1.25; }
.tk-final { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-6);
  width: 100%%; box-sizing: border-box; margin-top: var(--space-12); padding: clamp(32px, 5vw, 64px);
  background: var(--surface); box-shadow: var(--elev-soft); border-radius: var(--radius-lg); }

/* ---------- Footer ---------- */
.tk-foot { display: grid; grid-template-columns: 1fr auto 1fr; align-items: baseline; gap: var(--space-6);
  width: 100%%; padding: 14vh 0 30px; font-size: 14px; color: var(--text-soft); }
.tk-foot a { color: var(--text); text-decoration: none; }
.tk-foot a:hover { text-decoration: underline; text-underline-offset: 3px; }
.tk-foot-links { display: flex; gap: var(--space-6); flex-wrap: wrap; justify-content: center; }
.tk-foot-end { justify-self: end; text-align: right; }
.tk-foot-credits { grid-column: 1 / -1; display: grid; gap: 8px; font-size: 14px; color: var(--text-soft); line-height: 1.5;
  max-width: 64ch; }
.tk-foot-summary { cursor: pointer; color: var(--text); }

.tk-schema { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.tk-schema > div { display: inline-flex; gap: 6px; align-items: baseline; padding: 4px 10px; border-radius: var(--radius-pill);
  background: var(--canvas); color: var(--text-soft); font-size: 13px; }
.tk-schema b { color: var(--muted); font-weight: 600; }
@media (max-width: 1023px) { .tk-two-col { flex-wrap: wrap !important; } .tk-two-col > * { width: 100%% !important; } }

/* ---------- Hinweise und Chips ---------- */
.tk-chip { display: inline-flex; align-items: center; gap: var(--space-2); border-radius: var(--radius-pill);
  padding: 6px 12px; font-size: 13px; font-weight: 600; }
.tk-chip.is-quiet { background: none !important; padding: 6px 0; }
.tk-chip::before { content: ""; width: 7px; height: 7px; border-radius: 999px; background: currentColor; }
.tk-note { background: var(--note-tint); color: var(--text); border-radius: var(--radius-sm); padding: var(--space-3) var(--space-4); }
.tk-error { background: var(--danger-tint); color: var(--danger); border-radius: var(--radius-sm); padding: var(--space-3) var(--space-4); }
.tk-success { background: var(--accent-tint); color: var(--accent); border-radius: var(--radius-sm); padding: var(--space-3) var(--space-4); }
.tk-empty { display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-3); padding: var(--space-6);
  border: 1px dashed var(--line-strong); border-radius: var(--radius-md); }

/* ---------- Felder ---------- */
.tk-field { display: flex; flex-direction: column; gap: 6px; width: 100%%; }
.tk-field-label { color: var(--text); font-size: 14px; font-weight: 500; }
.tk-field-label .tk-id { color: var(--muted); font-weight: 500; margin-right: 6px; font-variant-numeric: tabular-nums; }
.tk-help { color: var(--muted); font-size: 13px; line-height: 1.45; }
.tk-help:empty { display: none; }
.q-field--outlined .q-field__control { border-radius: var(--radius-sm); background: var(--surface); min-height: 48px;
  transition: background-color var(--motion-fast) var(--ease-standard); }
.q-field--outlined .q-field__control:before { border-color: var(--line-strong); transition: border-color var(--motion-fast); }
.q-field--outlined:hover .q-field__control:before { border-color: var(--muted); }
.q-field--outlined.q-field--focused .q-field__control:after { border-color: var(--text); border-width: 2px !important; }
.q-field--error .q-field__bottom { color: var(--danger); }
.q-field__suffix { color: var(--muted); font-size: 14px; font-weight: 500; }
.q-field__native, .q-field__input { font-variant-numeric: tabular-nums; }
.q-field__native::placeholder { color: var(--muted); opacity: 1; }
.tk-field--changed .q-field__control { background: var(--accent-tint); }
.tk-field--changed .tk-help { color: var(--accent); font-weight: 500; }
.tk-rule-big .q-field__native { font-family: var(--font-display); font-size: var(--text-lg); }

/* ---------- Schaltflächen ---------- */
.q-btn { border-radius: 6px; font-weight: 500; letter-spacing: 0; padding: 6px 18px; min-height: 44px;
  transition: transform var(--motion-fast) var(--ease-standard), background-color var(--motion-fast) var(--ease-standard),
  box-shadow var(--motion-fast) var(--ease-standard); }
/* Darken via inset overlay: Quasar's layered .bg-primary !important beats any background override. */
.q-btn--unelevated.bg-primary:hover { box-shadow: inset 0 0 0 999px rgba(32, 25, 20, 0.10); }
.q-btn--unelevated.bg-primary:active { box-shadow: inset 0 0 0 999px rgba(32, 25, 20, 0.18); }
.q-btn:active { transform: scale(0.98); }
.q-btn.disabled, .q-btn[disabled] { opacity: 0.45 !important; }
.tk-btn-lg.q-btn { min-height: 44px; padding: 6px 20px; font-size: 16px; }
.tk-cta.is-loading { pointer-events: none; overflow: hidden; }
.tk-cta.is-loading .q-btn__content { opacity: 0.72; }
.tk-cta.is-loading::after { content: ""; position: absolute; left: 0; bottom: 0; width: 40%%; height: 2px;
  background: var(--brand-on); opacity: 0.8; animation: tk-slide 900ms var(--ease-standard) infinite; }
/* Outline buttons use Quasar color "dark" (= --text): Quasar sits in a cascade layer, so its !important wins. */
.q-btn--outline:before { border-color: var(--text) !important; opacity: 0.85; }
.q-btn--outline:hover { background: var(--canvas); }
.q-btn--flat { padding: 6px 12px; }
.tk-cta .q-btn__content::after { content: ""; width: 16px; height: 16px; background: currentColor;
  -webkit-mask: var(--icon-arrow-right) center / contain no-repeat; mask: var(--icon-arrow-right) center / contain no-repeat; margin-left: 10px; transition: transform var(--motion-fast) var(--ease-standard); }
.tk-cta:hover .q-btn__content::after { transform: translateX(3px); }
.tk-back .q-btn__content::before { content: ""; width: 16px; height: 16px; background: currentColor; margin-right: 10px;
  -webkit-mask: var(--icon-arrow-left) center / contain no-repeat; mask: var(--icon-arrow-left) center / contain no-repeat; }
.tk-link { position: relative; color: var(--text); text-decoration: underline; text-decoration-thickness: 1px;
  text-underline-offset: 3px; text-decoration-color: color-mix(in oklab, var(--text), transparent 60%%);
  cursor: pointer; background: none; border: 0; padding: 0; font-size: 14px; font-weight: 500;
  transition: text-decoration-color var(--motion-fast); }
.tk-link:hover { text-decoration-color: var(--text); }
.tk-link.q-btn { padding: 0; min-height: 0; border-radius: 0; }
.tk-link.q-btn .q-focus-helper { display: none; }

/* ---------- Umschalter ---------- */
.tk-segment { display: inline-flex; gap: 2px; padding: 4px; border-radius: var(--radius-pill); background: var(--canvas); }
.tk-segment button { padding: 8px 16px; min-height: 40px; font-size: 14px; font-weight: 500; color: var(--text-soft);
  border-radius: var(--radius-pill); background: transparent; border: 0; cursor: pointer; font-family: var(--font-body);
  transition: background-color var(--motion-fast) var(--ease-standard), color var(--motion-fast); }
.tk-segment button:hover { color: var(--text); }
.tk-segment button[aria-pressed="true"] { background: var(--surface); color: var(--text); font-weight: 600; }

/* ---------- Tabs ---------- */
.q-tabs { border-bottom: 1px solid var(--line); }
.q-tab { color: var(--muted); padding: 0 var(--space-4); min-height: 44px; }
/* Quasar fades inactive tabs with opacity; the muted ink already sets them apart (4.5:1 needs full opacity). */
.q-tab--inactive { opacity: 1; }
.q-tab--active { color: var(--text); }
.q-tab__label { font-weight: 500; font-size: 15px; }
.q-tab__indicator { height: 2px; background: var(--text); }
.tk-pilltabs.q-tabs { border-bottom: 0; }
.tk-pilltabs .q-tab { border-radius: var(--radius-pill); margin-right: var(--space-1); min-height: 44px;
  padding: 0 var(--space-4); transition: background-color var(--motion-fast) var(--ease-standard); }
.tk-pilltabs .q-tab:hover { background: var(--canvas); }
.tk-pilltabs .q-tab--active { background: var(--text); color: var(--surface); }
.tk-pilltabs .q-tab__indicator { display: none; }
.q-tab-panel { padding: var(--space-6) 0 0; }
.q-tab-panels { background: transparent; }
.q-uploader { border-radius: var(--radius-md); box-shadow: none; border: 1px dashed var(--line-strong); background: var(--surface); }
.q-expansion-item .q-item { border-radius: var(--radius-sm); padding-left: var(--space-1); min-height: 44px; }
.q-menu { border-radius: var(--radius-sm); box-shadow: var(--elev-raised); background: var(--surface); }

/* ---------- Tabellen ---------- */
.q-table__container, .q-table__card { background: transparent; box-shadow: none; }
.q-table th { font-weight: 500; color: var(--muted); font-size: 13px; }
.q-table td { font-variant-numeric: tabular-nums; }
.q-table thead tr, .q-table tbody td { border-color: var(--line); }
.q-table tbody tr { transition: background-color var(--motion-fast); }
.q-table tbody tr:hover > td { background: var(--canvas); }

/* ---------- Karte und Fortschritt ---------- */
.leaflet-tile-pane { filter: grayscale(1) contrast(0.9) brightness(1.06); }
.leaflet-container { border-radius: var(--radius-md); background: var(--canvas); }
.leaflet-tooltip.tk-map-label { background: color-mix(in oklab, var(--surface), transparent 15%%); border: 0;
  box-shadow: none; padding: 0 4px; font-size: 11px; font-weight: 500; color: var(--text); border-radius: 4px; }
.leaflet-tooltip.tk-map-label::before { display: none; }
.leaflet-tooltip.tk-map-start { font-size: 12px; font-weight: 600; }
.tk-progress { height: 2px; background: var(--line); overflow: hidden; border-radius: 2px; }
.tk-progress > div { height: 100%%; width: 40%%; background: var(--text); animation: tk-slide 900ms var(--ease-standard) infinite; }
:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
.tk-choice:focus-visible { outline: none; box-shadow: var(--focus-ring); }
.tk-footer { color: var(--muted); font-size: 13px; padding-top: var(--space-6); }

/* ---------- Bewegung ---------- */
@keyframes tk-rise { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
@keyframes tk-slide { from { transform: translateX(-100%%); } to { transform: translateX(250%%); } }
.tk-reveal { animation: tk-rise 480ms var(--ease-standard) both; animation-delay: var(--delay, 0ms); }
.tk-js .tk-inview { transition: opacity 600ms var(--ease-standard), transform 600ms var(--ease-standard);
  transition-delay: var(--delay, 0ms); }
.tk-js .tk-inview:not(.is-in) { opacity: 0; transform: translateY(16px); }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; }
  .tk-js .tk-inview:not(.is-in) { opacity: 1; transform: none; }
}

/* ---------- Breakpoints ---------- */
@media (max-width: 1279px) { .tk-choices { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 1023px) {
  .tk-nav-inner { grid-template-columns: auto 1fr auto; }
  .tk-brand-name { display: none; }
  .tk-pagenav { gap: 0; }
  .tk-docs { grid-template-columns: 1fr; }
  .tk-docs .q-tabs--vertical { position: static; border-left: 0; margin-bottom: var(--space-6); }
  .tk-foot { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tk-foot > :first-child { grid-column: 1 / -1; }
  .tk-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tk-grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 699px) {
  :root { --nav-h: 60px; }
  .tk-nav-inner { grid-template-columns: auto 1fr; }
  .tk-nav-cta { display: none; }
  .tk-pagenav { justify-self: end; }
  .tk-nav-inner { padding: 0 20px; }
  .tk-foot { grid-template-columns: 1fr; gap: 12px; }
  .tk-foot-links { justify-content: flex-start; gap: 8px 20px; }
  .tk-foot-end { justify-self: start; text-align: left; }
  .tk-pagenav a { font-size: 14px; padding: 10px 6px; }
  .tk-steps { flex-wrap: nowrap; gap: 4px; }
  .tk-step { padding-right: 6px; gap: 6px; }
  .tk-step-label, .tk-step-meta { display: none; }
  .tk-step-sep { width: 10px; }
  .tk-segment button { padding: 8px 10px; }
  .tk-choices, .tk-checks, .tk-flow, .tk-cols, .tk-grid-2, .tk-grid-3, .tk-foot { grid-template-columns: 1fr; }
  .tk-stats { gap: var(--space-3); }
  .tk-stats, .tk-flow { padding: var(--space-5); }
  .tk-stage-body { padding: var(--space-4); }
  .tk-rail { left: 15px; }
  .tk-node { width: 32px; height: 32px; font-size: 15px; }
  .tk-stage { padding-left: 48px; }
  .tk-stage-head { min-height: 32px; }
  .tk-result-head { padding-top: var(--space-8); }
  .q-btn-toggle { flex-wrap: wrap; }
}
@media (max-width: 420px) {
  .tk-pagenav a { white-space: nowrap; }
  .tk-pagenav a:not([aria-current="page"]):nth-child(1), .tk-pagenav a:not([aria-current="page"]):nth-child(3) { display: none; }
  .tk-brand .tk-logo-word { display: none; }
}
"""


SCRIPT = """<script>
document.documentElement.classList.add('tk-js');
(() => {
  const nav = () => document.querySelector('.tk-nav')?.classList.toggle('is-scrolled', window.scrollY > 8);
  window.addEventListener('scroll', nav, {passive: true});
  const seen = new IntersectionObserver((items) => items.forEach((it) => {
    if (it.isIntersecting) { it.target.classList.add('is-in'); seen.unobserve(it.target); }
  }), {rootMargin: '0px 0px -8% 0px'});
  const watch = () => document.querySelectorAll('.tk-inview:not(.is-in)').forEach((el) => seen.observe(el));
  new MutationObserver(watch).observe(document.documentElement, {childList: true, subtree: true});
  watch();
  window.addEventListener('beforeprint', () => document.querySelectorAll('.tk-inview').forEach((el) => el.classList.add('is-in')));
})();
</script>"""
"""Kopfzeile mit Haarlinie nach dem Scrollen; Abschnitte mit ``tk-inview`` blenden beim Erreichen ein."""


def css() -> str:
    tokens = design_tokens()
    lines = [f"  --{name}: {tokens[name]};" for name in PACKAGE_VARS]
    lines += [f"  --{name}: {value};" for name, value in TOKENS.items()]
    tones = "\n".join(
        f".tk-tone-{name} {{ --tone-bg: var(--{bg}); --tone-ink: var(--{ink}); }}"
        for name, (bg, ink) in TONES.items()
    )
    return CSS % {"tokens": "\n".join(lines), "tones": tones}


_fonts_registered = False


def apply_theme() -> None:
    """Schrift, CSS-Tokens und Quasar-Farben für die aktuelle Seite setzen."""
    global _fonts_registered
    if not _fonts_registered:
        app.add_static_files("/tk-fonts", FONT_DIR)
        app.add_static_files("/tk-photos", PHOTO_DIR)
        # Quasar paints filled buttons with white text; on the tangerine fill the text is navy.
        ui.button.default_props("text-color=dark")
        _fonts_registered = True
    ui.add_css(css())
    ui.add_css(mask_css())
    ui.add_head_html(SCRIPT)
    ui.colors(
        primary=TOKENS["brand"],
        secondary=TOKENS["muted"],
        accent=TOKENS["accent"],
        positive=TOKENS["accent"],
        negative=TOKENS["danger"],
        info=TOKENS["info"],
        warning=TOKENS["note-text"],
        dark=TOKENS["text"],
    )
    ui.query("body").classes("tk-body")


def status_chip(status: str) -> ui.html:
    """Status-Chip als Abbild von Input!R8, immer mit Text."""
    bg, fg = STATUS_STYLES.get(status, ("canvas", "muted"))
    return ui.html(
        f'<span class="tk-chip is-quiet" role="status" style="background:var(--{bg});color:var(--{fg})">{status}</span>'
    )


class ScenarioToggle:
    """Segmentierte Auswahl Ist, M2, M3 als Pillen. Aktiv: helle Pille, fette Schrift, aria-pressed."""

    OPTIONS = (("Ist", "Ist"), ("M2", "M2 Bündelung"), ("M3", "M3 Bahn + Bündelung"))

    def __init__(self, value: str, on_change: Callable[[str], object]) -> None:
        self.value = value
        self._on_change = on_change
        self._buttons: dict[str, ui.element] = {}
        with ui.element("div").classes("tk-segment").props('role="group" aria-label="Szenario"'):
            for key, label in self.OPTIONS:
                btn = ui.element("button").props(f'type="button" aria-pressed="{str(key == value).lower()}"')
                with btn:
                    ui.label(label)
                btn.on("click", lambda _e, k=key: self.set(k))
                self._buttons[key] = btn

    def set(self, key: str) -> None:
        self.value = key
        for k, btn in self._buttons.items():
            btn.props(f'aria-pressed="{str(k == key).lower()}"')
        self._on_change(key)

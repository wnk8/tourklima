"""Design-System: Tokens aus open-design warm-editorial, Komponentenklassen, Bewegung.

Quelle der Werte ist ``docs/design-system`` (siehe PROVENANCE.md): ``tokens.css`` aus dem Paket,
unverändert, und ``tk-overrides.css`` mit den Projektergänzungen. Dieses Modul liest beide Dateien,
löst ``var(--…)`` gegen die Paketwerte auf und erzeugt daraus die CSS-Variablen; Komponenten verwenden
nur ``var(--…)``. Regeln: ``.claude/skills/design-system-tourklima/SKILL.md``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextvars import ContextVar
from functools import cache
from pathlib import Path

from nicegui import app, context, ui
from nicegui.slot import Slot

from tk.ui.icons import mask_css

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
GEO_DIR = Path(__file__).resolve().parents[1] / "assets" / "geo"
GEO_URL = "/tk-geo"
DESIGN_DIR = Path(__file__).resolve().parents[3] / "docs" / "design-system"
PACKAGE_TOKENS = DESIGN_DIR / "tokens.css"
OVERRIDES = DESIGN_DIR / "tk-overrides.css"
LIGHT = DESIGN_DIR / "tk-light.css"

MODES = ("dark", "light")
MODE_COOKIE = "tk-mode"
_forced: ContextVar[str | None] = ContextVar("tk_mode", default=None)

_DECL = re.compile(r"--([a-z0-9-]+)\s*:\s*([^;]+);")
_VAR = re.compile(r"^var\(--([a-z0-9-]+)\)$")
_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def _declarations(path: Path) -> dict[str, str]:
    text = _COMMENT.sub("", path.read_text(encoding="utf-8"))
    return {name: value.strip() for name, value in _DECL.findall(text)}


@cache
def design_tokens(look: str = "dark") -> dict[str, str]:
    """Alle Tokens: Paketwerte, darüber die Overrides (hell: dazu ``tk-light.css``); ``var(--x)`` in Overrides zeigt auf das Paket."""
    package = _declarations(PACKAGE_TOKENS)
    merged = dict(package)
    for name, value in _declarations(OVERRIDES).items():
        ref = _VAR.match(value)
        merged[name] = package[ref.group(1)] if ref else value
    if look == "light":
        merged.update(_declarations(LIGHT))
    return merged


def mode() -> str:
    """Dunkel oder hell: der Wert des Cookies beim Laden der Seite, sonst dunkel."""
    if (forced := _forced.get()) is not None:
        return forced
    if not Slot.get_stack():  # outside a page, e.g. tests or start-up; asking for the client would create one
        return "dark"
    try:
        light = context.client.request.cookies.get(MODE_COOKIE) == "light"
    except RuntimeError:
        return "dark"
    return "light" if light else "dark"


def per_mode[T](build: Callable[[], T]) -> dict[str, T]:
    """Baut einen Wert einmal je Darstellung; Farben darin gelten für diese Darstellung."""
    out = {}
    for look in MODES:
        token = _forced.set(look)
        out[look] = build()
        _forced.reset(token)
    return out


class Themed[V](Mapping[str, V]):
    """Wörterbuch, das je nach Darstellung der aktuellen Seite andere Farben liefert."""

    def __init__(self, build: Callable[[], dict[str, V]]) -> None:
        self._by = per_mode(build)

    def __getitem__(self, key: str) -> V:
        return self._by[mode()][key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._by[mode()])

    def __len__(self) -> int:
        return len(self._by[mode()])


class ThemedColors(Sequence[str]):
    """Farbliste, die der Darstellung der aktuellen Seite folgt."""

    def __init__(self, build: Callable[[], tuple[str, ...]]) -> None:
        self._by = per_mode(build)

    def __getitem__(self, i):  # type: ignore[no-untyped-def]
        return self._by[mode()][i]

    def __len__(self) -> int:
        return len(self._by[mode()])


def _hex(name: str) -> str:
    value = design_tokens(mode())[name]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"Token --{name} ist keine Farbe: {value}")
    return value.upper()


COLOR_NAMES = (
    "bg", "ground", "surface", "canvas", "field", "line", "line-strong", "text", "text-soft", "muted", "brand", "brand-on",
    "accent", "accent-tint", "base", "base-tint", "info", "info-tint", "violet", "violet-tint",
    "note-tint", "note-text", "danger", "danger-tint",
    "day-bg", "day-text", "day-soft", "good", "bad", "plan-1", "plan-2",
    "good-fill", "good-tint", "bad-tint", "mat", "shadow", "act", "stage", "stage-soft", "stage-rail",
)  # fmt: skip

TOKENS: Themed[str] = Themed(lambda: {name: _hex(name) for name in COLOR_NAMES})
"""Farbtokens der App (Hex), aufgelöst aus tokens.css und tk-overrides.css."""

MAP_LINES: Themed[tuple[str, str]] = Themed(
    lambda: {
        "ist": (_hex("map-ist"), ""),
        "lkw": (_hex("map-lkw"), ""),
        "bahn": (_hex("map-bahn"), "8 6"),
        "luft": (_hex("map-luft"), "4 6"),
        "strasse": (_hex("map-strasse"), ""),
        "auswahl": (_hex("map-auswahl"), ""),
    }
)
"""Kartenlinien: Farbe und Strichmuster (Muster zusätzlich zur Farbe)."""

START_COLORS = ThemedColors(lambda: tuple(_hex(f"start-{i}") for i in range(1, 6)))
"""Linienfarbe je Startort (Reihenfolge der Startorte alphabetisch); Szenario über das Muster."""

SELECTION_COLORS = ThemedColors(lambda: tuple(_hex(f"select-{i}") for i in range(1, 9)))
"""Ausgewählte Routen: kategoriale Farben, überall gleich."""

CHART_M2 = _hex("chart-m2")
"""Balkenfarbe M2 neben ``accent`` für M3 im Szenarienvergleich."""


MAP_PALETTE: Themed[str] = Themed(
    lambda: {
        "land": _hex("map-land"),
        "water": _hex("map-water"),
        "road": _hex("map-road"),
        "border": _hex("map-border"),
        "label": TOKENS["muted"],
        "ink": TOKENS["text"],
        "halo": TOKENS["bg"],
        "paper": _hex("map-paper"),
        "dim": _hex("map-dim"),
    }
)
"""Farben der Grundkarte und der Beschriftung (``map_canvas.js`` enthält selbst keine Farbwerte)."""

FONT_BODY = "Montserrat, system-ui, sans-serif"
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
    ("text", "ground"),
    ("text-soft", "ground"),
    ("muted", "ground"),
    ("danger", "ground"),
    ("note-text", "ground"),
    ("bg", "text"),
    ("canvas", "text"),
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
    ("day-text", "day-bg"),
    ("day-soft", "day-bg"),
    ("ground", "text"),
    ("ground", "text-soft"),
    ("info", "bg"),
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
    "font-display", "font-body", "font-mono", "text-xs", "text-sm", "text-md", "text-base", "text-lg", "text-xl",
    "text-2xl", "text-3xl", "text-4xl", "leading-body", "leading-tight", "tracking-display", "space-1",
    "space-2", "space-3", "space-4", "space-5", "space-6", "space-8", "space-12", "section-y-desktop",
    "section-y-tablet", "section-y-phone", "radius-sm", "radius-md", "radius-lg", "radius-pill",
    "elev-ring", "elev-raised", "elev-soft", "focus-ring", "motion-fast", "motion-base", "ease-standard",
    "container-max", "container-gutter-desktop", "container-gutter-tablet", "container-gutter-phone",
)  # fmt: skip
"""Nicht-Farb-Tokens des Pakets, unverändert als CSS-Variablen ausgegeben."""

CSS = """
/* Jost sets the wordmark only. */
@font-face { font-family: 'Jost'; font-weight: 300 700; font-display: swap;
  src: url('/tk-fonts/Jost-Variable-latin.woff2') format('woff2');
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2190-2199, U+2212; }
@font-face { font-family: 'Montserrat'; font-weight: 100 900; font-display: swap;
  src: url('/tk-fonts/Montserrat-Variable-latin.woff2') format('woff2');
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2190-2199, U+2212; }
@font-face { font-family: 'Montserrat'; font-weight: 100 900; font-display: swap;
  src: url('/tk-fonts/Montserrat-Variable-latin-ext.woff2') format('woff2');
  unicode-range: U+0100-024F, U+0259, U+1E00-1EFF, U+2020, U+20A0-20AB, U+20AD-20CF, U+2113, U+2C60-2C7F, U+A720-A7FF; }
/* The subscript two is not in the subset: headings set CO₂ with .tk-sub2 in markup. */
:root {
%(tokens)s
  --detail-w: clamp(356px, 24vw, 460px);
  /* One frame for every page: header, content and footer share the same outer edges. */
  color-scheme: %(mode)s;
  --ease-out: cubic-bezier(.16, 1, .3, 1);
  --gutter: clamp(16px, 4.17vw, 80px);
  --page-max: 1920px;
  --nav-h: 72px;
  --tabbar-h: 0px;
  --map-ist: %(ist)s;
  --pane-h: clamp(440px, 66vh, 760px);
}
%(tones)s
html { scroll-behavior: smooth; scroll-padding-top: calc(var(--nav-h) + 16px); font-family: var(--font-body); }
code, kbd, samp, pre, .maplibregl-map { font-family: var(--font-body); }
/* Quasar's own glyphs (select, expansion, tab arrows) drawn with the Lucide set: one icon family. */
.q-select__dropdown-icon.material-icons, .q-expansion-item__toggle-icon.material-icons, .q-tabs__arrow.material-icons {
  color: transparent !important; text-shadow: none !important; position: relative; }
.q-select__dropdown-icon.material-icons::before, .q-expansion-item__toggle-icon.material-icons::before,
.q-tabs__arrow.material-icons::before { content: ""; position: absolute; inset: 0; margin: auto; width: 20px; height: 20px;
  background: var(--text); -webkit-mask: var(--icon-chevron-down) center / contain no-repeat; mask: var(--icon-chevron-down) center / contain no-repeat; }
.q-tabs__arrow--left.material-icons::before { -webkit-mask-image: var(--icon-chevron-left); mask-image: var(--icon-chevron-left); }
.q-tabs__arrow--right.material-icons::before { -webkit-mask-image: var(--icon-chevron-right); mask-image: var(--icon-chevron-right); }
body { background: var(--ground); color: var(--text); font-family: var(--font-body); font-size: var(--text-base);
  line-height: var(--leading-body); -webkit-font-smoothing: antialiased; }
.q-field, .q-btn, .q-tab, .q-table, .q-item, .q-chip, .q-menu, .q-tooltip { font-family: var(--font-body); }
.q-field__native, .q-field__input { color: var(--text); }
.nicegui-content { padding: 0; }
.tk-page { width: 100%%; max-width: var(--page-max); margin: 0 auto; box-sizing: border-box;
  padding: 0 var(--gutter) var(--space-8); gap: 0; }
.tk-main { display: flex; flex-direction: column; width: 100%%; min-width: 0; outline: none; }
/* First stop of the keyboard: jumps over the navigation. */
.tk-skip { position: fixed; z-index: 1300; left: var(--gutter); top: 12px; padding: 12px 18px; border-radius: var(--radius-sm);
  background: var(--text); color: var(--bg); font-weight: 500; text-decoration: none; opacity: 0; transform: translateY(-200%%); }
.tk-skip:focus { opacity: 1; transform: none; }
.tk-prose { color: var(--text-soft); max-width: 68ch; }
.tk-display { font-family: var(--font-display); font-weight: 500; letter-spacing: -0.025em; }

/* ---------- Typografie ---------- */
h1, h2, h3 { text-wrap: balance; font-variant-ligatures: no-common-ligatures; }
.tk-title { font-family: var(--font-display); font-size: var(--text-xl); line-height: 1.25; font-weight: 500; letter-spacing: -0.01em; }
.tk-section { font-size: var(--text-lg); font-weight: 600; line-height: 1.35; letter-spacing: -0.01em; }
.tk-label { color: var(--muted); font-size: var(--text-sm); font-weight: 400; }
.tk-num { font-variant-numeric: tabular-nums; }
.tk-kpi { font-family: var(--font-body); font-size: var(--text-xl); font-weight: 600; font-variant-numeric: tabular-nums; }

/* ---------- Navigation ---------- */
.tk-nav { position: sticky; top: 0; z-index: 1100; width: 100%%; background: var(--ground);
  box-shadow: 0 1px 0 transparent; transition: box-shadow var(--motion-base) var(--ease-standard), background-color var(--motion-base) var(--ease-standard); }
.tk-nav.is-scrolled { box-shadow: 0 1px 0 var(--line); }
.tk-nav-inner { display: flex; align-items: center; justify-content: space-between; gap: var(--space-6);
  height: var(--nav-h); max-width: var(--page-max); margin: 0 auto; padding: 0 var(--gutter); box-sizing: border-box; }
.tk-brand { display: inline-flex; align-items: center; min-height: 44px; text-decoration: none; color: var(--text); border-radius: var(--radius-sm); }
.tk-brand > div { display: flex; }
.tk-logo { display: inline-flex; align-items: center; gap: 10px; color: var(--text); }
.tk-logo-word { font-family: Jost, system-ui, sans-serif; font-size: 24px; font-weight: 500; letter-spacing: -0.02em; line-height: 1; }
.tk-logo svg { display: block; flex: none; }
.tk-pagenav { display: flex; gap: 8px; margin-left: auto; }
.tk-mode { display: grid; place-items: center; flex: none; width: 44px; height: 44px; margin: 0 -12px 0 -14px; padding: 0; border: 0; border-radius: var(--radius-sm);
  background: none; color: var(--text-soft); cursor: pointer; transition: color var(--motion-fast); }
.tk-mode:hover { color: var(--text); }
.tk-mode:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.tk-pagenav a { position: relative; color: var(--text-soft); font-size: var(--text-md); font-weight: 500; text-decoration: none;
  padding: 0 14px; border-radius: var(--radius-sm); min-height: 44px; box-sizing: border-box;
  display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; transition: color var(--motion-fast); }
.tk-pagenav a:hover, .tk-pagenav a[aria-current="page"] { color: var(--text); }
.tk-pagenav a::after { content: ""; position: absolute; left: 14px; right: 14px; bottom: 6px; height: 2px; background: var(--text);
  transform: scaleX(0); transform-origin: left; transition: transform 420ms var(--ease-out); }
.tk-pagenav a:is(:hover, [aria-current="page"])::after { transform: none; }
.tk-pagenav .tk-nav-icon { display: none; }
.tk-short { display: none; }
.tk-sr, .tk-rel small { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden; clip-path: inset(50%%);
  white-space: nowrap; border: 0; }
.tk-sub2 { font-size: 0.6em; vertical-align: -0.12em; line-height: 0; }

/* ---------- Stepper ---------- */
.tk-steps { display: flex; align-items: center; gap: var(--space-2); width: 100%%; padding: var(--space-6) 0 0;
  flex-wrap: wrap; }
.tk-step { display: inline-flex; align-items: center; gap: var(--space-3); padding: 6px 16px 6px 6px;
  min-height: 44px; box-sizing: border-box; border-radius: var(--radius-pill); color: var(--muted);
  font-size: var(--text-sm); font-weight: 500; text-decoration: none;
  transition: background-color var(--motion-fast) var(--ease-standard), color var(--motion-fast); }
a.tk-step:hover { background: var(--canvas); color: var(--text); }
.tk-step-no { display: inline-grid; place-items: center; width: 30px; height: 30px; border-radius: 999px;
  border: 1px solid var(--line-strong); font-size: var(--text-sm); font-variant-numeric: tabular-nums; color: var(--muted);
  background: var(--surface); }
.tk-step-meta { color: var(--muted); font-weight: 400; }
.tk-step[aria-current="step"] { color: var(--text); background: var(--surface); }
.tk-step[aria-current="step"] .tk-step-no { background: var(--text); border-color: var(--text); color: var(--surface); }
.tk-step.is-done .tk-step-no { background: var(--bg); border-color: var(--line-strong); color: var(--text); }
.tk-step[aria-disabled="true"] { cursor: default; }
.tk-step-sep { width: 24px; height: 1px; background: var(--line-strong); }

/* ---------- Seitenkopf (Arbeitsseiten) ---------- */
.tk-head { display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-3);
  padding: clamp(16px, 3vw, 40px) 0 clamp(20px, 2.4vw, 32px); width: 100%%; }
.tk-head-title { font-family: var(--font-display); font-weight: 500; font-size: clamp(34px, 3.6vw, 56px);
  line-height: 1.05; letter-spacing: -0.03em; margin: 0; color: var(--text); }

/* ---------- Karten, Kennzahlen ---------- */
.tk-card { background: var(--bg); box-shadow: var(--elev-soft); border-radius: var(--radius-md);
  padding: var(--space-6); }
.tk-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-8); width: 100%%;
  box-sizing: border-box; padding: clamp(24px, 3vw, 40px); background: var(--bg);
  border-radius: var(--radius-md); }
.tk-stat { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-2); min-width: 0; }
.tk-stat-label { color: var(--muted); font-size: var(--text-sm); font-weight: 500; }
.tk-stat-value { font-family: var(--font-display); font-weight: 500; font-size: clamp(28px, 2.4vw, 36px); line-height: 1.1;
  letter-spacing: -0.025em; font-variant-numeric: tabular-nums; color: var(--text); }
.tk-stat-meta { display: flex; align-items: baseline; justify-content: center; gap: var(--space-3); flex-wrap: wrap; color: var(--muted);
  font-size: var(--text-sm); }
.tk-stat .tk-link { align-self: center; margin-top: var(--space-2); color: var(--muted); font-size: var(--text-sm);
  text-decoration-color: color-mix(in oklab, var(--muted), transparent 60%%); }
.tk-stat .tk-link:hover { color: var(--text); text-decoration-color: var(--text); }
.tk-delta-chip { display: inline-flex; font-size: var(--text-sm); font-weight: 600; font-variant-numeric: tabular-nums; }
.tk-delta-chip.down, .tk-delta-chip.up { color: var(--text-soft); }
.tk-delta-chip.flat { color: var(--muted); }

/* ---------- Abschnitte ---------- */
.tk-sec { display: flex; flex-direction: column; gap: var(--space-5); width: 100%%; padding: var(--space-8) 0;
  scroll-margin-top: 80px; }
.tk-sec-head { display: flex; flex-direction: column; gap: var(--space-2); }
.tk-sec-body { min-width: 0; display: flex; flex-direction: column; gap: var(--space-5); }
.tk-sec-title { display: flex; align-items: baseline; gap: var(--space-3); font-family: var(--font-display);
  font-size: var(--text-xl); font-weight: 400; margin: 0; }
.tk-sec-num { color: var(--muted); font-family: var(--font-body); font-size: var(--text-sm); font-weight: 500;
  font-variant-numeric: tabular-nums; }
.tk-step-status { color: var(--muted); font-size: var(--text-sm); }
.tk-step-status:empty { display: none; }
.tk-group { color: var(--text); font-size: var(--text-base); font-weight: 500; width: 100%%; margin-top: var(--space-4); }
.tk-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-5) var(--space-6); width: 100%%; }
.tk-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-5) var(--space-6);
  width: 100%%; align-items: start; }

/* ---------- Planer: ein Schritt je Bildschirm ---------- */
.tk-journey { display: flex; flex-direction: column; width: 100%%; min-height: calc(100dvh - var(--nav-h) - var(--tabbar-h)); }
/* The way on top: done, here, next. The line under the current step is the only filled one. */
.tk-way { list-style: none; margin: 0; padding: 12px 0 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.tk-way button { position: relative; display: flex; align-items: center; gap: 12px; width: 100%%; min-height: 56px; padding: 0 0 6px; border: 0; background: none;
  font-family: var(--font-body); font-size: var(--text-md); font-weight: 600; text-align: left; color: var(--muted); cursor: pointer; transition: color var(--motion-fast); }
.tk-way button::before, .tk-way button::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 2px; background: var(--field); }
.tk-way button::after { background: var(--text); transform: scaleX(0); transform-origin: left; transition: transform 700ms var(--ease-out); }
.tk-way button:is(.is-done, .is-active)::after { transform: none; }
.tk-way button:is(.is-done, .is-active, :hover:not(:disabled)) { color: var(--text); }
.tk-way button:disabled { cursor: default; }
.tk-way-no { display: grid; place-items: center; flex: none; width: 28px; height: 28px; box-sizing: border-box; border: 1px solid var(--line-strong); border-radius: 4px;
  font-size: var(--text-sm); font-variant-numeric: tabular-nums; }
.tk-way-no > div { display: grid; }
.tk-way .is-active .tk-way-no { background: var(--text); border-color: var(--text); color: var(--ground); }
.tk-way-meta { margin-left: auto; padding-right: 12px; font-size: var(--text-sm); font-weight: 500; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tk-journey > .tk-progress { position: sticky; top: var(--nav-h); z-index: 30; margin-top: -2px; width: 100%%; }
.tk-stage { flex: 1; display: flex; flex-direction: column; min-width: 0; padding-top: clamp(28px, 6vh, 72px); }
.tk-stage > :is(.tk-stage-head, .tk-stage-body) { animation: tk-step-in 620ms var(--ease-out) both; }
.tk-stage > .tk-stage-body { animation-delay: 70ms; }
@keyframes tk-step-in { from { opacity: 0; transform: translateY(24px); } to { opacity: 1; transform: none; } }
.tk-stage-head { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 12px 40px; }
.tk-stage-title { margin: 0; outline: none; font-family: var(--font-display); font-weight: 500; font-size: clamp(30px, 3.6vw, 60px); line-height: 1.08;
  letter-spacing: -0.035em; color: var(--text); }
.tk-stage-body { display: flex; flex-direction: column; gap: 12px; min-width: 0; margin-top: clamp(24px, 4vh, 48px); }
.tk-stage-body .tk-card { padding: 0; border-radius: 0; background: none; }
/* Actions stay in reach at the lower edge, whatever the step holds. */
.tk-stage-actions { position: sticky; z-index: 20; bottom: var(--tabbar-h); display: flex; align-items: center; justify-content: flex-end; gap: 8px 12px;
  margin-top: auto; padding: 20px 0; background: var(--ground); }
.tk-stage-actions .tk-act-info { margin-right: auto; min-width: 0; font-size: var(--text-sm); line-height: 1.4; color: var(--text-soft); }
.tk-stage-actions .tk-act-info b { color: var(--text); font-weight: 600; }
.tk-journey ~ .tk-foot, .tk-main:has(.tk-journey) + .tk-foot { padding-top: 32px; }
.tk-wiz-count { color: var(--text-soft); font-size: var(--text-base); }
/* Three ways to load side by side, the chosen one opens its field right below. */
.tk-input-grid { display: grid; gap: 12px; width: 100%%; }
.tk-choices { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; width: 100%%; }
.tk-form-row { display: grid; grid-template-columns: 170px minmax(0, 1fr) minmax(0, 1fr) 160px; gap: 12px 16px; width: 100%%; align-items: start; }
.tk-choice { position: relative; display: grid; grid-template-columns: 24px minmax(0, 1fr) 20px; column-gap: 16px; align-items: center; text-align: left;
  padding: 20px; min-height: 92px; box-sizing: border-box; cursor: pointer; width: 100%%; background: var(--bg); border: 1.5px solid transparent; border-radius: var(--radius-md);
  font-family: var(--font-body); color: var(--text); transition: background-color var(--motion-base), border-color var(--motion-base); }
.tk-choice > :is(.tk-choice-icon, .tk-choice-on) { grid-row: 1 / span 2; display: grid; }
.tk-choice > :is(.tk-choice-title, .tk-choice-meta) { grid-column: 2; }
.tk-choice > .tk-choice-on { grid-column: 3; grid-row: 1 / span 2; visibility: hidden; }
.tk-choice:hover { background: var(--surface); }
.tk-choice:active { background: var(--canvas); }
.tk-choice[aria-pressed="true"] { background: var(--bg); border-color: var(--text); }
.tk-choice[aria-pressed="true"] .tk-choice-meta { color: var(--text-soft); }
.tk-choice[aria-pressed="true"] > .tk-choice-on { visibility: visible; }
.tk-choice-title { font-size: var(--text-lg); font-weight: 600; letter-spacing: -0.01em; }
.tk-choice-meta { color: var(--muted); font-size: var(--text-sm); }
.tk-stage-body .tk-wiz-panel { width: 100%%; box-sizing: border-box; padding: clamp(20px, 2.4vw, 36px); background: var(--bg); border-radius: var(--radius-md); }
/* Loaded sample: what is in it, as one row of figures above the first rows. */
.tk-sample { display: grid; gap: clamp(20px, 3vh, 36px); width: 100%%; }
.tk-facts-row { display: grid; grid-template-columns: minmax(0, 2.6fr) repeat(3, minmax(0, 1fr)); gap: 16px 24px; width: 100%%; margin: 0; }
.tk-facts-row > div { display: flex; flex-direction: column-reverse; justify-content: flex-end; }
.tk-facts-row dt { font-size: var(--text-sm); color: var(--muted); }
.tk-facts-row dd { margin: 0; font-size: var(--text-xl); font-weight: 500; letter-spacing: -0.03em; line-height: 1.25; font-variant-numeric: tabular-nums; }
.tk-peek { width: 100%%; border-collapse: collapse; font-size: var(--text-sm); }
.tk-peek th { font-weight: 500; color: var(--muted); text-align: left; padding: 0 16px 6px 0; }
.tk-peek td { padding: 8px 16px 8px 0; }
.tk-peek :is(th, td):last-child { text-align: right; padding-right: 0; font-variant-numeric: tabular-nums; }
.tk-checks { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 40px; }
.tk-checks .tk-success { background: none; padding: 0; }
.tk-stage-body > .nicegui-column:empty { display: none; }
.tk-check { display: flex; align-items: baseline; gap: 8px; }
.tk-check-value { font-weight: 600; font-size: 40px; line-height: 1; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; }
.tk-check.is-ok .tk-check-value { color: var(--accent); }
.tk-check.is-bad .tk-check-value { color: var(--danger); }

/* ---------- Schema der drei Pläne (Startseite und Ergebnis) ---------- */
.lp-scheme { fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.lp-scheme circle { fill: var(--text); }
.lp-scheme .is-trip { stroke: var(--text-soft); }
.lp-scheme :is(.is-tour, .is-last) { stroke: var(--text); stroke-width: 3; }
.lp-scheme .is-rail { stroke: var(--info); stroke-width: 3; stroke-dasharray: 8 7; }
.lp-scheme .is-stop { fill: var(--bg); stroke: var(--info); stroke-width: 3; }

/* ---------- Ergebnis ---------- */
.tk-result-head { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-6);
  padding: var(--space-12) 0 var(--space-8); width: 100%%; }
.tk-result-big { font-family: var(--font-display); font-weight: 500; font-size: 40px;
  line-height: 1.05; letter-spacing: -0.03em; color: var(--text); margin: 0; font-variant-numeric: tabular-nums; }
.tk-result-big .tk-mark { color: var(--text); }
.tk-result-head .tk-toolbar { justify-content: center; }
.tk-result-sub { color: var(--text-soft); font-size: var(--text-base); margin-top: var(--space-3); }
.tk-toolbar { display: flex; align-items: center; gap: var(--space-4); flex-wrap: wrap; }

/* ---------- Info ---------- */
.tk-docs { display: grid; grid-template-columns: clamp(232px, 14.5vw, 280px) minmax(0, 1fr); gap: 40px; width: 100%%; align-items: start; }
.tk-docs .q-tabs--vertical { position: sticky; top: calc(var(--nav-h) + 8px); border: 0; height: auto; box-sizing: border-box; }
.tk-docs .q-tabs--vertical .q-tab { justify-content: flex-start; padding: 0 14px; min-height: 44px; border-radius: var(--radius-sm); }
.tk-docs .q-tabs--vertical .q-tab { border-radius: 0; box-shadow: inset 2px 0 0 var(--field); transition: color var(--motion-fast), box-shadow var(--motion-base); }
.tk-docs .q-tabs--vertical .q-tab:hover { color: var(--text); }
.tk-docs .q-tabs--vertical .q-tab--active { color: var(--text); box-shadow: inset 2px 0 0 var(--text); }
.tk-docs .q-tabs--vertical .q-tab__content { justify-content: center; align-items: flex-start; min-height: 44px; }
.tk-docs .q-tabs--vertical .q-tab__indicator, .tk-docs .q-focus-helper { display: none; }
.tk-docs .q-tab-panels { background: none; min-height: 420px; }
.tk-docs .q-table__container { padding: 8px 12px; box-sizing: border-box; }
.tk-docs .q-tab-panel { padding: 0; }
/* Reading rhythm: a new topic inside a panel starts with more room than the lines of one topic. */
.tk-docs .q-tab-panel .tk-section { font-size: var(--text-xl); font-weight: 500; line-height: 1.25; }
.tk-docs .q-table__container + .tk-section { margin-top: var(--space-8); }
.tk-docs .q-table td { padding-top: 8px; padding-bottom: 8px; }
.tk-docs .q-field + .nicegui-column { margin-top: 16px; }
.tk-docs :is(.tk-note, .tk-success, .tk-error) { margin: 12px 0; }
.tk-docs math { font-size: 1.35em; }
.tk-docs .nicegui-markdown { max-width: 100%%; overflow-x: auto; overflow-y: hidden; padding: 8px 0; }
.q-uploader__subtitle { display: none; }
.tk-cols { list-style: none; margin: 0; padding: 0; align-items: start; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; width: 100%%; }
ol.tk-cols { counter-reset: col; align-items: stretch; }
@media (min-width: 1200px) { ol.tk-cols { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  ol.tk-cols > .tk-col { padding: 88px 24px 24px !important; } }
ol.tk-cols > .tk-col { counter-increment: col; position: relative; padding-left: 76px; }
ol.tk-cols > .tk-col::before { content: counter(col); position: absolute; left: 24px; top: 20px; font: 500 40px/1 var(--font-display); }
.tk-col { padding: 24px; background: var(--bg); border-radius: var(--radius-md); height: 100%%; box-sizing: border-box; display: flex; flex-direction: column; gap: var(--space-2); min-width: 0; }
.tk-col-title { font-family: var(--font-display); font-size: var(--text-xl); line-height: 1.25; font-weight: 500; color: var(--text); margin: 0; }
.tk-col-text { color: var(--text-soft); max-width: 58ch; }
/* Questions: one quiet field each instead of ruled lines. */
.tk-faq { display: grid; gap: 8px; width: 100%%; max-width: 860px; }
.tk-faq .q-expansion-item { background: var(--bg); border-radius: var(--radius-sm); }
.tk-faq .q-item { min-height: 52px; }
.tk-faq .q-item__label { font-size: var(--text-base); font-weight: 500; line-height: 1.35; }
.tk-faq .tk-prose { padding: 0 16px 20px 12px; }
.tk-col .tk-link { align-self: flex-start; margin-top: auto; padding-top: 8px; }

/* ---------- Footer ---------- */
.tk-foot { display: grid; grid-template-columns: 1fr auto 1fr; align-items: baseline; gap: var(--space-6);
  width: 100%%; padding: 56px 0 24px; font-size: var(--text-sm); color: var(--text-soft); }
.tk-foot a { display: inline-flex; align-items: center; min-height: 32px; color: var(--text); text-decoration: none; }
.tk-foot a:hover { text-decoration: underline; text-underline-offset: 3px; }
.tk-foot-links { display: flex; gap: var(--space-6); flex-wrap: wrap; justify-content: center; }
.tk-foot-end { justify-self: end; text-align: right; }
.tk-foot-credits { grid-column: 1 / -1; display: grid; gap: 8px; font-size: var(--text-sm); color: var(--text-soft); line-height: 1.5; }

/* Figures stay on one line, only the note at the end of a row may wrap. */
.tk-more .q-table :is(th, td):not(:last-child) { white-space: nowrap !important; }

.tk-schema { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.tk-schema > div { display: inline-flex; gap: 6px; align-items: baseline; padding: 4px 10px; border-radius: var(--radius-pill);
  background: var(--canvas); color: var(--text-soft); font-size: var(--text-sm); }
.tk-schema b { color: var(--muted); font-weight: 600; }
.tk-two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(420px, 100%%), 1fr)); gap: 24px; width: 100%%; }

/* ---------- Hinweise und Chips ---------- */
.tk-chip { display: inline-flex; align-items: center; gap: var(--space-2); border-radius: var(--radius-pill);
  padding: 6px 12px; font-size: var(--text-sm); font-weight: 600; }
.tk-chip.is-quiet { background: none !important; padding: 6px 0; }
.tk-chip::before { content: ""; width: 7px; height: 7px; border-radius: 999px; background: currentColor; }
.tk-note { background: var(--note-tint); color: var(--text); border-radius: var(--radius-sm); padding: var(--space-3) var(--space-4); }
.tk-error { background: var(--danger-tint); color: var(--danger); border-radius: var(--radius-sm); padding: var(--space-3) var(--space-4); }
.tk-success { background: var(--accent-tint); color: var(--accent); border-radius: var(--radius-sm); padding: var(--space-3) var(--space-4); }
.tk-empty { display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-3); padding: var(--space-6);
  border: 1px dashed var(--line-strong); border-radius: var(--radius-md); }

/* ---------- Felder ---------- */
.tk-field { display: flex; flex-direction: column; gap: 6px; width: 100%%; }
.tk-field-label { color: var(--text); font-size: var(--text-sm); font-weight: 500; }
.tk-field-label .tk-id { color: var(--muted); font-weight: 500; margin-right: 6px; font-variant-numeric: tabular-nums; }
.tk-help { color: var(--muted); font-size: var(--text-sm); line-height: 1.5; max-width: 110ch; }
.tk-help:empty { display: none; }
.q-field--outlined .q-field__control { border-radius: var(--radius-sm); background: var(--bg); min-height: 48px;
  transition: background-color var(--motion-fast) var(--ease-standard); }
/* Dense fields keep the 44 px target; content and icon sit on the same centre line. */
.q-field--dense.q-field--outlined .q-field__control, .q-field--dense.q-field--outlined .q-field__marginal { min-height: 44px; }
.q-field--dense:not(.q-textarea):not(.q-field--labeled) .q-field__control-container { align-self: center; }
.q-field--dense .q-field__append { align-self: center; }
.q-field--outlined .q-field__control:before { border-color: var(--line-strong); transition: border-color var(--motion-fast); }
.q-field--outlined:hover .q-field__control:before { border-color: var(--muted); }
.q-field--outlined.q-field--focused .q-field__control:after { border-color: var(--text); border-width: 2px !important; }
.q-field--outlined .q-field__control:before, .q-field--outlined .q-field__control:after { min-height: 100%%; }
.q-field--error .q-field__bottom { color: var(--danger); }
.q-field__suffix { color: var(--muted); font-size: var(--text-sm); font-weight: 500; }
.q-field__native, .q-field__input { font-variant-numeric: tabular-nums; }
.q-field__native::placeholder { color: var(--muted); opacity: 1; }
.tk-field--changed .q-field__control { background: var(--accent-tint); }
.tk-field--changed .tk-help { color: var(--accent); font-weight: 500; }
/* One rule: name and default on the left, the number to type on the right, the slider below. */
.tk-rule { display: grid; grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "name number" "hint number" "slider slider"; gap: 0 20px;
  align-items: center; padding: 0 0 20px; margin-bottom: 20px; border-bottom: 1px solid var(--line); }
.tk-rule .tk-field-label { grid-area: name; align-self: end; font-size: var(--text-base); font-weight: 600; }
.tk-rule .tk-help { grid-area: hint; align-self: start; }
.tk-rule .q-field { grid-area: number; width: clamp(132px, 10vw, 176px); }
.tk-rule .q-field__native { font-size: var(--text-xl); font-weight: 500; letter-spacing: -0.03em; }
.tk-rule .q-slider { grid-area: slider; margin-top: 10px; }
.q-slider__track { border-radius: 2px; background: var(--field); }
.q-slider__selection { border-radius: 2px; }
.q-slider__pin { font-weight: 600; }

/* ---------- Schaltflächen ---------- */
.q-btn, .q-field { font-size: var(--text-sm); }
.q-btn { border-radius: var(--radius-sm); font-weight: 500; letter-spacing: 0; padding: 6px 18px; min-height: 44px;
  transition: transform var(--motion-fast) var(--ease-standard), background-color var(--motion-fast) var(--ease-standard),
  box-shadow var(--motion-fast) var(--ease-standard); }
/* Darken via inset overlay: Quasar's layered .bg-primary !important beats any background override. */
.q-btn--unelevated.bg-primary:hover { box-shadow: inset 0 0 0 999px rgb(255 255 255 / 0.18); }
.q-btn--unelevated.bg-primary:active { box-shadow: inset 0 0 0 999px rgb(0 0 0 / 0.12); }
.q-btn:active { transform: scale(0.98); }
.q-btn.disabled, .q-btn[disabled] { opacity: 0.45 !important; }
.tk-btn-lg.q-btn { min-height: 52px; padding: 6px 24px; font-size: var(--text-base); }
.tk-cta.is-loading { pointer-events: none; overflow: hidden; }
.tk-cta.is-loading .q-btn__content { opacity: 0.72; }
.tk-cta.is-loading::after { content: ""; position: absolute; left: 0; bottom: 0; width: 40%%; height: 2px;
  background: var(--brand-on); opacity: 0.8; animation: tk-slide 900ms var(--ease-standard) infinite; }
/* Outline buttons use Quasar color "dark" (= --text): Quasar sits in a cascade layer, so its !important wins. */
.q-btn--outline { transition: box-shadow var(--motion-base), transform var(--motion-fast); }
.q-btn--outline:before { border-color: var(--line-strong) !important; }
.q-btn--outline:hover { box-shadow: inset 0 0 0 999px var(--canvas); }
.q-btn--outline:hover:before { border-color: var(--text) !important; }
.q-btn--flat { padding: 6px 12px; }
.tk-cta .q-btn__content::after { content: ""; width: 16px; height: 16px; background: currentColor;
  -webkit-mask: var(--icon-arrow-right) center / contain no-repeat; mask: var(--icon-arrow-right) center / contain no-repeat; margin-left: 10px; transition: transform var(--motion-fast) var(--ease-standard); }
.tk-cta:hover .q-btn__content::after { transform: translateX(3px); }
.tk-back .q-btn__content::before { content: ""; width: 16px; height: 16px; background: currentColor; margin-right: 10px;
  -webkit-mask: var(--icon-arrow-left) center / contain no-repeat; mask: var(--icon-arrow-left) center / contain no-repeat; }
.tk-link { position: relative; color: var(--text); text-decoration: underline; text-decoration-thickness: 1px;
  text-underline-offset: 3px; text-decoration-color: color-mix(in oklab, var(--text), transparent 60%%);
  cursor: pointer; background: none; border: 0; padding: 0; font-size: var(--text-sm); font-weight: 500;
  transition: text-decoration-color var(--motion-fast); }
.tk-link:hover { text-decoration-color: var(--text); }
.tk-link.q-btn { padding: 0; min-height: 0; border-radius: 0; }
.tk-link.q-btn .q-focus-helper { display: none; }

/* ---------- Umschalter ---------- */
.tk-segment, .q-btn-toggle { display: inline-flex; gap: 2px; padding: 3px; border-radius: var(--radius-md); background: var(--bg); }
.q-btn-toggle .q-btn { min-height: 36px; border-radius: var(--radius-sm); padding: 4px 14px; }
.tk-segment button { padding: 4px 14px; min-height: 36px; font-size: var(--text-sm); font-weight: 500; color: var(--text-soft);
  border-radius: var(--radius-sm); background: transparent; border: 0; cursor: pointer; font-family: var(--font-body);
  transition: background-color var(--motion-fast) var(--ease-standard), color var(--motion-fast); }
.tk-segment button:hover { color: var(--text); background: var(--canvas); }
.tk-segment button[aria-pressed="true"], .tk-segment button[aria-pressed="true"]:hover { background: var(--text); color: var(--bg); }
.tk-iconbtn { display: inline-grid; place-items: center; flex: none; width: 36px; height: 36px; padding: 0; border: 0; border-radius: var(--radius-sm);
  background: transparent; color: var(--text); cursor: pointer; transition: background-color var(--motion-fast) var(--ease-standard); }
.tk-iconbtn:hover { background: var(--canvas); }
.tk-iconbtn:active { background: var(--field); }
.tk-iconbtn > div { display: grid; }
.tk-iconbtn .tk-icon { vertical-align: 0; }

/* On a white panel the track of a switch takes the tint instead. */
:is(.tk-stage, .tk-more, .q-menu) :is(.tk-segment, .q-btn-toggle) { background: var(--canvas); }

/* ---------- Tabs ---------- */
.q-tabs { border-bottom: 1px solid var(--line); }
.q-tab { color: var(--muted); padding: 0 var(--space-4); min-height: 44px; }
/* Quasar fades inactive tabs with opacity; the muted ink already sets them apart (4.5:1 needs full opacity). */
.q-tab--inactive { opacity: 1; }
.q-tab--active { color: var(--text); }
.q-tab__label { font-weight: 500; font-size: var(--text-md); }
.q-tab__indicator { height: 2px; background: var(--text); }
.q-tab-panel { padding: var(--space-6) 0 0; }
.q-tab-panels { background: transparent; }
.q-uploader { border-radius: var(--radius-md); box-shadow: none; border: 2px dashed var(--line-strong); background: none; }
.q-expansion-item .q-item { border-radius: var(--radius-sm); padding-left: var(--space-3); min-height: 44px; }
.tk-stage-body > .q-expansion-item > .q-expansion-item__container > .q-item { padding: 0 12px; margin: 0 -12px; min-height: 56px; font-weight: 500; }
.tk-stage-body > .q-expansion-item > .q-expansion-item__container > .q-expansion-item__content { padding-inline: 0; }
.tk-input-grid > .nicegui-column:empty { display: none; }
.q-chip { font-size: var(--text-sm); font-weight: 600; height: 36px; padding: 0 14px; margin: 0; }
.q-menu { border-radius: var(--radius-sm); box-shadow: var(--elev-raised); background: var(--bg); }

/* ---------- Tabellen ---------- */
.q-table__middle:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.q-table__container, .q-table__card { color: var(--text); background: var(--bg); box-shadow: none; border-radius: var(--radius-md); }
.tk-table.q-table__container { padding: 4px 4px 0; box-sizing: border-box; }
.q-table th { font-weight: 500; color: var(--muted); font-size: var(--text-sm); }
.q-table td { font-size: var(--text-sm); font-variant-numeric: tabular-nums; }
.q-table__bottom, .q-table__bottom .q-field__native { font-size: var(--text-sm); color: var(--text-soft); }
.q-table tbody tr[tabindex]:focus-visible, .q-table th:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.q-table thead tr, .q-table tbody td { border-color: var(--line); }
.q-table tbody tr { transition: background-color var(--motion-fast); }
.q-table tbody tr:hover > td { background: var(--canvas); }
.q-table tbody tr.is-on > td { background: var(--canvas); font-weight: 600; }
.tk-table .q-table th { white-space: nowrap; user-select: none; }
.tk-table .q-table th.sortable:hover, .tk-table .q-table th.sorted { color: var(--text); }
.tk-table .q-table thead th { position: sticky; top: 0; z-index: 1; background: var(--bg); }
.tk-table.is-tall .q-table__middle { max-height: max(460px, calc(100dvh - var(--nav-h) - 190px)); }
.tk-side-table { flex: 1; min-height: 0; }
.tk-side-table .tk-table, .tk-side-table .q-table__middle { height: 100%%; max-height: 100%%; }
.tk-side-table .q-table th, .tk-side-table .q-table td { padding-left: 8px; padding-right: 8px; }
.tk-side-table .q-table :is(th, td):last-child { padding-right: 16px; }
/* The name wraps before a figure leaves the panel. */
.tk-side-table .q-table :is(th, td):first-child { padding-left: 16px; white-space: normal !important; }
.tk-side-table .q-table td:first-child { min-width: 11em; }

/* ---------- Karte und Fortschritt ---------- */
.tk-mapgrid { display: grid; grid-template-columns: minmax(0, 1fr) clamp(480px, 36vw, 648px); gap: 12px; width: 100%%; align-items: stretch; }
.tk-mapgrid.is-road { grid-template-columns: minmax(0, 1fr) clamp(520px, 46vw, 760px); }
.tk-map { position: relative; width: 100%%; height: 100%%; min-height: inherit; border-radius: var(--radius-md); overflow: hidden; background: var(--bg); }
.tk-map-box { position: absolute !important; inset: 0; }
.tk-map-frame { position: relative; width: 100%%; height: var(--pane-h); }
.tk-map-frame.is-small { height: 440px; }
.tk-map .maplibregl-map { font: 400 var(--text-sm)/1.45 var(--font-body); color: var(--text); }
.maplibregl-popup .maplibregl-popup-tip { display: none; }
/* The control glyphs of MapLibre are dark drawings: inverted they read white on the dark tile. */
.tk-map .maplibregl-ctrl-group { background: var(--surface); box-shadow: 0 0 0 1px var(--line-strong); border-radius: var(--radius-sm); overflow: hidden; }
.tk-map .maplibregl-ctrl-group button { width: 36px; height: 36px; color: var(--text); }
.tk-map .maplibregl-ctrl-group button + button { border-top-color: var(--line-strong); }
.tk-map .maplibregl-ctrl-group button > .maplibregl-ctrl-icon { filter: invert(%(invert)s); }
.tk-map .maplibregl-ctrl-group button:hover { background-color: var(--field); }
.tk-map .maplibregl-ctrl-group button:focus-visible { box-shadow: inset 0 0 0 2px var(--text); }
.tk-map .maplibregl-ctrl.maplibregl-ctrl-attrib { color: var(--text-soft); background: color-mix(in oklab, var(--bg), transparent 15%%); font-size: var(--text-xs); }
.tk-map .maplibregl-ctrl.maplibregl-ctrl-attrib a { color: var(--text-soft); }
.tk-map .maplibregl-cooperative-gesture-screen { font: 500 var(--text-lg)/1.4 var(--font-body); }
.tk-map-fit::before { content: ""; display: block; width: 100%%; height: 100%%; background: center / 20px no-repeat var(--icon-maximize); filter: invert(%(invert)s); }
.maplibregl-popup.tk-map-tip { pointer-events: none; }
.maplibregl-popup :is(.maplibregl-popup-content) { background: var(--canvas); padding: 12px 14px; border-radius: var(--radius-sm); box-shadow: 0 6px 24px color-mix(in oklab, var(--shadow), transparent 50%%);
  font: 400 var(--text-sm)/1.45 var(--font-body); color: var(--text); }
.tk-map-tip b { font-size: var(--text-md); font-weight: 500; }
.tk-map-tip table { margin-top: 4px; border-spacing: 0; }
.tk-map-tip td { padding: 1px 0; }
.tk-map-tip td:first-child { color: var(--muted); padding-right: 16px; }
.tk-map-tip td + td { text-align: right; font-variant-numeric: tabular-nums; }
.tk-map-tip p { margin: 6px 0 0; color: var(--muted); }
.tk-map-menu strong { display: block; font-weight: 500; font-size: var(--text-sm); margin: 0 20px 6px 0; }
.tk-map-menu .maplibregl-popup-content { max-height: 260px; overflow: auto; }
.tk-map-menu .maplibregl-popup-content > div button { display: block; width: 100%%; min-height: 36px; padding: 6px 8px; text-align: left; border: 0;
  border-radius: var(--radius-sm); background: none; font: inherit; font-size: var(--text-sm); color: var(--text); cursor: pointer; }
.tk-map-menu .maplibregl-popup-content > div button:is(:hover, :focus-visible) { background: var(--canvas); outline: none; }
.maplibregl-popup-close-button { width: 32px; height: 32px; font-size: 20px; color: var(--muted); }
.tk-map-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; width: 100%%; }
.tk-map-bar .q-field { min-width: 180px; }
.tk-map-bar .tk-tour-select { width: min(420px, 100%%); }
.tk-steps-btn { display: inline-flex; gap: 2px; padding: 4px; border-radius: var(--radius-md); background: var(--bg); }
.tk-map-foot { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 24px; width: 100%%; margin-top: -8px; }
.tk-map-foot > .w-full { width: auto; }
.tk-map-bar-end { margin-left: auto; }
.tk-legend { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 20px; color: var(--muted); font-size: var(--text-sm); }
.tk-legend > span { display: inline-flex; align-items: center; gap: 8px; }
.tk-side { display: flex; flex-direction: column; min-width: 0; height: var(--pane-h); box-sizing: border-box; border-radius: var(--radius-md);
  background: var(--bg); overflow: hidden; }
.tk-side-head { display: flex; flex-direction: column; gap: 6px; padding: 12px 16px; border-bottom: 1px solid var(--line); }
.tk-list .tk-side-head { flex-direction: row; align-items: center; justify-content: space-between; gap: 16px; padding: 8px 8px 8px 16px; border-bottom: 0; }
.tk-list .tk-side-title { white-space: nowrap; }
.tk-list-search { flex: 1; max-width: 250px; }
.tk-list-search .q-field__append > div { display: grid; place-items: center; }
.tk-kbd { display: inline-grid; place-items: center; min-width: 22px; height: 22px; box-sizing: border-box; border: 1px solid var(--line-strong); border-radius: 6px;
  color: var(--muted); font-size: var(--text-xs); font-weight: 500; line-height: 1; }
@media (pointer: coarse) { .tk-kbd { display: none; } }
.tk-list-search .q-field__control, .tk-list-search .q-field__marginal { min-height: 36px !important; height: 36px; }
/* Detail of the chosen relation: lies over the free edge of the map, the list beside it stays usable. */
.tk-detail { position: absolute; z-index: 5; top: 12px; right: 12px; width: var(--detail-w); max-width: calc(100%% - 24px); max-height: calc(100%% - 24px);
  display: flex; flex-direction: column; box-sizing: border-box; background: var(--bg); border-radius: var(--radius-md); overflow: hidden;
  box-shadow: 0 0 0 1px var(--line-strong), 0 6px 24px color-mix(in oklab, var(--shadow), transparent 50%%); animation: tk-rise 200ms var(--ease-standard) both; }
.tk-detail-nav { display: flex; align-items: center; margin: -4px -8px 0 0; }
.tk-detail-nav .tk-side-title { flex: 1; min-width: 0; }
.tk-map-frame:has(> .tk-detail:not(.hidden)) :is(.maplibregl-ctrl-top-right, .maplibregl-ctrl-bottom-right) { right: calc(var(--detail-w) + 12px); }
.tk-side-title { font-size: var(--text-lg); font-weight: 600; letter-spacing: -0.01em; line-height: 1.3; }
.tk-side-body { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 8px; display: flex; flex-direction: column; }
.tk-side-body.is-detail { padding: 12px 16px 16px; gap: 12px; line-height: 1.45; }
.tk-side-body.is-detail > * { flex: none; }
.tk-list .tk-side-body { padding: 0 0 8px; }
/* List as a table: header and rows share one grid, so numbers line up and the header sorts. */
.tk-rel-cols, .tk-rel-row { display: grid; grid-template-columns: 8px minmax(0, 1fr) 5.6em 4.2em 4.4em 3em; align-items: center; column-gap: 9px;
  font-size: var(--text-sm); width: 100%%; box-sizing: border-box; padding: 0 16px; }
.tk-list.is-ist :is(.tk-rel-cols, .tk-rel-row) { grid-template-columns: 8px minmax(0, 1fr) 4.4em 4.8em 4.8em; }
.tk-rel-cols { border-bottom: 1px solid var(--line); scrollbar-gutter: stable; }
.tk-rel-cols button { min-height: 32px; padding: 0; border: 0; background: none; font: 500 var(--text-sm)/1.2 var(--font-body); color: var(--muted);
  text-align: right; white-space: nowrap; cursor: pointer; }
.tk-rel-cols button > div { display: inline-block; padding-bottom: 2px; border-bottom: 2px solid transparent; }
.tk-rel-cols button:first-child { grid-column: 1 / 3; text-align: left; }
.tk-rel-cols button:hover { color: var(--text); }
.tk-rel-cols button[aria-pressed="true"] { color: var(--text); }
.tk-rel-cols button[aria-pressed="true"] > div { border-bottom-color: var(--text); }
.tk-rel { position: relative; display: block; flex: none; width: 100%%; height: max(36px, 2.5em); padding: 0; border: 0; background: none; text-align: left;
  font-family: var(--font-body); font-size: var(--text-sm); color: var(--text); cursor: pointer; }
.tk-rel.is-hover, .tk-rel:hover { background: var(--surface); }
.tk-rel.is-on { background: var(--canvas); box-shadow: inset 4px 0 0 var(--text); }
.tk-rel:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.tk-rel i { width: 8px; height: 8px; border-radius: 50%%; background: var(--c); }
.tk-rel b { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tk-rel span, .tk-rel em { font-style: normal; font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap; }
.tk-rel span { color: var(--text-soft); }
.tk-rel em { font-weight: 500; }
.tk-conds { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.tk-conds li { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 10px; align-items: start; font-size: var(--text-md); }
.tk-conds li .tk-icon { margin-top: 3px; }
.tk-conds li.is-bad { color: var(--danger); }
.tk-conds small { display: block; font-size: var(--text-sm); color: var(--muted); }
.tk-stops { width: 100%%; border-collapse: collapse; font-size: var(--text-sm); font-variant-numeric: tabular-nums; }
.tk-stops :is(th, td) { padding: 6px 0 6px 10px; border-bottom: 1px solid var(--line); text-align: right; vertical-align: top; font-weight: 400; }
.tk-stops :is(th, td):first-child { padding-left: 0; text-align: left; }
.tk-stops thead th { color: var(--muted); font-size: var(--text-sm); }
.tk-stops tbody th b { font-weight: 500; }
.tk-stops tbody th > div { display: flex; gap: 4px; }
.tk-stops tbody th span { flex: none; min-width: 18px; color: var(--muted); }
.tk-stops td { white-space: nowrap; }
.tk-stops small { display: block; font-size: var(--text-sm); color: var(--muted); }
.tk-facts { display: grid; grid-template-columns: minmax(0, 1fr) auto auto auto; gap: 0; width: 100%%; font-size: var(--text-sm); }
.tk-facts > * { padding: 5px 0 5px 14px; border-bottom: 1px solid var(--line); text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.tk-facts > :nth-child(4n+1) { text-align: left; padding-left: 0; color: var(--text-soft); white-space: normal; }
.tk-facts > :nth-child(-n+4) { color: var(--muted); font-size: var(--text-sm); }
@media (max-width: 1099px) { .tk-mapgrid, .tk-mapgrid.is-road { grid-template-columns: minmax(0, 1fr); } .tk-side { height: auto; max-height: 460px; } }
/* Touch: larger targets than the dense desktop rows. */
@media (pointer: coarse) { .tk-rel { height: 44px; } .tk-iconbtn { width: 44px; height: 44px; } .tk-segment button, .tk-rel-cols button { min-height: 44px; }
  .tk-list-search .q-field__control, .tk-list-search .q-field__marginal { min-height: 44px !important; height: 44px; } }
@media (max-width: 699px) { .tk-map-frame { height: 62vh; min-height: 360px; }
  /* Names before numbers: shipments and percent stand in the detail. */
  .tk-list :is(.tk-rel-cols, .tk-rel-row), .tk-list.is-ist :is(.tk-rel-cols, .tk-rel-row) { grid-template-columns: 8px minmax(0, 1fr) 3.9em 4.6em; }
  .tk-rel-cols button:nth-child(2), .tk-rel-row > :is(:nth-child(3), :nth-child(6)) { display: none; }
  /* No room beside the map: the detail follows below it. */
  .tk-map-frame:has(> .tk-detail:not(.hidden)) { height: auto; }
  .tk-map-frame:has(> .tk-detail) > .tk-map { height: 62vh; min-height: 360px; }
  .tk-detail { position: static; width: 100%%; max-width: none; max-height: none; margin-top: 12px; box-shadow: inset 0 0 0 1px var(--line); }
  .tk-map-frame:has(> .tk-detail:not(.hidden)) :is(.maplibregl-ctrl-top-right, .maplibregl-ctrl-bottom-right) { right: 0; } }
.tk-progress { height: 2px; background: var(--line); overflow: hidden; border-radius: 2px; }
.tk-progress > div { height: 100%%; width: 40%%; background: var(--text); animation: tk-slide 900ms var(--ease-standard) infinite; }
:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }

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
@media (max-width: 1023px) {
  .tk-form-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tk-docs { grid-template-columns: 1fr; }
  .tk-docs .q-tabs--vertical { position: static; margin-bottom: var(--space-6); }
  /* Quasar forces display: block on the content of vertical tabs, so the topics wrap as inline items. */
  .tk-docs .q-tabs--vertical .q-tab { display: inline-flex; width: auto; margin: 2px; padding: 0 12px; }
  .tk-docs .q-tabs--vertical .q-tab { box-shadow: inset 0 -2px 0 var(--field); }
  .tk-docs .q-tabs--vertical .q-tab--active { box-shadow: inset 0 -2px 0 var(--text); }
  .tk-docs .q-tabs--vertical { margin-bottom: 0 !important; }
  .tk-docs .q-tabs--vertical .q-tab__label { font-size: var(--text-sm); }
  .tk-foot { grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .tk-foot-links { justify-content: flex-start; gap: 8px 20px; }
  .tk-foot-end { justify-self: start; text-align: left; }
  .tk-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tk-grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 699px) {
  :root { --nav-h: 56px; --tabbar-h: calc(60px + env(safe-area-inset-bottom, 0px)); }
  /* Phone: the four pages sit in a bar at the bottom edge, within reach of the thumb. */
  .tk-nav { position: static; }
  .tk-long { display: none; }
  .tk-short { display: block; }
  .tk-pagenav { position: fixed; z-index: 1100; left: 0; right: 0; bottom: 0; margin: 0; background: var(--bg); height: var(--tabbar-h); box-sizing: border-box; gap: 0;
    padding: 4px 8px calc(4px + env(safe-area-inset-bottom, 0px)); border-radius: 0; box-shadow: 0 -1px 0 var(--field); }
  .tk-pagenav a { flex: 1 1 0; flex-direction: column; justify-content: center; gap: 2px; padding: 0; font-size: var(--text-xs); line-height: 1.2; }
  .tk-pagenav a::after { left: 24%%; right: 24%%; top: -4px; bottom: auto; }
  .tk-pagenav .tk-nav-icon { display: grid; }
  .tk-page { padding-bottom: calc(var(--tabbar-h) + 16px); }
  /* Wide text tables scroll in their own box instead of growing rows of ten lines. */
  .q-table__container:not(.q-table--no-wrap) .q-table { min-width: 760px; }
  .tk-docs .q-table__container:not(.q-table--no-wrap) .q-table { min-width: 1160px; }
  .tk-more .q-table__container:not(.q-table--no-wrap) .q-table { min-width: 1160px; }
  .tk-kbd { display: none; }
  .tk-steps { flex-wrap: nowrap; gap: 4px; }
  .tk-step { padding-right: 6px; gap: 6px; }
  .tk-step-label, .tk-step-meta { display: none; }
  .tk-step-sep { width: 10px; }
  .tk-segment button { padding: 8px 10px; }
  .tk-cols, .tk-grid-2, .tk-grid-3 { grid-template-columns: 1fr; }
  .tk-stats { gap: var(--space-3); }
  .tk-stats { padding: var(--space-5); }
  .tk-choices, .tk-form-row { grid-template-columns: minmax(0, 1fr); }
  .tk-peek { display: none; }
  .tk-facts-row { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
  .tk-facts-row > :first-child { grid-column: 1 / -1; }
  .tk-facts-row dd { font-size: 20px; }
  .tk-way button { gap: 8px; font-size: var(--text-xs); }
  .tk-way-no { width: 24px; height: 24px; font-size: var(--text-sm); }
  .tk-way-meta, .tk-act-info { display: none; }
  .tk-choice { min-height: 72px; padding: 14px 16px; }
  .tk-stage-actions { padding: 12px 0; flex-wrap: nowrap; }
  .tk-stage-actions .tk-cta:last-child { flex: 1 1 auto; }
  .tk-stage-actions .q-btn { padding-inline: 14px; }
  ol.tk-cols > .tk-col { padding-left: 24px; }
  ol.tk-cols .tk-col-title { padding-left: 40px; min-height: 34px; }
  .tk-result-head { padding-top: var(--space-8); }
  .q-btn-toggle { flex-wrap: wrap; }
}
"""


LIGHT_CSS = """
/* ---------- Light look: bright blue fields; type and lines on them turn white ---------- */
.lp :is(.lp-story, .lp-cta-box) { --text: var(--ground); --text-soft: var(--stage-soft); --muted: var(--stage-soft); --line-strong: var(--stage-soft);
  --line: color-mix(in oklab, var(--ground), transparent 75%); background: var(--stage); color: var(--text); }
.lp .lp-tilt { padding: clamp(16px, 4.17vw, 72px); background: var(--mat); border-radius: 6px; }
.lp .lp-win { border-color: transparent; }
.lp .lp-cta .lp-action.is-plain.q-btn { background: var(--ground) !important; color: var(--stage) !important; }
.lp .lp-cta .lp-action.is-plain.q-btn:hover { background: var(--stage-soft) !important; }
"""
"""Nur hell: leuchtend blaue Vollflächen der Startseite."""


SCRIPT = """<script>
document.documentElement.classList.add('tk-js');
(() => {
  const nav = () => document.querySelector('.tk-nav')?.classList.toggle('is-scrolled', window.scrollY > 8);
  window.addEventListener('scroll', nav, {passive: true});
  const seen = new IntersectionObserver((items) => items.forEach((it) => {
    if (it.isIntersecting) { it.target.classList.add('is-in'); seen.unobserve(it.target); }
  }), {rootMargin: '0px 0px -8% 0px'});
  // Tables and details that scroll inside their own box take the keyboard focus, so the arrow keys can scroll them.
  const tables = () => document.querySelectorAll(':is(.q-table__middle, .tk-side-body.is-detail):not([tabindex])').forEach((el) => {
    if (el.scrollWidth > el.clientWidth || el.scrollHeight > el.clientHeight) {
      el.tabIndex = 0; el.setAttribute('role', 'group'); el.setAttribute('aria-label', el.matches('.q-table__middle') ? 'Tabelle, scrollbar' : 'Details, scrollbar');
    }
  });
  // Quasar tables answer the mouse only: sortable heads and rows that open something also take Tab, Enter and Space.
  const rows = () => document.querySelectorAll('.q-table th.sortable:not([tabindex]), .tk-row-open tbody tr:not([tabindex])').forEach((el) => { el.tabIndex = 0; });
  document.addEventListener('keydown', (e) => {
    if ((e.key !== 'Enter' && e.key !== ' ') || !e.target.matches?.('.q-table th.sortable, .tk-row-open tbody tr')) return;
    e.preventDefault(); e.target.click();
  });
  const watch = () => { document.querySelectorAll('.tk-inview:not(.is-in)').forEach((el) => seen.observe(el)); requestAnimationFrame(() => { tables(); rows(); }); };
  new MutationObserver(watch).observe(document.documentElement, {childList: true, subtree: true});
  watch();
  window.addEventListener('beforeprint', () => document.querySelectorAll('.tk-inview').forEach((el) => el.classList.add('is-in')));
})();
</script>"""
"""Kopfzeile mit Haarlinie nach dem Scrollen; Abschnitte mit ``tk-inview`` blenden beim Erreichen ein."""


def css() -> str:
    look = mode()
    tokens = design_tokens(look)
    lines = [f"  --{name}: {tokens[name]};" for name in PACKAGE_VARS]
    lines += [f"  --{name}: {value};" for name, value in TOKENS.items()]
    tones = "\n".join(
        f".tk-tone-{name} {{ --tone-bg: var(--{bg}); --tone-ink: var(--{ink}); }}"
        for name, (bg, ink) in TONES.items()
    )
    sheet = CSS % {
        "ist": tokens["map-ist"], "tokens": "\n".join(lines), "tones": tones, "mode": look, "invert": int(look == "dark"),
    }  # fmt: skip
    return sheet + (LIGHT_CSS if look == "light" else "")


_fonts_registered = False


def apply_theme() -> None:
    """Schrift, CSS-Tokens und Quasar-Farben für die aktuelle Seite setzen."""
    global _fonts_registered
    if not _fonts_registered:
        app.add_static_files("/tk-fonts", FONT_DIR)
        app.add_static_files(GEO_URL, GEO_DIR)
        # Quasar paints filled buttons with white text; on the tangerine fill the text is near-black.
        ui.button.default_props("text-color=dark")
        _fonts_registered = True
    ui.add_css(css())
    if mode() == "light":
        ui.dark_mode(False)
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
        ink=TOKENS["brand-on"],
        act=TOKENS["act"],
    )
    ui.query("body").classes("tk-body")


def status_chip(status: str) -> ui.html:
    """Status-Chip als Abbild von Input!R8, immer mit Text."""
    bg, fg = STATUS_STYLES.get(status, ("canvas", "muted"))
    return ui.html(
        f'<span class="tk-chip is-quiet" role="status" style="background:var(--{bg});color:var(--{fg})">{status}</span>'
    )


class ScenarioToggle:
    """Segmentierte Auswahl Ist, M2, M3 als Pillen. Aktiv: Navy-Fläche, aria-pressed."""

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

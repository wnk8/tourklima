"""Kontrast nach WCAG 2.x für alle Farbpaare aus docs/design-system (Abnahmekriterium)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tk.ui.theme import (
    MAP_LINES,
    MAP_PALETTE,
    MODES,
    SELECTION_COLORS,
    START_COLORS,
    STATUS_STYLES,
    TEXT_PAIRS,
    TOKENS,
    _forced,
)


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    channels = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_formula_reference_values() -> None:
    assert contrast("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)


@pytest.fixture(params=MODES)
def look(request: pytest.FixtureRequest) -> Iterator[str]:
    """Jede Prüfung läuft dunkel und hell; die Farben folgen der gesetzten Darstellung."""
    token = _forced.set(request.param)
    yield request.param
    _forced.reset(token)


@pytest.mark.parametrize(("fg", "bg"), TEXT_PAIRS)
def test_text_pairs_at_least_4_5(look: str, fg: str, bg: str) -> None:
    assert contrast(TOKENS[fg], TOKENS[bg]) >= 4.5, (look, fg, bg)


@pytest.mark.parametrize("status", list(STATUS_STYLES))
def test_status_chips(look: str, status: str) -> None:
    bg, fg = STATUS_STYLES[status]
    assert contrast(TOKENS[fg], TOKENS[bg]) >= 4.5, look


@pytest.mark.parametrize("layer", list(MAP_LINES))
def test_map_lines_at_least_3(look: str, layer: str) -> None:
    color, _ = MAP_LINES[layer]
    assert contrast(color, MAP_PALETTE["land"]) >= 3.0, look
    assert contrast(color, TOKENS["surface"]) >= 3.0, look  # SVG-Rückfall


def test_route_colors_at_least_3(look: str) -> None:
    for color in (*START_COLORS, *SELECTION_COLORS):
        assert contrast(color, MAP_PALETTE["land"]) >= 3.0, (look, color)
        assert contrast(color, TOKENS["surface"]) >= 3.0, (look, color)


def test_chip_text_on_route_colors(look: str) -> None:
    """Chips der gewählten Routen: Schrift in der Quasar-Farbe "ink" auf der Routenfarbe."""
    for color in SELECTION_COLORS:
        assert contrast(TOKENS["brand-on"], color) >= 4.5, (look, color)


def test_documented_values() -> None:
    """Die in tk-overrides.css und im Skill genannten Werte sind gerundet korrekt."""
    assert round(contrast(TOKENS["text"], TOKENS["surface"]), 1) == 16.8
    assert round(contrast(TOKENS["text-soft"], TOKENS["surface"]), 1) == 9.9
    assert round(contrast(TOKENS["muted"], TOKENS["bg"]), 1) == 7.4
    assert round(contrast(TOKENS["brand-on"], TOKENS["brand"]), 1) == 8.8  # near-black on tangerine
    assert round(contrast(TOKENS["accent"], TOKENS["surface"]), 1) == 16.8
    assert round(contrast(TOKENS["info"], TOKENS["surface"]), 1) == 9.9
    assert round(contrast(TOKENS["danger"], TOKENS["surface"]), 1) == 9.4

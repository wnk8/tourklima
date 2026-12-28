"""Punktfeld der Startseite: liegt über Land, Deutschland ist getrennt ausgewiesen."""

from __future__ import annotations

from tk.ui.landing_scene import EXTENT, STEP, dots


def test_dots_cover_germany_and_its_neighbours() -> None:
    field = dots()
    german = list(zip(field["de"][::2], field["de"][1::2], strict=True))
    area = len(german) * STEP * STEP
    assert 330_000 < area < 385_000  # Germany has about 357,000 km²
    assert len(field["eu"]) > len(field["de"])
    west, east, south, north = EXTENT
    assert all(west <= x <= east and south <= y <= north for x, y in german)

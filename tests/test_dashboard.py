"""Übersicht der Seite Ergebnis: Diagramme und Kurzliste zeigen die Zahlen des Rechenkerns, ohne Orange."""

from __future__ import annotations

import colorsys
import json
import math
import re

import pytest

from tests.conftest import needs_excel
from tests.refdata import model_and_result
from tk.ui import dashboard
from tk.ui.map_view import relations
from tk.ui.theme import MAP_LINES, TOKENS

pytestmark = needs_excel
PLANS = [key for key, _ in dashboard.PLANS]


@pytest.mark.parametrize("plan", PLANS)
def test_months_add_up_to_the_tile(plan: str) -> None:
    result = model_and_result()[1]
    months = dashboard.month_values(result, plan)
    assert len(months) == 12
    assert math.fsum(months) == pytest.approx(result.kpis[plan].co2_fzgkm_kg, rel=1e-9)


def test_rail_share_only_in_the_rail_plan() -> None:
    result = model_and_result()[1]
    assert dashboard.rail_share(result, "Ist") == dashboard.rail_share(result, "M2") == 0
    rows = result.valid_rows
    rail = sum(r.tkm or 0 for r in rows if r.bahn == "Ja") / sum(r.tkm or 0 for r in rows)
    assert dashboard.rail_share(result, "M3") == pytest.approx(rail)
    assert 0 < rail < 1


def test_top_relations_are_ranked_and_real() -> None:
    result = model_and_result()[1]
    for plan in ("M2", "M3"):
        values = [v for _, v in dashboard.top_relations(result, plan)]
        every = sorted(r.co2_plan - r.co2_ist for r in relations(result, plan))
        assert values == every[: dashboard.TOP] and max(values) < 0
    assert dashboard.top_relations(result, "Ist")[0][1] == max(r.co2_ist for r in relations(result, "Ist"))


def test_delta_text() -> None:
    assert dashboard.delta_text("CO₂e", 50, 100).startswith("−50,0")
    assert dashboard.delta_text("Servicegrad", 0.757, 1).endswith("Pp.")
    assert dashboard.delta_text("Kosten", 100.001, 100) == "unverändert"


def test_nice_top_covers_the_value() -> None:
    for value in (0.3, 1, 37, 99, 1234, 70_000):
        assert value <= dashboard.nice_top(value) <= 2.5 * value
    assert dashboard.nice_top(0) == 1


@pytest.mark.parametrize("plan", PLANS)
def test_no_orange_or_yellow_on_the_dashboard(plan: str) -> None:
    result = model_and_result()[1]
    drawn = json.dumps([
        dashboard.plans_chart(result, plan),
        dashboard.months_chart(result, plan),
        [line.color for line in dashboard.overview_scene(result, plan, None).lines],
        [color for color, *_ in MAP_LINES.values()],
    ]).upper()  # fmt: skip
    assert TOKENS["note-text"].upper() in drawn  # the check does see the colours
    for color in set(re.findall(r"#([0-9A-F]{6})", drawn)):
        red, green, blue = (int(color[i : i + 2], 16) / 255 for i in (0, 2, 4))
        hue, _, saturation = colorsys.rgb_to_hls(red, green, blue)
        assert saturation < 0.3 or not 15 <= hue * 360 <= 70, color

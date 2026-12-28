"""Unloading and remaining load per stop (V2-3), checked against sheet Touren of v13 and as properties."""

from __future__ import annotations

import math
from collections import defaultdict

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tests.conftest import needs_excel, needs_reference_csv
from tests.core.test_properties import shipment
from tests.core.test_tour_legs import base_model, ship, with_relations
from tests.refdata import model_and_result, read_block
from tk.models import Result, Shipment
from tk.scenarios import calculate
from tk.stops import StopLoad, stop_loads, tour_lines, tour_stops

pytestmark = needs_excel


def all_stops(result: Result, nr: int) -> tuple[StopLoad, ...]:
    return tour_stops(result, nr, base_model().params)


@needs_reference_csv
def test_stops_match_sheet_touren() -> None:
    """Expected values come from the Excel cells alone: T new stop, I and J load, W and X tour, AZ leg."""
    model, result = model_and_result()
    ref: dict[int, list[dict[str, str]]] = defaultdict(list)
    for line in read_block("touren_ref.csv"):
        ref[int(line["S"])].append(line)
    assert len(ref) == len(result.tours) == 949
    for nr, lines in ref.items():
        stops = tour_stops(result, nr, model.params)
        starts = [i for i, line in enumerate(lines) if line["T"] == "1"]
        assert [s.place for s in stops] == [lines[i]["G"] for i in starts], nr
        assert len(stops) == int(lines[0]["V"])
        for stop, a, b in zip(stops, starts, [*starts[1:], len(lines)], strict=True):
            part, last = lines[a:b], lines[b - 1]
            assert stop.shipment_ids == tuple(line["D"] for line in part)
            want = {
                "unload_kg": math.fsum(float(line["I"]) for line in part),
                "unload_pallets": math.fsum(float(line["J"]) for line in part),
                # Q and R add up the load line by line, so the rest is tour load minus Q and R
                "remaining_kg": float(lines[0]["W"]) - float(last["Q"]),
                "remaining_pallets": float(lines[0]["X"]) - float(last["R"]),
                "leg_km": math.fsum(float(line["AZ"]) for line in part),
            }
            for name, value in want.items():
                assert getattr(stop, name) == pytest.approx(value, rel=1e-9, abs=1e-9), (nr, name)


def check_invariants(result: Result) -> None:
    p = base_model().params
    for tour in result.tours:
        stops = tour_stops(result, tour.tour_nr, p)
        assert [s.seq for s in stops] == list(range(1, len(stops) + 1))
        assert math.fsum(s.unload_kg for s in stops) == pytest.approx(tour.gewicht_kg, rel=1e-9)
        assert math.fsum(s.unload_pallets for s in stops) == pytest.approx(tour.paletten, rel=1e-9)
        assert math.fsum(s.leg_km for s in stops) == pytest.approx(tour.lkw_km, rel=1e-9)
        assert sum((s.shipment_ids for s in stops), ()) == tour.sendungen_ids
        for name in ("kg", "pallets"):
            load = [getattr(stops[0], f"arrival_{name}"), *(getattr(s, f"remaining_{name}") for s in stops)]
            assert load == sorted(load, reverse=True)
            assert load[-1] == 0
        used = [stops[0].utilization_before, *(s.utilization_after for s in stops)]
        assert used[0] <= 1 and used == sorted(used, reverse=True) and used[-1] == 0


def test_invariants_on_the_example_data() -> None:
    check_invariants(model_and_result()[1])


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.lists(shipment, min_size=1, max_size=40))
def test_invariants_on_random_shipments(ships: list[Shipment]) -> None:
    check_invariants(calculate(ships, base_model()))


def test_shipments_to_one_place_share_a_stop() -> None:
    result = calculate(
        [ship("50667 Köln", 100), ship("55116 Mainz", 300), ship("55116 Mainz", 500)], base_model()
    )
    mainz, koeln = all_stops(result, 1)
    assert (mainz.place, mainz.unload_kg, mainz.unload_pallets) == ("55116 Mainz", 800, 2)
    assert (mainz.arrival_kg, mainz.remaining_kg, mainz.remaining_pallets) == (900, 100, 1)
    assert (koeln.arrival_kg, koeln.unload_kg, koeln.remaining_kg) == (100, 100, 0)


def test_return_to_a_place_is_a_visit_of_its_own() -> None:
    """Own distances can sort A, B, A. The truck then drives to A twice, although Touren V counts 2 stops."""
    ships = [ship("55116 Mainz", km=150), ship("50667 Köln", km=160), ship("55116 Mainz", km=170)]
    result = calculate(ships, with_relations(("55116", "50667", 10.0)))
    assert len(result.tours) == 1 and result.tours[0].stopps == 2
    stops = all_stops(result, 1)
    assert [s.place for s in stops] == ["55116 Mainz", "50667 Köln", "55116 Mainz"]
    assert [s.leg_km for s in stops] == [150, 10, 10]
    check_invariants(result)


def test_unknown_tour_has_no_stops() -> None:
    _, result = model_and_result()
    assert tour_lines(result, 99_999) == []
    assert stop_loads([], base_model().params.vehicles[0]) == ()
    assert all_stops(result, 99_999) == ()

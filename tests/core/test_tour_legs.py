"""Tour logic of v13: nearest destination first, distance as sum of legs, new tour on a detour, check 21.

The example data contain neither missing destinations nor a relation table, so these branches of
Touren P, AX, AY and BA are covered here with small data sets.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tests.conftest import needs_excel
from tests.core.test_properties import shipment
from tests.refdata import model_and_result
from tk.bundling import leg_deviation
from tk.models import Result, Shipment
from tk.scenarios import Model, calculate, with_changes

pytestmark = needs_excel

DAY = "2025-05-05"
STUTTGART = "70173 Stuttgart"


def base_model() -> Model:
    return with_changes(model_and_result()[0], {"A01": 2000})  # no rail, all shipments on the road


def with_relations(*entries: tuple[str, str, object]) -> Model:
    m = base_model()
    db = replace(
        m.db,
        rel_keys=[f"{a}|{b}" for a, b, _ in entries],
        rel_km=[km for _, _, km in entries],
    )
    return Model(params=m.params, db=db, capacity=m.capacity)


def ship(ziel: str | None, kg: float = 300, **extra: object) -> Shipment:
    return Shipment(datum=DAY, start=STUTTGART, ziel=ziel, gewicht_kg=kg, paletten=1, **extra)  # type: ignore[arg-type]


def shape(result: Result) -> list[tuple[str, int, float | None]]:
    return [(line.ziel, line.tour_nr, line.weg_km) for line in result.tour_lines]


def test_order_is_nearest_first_and_same_place_costs_nothing() -> None:
    result = calculate([ship("50667 Köln"), ship("55116 Mainz"), ship("55116 Mainz")], base_model())
    assert [line.ziel for line in result.tour_lines] == ["55116 Mainz", "55116 Mainz", "50667 Köln"]
    first, second, third = result.tour_lines
    assert first.weg_km is None and first.teilstrecke_km == first.distanz_km
    assert second.weg_km == 0 and second.teilstrecke_km == 0
    assert third.weg_km is not None and 0 < third.weg_km < third.distanz_km
    assert len(result.tours) == 1
    assert result.tours[0].lkw_km == pytest.approx(first.distanz_km + third.weg_km, rel=1e-12)


def test_opposite_direction_starts_a_new_tour() -> None:
    result = calculate([ship("80331 München"), ship("55116 Mainz")], base_model())
    assert [line.tour_nr for line in result.tour_lines] == [1, 2]
    last = result.tour_lines[-1]
    assert last.weg_km is not None and last.weg_km >= last.distanz_km
    assert last.teilstrecke_km == last.distanz_km


@pytest.mark.parametrize(("km", "tours"), [(100.0, 1), (199.999999, 1), (200.0, 2), (200.000001, 2)])
def test_detour_rule_is_strict(km: float, tours: int) -> None:
    """New tour if the leg is not shorter than the direct trip, including equality (Touren P)."""
    ships = [ship("55116 Mainz", km=150), ship("50667 Köln", km=200)]
    result = calculate(ships, with_relations(("55116", "50667", km)))
    assert result.tour_lines[1].weg_relation_km == km
    assert len(result.tours) == tours


@pytest.mark.parametrize("pair", [("55116", "50667"), ("50667", "55116")])
def test_relation_table_applies_in_both_directions(pair: tuple[str, str]) -> None:
    ships = [ship("55116 Mainz"), ship("50667 Köln")]
    result = calculate(ships, with_relations((*pair, 12.3456789)))
    line = result.tour_lines[1]
    assert line.weg_relation_km == 12.3456789
    assert line.weg_km == 12.345679  # ROUND(...;6)
    assert result.gesamtstatus == "Alle Prüfungen bestanden"


def test_missing_coordinates_start_a_new_tour() -> None:
    ships = [ship(None, km=100), ship(None, km=110), ship("Atlantis", km=120), ship("55116 Mainz", km=130)]
    result = calculate(ships, base_model())
    assert [t for _, t, _ in shape(result)] == [1, 2, 3, 4]
    assert [w for _, _, w in shape(result)] == [None] * 4
    assert result.gesamtstatus == "Alle Prüfungen bestanden"


def test_unknown_place_twice_is_the_same_stop() -> None:
    result = calculate([ship("Atlantis", km=120), ship("Atlantis", km=120)], base_model())
    assert shape(result) == [("Atlantis", 1, None), ("Atlantis", 1, 0)]


def test_check_21_detects_a_wrong_tour_distance() -> None:
    result = calculate([ship("55116 Mainz"), ship("50667 Köln")], base_model())
    assert result.checks[20].nr == 21 and result.checks[20].status == "OK"
    lines = result.tour_lines
    km = result.tours[0].lkw_km
    assert leg_deviation(km, lines) == 0
    assert leg_deviation(km * 1.01, lines) == 1
    direct = math.fsum(line.distanz_km for line in lines)
    far = [replace(line, teilstrecke_pruef_km=line.distanz_km + 1) for line in lines]
    assert leg_deviation(direct + 2, far) == 1  # legs agree, but longer than all direct trips


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.lists(shipment, min_size=1, max_size=40))
def test_tour_distance_is_sum_of_legs_and_never_longer_than_direct_trips(ships: list[Shipment]) -> None:
    result = calculate(ships, base_model())
    for tour in result.tours:
        members = [line for line in result.tour_lines if line.tour_nr == tour.tour_nr]
        assert [m.distanz_km for m in members] == sorted(m.distanz_km for m in members)
        assert tour.lkw_km == pytest.approx(math.fsum(m.teilstrecke_km for m in members), rel=1e-12)
        assert tour.lkw_km <= math.fsum(m.distanz_km for m in members) + 1e-6
    assert result.checks[20].status == "OK"

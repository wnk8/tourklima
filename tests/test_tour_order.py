"""Map and road routes follow the stop order of v13 (V2-4), not an order of their own."""

from __future__ import annotations

import math
from collections import defaultdict

import pytest

from tests.conftest import needs_excel, needs_reference_csv
from tests.core.test_tour_legs import base_model, ship, with_relations
from tests.refdata import model_and_result, read_block
from tk.compare import custom_bundle
from tk.routing import CACHE_FILE, SNAP_RADIUS_M, RouteCache, tour_waypoints
from tk.scenarios import calculate
from tk.stops import tour_stops
from tk.ui.info_page import FAQ
from tk.ui.map_view import tour_scene

pytestmark = needs_excel


@needs_reference_csv
def test_waypoints_follow_sheet_touren() -> None:
    _, result = model_and_result()
    want: dict[int, list[tuple[str, float, float]]] = defaultdict(list)
    for line in read_block("touren_ref.csv"):
        if line["T"] == "1":
            want[int(line["S"])].append((line["G"], float(line["AV"]), float(line["AW"])))
    for tour in result.tours:
        points, labels = tour_waypoints(result, tour.tour_nr)
        assert labels[0] == tour.start
        got = [(name, *p) for name, p in zip(labels[1:], points[1:], strict=True)]
        assert got == want[tour.tour_nr], tour.tour_nr


def test_waypoints_keep_the_order_where_the_nearest_neighbour_differs() -> None:
    """Tour 178 drives Dortmund, Leipzig, Hannover, although Hannover is closer to Dortmund."""
    _, result = model_and_result()
    _, labels = tour_waypoints(result, 178)
    assert [name.split(" ", 1)[1] for name in labels[-3:]] == ["Dortmund", "Leipzig", "Hannover"]


def test_unknown_tour_has_no_waypoints() -> None:
    assert tour_waypoints(model_and_result()[1], 99_999) == ([], [])


def test_map_numbers_are_the_table_numbers() -> None:
    model, result = model_and_result()
    for nr in (3, 178, 631):
        stops = tour_stops(result, nr, model.params)
        points, _ = tour_waypoints(result, nr)
        scene = tour_scene(("70173 Stuttgart", *points[0]), stops, None)
        assert [(p.number, p.name, (p.lat, p.lon)) for p in scene.points[1:]] == [
            (str(s.seq), s.place.split(" ", 1)[1], (s.lat, s.lon)) for s in stops
        ]
        assert scene.geometry["tour:tour"] == [list(p) for p in points]


def test_map_section_holds_the_whole_road_route() -> None:
    """The road from Stuttgart to Freiburg runs north of both places: the section must not cut it off."""
    model, result = model_and_result()
    stops = tour_stops(result, 1, model.params)
    points, _ = tour_waypoints(result, 1)
    north = max(lat for lat, _ in points) + 0.4
    road = [list(points[0]), [north, 8.4], list(points[-1])]
    box = tour_scene(("70173 Stuttgart", *points[0]), stops, road).bounds()
    assert box is not None and box[1][1] == north


def test_place_visited_twice_is_one_point_with_both_numbers() -> None:
    ships = [ship("55116 Mainz", km=150), ship("50667 Köln", km=160), ship("55116 Mainz", km=170)]
    result = calculate(ships, with_relations(("55116", "50667", 10.0)))
    stops = tour_stops(result, 1, base_model().params)
    scene = tour_scene(("70173 Stuttgart", 48.77, 9.18), stops, None)
    assert [(p.number, p.name) for p in scene.points] == [("", "Stuttgart"), ("1, 3", "Mainz"), ("2", "Köln")]
    singles = {line.title: line.tip for line in scene.lines if line.key.startswith("einzel")}
    assert len(singles) == 2 and "2 Sendungen" in singles["55116 Mainz"]
    assert len(scene.geometry["tour:tour"]) == 4  # out, there and back again


def test_stop_without_coordinates_keeps_the_other_numbers() -> None:
    stops = tour_stops(
        calculate([ship("Atlantis", km=120)], base_model()), 1, base_model().params
    )
    scene = tour_scene(("70173 Stuttgart", 48.77, 9.18), stops, None)
    assert [p.name for p in scene.points] == ["Stuttgart"]


def test_unknown_start_draws_nothing_instead_of_a_wrong_place() -> None:
    from tk.models import Shipment

    model = base_model()
    lost = Shipment(datum="2025-05-05", start="Atlantis", ziel="55116 Mainz", gewicht_kg=100, km=50)
    result = calculate([lost], model)
    assert len(result.tours) == 1 and tour_waypoints(result, 1) == ([], [])
    (custom,) = custom_bundle(result, [result.routes[0].key], model.params).touren
    assert custom.start == ("Atlantis", None, None)
    scene = tour_scene(custom.start, custom.stopps, None)
    assert scene.lines == [] and scene.points == []


def test_custom_bundle_uses_the_same_order() -> None:
    model, result = model_and_result()
    start = result.routes[0].start
    keys = [r.key for r in result.routes if r.start == start]
    bundle = custom_bundle(result, keys, model.params, "M2", 0)
    own = {t.tour.sendungen_ids: t for t in bundle.touren}
    tours = [t for t in result.tours if t.start == start]
    assert len(own) == len(tours) > 0
    for tour in tours:
        custom = own[tour.sendungen_ids]
        assert custom.stopps == tour_stops(result, tour.tour_nr, model.params)
        assert math.fsum(s.leg_km for s in custom.stopps) == pytest.approx(custom.tour.lkw_km, rel=1e-9)
        assert custom.start[0] == start


def test_faq_describes_the_order_on_the_map() -> None:
    answer = next(text for question, text in FAQ if "Reihenfolge" in question)
    assert "nächsten Nachbarn" not in answer and "abweichen" not in answer
    assert "Karte" in answer and "schematisch" in answer


@pytest.mark.skipif(not CACHE_FILE.exists(), reason="Straßenrouten nur lokal (make routes)")
def test_cached_road_routes_pass_the_stops_in_v13_order() -> None:
    """A route found for a tour really visits its stops one after the other (snap radius plus 500 m)."""
    _, result = model_and_result()
    cache = RouteCache()
    checked = 0
    for tour in result.tours:
        points, _ = tour_waypoints(result, tour.tour_nr)
        route = cache.get(points)
        if route is None:
            continue
        at = 0
        for lat, lon in points:
            limit = (SNAP_RADIUS_M + 500) / 1000
            for i in range(at, len(route.geometry)):
                y, x = route.geometry[i]
                if math.hypot(y - lat, (x - lon) * math.cos(math.radians(lat))) * 111.2 <= limit:
                    at = i
                    break
            else:
                pytest.fail(f"Tour {tour.tour_nr}: Route verfehlt {lat}, {lon}")
        checked += 1
    assert checked > 0

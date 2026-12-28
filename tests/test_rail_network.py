"""Bahnverlauf: Wegsuche im Schienennetz, Abdeckung für Deutschland und Einbau in die Karte."""

from __future__ import annotations

import math
import random

import pytest

from tests.conftest import needs_excel
from tests.refdata import model_and_result
from tk.excelfn import fold
from tk.rail_network import NETWORK_FILE, SNAP_KM, RailNetwork, metres, rail_geometry, shared_network
from tk.ui.info_page import FAQ
from tk.ui.map_canvas import DASHED
from tk.ui.map_view import relation_scene

STUTTGART, HAMBURG = (48.7841, 9.1829), (53.5528, 10.0067)


def small(edges: list[list[object]]) -> RailNetwork:
    """Vier Knoten: 0 im Westen, 1 Weiche, 2 im Osten, 3 zurück nach Westen (spitzer Winkel an der Weiche)."""
    nodes = [5000000, 900000, 5000000, 920000, 5000000, 940000, 5001000, 900000]
    return RailNetwork({"nodes": nodes, "edges": edges})


def test_route_follows_the_track_in_both_directions() -> None:
    net = small([[0, 1, 1400, 1400, 90, 270, [5000100, 910000]], [1, 2, 1400, 1400, 90, 270, []]])
    there, back = net.route((50.0, 9.0), (50.0, 9.4)), net.route((50.0, 9.4), (50.0, 9.0))
    assert there is not None and back is not None
    assert there.distance_km == back.distance_km == pytest.approx(2.8)
    assert [50.001, 9.1] in there.geometry and there.geometry == back.geometry[::-1]


def test_train_does_not_turn_sharply_at_a_switch() -> None:
    sharp = [[0, 1, 1400, 1400, 90, 270, []], [1, 3, 1400, 1400, 272, 92, []]]
    detour = [[1, 2, 1400, 1400, 90, 270, []], [2, 3, 9000, 9000, 90, 92, []]]
    net = small(sharp + detour)
    route = net.route((50.0, 9.0), (50.01, 9.0))
    assert route is not None and route.distance_km == pytest.approx(11.8), "Umweg statt Spitzkehre"


def test_missing_or_broken_file_keeps_the_map_alive(tmp_path) -> None:  # type: ignore[no-untyped-def]
    broken = tmp_path / "net.json.gz"
    assert RailNetwork.load(broken) is None
    broken.write_bytes(b"kein gzip")
    assert RailNetwork.load(broken) is None


def test_network_is_part_of_the_package_and_plausible() -> None:
    net = shared_network()
    assert NETWORK_FILE.exists() and net is not None
    route = net.route(STUTTGART, HAMBURG)
    assert route is not None
    assert 620 < route.distance_km < 760  # OpenRailRouting 28.12.2026: 682,9 km
    assert route.geometry[0] == list(STUTTGART) and route.geometry[-1] == list(HAMBURG)
    assert net.route(STUTTGART, (54.18, 7.89)) is None, "Helgoland hat keine Bahn"


@needs_excel
def test_any_two_places_in_germany_have_a_track() -> None:
    from tk.scenarios import load_model
    from tk.workbook import load_workbook_data

    db, net = load_model(load_workbook_data()).db, shared_network()
    assert net is not None
    places = random.Random(1).sample([(a, b) for a, b in zip(db.lat, db.lon, strict=True) if a and b], 40)
    routes = net.routes_from(STUTTGART, places)
    missing = [p for p in places if routes[p] is None]
    assert not missing, f"ohne Gleis im Umkreis von {SNAP_KM} km: {missing}"
    for place, route in routes.items():
        assert route is not None
        assert route.distance_km >= metres(*STUTTGART, *place) / 1000 - 2 * SNAP_KM
        assert all(math.isfinite(v) for p in route.geometry for v in p)


@needs_excel
def test_map_draws_rail_on_the_tracks_and_keeps_it_dashed() -> None:
    _, result = model_and_result()
    rails = rail_geometry(result, shared_network())
    rail_keys = {fold(r.relation or "") for r in result.valid_rows if r.bahn == "Ja"}
    assert rails.keys() == rail_keys and len(rail_keys) == 11
    scene = relation_scene(result, "M3", "nachher", rails=rails)
    lines = [line for line in scene.lines if line.geometry.startswith("bahn:")]
    assert len(lines) == 11 and all(line.pattern == DASHED for line in lines)
    assert all(scene.geometry[line.geometry] == rails[fold(line.key)] for line in lines)
    bare = relation_scene(result, "M3", "nachher")
    assert all(len(bare.geometry[line.geometry]) == 17 for line in bare.lines), "ohne Netz bleibt der Bogen"


def test_faq_says_the_train_path_is_only_possible() -> None:
    answer = next(text for question, text in FAQ if "Güterzug" in question)
    assert "möglichen Weg" in answer and "Excel" in answer

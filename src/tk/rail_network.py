"""Bahnstrecken auf dem deutschen Schienennetz aus OpenStreetMap, ohne Dienst, Schlüssel und Internet.

Nicht Teil des Rechenkerns: Die Bahnprüfung rechnet weiter mit der Entfernung der Excel. Der Verlauf dient nur
der Darstellung und zeigt einen möglichen Weg auf der Schiene, nicht die Trasse eines bestimmten Zuges.

Das Netz liegt als ``assets/rail_network_de.json.gz`` bei (``scripts/make_rail_network.py``): Weichen und
Zwischenpunkte als Knoten, Gleisabschnitte als Kanten mit Länge, Kosten und Fahrtrichtung an beiden Enden.
Gesucht wird mit Dijkstra über gerichtete Kanten. So kostet ein Fahrtrichtungswechsel extra, und ein Zug
biegt an einer Weiche nicht im spitzen Winkel ab.
"""

from __future__ import annotations

import functools
import gzip
import heapq
import json
import logging
import math
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tk.excelfn import fold
from tk.models import Result
from tk.routing import LatLon, relation_stops, simplify

NETWORK_FILE = Path(__file__).parent / "assets" / "rail_network_de.json.gz"
ATTRIBUTION = "Schienennetz: © OpenStreetMap contributors (ODbL)"
SNAP_KM = 25.0
"""Größter Abstand zwischen Ort und Gleis; darüber (etwa Inseln ohne Bahn) gibt es keine Strecke."""
MAX_TURN_DEG = 75
REVERSAL_M = 20_000.0
"""Aufschlag für einen Fahrtrichtungswechsel in Metern."""
SCALE = 1e5
"""Koordinaten stehen als ganze Zahlen in 1e-5 Grad (etwa 1 m) in der Datei."""
CELL = 0.1
"""Raster in Grad für die Suche nach dem nächsten Knoten."""
BUDGET_S = 5.0

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RailRoute:
    """Möglicher Weg auf der Schiene."""

    distance_km: float
    geometry: list[list[float]]  # [[lat, lon], ...], beginnt und endet am Ort


def metres(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Abstand auf der Kugel in Metern."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 12_742_000 * math.asin(math.sqrt(h))


class RailNetwork:
    """Streckennetz mit Wegsuche. Kante ``2k`` läuft vorwärts, ``2k + 1`` ist dieselbe Kante rückwärts."""

    def __init__(self, data: dict[str, Any]) -> None:
        flat = data["nodes"]
        self.lat = [v / SCALE for v in flat[0::2]]
        self.lon = [v / SCALE for v in flat[1::2]]
        self._shapes: list[list[int]] = []
        self.head: list[int] = []  # node a directed edge leads to
        self.cost: list[float] = []
        self.length: list[float] = []
        self._leave: list[int] = []  # heading at the start of a directed edge, degrees
        self._arrive: list[int] = []  # heading at its end
        self._out: list[list[int]] = [[] for _ in self.lat]
        for a, b, length, cost, h_a, h_b, shape in data["edges"]:
            k = len(self.head)
            self.head += [b, a]
            self.cost += [cost, cost]
            self.length += [length, length]
            # h_a, h_b: headings from each end into the edge
            self._leave += [h_a, h_b]
            self._arrive += [(h_b + 180) % 360, (h_a + 180) % 360]
            self._out[a].append(k)
            self._out[b].append(k + 1)
            self._shapes.append(shape)
        self._cells: dict[tuple[int, int], list[int]] = {}
        for i, (lat, lon) in enumerate(zip(self.lat, self.lon, strict=True)):
            self._cells.setdefault((int(lat / CELL), int(lon / CELL)), []).append(i)
        self._known: dict[tuple[LatLon, LatLon], RailRoute | None] = {}

    @classmethod
    def load(cls, path: Path = NETWORK_FILE) -> RailNetwork | None:
        """Netz aus der Datei; ``None``, wenn sie fehlt oder beschädigt ist (die Karte zeigt dann Bögen)."""
        try:
            return cls(json.loads(gzip.decompress(path.read_bytes())))
        except FileNotFoundError:
            log.info("Kein Schienennetz unter %s", path)
        except (OSError, EOFError, ValueError, KeyError, TypeError, IndexError):
            log.warning("Schienennetz nicht lesbar: %s", path)
        return None

    def nearest(self, lat: float, lon: float) -> int | None:
        """Nächster Knoten im Umkreis von :data:`SNAP_KM`."""
        r_lat = math.ceil(SNAP_KM / 111 / CELL)
        r_lon = math.ceil(SNAP_KM / (111 * max(0.2, math.cos(math.radians(lat)))) / CELL)
        cy, cx = int(lat / CELL), int(lon / CELL)
        best, found = SNAP_KM * 1000, None
        for y in range(cy - r_lat, cy + r_lat + 1):
            for x in range(cx - r_lon, cx + r_lon + 1):
                for i in self._cells.get((y, x), ()):
                    d = metres(lat, lon, self.lat[i], self.lon[i])
                    if d < best:
                        best, found = d, i
        return found

    def route(self, start: LatLon, ziel: LatLon) -> RailRoute | None:
        """Weg zwischen zwei Orten; ``None``, wenn kein Gleis in der Nähe liegt oder kein Weg existiert."""
        return self.routes_from(start, [ziel])[ziel]

    def routes_from(self, start: LatLon, ziele: Sequence[LatLon]) -> dict[LatLon, RailRoute | None]:
        """Wege von einem Ort zu mehreren Zielen in einem Suchlauf; bekannte Wege kommen aus dem Speicher."""
        todo = [z for z in dict.fromkeys(ziele) if (start, z) not in self._known]
        if todo:
            for ziel, route in self._search(start, todo).items():
                self._known[(start, ziel)] = route
        return {z: self._known[(start, z)] for z in ziele}

    def _search(self, start: LatLon, ziele: Sequence[LatLon]) -> dict[LatLon, RailRoute | None]:
        found: dict[LatLon, RailRoute | None] = dict.fromkeys(ziele)
        origin = self.nearest(*start)
        goals: dict[int, list[LatLon]] = {}
        for ziel in ziele:
            node = self.nearest(*ziel)
            if node is not None and node != origin:
                goals.setdefault(node, []).append(ziel)
        if origin is None:
            return found
        best = {e: self.cost[e] for e in self._out[origin]}
        before: dict[int, int] = {}
        done: set[int] = set()
        queue = [(cost, e) for e, cost in best.items()]
        heapq.heapify(queue)
        while queue and goals:
            so_far, e = heapq.heappop(queue)
            if e in done:
                continue
            done.add(e)
            node = self.head[e]
            for ziel in goals.pop(node, ()):
                found[ziel] = self._build(e, before, start, ziel)
            came = self._arrive[e]
            for f in self._out[node]:
                if f in done or f == e ^ 1:
                    continue
                turn = abs((self._leave[f] - came + 180) % 360 - 180)
                total = so_far + self.cost[f] + (REVERSAL_M if turn > MAX_TURN_DEG else 0.0)
                if total < best.get(f, math.inf):
                    best[f], before[f] = total, e
                    heapq.heappush(queue, (total, f))
        return found

    def _build(self, last: int, before: dict[int, int], start: LatLon, ziel: LatLon) -> RailRoute:
        path = [last]
        while path[-1] in before:
            path.append(before[path[-1]])
        path.reverse()
        first = self.head[path[0] ^ 1]
        points = [[start[0], start[1]], [self.lat[first], self.lon[first]]]
        for e in path:
            shape = self._shapes[e >> 1]
            inner = [[shape[i] / SCALE, shape[i + 1] / SCALE] for i in range(0, len(shape), 2)]
            points += inner[::-1] if e & 1 else inner
            points.append([self.lat[self.head[e]], self.lon[self.head[e]]])
        points.append([ziel[0], ziel[1]])
        return RailRoute(math.fsum(self.length[e] for e in path) / 1000, simplify(points))


@functools.cache
def shared_network() -> RailNetwork | None:
    """Gemeinsames Netz des Prozesses."""
    return RailNetwork.load()


def rail_geometry(result: Result, network: RailNetwork | None) -> dict[str, list[list[float]]]:
    """Bahnverlauf je Relation mit Bahnsendungen (Schlüssel in Kleinschreibung), nur Darstellung.

    Einmal je Ergebnis gesucht. Bei sehr vielen Startorten endet die Suche nach :data:`BUDGET_S`; die übrigen
    Relationen zeigt die Karte als Bogen, die nächste Rechnung setzt dort fort.
    """
    known: dict[str, list[list[float]]] | None = result.memo.get(("rail_geometry",))
    if known is not None:
        return known
    out: dict[str, list[list[float]]] = {}
    if network is not None:
        wanted = {fold(r.relation) for r in result.valid_rows if r.bahn == "Ja" and r.relation}
        by_start: dict[LatLon, dict[str, LatLon]] = {}
        for stop in relation_stops(result):
            if fold(stop.key) in wanted:
                by_start.setdefault(stop.waypoints[0], {})[fold(stop.key)] = stop.waypoints[1]
        end = time.monotonic() + BUDGET_S
        for start, ziele in by_start.items():
            if time.monotonic() > end:
                break
            routes = network.routes_from(start, list(ziele.values()))
            out |= {key: route.geometry for key, z in ziele.items() if (route := routes[z]) is not None}
    result.memo[("rail_geometry",)] = out
    return out

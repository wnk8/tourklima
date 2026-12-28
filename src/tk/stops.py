r"""Stopps einer Tour in der Reihenfolge der Excel v13: Teilstrecke, Abladung und Restladung.

Abgeleitet aus dem Blatt Touren (Spalten G, I, J, S, AZ), keine eigene Planung. Der Lkw lädt am
Startort die ganze Tour (Touren W, X) und lädt an jedem Stopp :math:`k` dessen Sendungen ab:

.. math:: R_k = \sum_{j > k} L_j, \qquad R_n = 0

Systemgrenze: ab Startort bis zum letzten Ziel, keine Rückfahrt. Volumen ist nicht berechenbar, weil der
Datensatz keines enthält.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

from tk.excelfn import fold, round_half_away
from tk.models import Assumptions, Result, TourLine, Vehicle


@dataclass(frozen=True, slots=True)
class StopLoad:
    """Ein Halt: was ankommt, was abgeladen wird und was an Bord bleibt."""

    seq: int  # 1..n, also the number on the map
    place: str
    lat: float | None
    lon: float | None
    shipment_ids: tuple[str, ...]
    leg_km: float  # from the previous stop, first stop: from the start (Touren AZ)
    arrival_kg: float
    arrival_pallets: float
    unload_kg: float
    unload_pallets: float
    remaining_kg: float
    remaining_pallets: float
    utilization_before: float  # larger share of weight and pallets, as in Input AG
    utilization_after: float


def visits(lines: Sequence[TourLine]) -> list[list[TourLine]]:
    """Tourzeilen je Halt: aufeinanderfolgende Sendungen zum selben Ort gehören zusammen."""
    return [list(group) for _, group in groupby(lines, key=lambda line: fold(line.ziel))]


def stop_loads(lines: Sequence[TourLine], vehicle: Vehicle) -> tuple[StopLoad, ...]:
    """Stopps einer Tour aus ihren Zeilen im Blatt Touren.

    Aufeinanderfolgende Sendungen zum selben Ort sind ein Stopp. Liegt ein anderer Ort dazwischen, was nur
    bei eigenen Entfernungen vorkommt, fährt der Lkw den Ort erneut an: Das ist ein weiterer Halt, während
    Touren V verschiedene Orte zählt. So ergibt die Summe der Teilstrecken immer die Tourstrecke.
    Summen sind wie in der Excel auf 6 Nachkommastellen gerundet.
    """
    halts = visits(lines)
    kg = [[line.gewicht_kg for line in visit] for visit in halts]
    pallets = [[line.paletten for line in visit] for visit in halts]

    def total(loads: list[list[float]]) -> float:
        return round_half_away(math.fsum(x for load in loads for x in load), 6)

    def utilization(first: int) -> float:
        return max(total(kg[first:]) / vehicle.nutzlast_kg, total(pallets[first:]) / vehicle.paletten)

    return tuple(
        StopLoad(
            seq=i + 1,
            place=visit[0].ziel,
            lat=visit[0].ziel_lat,
            lon=visit[0].ziel_lon,
            shipment_ids=tuple(line.sendung for line in visit),
            leg_km=math.fsum(line.teilstrecke_km for line in visit),
            arrival_kg=total(kg[i:]),
            arrival_pallets=total(pallets[i:]),
            unload_kg=total(kg[i : i + 1]),
            unload_pallets=total(pallets[i : i + 1]),
            remaining_kg=total(kg[i + 1 :]),
            remaining_pallets=total(pallets[i + 1 :]),
            utilization_before=utilization(i),
            utilization_after=utilization(i + 1),
        )
        for i, visit in enumerate(halts)
    )


def tour_lines(result: Result, tour_nr: int) -> list[TourLine]:
    """Zeilen einer Tour in der Reihenfolge der Excel; leer, wenn es die Tour nicht gibt."""
    index: dict[int, list[TourLine]] | None = result.memo.get(("tour_lines",))
    if index is None:
        index = defaultdict(list)
        for line in result.tour_lines:
            index[line.tour_nr].append(line)
        index = dict(index)
        result.memo[("tour_lines",)] = index
    return index.get(tour_nr, [])


def tour_stops(result: Result, tour_nr: int, params: Assumptions) -> tuple[StopLoad, ...]:
    """Stopps einer Tour des Plans, Auslastung bezogen auf das gewählte Tourfahrzeug (Touren AD)."""
    tour = next((t for t in result.tours if t.tour_nr == tour_nr), None)
    if tour is None:
        return ()
    return stop_loads(tour_lines(result, tour_nr), params.vehicles[tour.fahrzeug_rang - 1])

"""Distanzermittlung: Eingabe, Relationstabelle, Näherung Luftlinie mal I01.

Entspricht Input W bis AA, den Teilstrecken in Touren AX, AY, BA und der Schnittstelle J2.2 ``distance_km``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from tk.excelfn import Cell, fold, is_blank, is_number, round_half_away, to_number
from tk.geo import Place, PlaceDB, haversine_km
from tk.models import Assumptions, ShipmentRow

SOURCE_INPUT = "Eingabe"
SOURCE_RELATION = "Relationstabelle"
SOURCE_APPROX = "Näherung (Luftlinie x I01)"


@dataclass(slots=True)
class Distance:
    luftlinie_km: float | None  # W
    relation_km: float | None  # X
    naeherung_km: float | None  # Y
    distanz_km: float | None  # Z
    quelle: str | None  # AA


def relation_km(start: Place, ziel: Place, db: PlaceDB) -> float | None:
    """Input X: eigene Straßenentfernung aus PLZ_Orte, Schlüssel ``Start|Ziel`` in beiden Richtungen."""
    return _relation_by_key(start.key, ziel.key, db)


def _relation_by_key(a: str | None, b: str | None, db: PlaceDB) -> float | None:
    if not a or not b:
        return None
    for key in (f"{a}|{b}", f"{b}|{a}"):
        pos = db.match_relation(key)
        if pos is not None:
            value = db.rel_km[pos]
            if is_blank(value):
                return 0.0  # INDEX on an empty cell yields 0 in Excel
            return to_number(value) if is_number(value) else None
    return None


def distance_km(start: Place, ziel: Place, km_eingabe: Cell, db: PlaceDB, params: Assumptions) -> Distance:
    r"""J2.2 ``distance_km`` (Register K2.1, K2.2; Assumptions I2.3).

    .. math:: d = \begin{cases} d^{\text{Eingabe}} & \text{falls angegeben}\\
              d^{\text{Relation}} & \text{falls vorhanden}\\
              I_{01}\cdot d_L & \text{sonst}\end{cases}

    Die verwendete Distanz wird auf 6 Nachkommastellen gerundet (Input Z, ROUND(...;6)).
    Annahme: Straße = Luftlinie mal Straßenfaktor I01 (Näherung, kein Routing).
    Quelle: PLZ_Orte (GeoNames, CC BY 4.0), Relationstabelle der Nutzer.
    """
    luft = None
    if None not in (start.lat, start.lon, ziel.lat, ziel.lon):
        assert start.lat is not None and start.lon is not None
        assert ziel.lat is not None and ziel.lon is not None
        luft = haversine_km(start.lat, start.lon, ziel.lat, ziel.lon, params.i03_erdradius_km)
    rel = relation_km(start, ziel, db)
    approx = luft * params.i01_strassenfaktor if luft is not None else None
    used: float | None
    if not is_blank(km_eingabe):
        used = round_half_away(to_number(km_eingabe), 6) if is_number(km_eingabe) else None
    elif rel is not None:
        used = round_half_away(rel, 6)
    elif approx is not None:
        used = round_half_away(approx, 6)
    else:
        used = None
    if used is None:
        source = None
    elif not is_blank(km_eingabe):
        source = SOURCE_INPUT
    elif rel is not None:
        source = SOURCE_RELATION
    else:
        source = SOURCE_APPROX
    return Distance(luft, rel, approx, used, source)


def leg_km(
    prev: ShipmentRow, row: ShipmentRow, db: PlaceDB, params: Assumptions
) -> tuple[float | None, float | None]:
    r"""Weg vom vorherigen Stopp (Register K2.14, Touren AX und AY).

    .. math:: d(Z_{k-1}, Z_k) = \begin{cases} 0 & \text{gleicher Zielort}\\
              d^{\text{Relation}} & \text{falls vorhanden}\\
              I_{01}\cdot d_L & \text{sonst}\end{cases}

    Auf 6 Nachkommastellen gerundet. Rückgabe: Wert der Relationstabelle (AX) und Weg (AY).
    ``None`` als Weg heißt: nicht berechenbar, weil Koordinaten fehlen.
    """
    rel = _relation_by_key(prev.ziel_key, row.ziel_key, db)
    if row.ziel_label and fold(row.ziel_label) == fold(prev.ziel_label or ""):
        return rel, 0.0
    if rel is not None:
        return rel, round_half_away(rel, 6)
    if prev.ziel_lat is None or prev.ziel_lon is None or row.ziel_lat is None or row.ziel_lon is None:
        return None, None
    luft = haversine_km(prev.ziel_lat, prev.ziel_lon, row.ziel_lat, row.ziel_lon, params.i03_erdradius_km)
    return None, round_half_away(luft * params.i01_strassenfaktor, 6)


def leg_check_km(prev: ShipmentRow, row: ShipmentRow, relation: float | None, params: Assumptions) -> float:
    r"""Zweiter Rechenweg der Teilstrecke für Prüfung 21 (Touren BA), nicht gerundet.

    Sehnenlänge :math:`c` der Einheitsvektoren beider Orte statt Haversine:
    :math:`d = 2 R\, I_{01} \arcsin(c/2)`.
    """
    if fold(row.ziel_label or "") == fold(prev.ziel_label or ""):
        return 0.0
    if relation is not None:
        return relation
    assert prev.ziel_lat is not None and prev.ziel_lon is not None
    assert row.ziel_lat is not None and row.ziel_lon is not None
    chord = math.dist(_unit_vector(prev.ziel_lat, prev.ziel_lon), _unit_vector(row.ziel_lat, row.ziel_lon))
    return 2 * params.i03_erdradius_km * params.i01_strassenfaktor * math.asin(chord / 2)


def _unit_vector(lat: float, lon: float) -> tuple[float, float, float]:
    phi, lam = math.radians(lat), math.radians(lon)
    return math.cos(phi) * math.cos(lam), math.cos(phi) * math.sin(lam), math.sin(phi)

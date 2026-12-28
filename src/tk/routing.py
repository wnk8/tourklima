"""Straßenrouten über OpenRouteService (Profil driving-hgv) mit lokalem Cache.

Nicht Teil des Rechenkerns: Die Standardrechnung nutzt Luftlinie mal I01 wie die Excel.
Straßenrouten dienen der Darstellung und der optionalen Variante "Straßen-km" über die
Relationstabelle (Input X, PLZ_Orte R:T).

Dienst: https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/geojson
Schlüssel nur aus ``ORS_API_KEY`` (lokal ``.env``). Limits des kostenlosen Standard-Plans laut
openrouteservice.org (geprüft 20.10.2026): Directions 2.000 je Tag, 40 je Minute. Der Client
wartet deshalb mindestens 1,6 s zwischen zwei Anfragen und wiederholt bei HTTP 429.
Routendaten: © openrouteservice.org by HeiGIT, Kartendaten © OpenStreetMap contributors (ODbL).
"""

from __future__ import annotations

import datetime as dt
import functools
import json
import logging
import math
import os
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

import httpx

from tk.excelfn import fold
from tk.files import write_atomic
from tk.models import Result
from tk.scenarios import Model
from tk.stops import tour_lines, visits
from tk.workbook import DATA

ORS_URL = "https://api.heigit.org/openrouteservice/v2/directions/{profile}/geojson"
"""api.openrouteservice.org ist seit 24.11.2026 abgeschaltet (HTTP 410); der Schlüssel gilt weiter."""
PROFILE = "driving-hgv"
FALLBACK_PROFILE = "driving-car"
"""Rückfall, wenn das Lkw-Netz von ORS keine Route kennt (Fehler 2009, etwa Freiburg, 22.10.2026)."""
MIN_INTERVAL_S = 1.6
CACHE_FILE = DATA / "routes" / "routes.json"
ATTRIBUTION = "Routen: © openrouteservice.org by HeiGIT, Daten © OpenStreetMap contributors (ODbL)"
SNAP_RADIUS_M = 5000
"""Fangradius je Wegpunkt: PLZ-Schwerpunkte liegen oft abseits Lkw-tauglicher Straßen (ORS-Standard 350 m)."""
SIMPLIFY_DEG = 0.0005
"""Toleranz der Linienvereinfachung (etwa 50 m); nur Darstellung."""

LatLon = tuple[float, float]
log = logging.getLogger(__name__)


class RoutingUnavailable(RuntimeError):
    """Kein Schlüssel, kein Netz oder Dienstfehler."""


class RouteNotFound(RoutingUnavailable):
    """ORS findet zwischen den Wegpunkten keine Route (Fehler 2009 bzw. 2010); andere Routen gehen weiter."""


@dataclass(slots=True)
class RoadRoute:
    """Eine Straßenroute über zwei oder mehr Wegpunkte."""

    waypoints: list[list[float]]  # [[lat, lon], ...]
    distance_km: float
    duration_h: float
    geometry: list[list[float]]  # [[lat, lon], ...], vereinfacht
    service: str = "openrouteservice"
    profile: str = PROFILE
    abgerufen: str = ""
    lizenz: str = ATTRIBUTION
    labels: list[str] = field(default_factory=list)


def route_key(waypoints: Sequence[LatLon], profile: str = PROFILE) -> str:
    """Cache-Schlüssel aus Profil und Wegpunkten (5 Nachkommastellen, etwa 1 m)."""
    return profile + ":" + ";".join(f"{lat:.5f},{lon:.5f}" for lat, lon in waypoints)


def simplify(points: list[list[float]], tolerance: float = SIMPLIFY_DEG) -> list[list[float]]:
    """Douglas-Peucker in Grad; erhält Anfangs- und Endpunkt."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (y1, x1), (y2, x2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy) or 1e-12
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            y, x = points[i]
            dist = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm
            if dist > best:
                best, idx = dist, i
        if best > tolerance and idx > 0:
            keep[idx] = True
            stack.extend([(a, idx), (idx, b)])
    return [p for p, k in zip(points, keep, strict=True) if k]


def parse_ors_geojson(data: dict[str, Any], waypoints: Sequence[LatLon]) -> RoadRoute:
    """Antwort von ORS (GeoJSON) in eine :class:`RoadRoute`."""
    feature = data["features"][0]
    summary = feature["properties"]["summary"]
    coords = feature["geometry"]["coordinates"]  # [lon, lat]
    geometry = [[float(lat), float(lon)] for lon, lat, *_ in coords]
    return RoadRoute(
        waypoints=[[lat, lon] for lat, lon in waypoints],
        distance_km=float(summary.get("distance", 0.0)) / 1000,
        duration_h=float(summary.get("duration", 0.0)) / 3600,
        geometry=simplify(geometry),
        abgerufen=dt.date.today().isoformat(),
    )


class ORSClient:
    """Minimaler Client für ORS Directions mit Drosselung und Wiederholung bei 429."""

    def __init__(
        self,
        api_key: str | None = None,
        profile: str = PROFILE,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        retries: int = 3,
    ) -> None:
        key = api_key or os.environ.get("ORS_API_KEY", "")
        if not key:
            raise RoutingUnavailable("ORS_API_KEY ist nicht gesetzt (.env)")
        self._key = key
        self.profile = profile
        self._http = http or httpx.Client(timeout=30)
        self._sleep = sleep
        self._retries = retries
        self._last = 0.0

    def route_with_fallback(self, waypoints: Sequence[LatLon]) -> RoadRoute:
        """Lkw-Route; findet ORS keine, die Pkw-Route (``profile`` der Route zeigt das an)."""
        try:
            return self.route(waypoints)
        except RouteNotFound:
            car = ORSClient(api_key=self._key, profile=FALLBACK_PROFILE, http=self._http, sleep=self._sleep)
            car._last = self._last
            route = car.route(waypoints)
            self._last = car._last
            return route

    def route(self, waypoints: Sequence[LatLon]) -> RoadRoute:
        wait = MIN_INTERVAL_S - (time.monotonic() - self._last)
        if wait > 0:
            self._sleep(wait)
        body = {
            "coordinates": [[lon, lat] for lat, lon in waypoints],
            "radiuses": [SNAP_RADIUS_M] * len(waypoints),
            "instructions": False,
        }
        headers = {"Authorization": self._key, "Content-Type": "application/json"}
        url = ORS_URL.format(profile=self.profile)
        for attempt in range(self._retries + 1):
            try:
                resp = self._http.post(url, json=body, headers=headers)
            except httpx.HTTPError as exc:
                raise RoutingUnavailable(f"Netzfehler: {exc}") from exc
            finally:
                self._last = time.monotonic()
            if resp.status_code == 429 and attempt < self._retries:
                self._sleep(10 * 2**attempt)
                continue
            if resp.status_code == 404 and any(code in resp.text for code in ('"code":2009', '"code":2010')):
                raise RouteNotFound(f"keine Route: {resp.text[:160]}")
            if resp.status_code != 200:
                raise RoutingUnavailable(_reason(resp))
            try:
                route = parse_ors_geojson(resp.json(), waypoints)
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise RoutingUnavailable("ORS liefert eine unerwartete Antwort") from exc
            route.profile = self.profile
            return route
        raise RoutingUnavailable("ORS: Ratenlimit")


def _reason(resp: httpx.Response) -> str:
    """Fehlertext in einem Satz: bekannte Statuscodes erklärt, sonst die Meldung des Dienstes ohne HTML."""
    known = {
        401: "ORS_API_KEY fehlt oder ist ungültig",
        403: "ORS_API_KEY ist gesperrt oder ohne Berechtigung für diesen Dienst",
        410: "die Adresse des Dienstes ist abgeschaltet (ORS_URL in tk/routing.py prüfen)",
        429: "Ratenlimit erreicht, später erneut versuchen",
    }
    text = known.get(resp.status_code, "")
    if not text and "json" in resp.headers.get("content-type", ""):
        text = resp.text[:200]
    return f"ORS antwortet {resp.status_code}" + (f": {text}" if text else "")


class RouteCache:
    """Routen als JSON-Datei (``data/routes/routes.json``), lesbar ohne Netz.

    Eine beschädigte Datei hält die App nicht auf: Sie wird zur Seite gelegt (``.defekt``) und der Cache
    startet leer. Einzelne unlesbare Einträge werden übersprungen.
    """

    def __init__(self, path: Path = CACHE_FILE) -> None:
        self.path = path
        self._routes: dict[str, RoadRoute] = {}
        self._lock = threading.Lock()
        if path.exists():
            self._load()

    def _load(self) -> None:
        try:
            entries = json.loads(self.path.read_text(encoding="utf-8"))["routes"].items()
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            log.warning("Routen-Cache nicht lesbar, wird neu aufgebaut: %s", self.path)
            try:
                self.path.replace(self.path.with_name(self.path.name + ".defekt"))
            except OSError:
                log.warning("Beschädigter Routen-Cache konnte nicht verschoben werden")
            return
        for key, value in entries:
            try:
                self._routes[key] = RoadRoute(**value)
            except TypeError:
                log.warning("Route im Cache übersprungen, unbekanntes Format: %s", key)

    def __len__(self) -> int:
        return len(self._routes)

    def get(self, waypoints: Sequence[LatLon], profile: str = PROFILE) -> RoadRoute | None:
        return self._routes.get(route_key(waypoints, profile))

    def put(self, route: RoadRoute, profile: str = PROFILE) -> None:
        """Speichert unter dem angefragten Profil; ``route.profile`` nennt das tatsächlich genutzte."""
        with self._lock:
            self._routes[route_key([(p[0], p[1]) for p in route.waypoints], profile)] = route

    def save(self) -> None:
        with self._lock:
            payload = {"hinweis": ATTRIBUTION, "routes": {k: asdict(v) for k, v in self._routes.items()}}
            write_atomic(self.path, json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def get_or_fetch(
        self, waypoints: Sequence[LatLon], client: ORSClient | None, labels: Sequence[str] = ()
    ) -> RoadRoute | None:
        """Route aus dem Cache; fehlt sie und ist ein Client da, wird sie abgerufen und gespeichert."""
        hit = self.get(waypoints)
        if hit is not None or client is None:
            return hit
        route = client.route_with_fallback(waypoints)
        route.labels = list(labels)
        self.put(route)
        self.save()
        return route


@functools.cache
def shared_cache() -> RouteCache:
    """Gemeinsamer Routen-Cache des Prozesses (``data/routes/routes.json``)."""
    return RouteCache()


@dataclass(slots=True)
class RelationStop:
    """Eine Relation mit Schlüsseln (Input K, Q) und Koordinaten (O, P, U, V)."""

    key: str
    start_key: str
    ziel_key: str
    waypoints: list[LatLon]


def relation_stops(result: Result) -> list[RelationStop]:
    """Alle Relationen der gültigen Sendungen mit Koordinaten, in der Reihenfolge des Auftretens."""
    seen: dict[str, RelationStop] = {}
    for r in result.valid_rows:
        if None in (r.start_lat, r.start_lon, r.ziel_lat, r.ziel_lon) or not r.relation:
            continue
        k = fold(r.relation)
        if k not in seen:
            seen[k] = RelationStop(
                key=r.relation,
                start_key=r.start_key or "",
                ziel_key=r.ziel_key or "",
                waypoints=[(r.start_lat or 0.0, r.start_lon or 0.0), (r.ziel_lat or 0.0, r.ziel_lon or 0.0)],
            )
    return list(seen.values())


def tour_waypoints(result: Result, tour_nr: int) -> tuple[list[LatLon], list[str]]:
    """Wegpunkte einer Tour: Start, dann die Stopps in der Reihenfolge der Excel v13 (Blatt Touren).

    Stopps ohne Koordinaten fehlen; sie lassen sich weder zeichnen noch über die Straße verbinden.
    """
    lines = tour_lines(result, tour_nr)
    if not lines:
        return [], []
    head = result.rows[lines[0].input_pos - 1]
    if head.start_lat is None or head.start_lon is None:
        return [], []
    points, labels = [(head.start_lat, head.start_lon)], [head.start_label or ""]
    for first, *_ in visits(lines):
        if first.ziel_lat is not None and first.ziel_lon is not None:
            points.append((first.ziel_lat, first.ziel_lon))
            labels.append(first.ziel)
    return points, labels


def road_geometry(result: Result, cache: RouteCache) -> dict[str, list[list[float]]]:
    """Straßenverlauf je Relation (Schlüssel in Kleinschreibung) aus dem Cache, nur Darstellung."""
    out = {}
    for stop in relation_stops(result):
        route = cache.get(stop.waypoints)
        if route is not None and len(route.geometry) >= 2:
            out[fold(stop.key)] = route.geometry
    return out


def road_distances(result: Result, cache: RouteCache) -> dict[str, float]:
    """Straßen-km je Relation (Schlüssel in Kleinschreibung) aus dem Cache."""
    out = {}
    for stop in relation_stops(result):
        route = cache.get(stop.waypoints)
        if route is not None:
            out[fold(stop.key)] = route.distance_km
    return out


def with_road_km(model: Model, result: Result, cache: RouteCache) -> tuple[Model, int]:
    """Variante "Straßen-km": Straßenrouten als Einträge der Relationstabelle (PLZ_Orte R:T).

    Die Excel kennt diesen Weg (Input X, Quelle "Relationstabelle"); eingetragene eigene
    Entfernungen der Nutzer haben Vorrang, weil die Suche den ersten Treffer nimmt.
    Rückgabe: neues Modell und Anzahl der ergänzten Relationen.
    """
    keys = list(model.db.rel_keys)
    kms = list(model.db.rel_km)
    added = 0
    for stop in relation_stops(result):
        route = cache.get(stop.waypoints)
        if route is None or not stop.start_key or not stop.ziel_key:
            continue
        keys.append(f"{stop.start_key}|{stop.ziel_key}")
        kms.append(round(route.distance_km, 3))
        added += 1
    db = replace(model.db, rel_keys=keys, rel_km=kms)
    return Model(params=model.params, db=db, capacity=model.capacity), added


def relation_table_csv(result: Result, cache: RouteCache) -> str:
    """Relationstabelle zum Einfügen in PLZ_Orte R:T (Start;Ziel;Straßenentfernung km)."""
    lines = ["Start;Ziel;Straßenentfernung km"]
    for stop in relation_stops(result):
        route = cache.get(stop.waypoints)
        if route is not None:
            lines.append(f"{stop.start_key};{stop.ziel_key};{route.distance_km:.3f}".replace(".", ","))
    return "\r\n".join(lines) + "\r\n"

"""Deutsches Schienennetz einmal aus OpenStreetMap laden und für die Wegsuche verkleinern.

Eine Anfrage an die Overpass-API liefert alle Gleise (``railway=rail``) ohne Rangier-, Anschluss- und
Abstellgleise. Daraus entsteht ``src/tk/assets/rail_network_de.json.gz`` für
``tk.rail_network``. Danach braucht die App
für Bahnstrecken in Deutschland kein Internet mehr. Daten: © OpenStreetMap contributors (ODbL).

Usage: ``uv run python scripts/make_rail_network.py [overpass.json]``
(eine gespeicherte Antwort statt des Abrufs)
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import httpx

from tk.files import write_atomic
from tk.rail_network import ATTRIBUTION, NETWORK_FILE, SCALE, metres
from tk.routing import simplify

OVERPASS = "https://overpass-api.de/api/interpreter"
QUERY = """[out:json][timeout:400][maxsize:1500000000];
area["ISO3166-1"="DE"]["admin_level"="2"]->.a;
way(area.a)["railway"="rail"]["service"!~"^(yard|spur|siding)$"];
out body geom qt;"""
MAX_EDGE_M = 3000
"""Längere Abschnitte bekommen Zwischenknoten, damit jeder Ort nah an einem Knoten liegt."""
TOLERANCE_DEG = 0.0004
HEADING_M = 25.0


def cost_factor(tags: dict[str, str]) -> float:
    """Aufschlag je Gleisart: Hauptstrecken zuerst, Schnellfahrstrecken und Nebenbahnen nur wenn nötig."""
    usage = tags.get("usage", "")
    if usage == "main" or tags.get("service") == "crossover":
        factor = 1.0
    elif usage == "branch":
        factor = 1.4
    elif usage in ("tourism", "military", "industrial", "test"):
        factor = 4.0
    else:
        factor = 2.0
    if tags.get("electrified") in (None, "no"):
        factor *= 1.3
    if tags.get("highspeed") == "yes":
        factor *= 1.5
    return factor


def heading(points: list[tuple[float, float]]) -> int:
    """Richtung vom ersten Punkt in den Abschnitt hinein, gemessen nach etwa 25 m."""
    lat, lon = points[0]
    target = next((p for p in points[1:] if metres(lat, lon, *p) >= HEADING_M), points[-1])
    dx = (target[1] - lon) * math.cos(math.radians(lat))
    return round(math.degrees(math.atan2(dx, target[0] - lat))) % 360


def build(ways: list[dict[str, Any]]) -> dict[str, Any]:
    """Overpass-Wege zu einem Netz aus Knoten und Kanten zusammenfassen."""
    ways = [w for w in ways if w.get("tags", {}).get("gauge", "1435").startswith("1435") and "geometry" in w]
    uses: Counter[int] = Counter()
    for w in ways:
        uses.update(w["nodes"])
        uses.update((w["nodes"][0], w["nodes"][-1]))  # ends of a way are always nodes
    where: dict[int, tuple[float, float]] = {}
    edges: list[tuple[int, int, float, float, list[tuple[float, float]]]] = []
    for w in ways:
        factor, nodes = cost_factor(w["tags"]), w["nodes"]
        coords = [(p["lat"], p["lon"]) for p in w["geometry"]]
        first, length = 0, 0.0
        for i in range(1, len(nodes)):
            length += metres(*coords[i - 1], *coords[i])
            if uses[nodes[i]] > 1 or length >= MAX_EDGE_M:
                where[nodes[first]], where[nodes[i]] = coords[first], coords[i]
                if nodes[first] != nodes[i]:
                    edges.append((nodes[first], nodes[i], length, length * factor, coords[first : i + 1]))
                first, length = i, 0.0
    edges = join(edges)
    keep = largest_part(edges)
    index: dict[int, int] = {}
    flat: list[int] = []
    out = []
    for a, b, length, cost, pts in edges:
        if a not in keep:
            continue
        for n in (a, b):
            if n not in index:
                index[n] = len(index)
                flat += [round(where[n][0] * SCALE), round(where[n][1] * SCALE)]
        inner = simplify([list(p) for p in pts], TOLERANCE_DEG)[1:-1]
        shape = [round(v * SCALE) for p in inner for v in p]
        out.append([index[a], index[b], round(length), round(cost), heading(pts), heading(pts[::-1]), shape])
    return {"nodes": flat, "edges": out}


def join(
    edges: list[tuple[int, int, float, float, list[tuple[float, float]]]],
) -> list[tuple[int, int, float, float, list[tuple[float, float]]]]:
    """Abschnitte an Punkten ohne Weiche verbinden, bis zu :data:`MAX_EDGE_M`."""
    alive = dict(enumerate(edges))
    at: dict[int, set[int]] = {}
    for k, (a, b, *_) in alive.items():
        at.setdefault(a, set()).add(k)
        at.setdefault(b, set()).add(k)
    for node, ids in at.items():
        if len(ids) != 2:
            continue
        i, k = ids
        a1, b1, l1, c1, p1 = alive[i]
        a2, b2, l2, c2, p2 = alive[k]
        if l1 + l2 > MAX_EDGE_M:
            continue
        if b1 != node:
            a1, b1, p1 = b1, a1, p1[::-1]
        if a2 != node:
            a2, b2, p2 = b2, a2, p2[::-1]
        if a1 == b2:
            continue
        alive[i] = (a1, b2, l1 + l2, c1 + c2, p1 + p2[1:])
        del alive[k]
        at[b2].discard(k)
        at[b2].add(i)
        at[node] = set()
    return list(alive.values())


def largest_part(edges: list[tuple[int, int, float, float, list[tuple[float, float]]]]) -> set[int]:
    """Knoten des größten zusammenhängenden Netzes."""
    near: dict[int, list[int]] = {}
    for a, b, *_ in edges:
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    seen: set[int] = set()
    best: set[int] = set()
    for n in near:
        if n in seen:
            continue
        part, stack = {n}, [n]
        while stack:
            for m in near[stack.pop()]:
                if m not in part:
                    part.add(m)
                    stack.append(m)
        seen |= part
        if len(part) > len(best):
            best = part
    return best


def main() -> int:
    if len(sys.argv) > 1:
        raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    else:
        print("Lade das Schienennetz (etwa 160 MB, eine bis zwei Minuten)")
        resp = httpx.post(
            OVERPASS, data={"data": QUERY}, timeout=600, headers={"User-Agent": "rail-network-export/1.0"}
        )
        resp.raise_for_status()
        raw = resp.json()
    if raw.get("remark"):
        print(f"Abbruch: Overpass meldet {raw['remark']}")
        return 2
    net = build(raw["elements"])
    net = {"hinweis": ATTRIBUTION, "stand": raw["osm3s"]["timestamp_osm_base"][:10], **net}
    payload = gzip.compress(json.dumps(net, separators=(",", ":")).encode(), 9, mtime=0)
    write_atomic(NETWORK_FILE, payload)
    print(f"{len(net['nodes']) // 2} Knoten, {len(net['edges'])} Kanten, {len(payload) / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

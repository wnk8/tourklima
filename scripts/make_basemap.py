"""Umrisse der Karte (Land und Grenzen) aus Natural Earth 1:50m, gemeinfrei.

Quelle: ne_50m_admin_0_countries.geojson (naturalearthdata.com, über nvkelso/natural-earth-vector).
Das Ergebnis liegt im Repository, damit die Karte ohne Netz Land und Grenzen zeigt. Aufruf:
``uv run python scripts/make_basemap.py PFAD/ne_50m_admin_0_countries.geojson``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from tk.routing import simplify

TARGET = Path(__file__).resolve().parents[1] / "src" / "tk" / "assets" / "geo" / "europe.json"
WEST, SOUTH, EAST, NORTH = -12.0, 41.0, 30.0, 61.0
TOLERANCE_DEG = 0.012


def main(source: Path) -> None:
    data = json.loads(source.read_text(encoding="utf-8"))
    features = []
    for feature in data["features"]:
        geometry = feature["geometry"]
        polygons = (
            geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        )
        kept = []
        for polygon in polygons:
            xs, ys = [p[0] for p in polygon[0]], [p[1] for p in polygon[0]]
            if max(xs) < WEST or min(xs) > EAST or max(ys) < SOUTH or min(ys) > NORTH:
                continue
            rings = [[[round(x, 3), round(y, 3)] for x, y in thin(ring)] for ring in polygon]
            kept.append([r for r in rings if len(r) >= 4])
        if kept:
            features.append(
                {
                    "type": "Feature",
                    "properties": {"iso": feature["properties"].get("ISO_A2_EH", "")},
                    "geometry": {"type": "MultiPolygon", "coordinates": [k for k in kept if k]},
                }
            )
    TARGET.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"{TARGET.name}: {len(features)} Länder, {TARGET.stat().st_size / 1024:.0f} KB")


def thin(ring: list[list[float]]) -> list[list[float]]:
    """Ring in zwei Hälften vereinfachen: Anfang und Ende sind gleich und ergäben sonst keine Bezugslinie."""
    mid = len(ring) // 2
    return simplify(ring[: mid + 1], TOLERANCE_DEG)[:-1] + simplify(ring[mid:], TOLERANCE_DEG)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

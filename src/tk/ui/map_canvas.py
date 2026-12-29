"""Kartenelement: MapLibre GL JS (lokal mitgeliefert) mit Vektorkacheln von OpenFreeMap.

Python schickt vollständige Szenen (:class:`Scene`), das Element zeichnet sie und meldet Klicks. Eine Karte trägt alle
Ansichten; Umschalten tauscht nur die Szene. Geometrien gehen je Karte einmal über die Leitung (``geometry`` enthält nur,
was der Browser noch nicht hat). Umrisse von Land und Grenzen liegen im Repository: ohne Netz bleibt die Karte lesbar.
"""

from __future__ import annotations

import mimetypes
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from nicegui.element import Element
from nicegui.events import GenericEventArguments

from tk.ui.theme import GEO_URL, MAP_PALETTE

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "maplibre"
GERMANY_BOUNDS = [[5.9, 47.3], [15.0, 55.0]]
"""Startausschnitt: Südwest- und Nordostecke als [Länge, Breite]."""

SOLID, DASHED, DOTTED = 0, 1, 2
"""Linienmuster; das Muster trägt die Aussage zusätzlich zur Farbe."""

# Browsers refuse ES modules with a wrong MIME type, and Windows reads the mapping from the registry.
mimetypes.add_type("text/javascript", ".mjs")


@dataclass(slots=True)
class Line:
    """Eine Linie: Relationsschlüssel, Name, Geometrie-ID und Darstellung."""

    key: str
    title: str
    geometry: str
    color: str
    width: float
    opacity: float = 0.9
    pattern: int = SOLID
    offset: float = 0.0
    order: float = 0.0
    tip: str = ""

    def payload(self) -> dict[str, Any]:
        return {
            "k": self.key, "n": self.title, "g": self.geometry, "c": self.color, "w": round(self.width, 2),
            "o": self.opacity, "d": self.pattern, "f": self.offset, "s": self.order, "t": self.tip,
        }  # fmt: skip


@dataclass(slots=True)
class Point:
    """Ein Ort: Name, Breite, Länge und Darstellung; ``number`` steht im Punkt (Stopp einer Tour)."""

    name: str
    lat: float
    lon: float
    color: str
    radius: float = 4.5
    start: bool = False
    number: str = ""

    def payload(self) -> dict[str, Any]:
        return {
            "name": self.name, "at": [round(self.lon, 5), round(self.lat, 5)], "c": self.color, "r": self.radius,
            "start": self.start, "no": self.number,
        }  # fmt: skip


@dataclass(slots=True)
class Scene:
    """Alles, was eine Karte zeigt. ``geometry``: ID zu ``[[Breite, Länge], ...]``."""

    name: str = ""
    lines: list[Line] = field(default_factory=list)
    points: list[Point] = field(default_factory=list)
    geometry: dict[str, list[list[float]]] = field(default_factory=dict)
    clickable: bool = True

    def bounds(self) -> list[list[float]] | None:
        """Ausschnitt um alle Orte und den Verlauf der Linien als [[West, Süd], [Ost, Nord]]."""
        if not self.points:
            return None
        used = {line.geometry for line in self.lines} & set(self.geometry)
        way = [at for g in used for at in self.geometry[g]]
        lats = [p.lat for p in self.points] + [at[0] for at in way]
        lons = [p.lon for p in self.points] + [at[1] for at in way]
        return [[min(lons), min(lats)], [max(lons), max(lats)]]

    def payload(self, known: set[str]) -> dict[str, Any]:
        """Nachricht an den Browser; Geometrien aus ``known`` hat er schon."""
        used = {line.geometry for line in self.lines} & set(self.geometry)
        return {
            "name": self.name,
            "lines": [line.payload() for line in self.lines],
            "nodes": [p.payload() for p in self.points],
            "geometry": {
                g: [[round(lon, 5), round(lat, 5)] for lat, lon in self.geometry[g]]
                for g in sorted(used - known)
            },
            "bounds": self.bounds(),
            "clickable": self.clickable,
        }


class MapCanvas(Element, component="map_canvas.js"):
    """Eine Karte. ``show`` setzt die Szene; vor dem Laden im Browser wird die letzte Szene nachgereicht."""

    def __init__(
        self,
        label: str,
        on_relation: Callable[[str], Any] | None = None,
        on_unsupported: Callable[[], Any] | None = None,
        on_tiles: Callable[[bool], Any] | None = None,
    ) -> None:
        super().__init__()
        self.add_resource(ASSETS)
        self._props["outline"] = f"{GEO_URL}/europe.json"
        self._props["palette"] = dict(MAP_PALETTE)
        self._props["label"] = label
        self._props["start"] = GERMANY_BOUNDS
        self.scene: Scene | None = None
        self.supported = True
        self._ready = False
        self._known: set[str] = set()
        self._on_unsupported = on_unsupported
        self.on("ready", self._handle_ready)
        self.on("unsupported", self._handle_unsupported)
        if on_tiles is not None:
            self.on("tiles", lambda e: on_tiles(bool(e.args)))
        if on_relation is not None:
            self.on("relation", lambda e: on_relation(str(e.args)))

    def _handle_ready(self, _e: GenericEventArguments) -> None:
        # Also fires after a remount: the browser starts empty, so every geometry goes out again.
        self._ready = True
        self._known.clear()
        if self.scene is not None:
            self._send(self.scene, fit=True)

    def _handle_unsupported(self, _e: GenericEventArguments) -> None:
        self.supported = False
        if self._on_unsupported is not None:
            self._on_unsupported()

    def _send(self, scene: Scene, fit: bool) -> None:
        payload = scene.payload(self._known)
        self._known |= set(payload["geometry"])
        self.run_method("setScene", {**payload, "fit": fit})

    def show(self, scene: Scene, fit: bool = False) -> None:
        """Szene zeigen; ``fit`` passt den Ausschnitt an (sonst bleibt der gewählte Ausschnitt stehen)."""
        self.scene = scene
        if self._ready:
            self._send(scene, fit)

    def refit(self) -> None:
        """Ausschnitt an die freie Kartenfläche anpassen, etwa nach dem Öffnen des Details; ein eigener bleibt stehen."""
        if self._ready:
            self.run_method("refit")

    def link_hover(self, element: Element, key: str) -> None:
        """Element der Liste mit der Linie verbinden: Überfahren oder Fokus hebt sie hervor, ohne Umweg über Python."""
        import json

        on = f"() => getElement({self.id})?.hover({json.dumps(key)})"
        off = f"() => getElement({self.id})?.hover(null)"
        for event, handler in (("mouseenter", on), ("focus", on), ("mouseleave", off), ("blur", off)):
            element.on(event, js_handler=handler)

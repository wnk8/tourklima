"""Zustand der Oberfläche: Basismodell aus der Excel-Mappe und Sitzung je Browser."""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from nicegui import run

from tk.agent.trace import Trace
from tk.models import Assumptions, Result, ScenarioKpis, Shipment
from tk.rail_network import rail_geometry, shared_network
from tk.routing import shared_cache, with_road_km
from tk.scenarios import Model, calculate, load_model, with_changes, workbook_shipments
from tk.workbook import DATA, DEFAULT_WORKBOOK, load_workbook_data

REFERENCE_FILE = DATA / "reference" / "expected.json"
SNAPSHOT_FILE = DATA / "reference" / "snapshot.json"


@dataclass(slots=True)
class BaseData:
    """Unveränderliche Grundlage: Modell mit Parametern aus Assumptions und Beispieldaten."""

    model: Model
    shipments: list[Shipment]
    result: Result
    source: str


_base: dict[Path, BaseData] = {}
_base_lock = threading.Lock()


def base_data(path: Path | None = None) -> BaseData | None:
    """Lädt die Excel-Mappe einmal je Prozess. ``None``, wenn die Mappe fehlt.

    Ein fehlender Fund wird nicht gemerkt: Nach dem Kopieren der Mappe genügt es, die Seite neu zu laden.
    """
    workbook = path or DEFAULT_WORKBOOK
    with _base_lock:
        if workbook not in _base:
            if not workbook.exists():
                return None
            data = load_workbook_data(workbook)
            model = load_model(data)
            shipments = workbook_shipments(data)
            _base[workbook] = BaseData(model, shipments, compute(shipments, model, False), data.source)
        return _base[workbook]


@cache
def reference() -> dict[str, Any] | None:
    if not REFERENCE_FILE.exists():
        return None
    data: dict[str, Any] = json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))
    return data


@cache
def snapshot() -> dict[str, Any] | None:
    if not SNAPSHOT_FILE.exists():
        return None
    data: dict[str, Any] = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    return data


@dataclass
class Session:
    """Zustand eines Browsers; alle Tabs desselben Browsers teilen ihn."""

    base: BaseData
    shipments: list[Shipment]
    changes: dict[str, object] = field(default_factory=dict)
    scenario: str = "M3"
    result: Result | None = None
    road_km: bool = False
    agent_trace: Trace | None = None
    own: tuple[float, float] | None = None
    """Eigener Plan auf dem Dashboard: Bahn ab (km) und Auslastungsgrenze (%); ändert die Regeln des Planers nicht."""
    kept: list[tuple[float, float]] = field(default_factory=list)
    """Gemerkte eigene Pläne."""
    planned: bool = False
    """Der Planer ist durchlaufen; erst dann öffnet die Seite Ergebnis."""
    undo: list[Shipment] | None = None
    """Sendungen vor der letzten Änderung der Liste (ein Schritt zurück)."""
    last_used: float = field(default_factory=time.monotonic)
    _requested: int = 0
    _computed: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    @property
    def model(self) -> Model:
        return with_changes(self.base.model, self.changes) if self.changes else self.base.model

    @property
    def params(self) -> Assumptions:
        return self.model.params

    @property
    def is_sample(self) -> bool:
        """Beispieldaten der Excel-Mappe, unverändert."""
        return self.shipments == self.base.shipments

    def replace_shipments(self, shipments: list[Shipment]) -> None:
        """Neue Liste setzen und die bisherige für "Rückgängig" merken."""
        self.undo = self.shipments
        self.shipments = shipments

    def recalculate(self) -> Result:
        """Rechnet neu; mit ``road_km`` gehen Straßen-km als Relationstabelle ein (Variante)."""
        self.result = compute(list(self.shipments), self.model, self.road_km)
        return self.result

    async def variant(self, changes: dict[str, object]) -> ScenarioKpis | None:
        """Kennzahlen von Bahn und Bündelung mit anderen Regeln; Sitzung und Planer bleiben unverändert."""
        model = with_changes(self.model, changes)
        result = await run.io_bound(figures, list(self.shipments), model, self.road_km)
        return None if result is None else result.kpis["M3"]  # None only while the server shuts down

    async def refresh(self) -> None:
        """Rechnet im Hintergrund neu, Läufe nacheinander.

        Änderungen, die während eines Laufs eintreffen, deckt der nächste Lauf gemeinsam ab. Ein älteres
        Ergebnis kann deshalb nie ein neueres überschreiben.
        """
        self._requested += 1
        ticket = self._requested
        async with self._lock:
            if self._computed >= ticket:
                return
            covers = self._requested
            result = await run.io_bound(compute, list(self.shipments), self.model, self.road_km)
            if result is not None:  # None only while the server shuts down
                self.result, self._computed = result, covers


def figures(shipments: list[Shipment], model: Model, road_km: bool) -> Result:
    """Rechenlauf ohne Verlauf der Bahnlinien (für Vergleiche, die nur Kennzahlen zeigen)."""
    result = calculate(shipments, model)
    if road_km:
        road_model, _ = with_road_km(model, result, shared_cache())
        result = calculate(shipments, road_model)
    return result


def compute(shipments: list[Shipment], model: Model, road_km: bool) -> Result:
    result = figures(shipments, model, road_km)
    rail_geometry(result, shared_network())  # search here, off the event loop; the map reads the stored lines
    return result


MAX_SESSIONS = 100
IDLE_SECONDS = 12 * 3600

SESSIONS: OrderedDict[str, Session] = OrderedDict()
"""Sitzungen je Browser (Cookie-ID), zuletzt benutzte hinten. Nur im Speicher, begrenzt nach Zahl und Leerlauf."""


def session_for(browser_id: str, base: BaseData) -> Session:
    """Sitzung des Browsers; beim ersten Aufruf mit den Beispieldaten der Excel-Mappe."""
    now = time.monotonic()
    session = SESSIONS.get(browser_id)
    if session is None:
        session = SESSIONS[browser_id] = Session(
            base=base, shipments=list(base.shipments), result=base.result
        )
    session.last_used = now
    SESSIONS.move_to_end(browser_id)
    while len(SESSIONS) > MAX_SESSIONS or now - next(iter(SESSIONS.values())).last_used > IDLE_SECONDS:
        SESSIONS.popitem(last=False)
    return session

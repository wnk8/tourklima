"""Verhalten bei Störungen: beschädigte Dateien, schlechte Eingaben, gleichzeitige Rechnungen."""

from __future__ import annotations

import asyncio
import datetime as dt
import io
import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import openpyxl
import pytest

from tests.conftest import needs_excel
from tests.refdata import model_and_result
from tk import inputs
from tk.agent.tools import AgentContext, call_tool
from tk.files import write_atomic
from tk.models import Shipment
from tk.routing import RoadRoute, RouteCache
from tk.ui import state
from tk.ui.results_page import headline
from tk.workbook import load_workbook_data


def test_atomic_write_keeps_old_file_on_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "x.json"
    write_atomic(target, b"alt")

    def refuse(self: Path, _to: Path) -> Path:
        raise PermissionError

    monkeypatch.setattr(Path, "replace", refuse)
    monkeypatch.setattr("tk.files.WAIT_S", 0)
    with pytest.raises(PermissionError):
        write_atomic(target, b"neu")
    assert target.read_bytes() == b"alt"
    assert [p.name for p in tmp_path.iterdir()] == ["x.json"]


@pytest.mark.parametrize("content", ["{halb", "[]", "{}", '{"routes": 3}'])
def test_damaged_route_cache_starts_empty_and_keeps_a_copy(tmp_path: Path, content: str) -> None:
    path = tmp_path / "routes.json"
    path.write_text(content, encoding="utf-8")
    cache = RouteCache(path)
    assert len(cache) == 0
    assert (tmp_path / "routes.json.defekt").read_text(encoding="utf-8") == content


def test_unknown_route_entry_is_skipped(tmp_path: Path) -> None:
    path = tmp_path / "routes.json"
    path.write_text(json.dumps({"routes": {"a": {"fremd": 1}}}), encoding="utf-8")
    assert len(RouteCache(path)) == 0
    assert path.exists()


def test_road_route_survives_reload(tmp_path: Path) -> None:
    path = tmp_path / "routes.json"
    points = [(48.7, 9.1), (50.0, 8.2)]
    line = [[48.7, 9.1], [50.0, 8.2]]
    cache = RouteCache(path)
    cache.put(RoadRoute(waypoints=line, distance_km=213.5, duration_h=2.6, geometry=line))
    cache.save()
    found = RouteCache(path).get(points)
    assert found is not None and found.distance_km == 213.5


@needs_excel
def test_damaged_workbook_cache_is_rebuilt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tk.workbook.CACHE_DIR", tmp_path)
    sheets = load_workbook_data().sheets.keys()
    (cache,) = tmp_path.iterdir()
    cache.write_bytes(b"kein pickle")
    assert load_workbook_data().sheets.keys() == sheets


def test_quoted_line_break_stays_in_one_cell() -> None:
    ships = inputs.parse_text('01.02.2026;"70173\nStuttgart";55116 Mainz;200\n02.02.2026;70173;20095;50\n')
    assert len(ships) == 2
    assert "\n" in str(ships[0].start)


def test_import_limits_and_broken_files(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inputs, "MAX_ROWS", 2)
    with pytest.raises(inputs.ImportProblem, match="Mehr als 2 Zeilen"):
        inputs.parse_text("1;2;3;4\n" * 3)
    with pytest.raises(inputs.ImportProblem, match="keine lesbare Excel-Mappe"):
        inputs.parse_xlsx(b"kein zip")


def test_unusual_cell_types_reach_the_input_check() -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Datum", "Start", "Ziel", "Gewicht kg"])
    ws.append([dt.time(8, 30), "70173", True, 100])
    buf = io.BytesIO()
    wb.save(buf)
    ships = inputs.parse_xlsx(buf.getvalue())
    assert [(s.datum, s.ziel) for s in ships][-1] == ("08:30:00", "WAHR")


@needs_excel
def test_agent_tool_reports_bad_arguments_and_keeps_the_list() -> None:
    model, result = model_and_result()
    ctx = AgentContext(model=model, bestand=[row.shipment for row in result.rows[:3]])
    kept = Shipment(start="70173")
    ctx.arbeitsliste = [kept]
    for args in ({"sendungen": ["x"], "ersetzen": True}, {"sendungen": 5}, {"quatsch": 1}):
        assert "fehler" in call_tool(ctx, "parse_shipments", dict(args))
        assert ctx.arbeitsliste == [kept]


def _session(monkeypatch: pytest.MonkeyPatch, calls: list[int]) -> state.Session:
    model, result = model_and_result()
    base = state.BaseData(model, [], result, "Test")

    def slow(shipments: list[Shipment], _model: Any, _road: bool) -> Any:
        time.sleep(0.05)
        calls.append(len(shipments))
        return len(shipments)

    monkeypatch.setattr(state, "compute", slow)

    async def io_bound(func: Any, *args: Any) -> Any:
        return await asyncio.to_thread(func, *args)

    monkeypatch.setattr(state.run, "io_bound", io_bound)
    return state.Session(base=base, shipments=[], result=result)


@needs_excel
def test_fast_changes_share_runs_and_the_newest_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    session = _session(monkeypatch, calls)

    async def burst() -> None:
        tasks = []
        for n in range(1, 11):
            session.shipments = [Shipment()] * n
            tasks.append(asyncio.create_task(session.refresh()))
            await asyncio.sleep(0.002)
        await asyncio.gather(*tasks)

    asyncio.run(burst())
    assert session.result == 10  # type: ignore[comparison-overlap]
    assert len(calls) < 10


@needs_excel
def test_sessions_are_limited_and_oldest_leaves_first(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(state, "MAX_SESSIONS", 3)
    monkeypatch.setattr(state, "SESSIONS", type(state.SESSIONS)())
    model, result = model_and_result()
    base = state.BaseData(model, [], result, "Test")
    first = state.session_for("a", base)
    for key in "bc":
        state.session_for(key, base)
    assert state.session_for("a", base) is first
    state.session_for("d", base)
    assert list(state.SESSIONS) == ["c", "a", "d"]


@needs_excel
def test_headline_follows_the_sign() -> None:
    _, result = model_and_result()
    big, sub = headline("M3", result)
    assert "50,8" in big and "weniger" in big and sub == "mit Bahn und Bündelung statt Einzelversand"
    worse = result.kpis["M3"].model_copy(update={"delta_co2_fzgkm": 0.12, "delta_kosten": 0.0})
    changed = replace(result, kpis={**result.kpis, "M3": worse})
    big, _ = headline("M3", changed)
    assert "12,0" in big and "mehr" in big

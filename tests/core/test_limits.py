"""Limits stated in docs/Annahmen.md (section 7.1), recomputed, and the wording of the baseline."""

from __future__ import annotations

import re
from collections.abc import Iterator
from functools import cache
from typing import Any

import openpyxl

from tests.conftest import EXCEL, ROOT, needs_excel
from tests.refdata import model_and_result
from tk.routing import RouteCache, tour_waypoints
from tk.ui.info_page import FAQ

ANNAHMEN = ROOT / "docs" / "Annahmen.md"


def limits_section() -> str:
    text = ANNAHMEN.read_text(encoding="utf-8")
    return text.split("### 7.1", 1)[1].split("\n## 8", 1)[0]


def percent(x: float) -> str:
    return f"{x * 100:+.1f} %".replace(".", ",").replace("-", "−")


def number(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


@cache
def original_data() -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    """Shipments (A to L) and actual tours (N to T) of sheet Original_Data."""
    wb = openpyxl.load_workbook(EXCEL, read_only=True, data_only=True)
    rows = list(wb["Original_Data"].iter_rows(min_row=6, values_only=True))
    wb.close()
    return [r[:12] for r in rows if r[0]], [r[13:20] for r in rows if r[13]]


@needs_excel
def test_actual_tours_against_the_plans() -> None:
    model, result = model_and_result()
    p = model.params
    shipments, tours = original_data()
    vehicles = {v.name: v for v in p.vehicles}
    assert (len(shipments), len(tours)) == (2266, 621)

    def lorry(rows: list[tuple[Any, ...]]) -> float:
        return sum(t[4] * p.kg_co2_je_km(vehicles[t[1]]) for t in rows)

    rail = {t[0] for t in tours if t[5] == "Bahn"}
    all_lorry = lorry(tours)
    rail_tkm = sum(s[7] / 1000 * s[6] for s in shipments if s[11] in rail)
    mixed = lorry([t for t in tours if t[0] not in rail]) + rail_tkm * p.bahn_elektrisch_g_tkm / 1000
    text = limits_section()
    assert f"{all_lorry / 1000:.1f} t".replace(".", ",") in text
    assert f"{mixed / 1000:.1f} t".replace(".", ",") in text
    assert number(sum(t[4] for t in tours)) in text
    for name in ("M2", "M3"):
        co2 = result.kpis[name].co2_fzgkm_kg
        assert percent(co2 / all_lorry - 1) in text, name
        assert percent(co2 / mixed - 1) in text, name
    cost = sum(t[4] * vehicles[t[1]].kostensatz_eur_km for t in tours)
    assert percent(result.kpis["M2"].kosten_eur / result.c04 / cost - 1) in text


@needs_excel
def test_rail_with_own_lorry_for_pre_and_onward_carriage() -> None:
    model, result = model_and_result()
    p = model.params
    lorry = next(v for v in p.vehicles if v.name == p.a03_vnl_fahrzeug)
    rows = [r for r in result.rows if r.ok and r.bahn == "Ja"]
    share = sum(float(str(r.shipment.gewicht_kg)) for r in rows) / 1000 * p.a02_vnl_km * lorry.g_tkm / 1000
    own = len(rows) * p.a02_vnl_km * p.kg_co2_je_km(lorry)
    worst = (result.kpis["M3"].co2_fzgkm_kg - share + own) / result.kpis["Ist"].co2_fzgkm_kg - 1
    text = limits_section()
    assert percent(worst) in text
    assert f"{share / 1000:.1f} t".replace(".", ",") in text
    assert f"{own / 1000:.1f} t".replace(".", ",") in text


@needs_excel
def test_long_bundled_tours() -> None:
    bundled = [t for t in model_and_result()[1].tours if t.gebuendelt]
    text = limits_section()
    assert f"{sum(t.lkw_km > 700 for t in bundled)} der {len(bundled)} gebündelten Touren" in text
    assert f"{number(max(t.lkw_km for t in bundled))} km" in text


@needs_excel
def test_road_length_and_driving_time_of_bundled_tours() -> None:
    _, result = model_and_result()
    cache = RouteCache()
    bundled = [t for t in result.tours if t.gebuendelt]
    routes = [r for t in bundled if (r := cache.get(tour_waypoints(result, t.tour_nr)[0])) is not None]
    assert len(routes) == len(bundled), "Straßenrouten fehlen: make routes"
    longer = sum(r.distance_km for r in routes) / sum(t.lkw_km for t in bundled) - 1
    hours = [r.duration_h for r in routes]
    text = limits_section()
    assert f"{longer * 100:.1f} % länger".replace(".", ",") in text
    assert f"{sum(h > 9 for h in hours)} mehr als 9 Stunden" in text
    assert f"{sum(h > 13 for h in hours)} mehr als 13 Stunden" in text
    assert f"höchstens {max(hours):.1f} Stunden".replace(".", ",") in text


def user_texts() -> Iterator[tuple[str, str]]:
    for path in [ROOT / "README.md", ROOT / "docs" / "Demo_Skript.md", *(ROOT / "src" / "tk").rglob("*.py")]:
        yield path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8")


def test_single_shipment_is_never_called_the_current_state() -> None:
    """The baseline is a yardstick. The data set holds 621 tours that were actually driven."""
    pattern = re.compile(r"heutige[rnms]? (Zustand|Stand)|so wie heute|Ist-Zustand", re.IGNORECASE)
    assert not [name for name, text in user_texts() if pattern.search(text)]


def test_faq_explains_the_baseline() -> None:
    answer = next(text for question, text in FAQ if "Einzelversand" in question)
    assert "Rechenmaßstab" in answer and "gefahrenen Touren" in answer

"""Gate G2: generated reference matches Aenderungen_v13.md; single shipments still match the v11 delivery."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.conftest import REFERENCE

GIVEN = REFERENCE / "given" / "referenz_v11_kennzahlen.json"


def test_key_figures_of_v13(expected: dict[str, Any]) -> None:
    k = expected["kennzahlen"]
    assert "_v13_" in expected["quelle_datei"]
    assert k["Ist"]["co2_fzgkm_kg"] == pytest.approx(306924, abs=0.5)
    assert k["M2"]["delta_co2_fzgkm"] == pytest.approx(-0.144, abs=5e-4)
    assert k["M3"]["delta_co2_fzgkm"] == pytest.approx(-0.508, abs=5e-4)
    assert k["M3"]["delta_co2_tkm"] == pytest.approx(-0.446, abs=5e-4)
    assert k["M3"]["delta_kosten"] == pytest.approx(-0.179, abs=5e-4)
    assert k["M3"]["delta_lkw_km"] == pytest.approx(-0.579, abs=5e-4)
    assert k["M3"]["bahn_sendungen"] == 551
    assert k["M3"]["servicegrad"] == pytest.approx(0.7568, abs=5e-5)
    assert expected["touren_gesamt"] == 949
    assert expected["touren_gebuendelt"] == 402
    assert expected["sendungen_in_gebuendelten_touren"] == 1109
    assert expected["abgeleitet"]["C04"] == pytest.approx(0.6465, abs=5e-5)
    assert expected["gesamtstatus"] == "Alle Prüfungen bestanden"


@pytest.mark.skipif(not GIVEN.exists(), reason="mitgelieferte Referenz nur lokal")
def test_single_shipments_unchanged_since_v11(expected: dict[str, Any]) -> None:
    """v13 changes the tour logic only: the single-shipment baseline must equal the v11 delivery."""
    given = json.loads(GIVEN.read_text(encoding="utf-8"))["kennzahlen"]["Ist"]
    for key, want in given.items():
        got = expected["kennzahlen"]["Ist"][key]
        if want is None:
            assert got in (None, "")
        else:
            assert got == pytest.approx(want, rel=1e-9, abs=1e-12), key

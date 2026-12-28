"""Table "Ladung je Stopp" on the results page: one row for the start and one per stop."""

from __future__ import annotations

import re

from tests.conftest import needs_excel
from tests.core.test_tour_legs import base_model, ship
from tk.scenarios import calculate
from tk.stops import StopLoad, tour_stops
from tk.ui.stop_table import stop_table_html


def cells(markup: str) -> list[list[str]]:
    rows = re.findall(r"<tr>(.*?)</tr>", markup.replace("\u202f", " "), re.S)
    parts = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S) for row in rows]
    return [[" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in row] for row in parts]


@needs_excel
def test_rows_show_unloading_and_rest() -> None:
    model = base_model()
    result = calculate([ship("50667 Köln", 100), ship("55116 Mainz", 300.5)], model)
    head, start, mainz, koeln = cells(
        stop_table_html("70173 Stuttgart", tour_stops(result, 1, model.params))
    )
    assert head == ["Stopp", "km", "Lädt ab, kg", "Rest an Bord, kg"]
    assert start[0] == "Start Stuttgart" and "400,5" in start[3] and "2 Pal." in start[3]
    assert mainz[0] == "1 Mainz" and "300,5" in mainz[2] and "100,0" in mainz[3] and "1 Pal." in mainz[3]
    assert koeln[0] == "2 Köln" and "0,0" in koeln[3] and "0 Pal." in koeln[3]
    assert start[3].endswith("% voll") and koeln[3].endswith("0 % voll")


def test_names_are_escaped_and_half_pallets_stay_visible() -> None:
    stop = StopLoad(1, "<b>X", None, None, ("1",), 5.0, 10.0, 0.5, 10.0, 0.5, 0.0, 0.0, 0.1, 0.0)
    markup = stop_table_html("<i>Y", (stop,))
    assert "<b>X" not in markup and "<i>Y" not in markup
    assert "0,5 Pal." in re.sub("\u202f", " ", markup)


def test_no_stops_no_table() -> None:
    assert stop_table_html("Stuttgart", ()) == ""

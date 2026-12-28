"""Anteile im Parameterpanel als Prozent: Hin- und Rückweg ohne Gleitkommareste."""

from __future__ import annotations

import datetime as dt

from hypothesis import given
from hypothesis import strategies as st

from tk.ui.format import display_unit, from_display, to_display


def test_known_values() -> None:
    assert to_display(0.1, "Anteil") == 10
    assert to_display(0.2, "Anteil") == 20
    assert from_display(10, "Anteil") == 0.1
    assert display_unit("Anteil") == "%"
    assert to_display(500.0, "km") == 500.0
    assert display_unit("km") == "km"


@given(st.integers(min_value=0, max_value=10_000))
def test_round_trip_exact(n: int) -> None:
    value = n / 10_000
    assert from_display(to_display(value, "Anteil"), "Anteil") == value


def test_period_names_months_and_year() -> None:
    from tk.excelfn import date_to_serial
    from tk.ui.app import period

    jan, feb, next_year = (date_to_serial(dt.date(*d)) for d in ((2025, 1, 7), (2025, 2, 1), (2026, 3, 1)))
    assert period([]) == ("offen", "")
    assert period([jan]) == ("Jan", "2025")
    assert period([feb, jan]) == ("Jan bis Feb", "2025")
    assert period([jan, next_year]) == ("01.25 bis 03.26", "")

"""Zustände des Begleitwegs im Planer (ohne Oberfläche)."""

from __future__ import annotations

from tk.ui.journey import ACTIVE, DONE, LOCKED, reached, stage_states


def test_without_valid_shipments_only_first_step_is_open() -> None:
    states = stage_states(0, {1, 2, 3})
    assert states == {1: ACTIVE, 2: LOCKED, 3: LOCKED, 4: LOCKED}
    assert reached(states) == 1


def test_with_shipments_first_open_step_is_active() -> None:
    assert stage_states(5, set()) == {1: ACTIVE, 2: LOCKED, 3: LOCKED, 4: LOCKED}
    assert stage_states(5, {1}) == {1: DONE, 2: ACTIVE, 3: LOCKED, 4: LOCKED}
    states = stage_states(5, {1, 2, 3})
    assert states == {1: DONE, 2: DONE, 3: DONE, 4: ACTIVE}
    assert reached(states) == 4


def test_gap_in_done_steps_stops_at_first_open_step() -> None:
    assert stage_states(5, {1, 3}) == {1: DONE, 2: ACTIVE, 3: LOCKED, 4: LOCKED}


def test_losing_all_shipments_locks_everything_after_step_one() -> None:
    done = {1, 2, 3}
    assert stage_states(5, done)[4] == ACTIVE
    assert stage_states(0, done) == {1: ACTIVE, 2: LOCKED, 3: LOCKED, 4: LOCKED}

"""Export-Schaltflächen (CSV, XLSX im Input-Schema)."""

from __future__ import annotations

from typing import Protocol

from nicegui import ui

from tk.export import to_csv, to_xlsx_bytes
from tk.ui.state import Session


class HasSession(Protocol):
    s: Session


def build_export(page: HasSession, box: ui.row) -> None:
    with box:
        ui.button(
            "Als CSV exportieren",
            on_click=lambda: ui.download.content(
                to_csv(page.s.shipments).encode("utf-8-sig"), "sendungen_input.csv"
            ),
        ).props("flat no-caps color=primary")
        ui.button(
            "Als Excel exportieren",
            on_click=lambda: ui.download.content(to_xlsx_bytes(page.s.shipments), "sendungen_input.xlsx"),
        ).props("flat no-caps color=primary")

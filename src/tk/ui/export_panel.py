"""Export der Sendungen (CSV, XLSX im Input-Schema)."""

from __future__ import annotations

from typing import Protocol

from nicegui import run, ui

from tk.export import to_csv, to_xlsx_bytes
from tk.ui.state import Session


class HasSession(Protocol):
    s: Session


def export_menu(page: HasSession) -> None:
    """Eine Schaltfläche mit beiden Formaten; die Datei entsteht erst auf Klick, im Hintergrund."""

    async def excel() -> None:
        data = await run.io_bound(to_xlsx_bytes, list(page.s.shipments))
        if data is not None:  # None only while the server shuts down
            ui.download.content(data, "sendungen_input.xlsx")

    async def csv() -> None:
        text = await run.io_bound(to_csv, list(page.s.shipments))
        if text is not None:
            ui.download.content(text.encode("utf-8-sig"), "sendungen_input.csv")

    with (
        ui.button("Sendungen exportieren").props('outline no-caps color=dark aria-haspopup="menu"'),
        ui.menu().props('anchor="bottom right" self="top right"'),
    ):
        ui.menu_item("Excel (Schema Input)", on_click=excel)
        ui.menu_item("CSV mit Semikolon", on_click=csv)

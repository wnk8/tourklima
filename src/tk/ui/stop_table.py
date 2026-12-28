"""Tabelle je Tour: was der Lkw an jedem Stopp ablädt und was an Bord bleibt (Werte aus ``tk.stops``)."""

from __future__ import annotations

import html
from collections.abc import Sequence

from tk.stops import StopLoad
from tk.ui import format as fmt
from tk.ui.map_view import short_name


def _load(kg: float, pallets: float, used: float | None = None) -> str:
    text = fmt.with_unit(pallets, "Pal.", 0 if float(pallets).is_integer() else 1)
    if used is not None:
        text += f", {fmt.percent(used, 0, False)} voll"
    return f"{fmt.number(kg, 1)}<small>{text}</small>"


def _row(head: str, km: str, unload: str, rest: str) -> str:
    cells = "".join(f"<td>{c}</td>" for c in (km, unload, rest))
    return f'<tr><th scope="row"><div>{head}</div></th>{cells}</tr>'


def stop_table_html(start: str, stops: Sequence[StopLoad]) -> str:
    """Startzeile mit der ganzen Ladung, dann ein Stopp je Zeile; die Nummern stehen auch auf der Karte."""
    if not stops:
        return ""
    first = stops[0]
    loaded = _load(first.arrival_kg, first.arrival_pallets, first.utilization_before)
    rows = [_row(f"Start {html.escape(short_name(start))}", "", "", loaded)]
    for s in stops:
        rows.append(
            _row(
                f"<span>{s.seq}</span> <b>{html.escape(short_name(s.place) or 'ohne Ziel')}</b>",
                fmt.number(s.leg_km, 1),
                _load(s.unload_kg, s.unload_pallets),
                _load(s.remaining_kg, s.remaining_pallets, s.utilization_after),
            )
        )
    head = "".join(f'<th scope="col">{c}</th>' for c in ("Stopp", "km", "Lädt ab, kg", "Rest an Bord, kg"))
    return (
        '<table class="tk-stops" aria-label="Ladung je Stopp">'
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )

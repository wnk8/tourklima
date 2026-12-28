"""Import von Sendungen im Schema Input!A:H (Einfügen aus Excel, CSV, XLSX).

Zahlen in Textform (``266,4`` oder ``266.4``) werden wie beim Einfügen in Excel zu Zahlen.
Alles andere bleibt Text und wird von der Eingabeprüfung (Spalte I) bewertet. Eine
Kopfzeile wird erkannt, wenn die erste Zelle kein Datum ist und "Datum" enthält.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import zipfile
from pathlib import Path

import openpyxl

from tk.excelfn import Cell
from tk.models import INPUT_FIELDS, Shipment

_GERMAN_NUMBER = re.compile(r"^[+-]?\d{1,3}(\.\d{3})+(,\d+)?$|^[+-]?\d+,\d+$")
_PLAIN_NUMBER = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
MAX_ROWS = 50_000
"""Obergrenze je Import; darüber rechnet die Oberfläche nicht mehr flüssig."""
MAX_BYTES = 20 * 1024 * 1024


class ImportProblem(ValueError):
    """Datei oder Text lässt sich nicht übernehmen; der Text ist für die Oberfläche geschrieben."""


NUMERIC_COLUMNS = {3, 5, 6, 7}  # D Gewicht, F Entfernung, G Paletten, H Fracht


def convert_cell(text: str, column: int) -> Cell:
    """Textzelle in den Wert, den Excel beim Einfügen erzeugt (nur Zahlenspalten D, F, G, H)."""
    value = text.strip()
    if value == "":
        return None
    if column in NUMERIC_COLUMNS:
        if _GERMAN_NUMBER.match(value):
            return float(value.replace(".", "").replace(",", "."))
        if _PLAIN_NUMBER.match(value):
            return float(value)
    return value


def _is_header(cells: list[str]) -> bool:
    return bool(cells) and "datum" in cells[0].strip().lower()


def rows_to_shipments(rows: list[list[str]]) -> list[Shipment]:
    if rows and _is_header(rows[0]):
        rows = rows[1:]
    out = []
    for cells in rows:
        padded = (list(cells) + [""] * len(INPUT_FIELDS))[: len(INPUT_FIELDS)]
        values = [convert_cell(c, i) for i, c in enumerate(padded)]
        ship = Shipment(**dict(zip(INPUT_FIELDS, values, strict=True)))
        if not ship.is_empty():
            out.append(ship)
    return out


def parse_text(text: str) -> list[Shipment]:
    """Eingefügter Text: Tabulator (aus Excel), Semikolon oder Komma als Trenner."""
    sample = next((line for line in text.splitlines() if line.strip()), "")
    if not sample:
        return []
    delimiter = "\t" if "\t" in sample else ";" if ";" in sample else ","
    # The csv reader splits lines itself: a quoted cell may contain a line break.
    try:
        rows = [
            r
            for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
            if any(c.strip() for c in r)
        ]
    except csv.Error as exc:
        raise ImportProblem(
            "Die Zeilen lassen sich nicht trennen. Ist ein Anführungszeichen nicht geschlossen?"
        ) from exc
    _check_rows(len(rows))
    return rows_to_shipments(rows)


def _check_rows(n: int) -> None:
    if n > MAX_ROWS:
        limit = f"{MAX_ROWS:,}".replace(",", ".")
        raise ImportProblem(f"Mehr als {limit} Zeilen. Bitte in mehrere Dateien aufteilen.")


def parse_csv_bytes(data: bytes) -> list[Shipment]:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return parse_text(data.decode(encoding))
        except UnicodeDecodeError:
            continue
    raise ImportProblem("Die Datei ist weder als UTF-8 noch als Windows-1252 lesbar.")


def _cell(value: object) -> Cell:
    """Zellwert übernehmen; Typen, die das Schema nicht kennt (Uhrzeit, Dauer, Wahrheitswert), als Text.

    So bewertet die Eingabeprüfung die Zeile, statt dass eine Zelle den ganzen Import abbricht.
    """
    if isinstance(value, bool):
        return "WAHR" if value else "FALSCH"
    if value is None or isinstance(value, int | float | str | dt.date):
        return value
    return str(value)


def parse_xlsx(path_or_bytes: Path | bytes) -> list[Shipment]:
    """XLSX im Input-Schema: Modellmappe (Input ab Zeile 14) oder erstes Blatt ab Zeile 1 mit Kopf."""
    source = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    try:
        wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
        raise ImportProblem(
            "Die Datei ist keine lesbare Excel-Mappe (XLSX), oder sie ist mit Kennwort geschützt."
        ) from exc
    try:
        if "Input" in wb.sheetnames and "Assumptions" in wb.sheetnames:
            ws, first = wb["Input"], 14
        else:
            ws, first = wb.worksheets[0], 1
        out = []
        for i, values in enumerate(ws.iter_rows(min_row=first, max_col=8, values_only=True)):
            cells = list(values) + [None] * (8 - len(values))
            if i == 0 and first == 1 and isinstance(cells[0], str) and "datum" in cells[0].lower():
                continue
            ship = Shipment(**dict(zip(INPUT_FIELDS, [_cell(c) for c in cells], strict=True)))
            out.append(ship)
            _check_rows(len(out))
        while out and out[-1].is_empty():
            out.pop()
        return out
    finally:
        wb.close()

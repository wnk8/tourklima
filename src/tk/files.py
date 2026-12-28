"""Dateien sicher schreiben: erst vollständig in eine Nachbardatei, dann umbenennen.

Ein Abbruch mitten im Schreiben hinterlässt so nie eine halbe Datei. Auf Windows kann ein anderer Prozess
(Virenscanner, Synchronisierung) die Zieldatei kurz sperren; das Umbenennen wird deshalb wiederholt.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

ATTEMPTS = 5
WAIT_S = 0.05


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}-", suffix=".tmp", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        for attempt in range(1, ATTEMPTS + 1):
            try:
                temp.replace(path)
                return
            except PermissionError:
                if attempt == ATTEMPTS:
                    raise
                time.sleep(WAIT_S * attempt)
    finally:
        temp.unlink(missing_ok=True)

"""Marke: Zeichen und Wortmarke "tourklima".

Das Zeichen zeigt zwei Sendungen, die zu einer Tour zusammenlaufen (Bündelung). Es steht in der Schriftfarbe
(``currentColor``), damit es auf Papier und auf Foto gleich funktioniert; die Wortmarke ist Jost 500 in
Kleinbuchstaben.
"""

from __future__ import annotations

from pathlib import Path

BRAND = "tourklima"
"""Markenname in Texten und in der Wortmarke."""

MARK_PATHS = '<path d="M4 9c8 0 9 7 15 7"/><path d="M4 23c8 0 9-7 15-7"/><path d="M19 16h9"/>'
"""Zwei Linien laufen in eine (32 px Raster)."""

FAVICON = Path(__file__).resolve().parents[1] / "assets" / "favicon.svg"


def logo_mark(size: int = 28) -> str:
    return (
        f'<svg class="tk-mark" width="{size}" height="{size}" viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{MARK_PATHS}</svg>'
    )


def logo(size: int = 28) -> str:
    """Zeichen und Wortmarke als eine Zeile."""
    return f'<span class="tk-logo">{logo_mark(size)}<span class="tk-logo-word">{BRAND}</span></span>'

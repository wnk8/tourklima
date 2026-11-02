"""Icons: one line family (Lucide, ISC licence, see THIRD_PARTY.md), 1.75 px stroke, ``currentColor``.

Only where an icon helps an action (check, arrows, chevron). ``icon`` returns inline SVG for markup;
``mask_css`` exposes the same shapes as CSS masks for pseudo-elements (button arrows).
"""

from __future__ import annotations

from urllib.parse import quote

PATHS: dict[str, str] = {
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-left": '<path d="m15 18-6-6 6-6"/>',
    "chevron-right": '<path d="m9 18 6-6-6-6"/>',
}
"""Lucide 0.4xx outlines on a 24 px grid."""

SIZES = {"sm": 16, "md": 20, "lg": 24}


def icon(name: str, size: str = "md", label: str | None = None) -> str:
    """Inline SVG; decorative (aria-hidden) unless a label is given."""
    px = SIZES[size]
    a11y = f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'
    return (
        f'<svg class="tk-icon" width="{px}" height="{px}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" {a11y}>{PATHS[name]}</svg>'
    )


def mask_css() -> str:
    """CSS custom properties ``--icon-<name>`` as SVG data URIs for ``mask``."""
    lines = []
    for name, paths in PATHS.items():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" '
            f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{paths}</svg>'
        )
        lines.append(f'  --icon-{name}: url("data:image/svg+xml,{quote(svg)}");')
    return (
        ":root {\n"
        + "\n".join(lines)
        + "\n}\n.tk-icon { display: inline-block; flex: none; vertical-align: -0.2em; }"
    )

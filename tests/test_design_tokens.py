"""Design-System aus docs/design-system: Paket vorhanden, Tokens aufgelöst, keine Farbwerte im UI-Code."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tk.ui import theme

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "src" / "tk" / "ui"
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def test_open_design_package_present() -> None:
    manifest = json.loads((theme.DESIGN_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schemaVersion"] == "od-design-system-project/v1"
    assert manifest["id"] == "warm-editorial"
    for name in ("DESIGN.md", "tokens.css", "tk-overrides.css", "PROVENANCE.md", "LICENSE-open-design.txt"):
        assert (theme.DESIGN_DIR / name).is_file(), name


def test_typeui_skills_present() -> None:
    skills = ROOT / ".claude" / "skills"
    assert (skills / "typeui-fundamentals" / "SKILL.md").is_file()
    assert (skills / "typeui-fundamentals" / "LICENSE.md").is_file()
    assert (skills / "design-system-tourklima" / "SKILL.md").is_file()


def test_package_values_win_where_not_overridden() -> None:
    tokens = theme.design_tokens()
    assert theme.TOKENS["bg"] == tokens["bg"].upper()
    assert theme.TOKENS["text"] == "#FFFFFF"  # white on near-black (deviation 7)
    assert theme.TOKENS["brand"] == "#F7941D"  # tangerine, fill of the one primary action (deviation 7)
    assert theme.TOKENS["accent"] != theme.TOKENS["brand"]  # tangerine is a fill, never an accent text


def test_every_override_reference_resolves() -> None:
    overrides = theme._declarations(theme.OVERRIDES)
    package = theme._declarations(theme.PACKAGE_TOKENS)
    for name, value in overrides.items():
        ref = theme._VAR.match(value)
        assert ref is None or ref.group(1) in package, name


def test_font_sizes_come_from_the_type_scale() -> None:
    """Kleine Schrift nur über Tokens: feste Größen unter 15 px wären am Beamer nicht lesbar."""
    small = re.compile(r"font(?:-size)?:[^;]*?\b(?:[0-9]|1[0-4])(?:\.\d+)?px")
    offenders = [
        f"{path.name}:{n}"
        for path in sorted(UI.glob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if small.search(re.sub(r"clamp\([^)]*\)", "", line))
    ]
    assert offenders == []


def test_no_hex_colours_in_ui_code() -> None:
    """Farben kommen nur über die Tokens; im UI-Code steht kein Hex-Wert."""
    offenders = [
        f"{path.name}:{n}"
        for path in sorted(UI.glob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if HEX.search(line)
    ]
    assert offenders == []

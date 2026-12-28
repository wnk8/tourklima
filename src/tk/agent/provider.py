"""Schnittstelle LLMProvider mit aufgezeichnetem Anbieter.

Der Anbieter liefert nur Text oder Werkzeugaufrufe. Er rechnet nie; alle Zahlen stammen
aus den Werkzeugen (``tk.agent.tools``). Ein Anbieter mit Netzzugriff ist seit dem 22.12.2026
entfernt, und die Oberfläche bindet den Assistenten nicht ein.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(slots=True)
class ToolCall:
    name: str
    args: dict[str, Any]


@dataclass(slots=True)
class Message:
    """Nachricht im Verlauf: Nutzer, Modell (Text oder Werkzeugaufrufe) oder Werkzeugergebnis."""

    role: Literal["user", "model", "tool"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_name: str = ""
    tool_result: dict[str, Any] = field(default_factory=dict)
    raw: Any = None
    """Originalinhalt des Anbieters, unverändert zurückzusenden."""


@dataclass(slots=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(slots=True)
class Reply:
    text: str
    tool_calls: list[ToolCall]
    raw: Any = None


class RateLimitError(RuntimeError):
    """Ratenlimit (HTTP 429) oder vorübergehende Überlastung des Modells (HTTP 503)."""


class ProviderUnavailable(RuntimeError):
    """Kein Schlüssel, kein Netz oder Anbieterfehler."""


class LLMProvider(Protocol):
    name: str

    def generate(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> Reply: ...


class ScriptedProvider:
    """Ersatzanbieter für Tests und Demo: spielt vorbereitete Antworten der Reihe nach ab.

    Ein Schritt ist eine Liste von Werkzeugaufrufen oder ein Text. Ein Text darf den
    Platzhalter ``{tool:NAME:PFAD}`` enthalten, der aus dem letzten Ergebnis des Werkzeugs
    NAME gefüllt wird (Pfad mit Punkten, z. B. ``kennzahlen.M3.co2_fzgkm_kg``).
    """

    name = "aufgezeichnet"

    def __init__(self, steps: list[list[ToolCall] | str]) -> None:
        self.steps = list(steps)
        self.calls = 0

    def generate(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> Reply:
        if self.calls >= len(self.steps):
            return Reply(text="", tool_calls=[])
        step = self.steps[self.calls]
        self.calls += 1
        if isinstance(step, str):
            return Reply(text=_fill(step, messages), tool_calls=[])
        return Reply(text="", tool_calls=step)


def _fill(template: str, messages: list[Message]) -> str:
    import re

    from tk import numfmt as fmt

    def lookup(match: re.Match[str]) -> str:
        name, path, spec = match.group(1), match.group(2), match.group(3)
        for m in reversed(messages):
            if m.role == "tool" and m.tool_name == name:
                value: Any = m.tool_result
                try:
                    for key in path.split("."):
                        value = value[int(key)] if isinstance(value, list) else value[key]
                except (KeyError, IndexError, TypeError, ValueError):
                    return "nicht berechenbar"
                if isinstance(value, int | float) and not isinstance(value, bool) and spec:
                    return fmt.percent(value, 1, False) if spec == "%" else fmt.number(value, int(spec))
                return str(value)
        return "nicht berechenbar"

    return re.sub(r"\{tool:([a-z_]+):([^}:]+)(?::([0-9%]))?\}", lookup, template)

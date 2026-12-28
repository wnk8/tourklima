"""Freitext-Eingabe über den Agenten und Agent-Spur (seit dem 22.12.2026 nicht eingebunden)."""

from __future__ import annotations

import html
import json
import logging
from typing import TYPE_CHECKING, Any

from nicegui import run, ui

from tk.agent.demo import CASES, demo_provider
from tk.agent.orchestrator import AgentAnswer, Orchestrator
from tk.agent.provider import ProviderUnavailable, RateLimitError
from tk.agent.tools import AgentContext
from tk.agent.trace import Trace
from tk.ui import components

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from tk.ui.app import Page
    from tk.ui.state import Session


def build_agent_input(page: Page, box: ui.column) -> None:
    if page.s.agent_trace is None:
        page.s.agent_trace = Trace()
    page.agent_ctx = AgentContext(model=page.s.model)  # type: ignore[attr-defined]
    with box:
        ui.label("Modus: Demo-Modus (aufgezeichnet)").classes("tk-label")
        text = (
            ui.textarea(placeholder="z. B. 800 kg von Mannheim nach Hamburg am 12.11.2026")
            .props('outlined rows=3 aria-label="Anfrage"')
            .classes("w-full")
        )
        with ui.row().classes("gap-1 flex-wrap"):
            for case in CASES.values():
                ui.button(
                    str(case["titel"]), on_click=lambda c=case: text.set_value(str(c["anfrage"]))
                ).props("flat dense no-caps color=dark")
        send_btn = ui.button("Senden").props("outline no-caps color=dark").classes("self-start")
        answer_box = ui.column().classes("w-full gap-2")

        def failed(cause: str) -> None:
            answer_box.clear()
            with answer_box:
                components.error_state(cause, "Später erneut senden oder die Sendung einzeln eingeben.")

        async def send() -> None:
            request = (text.value or "").strip()
            if not request:
                return
            send_btn.disable()
            ctx = AgentContext(model=page.s.model, bestand=list(page.s.shipments))
            orch = Orchestrator(demo_provider(request), ctx)
            answer_box.clear()
            with answer_box:
                components.loading_state("Der Assistent arbeitet")
            try:
                result = await run.io_bound(orch.run, request)
            except (ProviderUnavailable, RateLimitError) as exc:
                log.warning("Assistent nicht erreichbar: %s", exc)
                failed("Der Assistent ist gerade nicht erreichbar.")
                return
            except Exception:
                log.exception("Assistent abgebrochen")
                failed("Der Assistent hat die Anfrage abgebrochen.")
                return
            finally:
                send_btn.enable()
            if result is None:
                return
            answer: AgentAnswer = result
            page.s.agent_trace = answer.trace
            page.agent_ctx = ctx  # type: ignore[attr-defined]
            answer_box.clear()
            with answer_box:
                if answer.accepted:
                    # Model text as Markdown; HTML in the model output is escaped first.
                    ui.markdown(html.escape(answer.text, quote=False)).classes("tk-card w-full")
                else:
                    components.error_state(
                        answer.text, "Assistent-Protokoll prüfen; Zahlen stehen in den Werkzeugausgaben."
                    )
                if ctx.arbeitsliste:
                    n = len(ctx.arbeitsliste)

                    async def adopt() -> None:
                        adopt_btn.disable()  # a second click must not add the same shipments again
                        await page.set_shipments(list(ctx.arbeitsliste), replace=False, origin="Assistent")

                    adopt_btn = ui.button(
                        f"{n} Sendung{'' if n == 1 else 'en'} übernehmen", on_click=adopt
                    ).props("outline no-caps color=dark")
                ui.link("Assistent-Protokoll ansehen", "/info?tab=agent").classes("tk-link")

        send_btn.on_click(send)


def _short(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str, indent=1)
    return text if len(text) < 4000 else text[:4000] + "\n(gekürzt)"


def render_trace(session: Session, box: ui.column) -> None:
    box.clear()
    trace = session.agent_trace
    with box:
        if trace is None or not trace.entries:
            components.empty_state(
                "Noch keine Anfrage an den Assistenten. Planer, Schritt Sendungen, In Worten."
            )
            return
        ui.label("Chronologische Werkzeugaufrufe mit Ein- und Ausgabe.").classes("tk-label")
        for e in trace.entries:
            title = f"{e.zeit}  {e.art}: {e.name}" + (f" ({e.dauer_ms:.0f} ms)" if e.dauer_ms else "")
            with ui.expansion(title).props("dense").classes("w-full"):
                if e.eingabe not in ("", None, {}):
                    ui.label("Eingabe").classes("tk-label")
                    ui.code(_short(e.eingabe), language="json").classes("w-full")
                if e.ausgabe not in ("", None, {}):
                    ui.label("Ausgabe").classes("tk-label")
                    ui.code(_short(e.ausgabe), language="json").classes("w-full")

# ruff: noqa: E501
"""Export a static demo of the app for GitHub Pages.

GitHub Pages serves files only, no Python. This script opens the running app in a browser, records what the server
sends for each page (first HTML, then the socket messages) and writes pages that replay the recording without a server.
Charts, map and the start page stay interactive; plans, topics and looks are separate files linked with each other.
Planner, own plans, exports and the areas below the overview need Python and are left out. Shipment rows are never
exported: only the overview of the result is recorded, which holds totals and sums per relation and month.

Usage (the app must run with the Excel workbook):
    python scripts/export_pages.py http://127.0.0.1:8091 build/pages Transportoptimierung
"""

from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import Browser, sync_playwright

from tk.explain import SPEC
from tk.ui.info_page import TABS
from tk.ui.theme import FONT_DIR

REPO = "https://github.com/wnk8/Transportoptimierung"
INSTALL = f"{REPO}#installation-in-unter-10-minuten"
PLANS = {"Ist": "ergebnis/einzelversand/", "M2": "ergebnis/buendelung/", "M3": "ergebnis/"}
LOOKS = {"dark": "", "light": "hell/"}
TOPICS = {key: f"info/{key}/" for key in TABS}
FIGURES = {key: f"info/erklaerung/{key}/" for key in SPEC}
SETTLE_MS = 5000

ROOTED = re.compile(r"(?<![\w.:/])/(_nicegui|tk-fonts|tk-geo|favicon\.ico)(?=[/\"'?)]|$)")
HREF = re.compile(r'(\\?"href\\?":\s*\\?"|href=\\?"|href=&quot;)(/(?:rechnen|ergebnis|info)?(?:\?[^"\\&]*)?)(?=\\?"|&quot;)')
SOCKET = re.compile(r'<script defer src="[^"]*socket\.io\.min\.js"></script>')

STYLE = """<style>
.rs-side, .rs-actions, .is-model > :first-child, .db-plans .is-own, .tk-docs .q-btn { display: none !important; }
.rs-frame, .is-model { grid-template-columns: minmax(0, 1fr) !important; }
.db-view button:not(.rs-plan) { pointer-events: none; }
</style>"""

# Stands in for socket.io: replays the recorded messages and turns the few remaining clicks into links.
RUNTIME = """<script>
(() => {
  const demo = %s;
  const go = (path) => { location.href = path; };
  window.io = () => {
    const handlers = {};
    setTimeout(async () => { handlers.connect?.(); for (const [name, msg] of demo.messages) await handlers[name]?.(msg); }, 0);
    return { on: (name, handler) => { handlers[name] = handler; }, io: { on() {}, opts: {}, engine: {} },
      emit: (name, msg) => { let v = name === 'event' && demo.figures && msg.args?.[0]; if (typeof v === 'string') v = JSON.parse(v); v = v?.value; if (Number.isInteger(v)) go(demo.figures[v]); } };
  };
  addEventListener('click', (e) => {
    const hit = (selector) => e.target.closest?.(selector), nth = (el, all) => [...document.querySelectorAll(all)].indexOf(el);
    const plan = hit('.rs-plan'), topic = hit('.tk-docs .q-tab'), cta = hit('.tk-cta');
    const path = hit('.tk-mode') ? demo.look : plan ? demo.plans[nth(plan, '.rs-plan')] : topic ? demo.topics[nth(topic, '.tk-docs .q-tab')]
      : cta ? (cta.closest('.lp-hero') ? demo.plans[2] : demo.install) : null;
    if (path) { e.preventDefault(); e.stopImmediatePropagation(); go(path); }
  }, true);
})();
</script>"""


def _link(path: str, home: str) -> str:
    """Address of an app link inside the demo; what needs Python leads to the installation."""
    parts = urlsplit(path)
    query = dict(pair.split("=", 1) for pair in parts.query.split("&") if "=" in pair)
    if parts.path == "/rechnen":
        return INSTALL
    if parts.path == "/ergebnis":
        return home + PLANS["M3"]
    if parts.path == "/info":
        return home + (FIGURES.get(query.get("k", "")) or TOPICS.get(query.get("tab", ""), "info/"))
    return home


def _texts(text: str) -> str:
    """Wording that differs in the demo."""
    for old, new in (
        ('"text":"Planer"', '"text":"Installation"'),
        ("Eigene Sendungen planen", "App installieren"),
        ("Hochladen oder einfügen. Der Planer rechnet alle drei Pläne.", "Der Planer rechnet auf deinem Rechner."),
        ("Transportplanung mit CO₂e-Bilanz", "Demo mit festen Beispieldaten"),
    ):
        text = text.replace(old, new).replace(json.dumps(old)[1:-1], json.dumps(new)[1:-1])
    return text


class Export:
    def __init__(self, app: str, out: Path, base: str) -> None:
        self.app, self.out, self.base = app.rstrip("/"), out, "/" + base.strip("/")
        self.assets: set[str] = set()

    def _write(self, path: str, body: bytes) -> None:
        target = self.out / path.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)

    def _rooted(self, text: str) -> str:
        return ROOTED.sub(lambda m: f"{self.base}/{m[1]}", text)

    def _asset(self, url: str) -> None:
        path = urlsplit(url).path
        if url.startswith(self.app) and ROOTED.match(path):
            with urlopen(url, timeout=30) as response:
                body: bytes = response.read()
            if path.endswith((".js", ".mjs", ".css")):
                body = self._rooted(body.decode("utf-8")).encode("utf-8")
            self._write(path, body)

    def _page(self, browser: Browser, look: str, plan: str | None, url: str, path: str) -> None:
        context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="de-DE")
        context.add_cookies([{"name": "tk-mode", "value": look, "url": self.app}])
        page = context.new_page()
        if plan is not None:  # the result opens only after the planner
            page.goto(f"{self.app}/rechnen?schritt=2")
            page.get_by_role("button", name="Ergebnis zeigen").click()
            page.wait_for_url("**/ergebnis")
            page.locator(".rs-plan").nth(list(PLANS).index(plan)).click()
            page.wait_for_timeout(1500)
        messages: list[tuple[str, object]] = []

        def frame(data: str | bytes) -> None:
            if isinstance(data, str) and data.startswith("42["):
                name, *args = json.loads(data[2:])
                keep = name in ("update", "load_js_components", "run_javascript")
                if keep and "history." not in str(args[0].get("code", "")):
                    messages.append((name, {k: v for k, v in args[0].items() if k != "_id"}))

        page.on("websocket", lambda ws: ws.on("framereceived", frame))
        page.on("requestfinished", lambda request: self.assets.add(request.url))
        response = page.goto(self.app + url)
        assert response is not None and response.ok
        source = response.text()
        page.wait_for_selector(".tk-foot")
        page.wait_for_timeout(SETTLE_MS)
        context.close()

        home = f"{self.base}/{LOOKS[look]}"
        other = f"{self.base}/{LOOKS['light' if look == 'dark' else 'dark']}{path}"
        data = {
            "messages": messages, "look": other, "install": INSTALL,
            "plans": [home + p for p in PLANS.values()], "topics": [home + p for p in TOPICS.values()],
            "figures": [home + p for p in FIGURES.values()] if path.startswith("info/erklaerung/") else None,
        }  # fmt: skip
        script = RUNTIME % json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
        text = SOCKET.sub("", source).replace("</head>", STYLE + "\n@@RUNTIME@@</head>", 1).replace("@@RUNTIME@@", script)
        text = re.sub(r"<head[^>]*>", lambda m: m[0] + '<meta charset="utf-8" />', text, count=1)
        if plan is not None:  # the result hangs below the planner, which the demo does not have
            text = text.replace('"aria-current":"page"', '"aria-current":"false"')
        text = HREF.sub(lambda m: m[1] + _link(m[2], home), self._rooted(_texts(text)))
        self._write(f"{LOOKS[look]}{path}index.html", text.encode("utf-8"))

    def run(self) -> None:
        jobs: list[tuple[str | None, str, str]] = [(None, "/", ""), (None, "/info", "info/")]
        jobs += [(plan, "/ergebnis", path) for plan, path in PLANS.items()]
        jobs += [(None, f"/info?tab={key}", path) for key, path in TOPICS.items()]
        jobs += [(None, f"/info?tab=erklaerung&k={key}", path) for key, path in FIGURES.items()]
        todo = [(look, *job) for look in LOOKS for job in jobs]

        def work(part: list[tuple[str, str | None, str, str]]) -> None:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                for job in part:
                    self._page(browser, *job)
                browser.close()

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(work, [todo[i::4] for i in range(4)]))
            list(pool.map(self._asset, self.assets))
        for font in FONT_DIR.glob("*.woff2"):
            self._write(f"tk-fonts/{font.name}", font.read_bytes())
        self._write(".nojekyll", b"")
        print(len(todo), "pages,", sum(1 for f in self.out.rglob("*") if f.is_file()), "files")


if __name__ == "__main__":
    Export(sys.argv[1], Path(sys.argv[2]), sys.argv[3]).run()

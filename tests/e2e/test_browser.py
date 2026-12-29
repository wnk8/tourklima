"""Browsertests der Ergebnisseite (pytest-playwright). Laufen nur mit ``pytest -m e2e``.

Startet die App als Server im Demo-Modus und prüft die Karte, den Routenvergleich und die
eigene Bündelung so, wie eine Person sie bedient.
"""

from __future__ import annotations

import datetime as dt
import os
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator

import pytest

from tests.conftest import ROOT, needs_excel
from tests.refdata import model_and_result
from tk.bundling import GROUP_FACTOR
from tk.excelfn import date_to_serial
from tk.stops import tour_stops
from tk.ui import format as fmt

pytestmark = [pytest.mark.e2e, needs_excel]

ROUTES = "70173-55116,70173-60311,70173-50667"
TILES = "**://tiles.openfreemap.org/**"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def app_url() -> Iterator[str]:
    port = _free_port()
    # NiceGUI switches to its test mode when it sees pytest variables; start it as a normal server.
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST")}
    env.update({"PYTHONPATH": "src", "TK_PORT": str(port)})
    proc = subprocess.Popen([sys.executable, "-m", "tk.ui.app"], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url, timeout=2).close()
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("App startet nicht")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture
def planned(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    """The result opens only after the planner: go through its last step once."""
    page.goto(f"{app_url}/rechnen?schritt=2")
    page.get_by_role("button", name="Ergebnis zeigen").click()
    page.wait_for_url("**/ergebnis")


def _scene(page, name: str) -> None:  # type: ignore[no-untyped-def]
    """Warten, bis die sichtbare Karte die Szene gezeichnet hat (Testhaken der Komponente)."""
    page.wait_for_selector(f"[data-scene='{name}']:visible", timeout=30_000)


@pytest.mark.usefixtures("planned")
def test_map_switches_between_plan_and_difference(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    card = page.locator("[data-scene]:visible").first
    assert int(card.get_attribute("data-lines") or 0) >= 45
    assert int(card.get_attribute("data-dashed") or 0) > 0  # rail
    page.get_by_role("button", name="Unterschied zum Einzelversand").click()
    _scene(page, "diff")
    page.locator(".rs-plan").nth(0).click()
    _scene(page, "vorher")
    assert page.locator("[data-scene]:visible").first.get_attribute("data-dashed") == "0"


@pytest.mark.usefixtures("planned")
def test_single_shipments_have_no_after_view(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    page.locator(".rs-plan").nth(0).click()
    _scene(page, "vorher")
    assert not page.get_by_role("button", name="Unterschied zum Einzelversand").is_visible()
    page.locator(".rs-plan").nth(2).click()
    _scene(page, "nachher")


@pytest.mark.usefixtures("planned")
def test_relation_list_search_and_detail(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    assert page.locator(".tk-rel:visible").count() == 45
    page.get_by_label("Relation suchen").fill("Berlin")
    page.get_by_text("3 von 45 Relationen").wait_for()
    assert page.locator(".tk-rel:visible").count() == 3
    page.locator(".tk-rel:visible", has_text="Karlsruhe").click()
    page.get_by_role("button", name="Zum Vergleich hinzufügen").click()
    page.wait_for_url("**routen=76131-10115**")
    page.get_by_role("button", name="Alle Relationen").click()
    page.get_by_text("3 von 45 Relationen").wait_for()


@pytest.mark.usefixtures("planned")
def test_map_works_without_tiles(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.route(TILES, lambda route: route.abort())
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    page.get_by_text("Grundkarte nicht erreichbar").wait_for()


@pytest.mark.usefixtures("planned")
def test_slow_tile_server_does_not_hold_back_the_lines(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.route(TILES, lambda _route: None)  # never answered, neither success nor error
    page.goto(f"{app_url}/ergebnis?tab=karte")
    page.wait_for_selector("[data-scene='nachher']:visible", timeout=10_000)
    page.get_by_text("Grundkarte nicht erreichbar").wait_for(timeout=20_000)


@pytest.mark.usefixtures("planned")
def test_svg_replaces_the_map_without_webgl(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.add_init_script(
        "const g = HTMLCanvasElement.prototype.getContext;"
        "HTMLCanvasElement.prototype.getContext = function (t, ...a)"
        " { return /webgl/.test(t) ? null : g.call(this, t, ...a); };"
    )
    page.goto(f"{app_url}/ergebnis?tab=karte")
    page.get_by_text("WebGL fehlt").wait_for()
    assert page.locator(".tk-map-frame svg:visible").count() > 0


@pytest.mark.usefixtures("planned")
def test_tour_opens_from_table_and_url(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tour=4")
    _scene(page, "tour4")
    day = date_to_serial(dt.date(2025, 1, 2))
    tours = sorted(model_and_result()[1].tours, key=lambda t: (-t.gebuendelt, t.tour_nr))
    first = next(t.tour_nr for t in tours if t.gruppe // GROUP_FACTOR == day)
    page.locator("tbody tr", has_text="02.01.2025").first.click()
    page.wait_for_url(f"**tour={first}**")
    _scene(page, f"tour{first}")


@pytest.mark.usefixtures("planned")
def test_route_selection_from_url(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte&routen={ROUTES}")
    page.wait_for_selector(".q-chip")
    assert page.locator(".q-chip").count() == 3
    assert page.get_by_text("Alle per Bahn").first.is_visible()
    page.locator(".q-chip").first.locator(".q-chip__icon--remove").click()
    page.wait_for_function("document.querySelectorAll('.q-chip').length === 2")
    page.wait_for_url(lambda url: "70173-55116" not in url and "70173-60311" in url)


def test_replacing_shipments_can_be_undone(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen")
    page.get_by_text("Alle Sendungen entfernen").click()
    page.get_by_text("2.266 Sendungen entfernt").wait_for()
    page.get_by_role("button", name="Rückgängig").click()
    page.get_by_text("Wieder da: 2.266 Sendungen").wait_for()


def test_rows_with_errors_can_be_undone_too(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen")
    page.get_by_text("Datei oder Excel").click()
    page.get_by_label("Aus Excel einfügen").fill("01.02.2026;70173;55116;200\n02.02.2026;70173;Atlantis;50")
    page.get_by_role("button", name="Zeilen übernehmen").click()
    page.get_by_text("2 Zeilen übernommen, davon 1 mit Fehler").wait_for()
    page.get_by_role("button", name="Rückgängig").click()
    page.get_by_text("Wieder da: 2.266 Sendungen").wait_for()


@pytest.mark.usefixtures("planned")
def test_all_pages_reachable_on_a_phone(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.set_viewport_size({"width": 360, "height": 740})
    for path in ("/", "/rechnen", "/ergebnis", "/info"):
        page.goto(app_url + path)
        page.wait_for_selector(".tk-pagenav a")
        assert page.locator(".tk-pagenav a:visible").count() == 3
        assert page.evaluate("document.documentElement.scrollWidth") <= 360, path


@pytest.mark.usefixtures("planned")
def test_custom_bundle_same_day_and_window(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte&routen={ROUTES}")
    page.wait_for_selector(".q-chip")
    page.get_by_role("button", name="Eigene Gruppe").click()
    page.wait_for_timeout(800)
    assert page.get_by_text("keine Verschiebung").first.is_visible()
    page.get_by_role("button", name="Zeitfenster").click()
    page.wait_for_timeout(1200)
    assert page.get_by_text("Block von 3 Tagen").first.is_visible()
    assert page.get_by_text("Verschiebung bis").first.is_visible()


def test_no_assistant_in_planner_or_info(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen")
    page.get_by_text("Einzeln eingeben").wait_for()
    assert page.get_by_text("In Worten").count() == 0
    page.goto(f"{app_url}/info?tab=agent")  # old link: falls back to the first topic
    page.get_by_role("tab", name="Sensitivität").wait_for()
    assert page.get_by_text("Assistent").count() == 0


@pytest.mark.usefixtures("planned")
def test_map_and_list_fit_on_one_desktop_screen(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for width, height in ((1280, 800), (1440, 900), (1920, 1080)):
        page.set_viewport_size({"width": width, "height": height})
        page.goto(f"{app_url}/ergebnis?tab=karte")
        _scene(page, "nachher")
        for selector in (".tk-map-frame:visible", ".tk-list"):
            box = page.locator(selector).first.bounding_box()
            assert box is not None and box["y"] + box["height"] <= height, (selector, width)
        assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.usefixtures("planned")
def test_list_stays_while_stepping_through_relations(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    page.locator(".tk-rel").nth(1).click()
    title = page.locator(".tk-detail .tk-side-title")
    title.get_by_text("Stuttgart > Berlin").wait_for()
    assert page.locator(".tk-rel:visible").count() == 45
    page.get_by_role("button", name="Nächste Relation").click()
    title.get_by_text("Karlsruhe > Berlin").wait_for()
    assert page.locator(".tk-rel.is-on").count() == 1
    page.keyboard.press("Escape")
    page.locator(".tk-detail").wait_for(state="hidden")
    page.wait_for_function("document.querySelectorAll('.tk-rel.is-on').length === 0")


@pytest.mark.usefixtures("planned")
def test_relation_list_by_keyboard(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    page.keyboard.press("/")
    page.keyboard.type("hamburg karl")
    page.get_by_text("1 von 45 Relationen").wait_for()
    page.keyboard.press("ArrowDown")
    assert "Karlsruhe > Hamburg" in page.evaluate("document.activeElement.textContent")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    page.locator(".tk-detail .tk-side-title").get_by_text("Karlsruhe > Hamburg").wait_for()


@pytest.mark.usefixtures("planned")
def test_relation_list_sorts_by_column(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")

    def column(selector: str) -> list[float]:
        cells = page.locator(f".tk-rel {selector}").evaluate_all(
            "els => els.map((e) => e.firstChild.textContent)"
        )
        return [float(c.replace(".", "").replace("−", "-")) for c in cells]

    savings = column("em")
    assert savings == sorted(savings)
    page.locator(".tk-rel-cols button", has_text="Sendungen").click()
    page.locator(".tk-rel-cols button[aria-pressed='true']", has_text="Sendungen").wait_for()
    page.wait_for_timeout(500)
    counts = column("b + span")
    assert counts == sorted(counts, reverse=True) and sum(counts) == 2266
    page.locator(".tk-rel-cols button", has_text="Relation").click()
    page.wait_for_function("document.querySelector('.tk-rel b').textContent === 'Karlsruhe > Berlin'")


@pytest.mark.usefixtures("planned")
def test_next_tour_updates_url_and_row(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tour=4")
    _scene(page, "tour4")
    page.get_by_role("button", name="Nächste Tour").click()
    page.wait_for_url("**tour=5**")
    _scene(page, "tour5")
    page.wait_for_function("document.querySelector('tbody tr.is-on td')?.textContent.trim() === '5'")


def test_enter_adds_a_shipment_and_undo_restores(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen")
    page.get_by_text("Einzeln eingeben").click()
    page.get_by_role("textbox", name="Start", exact=True).fill("68159")
    page.get_by_role("textbox", name="Ziel", exact=True).fill("Hamburg")
    page.get_by_label("Gewicht", exact=True).fill("800")
    page.keyboard.press("Enter")
    page.get_by_text("Formular: 1 Sendung übernommen").wait_for()
    page.wait_for_function(
        "document.activeElement.ariaLabel === 'Start' && document.activeElement.value === ''"
    )
    page.get_by_role("button", name="Rückgängig").click()
    page.get_by_text("Wieder da: 2.266 Sendungen").wait_for()


@pytest.mark.usefixtures("planned")
def test_exports_download_every_shipment(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    page.get_by_role("button", name="Sendungen exportieren").click()
    with page.expect_download() as download:
        page.get_by_text("CSV mit Semikolon").click()
    lines = download.value.path().read_text(encoding="utf-8-sig").splitlines()
    assert len([line for line in lines if line.strip()]) in (2266, 2267)


@pytest.mark.usefixtures("planned")
def test_every_page_shares_the_same_outer_edge(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for width in (390, 1280, 1920):
        page.set_viewport_size({"width": width, "height": 900})
        for path in ("/", "/rechnen", "/ergebnis", "/info"):
            page.goto(app_url + path)
            page.wait_for_selector(".tk-foot")
            # Planner and result start with their side bar, the other pages with the title.
            first = ".rs-side" if path in ("/rechnen", "/ergebnis") else "h1"
            edges = page.evaluate(
                "(sel) => ['.tk-brand', sel, '.tk-foot'].map((s) => "
                "Math.round(document.querySelector(s).getBoundingClientRect().left))",
                first,
            )
            assert len(set(edges)) == 1, (width, path, edges)


@pytest.mark.usefixtures("planned")
def test_dashboard_fits_the_screen(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for width, height, last in (
        (1280, 800, ".is-main"),
        (1440, 900, ".is-main"),
        (1920, 1080, ".is-second"),
    ):
        page.set_viewport_size({"width": width, "height": height})
        page.goto(f"{app_url}/ergebnis")
        _scene(page, "uebersicht")
        box = page.locator(f".db-row{last}").bounding_box()
        assert box is not None and box["y"] + box["height"] <= height, (width, box)
        assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.usefixtures("planned")
def test_tile_figures_stay_inside_their_card(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis")
    page.wait_for_selector(".db-tile-d")
    for width in (360, 390, 900, 1024, 1100, 1280, 1360, 1440, 1600, 1920):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate(
            "[...document.querySelectorAll('.db-tile')].every((t) => { const r = t.getBoundingClientRect(); "
            "return [...t.children].filter((c) => c.offsetParent).every((c) => { "
            "const x = document.createRange(); x.selectNodeContents(c); const b = x.getBoundingClientRect(); "
            "return b.left >= r.left && b.right <= r.right - 8; }); })"
        ), width


@pytest.mark.usefixtures("planned")
def test_plan_switch_updates_the_whole_dashboard(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    kpis = model_and_result()[1].kpis
    page.goto(f"{app_url}/ergebnis")
    _scene(page, "uebersicht")
    tile = page.locator(".db-tile-v").first
    assert tile.inner_text().startswith(fmt.number(kpis["M3"].co2_fzgkm_kg))
    assert int(page.locator("[data-scene]:visible").get_attribute("data-dashed") or 0) > 0
    for n, key in ((1, "M2"), (0, "Ist")):
        page.locator(".rs-plan").nth(n).click()
        tile.get_by_text(fmt.number(kpis[key].co2_fzgkm_kg)).wait_for()
        page.wait_for_selector("[data-scene='uebersicht'][data-dashed='0']:visible")
        assert page.locator(".rs-plan[aria-pressed='true']").count() == 1
    page.get_by_role("heading", name="Größter CO₂e-Ausstoß").wait_for()
    assert page.locator(".db-tile-d").first.inner_text() == "Vergleichsbasis"


@pytest.mark.usefixtures("planned")
def test_relation_on_the_dashboard_is_highlighted(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis")
    _scene(page, "uebersicht")
    row = page.locator(".db-rel").first
    name = row.locator(".db-rel-n").inner_text()
    row.click()
    page.wait_for_selector(".db-rel[aria-pressed='true']")
    assert page.locator(".db-rel[aria-pressed='true']").count() == 1
    page.locator(".rs-side [data-area='karte']").click()  # the choice goes along to the large map
    page.locator(".tk-detail .tk-side-title").get_by_text(name).wait_for()
    page.locator(".rs-side [data-area='uebersicht']").click()
    row.click()
    page.wait_for_function("!document.querySelector('.db-rel[aria-pressed=\"true\"]')")


@pytest.mark.usefixtures("planned")
def test_side_bar_opens_every_area(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(f"{app_url}/ergebnis")
        _scene(page, "uebersicht")
        for key, content in (
            ("karte", ".tk-list"), ("touren", "table.tk-stops, .tk-row-open"),
            ("sendungen", ".q-table"), ("uebersicht", ".db-tiles"),
        ):  # fmt: skip
            page.locator(f".rs-side [data-area='{key}']").click()
            page.locator(content).locator("visible=true").first.wait_for()
            page.wait_for_selector(f".rs-side [data-area='{key}'][aria-current='true']")
            if key != "uebersicht":
                page.wait_for_url(f"**tab={key}*")
            # Tours are the same in every plan, so the switch would do nothing there.
            assert page.locator(".rs-plans").is_visible() == (key != "touren")
        assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.usefixtures("planned")
def test_own_plan_is_calculated_kept_and_dropped(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=vergleich")
    own = page.locator(".db-plans .is-own td").first
    own.wait_for()
    page.get_by_role("button", name="Zurücksetzen").click()
    page.get_by_text("500 km", exact=True).wait_for()
    base = fmt.number(model_and_result()[1].kpis["M3"].co2_fzgkm_kg)
    own.get_by_text(base).wait_for()  # the planner's own rules give the plan rail and bundling
    page.get_by_role("slider", name="Bahn ab").locator("[tabindex='0']").focus()
    page.keyboard.press("ArrowLeft")
    page.get_by_text("490 km", exact=True).wait_for()
    page.get_by_role("button", name="Plan merken").click()
    page.get_by_text("Gemerkter Plan 1", exact=True).wait_for()
    assert page.locator(".db-plans tbody tr").count() == 5
    page.get_by_role("button", name="Gemerkter Plan 1 entfernen").click()
    page.wait_for_function("document.querySelectorAll('.db-plans tbody tr').length === 4")
    # The three plans and the planner stay as they were.
    assert page.locator(".db-tile-v").first.inner_text().startswith(base)
    page.goto(f"{app_url}/rechnen?schritt=2")
    assert page.get_by_label("Bahn ab", exact=True).input_value() == "500"


@pytest.mark.usefixtures("planned")
def test_skip_link_is_the_first_stop_and_jumps_to_the_content(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for path in ("/", "/rechnen", "/ergebnis", "/info"):
        page.goto(app_url + path)
        page.wait_for_selector(".tk-foot")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.textContent.trim()") == "Zum Inhalt springen", path
        page.keyboard.press("Enter")
        page.wait_for_function("document.activeElement.id === 'inhalt'")


@pytest.mark.usefixtures("planned")
def test_tour_rows_and_table_heads_work_by_keyboard(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=touren&tour=1")
    row = page.locator(".tk-row-open tbody tr[tabindex='0']").nth(4)
    row.focus()
    page.keyboard.press("Enter")
    page.wait_for_url("**tour=5*")
    head = page.locator(".tk-row-open th[tabindex='0']", has_text="Sendungen")
    head.focus()
    page.keyboard.press("Enter")
    page.locator(".tk-row-open th.sorted", has_text="Sendungen").wait_for()


@pytest.mark.usefixtures("planned")
def test_tour_map_draws_when_opened_by_url(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{app_url}/ergebnis?tab=touren&tour=1")
    page.wait_for_selector("[data-lines]:visible", timeout=30_000)
    assert int(page.locator("[data-lines]:visible").first.get_attribute("data-lines") or 0) > 0
    assert errors == []


@pytest.mark.usefixtures("planned")
def test_page_bar_sits_at_the_bottom_on_a_phone(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.set_viewport_size({"width": 390, "height": 844})
    for path in ("/", "/rechnen", "/ergebnis", "/info"):
        page.goto(app_url + path)
        page.wait_for_selector(".tk-foot")
        box = page.locator(".tk-pagenav").bounding_box()
        assert box is not None and box["y"] + box["height"] == 844, path
        links = page.locator(".tk-pagenav a")
        heights = links.evaluate_all("els => els.map((e) => e.getBoundingClientRect().height)")
        assert min(heights) >= 44, path
        if path == "/ergebnis":
            page.wait_for_selector(".db-plans")  # calculated after the page has loaded
        # The bar never covers the end of the page.
        page.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})")
        foot = page.locator(".tk-foot").bounding_box()
        assert foot is not None and foot["y"] + foot["height"] <= box["y"] + 1, path


def test_start_scene_draws_and_can_be_paused(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(app_url)
    page.wait_for_selector(".tk-foot")
    frame = "document.querySelector('.lp-scene').toDataURL()"
    page.wait_for_function(f"{frame}.length > 20000")
    page.get_by_role("button", name="Animation anhalten").click()
    page.wait_for_timeout(200)
    still = page.evaluate(frame)
    page.wait_for_timeout(400)
    assert page.evaluate(frame) == still
    page.get_by_role("button", name="Animation abspielen").click()
    page.wait_for_timeout(400)
    assert page.evaluate(frame) != still
    assert errors == []


def test_story_shows_deliveries_and_can_be_paused(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(app_url)
    page.wait_for_selector(".tk-foot")
    frame = "document.querySelector('.lp-morph').toDataURL()"
    for part in (0.08, 0.49, 0.95):  # single trips, tour, rail
        page.evaluate(
            "(f) => { const s = document.querySelector('.lp-story'); scrollTo({behavior: 'instant', "
            "top: s.getBoundingClientRect().top + scrollY + f * (s.offsetHeight - innerHeight)}); }",
            part,
        )
        page.wait_for_timeout(1500)
        before = page.evaluate(frame)
        page.wait_for_timeout(300)
        assert page.evaluate(frame) != before, part
    page.get_by_role("button", name="Fahrten anhalten").click()
    page.wait_for_timeout(300)
    still = page.evaluate(frame)
    page.wait_for_timeout(400)
    assert page.evaluate(frame) == still
    assert errors == []


def test_start_page_leads_to_the_planner(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(app_url)
    page.get_by_role("button", name="Eigene Sendungen planen").click()
    page.wait_for_url("**/rechnen")
    page.get_by_role("button", name="Weiter zu den Regeln").wait_for()


def test_planner_leads_step_by_step_to_the_result(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(app_url)
    page.wait_for_selector(".tk-foot")
    assert page.locator("a[href^='/ergebnis']").count() == 0
    page.goto(f"{app_url}/ergebnis")  # nothing planned yet
    page.wait_for_url("**/rechnen")
    assert not page.get_by_role("button", name="Ergebnis zeigen").is_visible()
    page.get_by_role("button", name="Weiter zu den Regeln").click()
    page.wait_for_url("**/rechnen?schritt=2")
    page.get_by_role("button", name="Ergebnis zeigen").click()
    page.wait_for_url("**/ergebnis")
    page.reload()
    _scene(page, "uebersicht")


def test_planner_fits_the_screen(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for width, height in ((1440, 900), (1920, 1080)):
        page.set_viewport_size({"width": width, "height": height})
        for step in (1, 2):
            page.goto(f"{app_url}/rechnen?schritt={step}")
            page.wait_for_selector(".tk-foot")
            assert page.locator("h1:visible").count() == 1
            # At 1440 x 900 only the lists may end below the fold, the next action stays in sight.
            action = ("Weiter zu den Regeln", "Ergebnis zeigen")[step - 1]
            parts = [page.get_by_role("button", name=action)]
            if width == 1920:
                parts += page.locator(".pl .db-card:visible").all()
            for part in parts:
                box = part.bounding_box()
                assert box is not None and box["y"] + box["height"] <= height, (width, step, box)
            assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.usefixtures("planned")
def test_look_switch_is_remembered_on_every_page(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    ground = "getComputedStyle(document.documentElement).getPropertyValue('--ground').trim().toLowerCase()"
    page.goto(app_url)
    page.wait_for_selector(".tk-foot")
    assert page.evaluate(ground) != "#ffffff"  # dark is the default
    page.get_by_role("button", name="Helle Ansicht").click()
    page.get_by_role("button", name="Dunkle Ansicht").wait_for()
    for path in ("/", "/rechnen", "/ergebnis", "/info"):
        page.goto(app_url + path)
        page.wait_for_selector(".tk-foot")
        assert page.evaluate(ground) == "#ffffff", path
    page.get_by_role("button", name="Dunkle Ansicht").click()
    page.get_by_role("button", name="Helle Ansicht").wait_for()
    assert page.evaluate(ground) != "#ffffff"
    assert errors == []


def test_allowed_delay_decides_about_rail(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen?schritt=2")
    allowed = page.get_by_label("Bahn darf länger brauchen", exact=True)
    assert allowed.input_value() == "2"
    page.get_by_label("Bahn braucht länger", exact=True).fill("3")
    page.get_by_text("keine per Bahn: 3 Tage länger, erlaubt 2 Tage").wait_for()
    allowed.fill("3")
    page.wait_for_function("!document.querySelector('.pl-far').textContent.includes('keine per Bahn')")
    page.get_by_label("Kostenaufschlag der Bahn", exact=True).fill("30")
    page.get_by_text("Aufschlag über der Kostengrenze").wait_for()


@pytest.mark.usefixtures("planned")
def test_road_check_sits_behind_the_map(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte")
    _scene(page, "nachher")
    page.get_by_role("button", name="Darstellung").click()
    page.get_by_role("button", name="Straße gegen Luftlinie").click()
    page.wait_for_url("**tab=strasse")
    page.locator(".is-road").wait_for()
    assert not page.locator(".rs-plans").is_visible()
    page.get_by_role("button", name="Zurück zur Karte").click()
    page.wait_for_url("**tab=karte")


def test_start_preview_shows_real_figures(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    kpis = model_and_result()[1].kpis
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(app_url)
    window = page.locator(".lp-win")
    window.scroll_into_view_if_needed()
    for name, key in (("Bündelung", "M2"), ("Einzelversand", "Ist")):
        window.get_by_role("button", name=name, exact=True).click()
        window.locator(".lw-tile b").first.get_by_text(fmt.number(kpis[key].co2_fzgkm_kg)).wait_for()
    assert errors == []


@pytest.mark.usefixtures("planned")
def test_change_rules_opens_the_rules(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{app_url}/ergebnis")
    page.get_by_role("button", name="Regeln ändern").click()
    page.wait_for_url("**/rechnen?schritt=2")
    rule = page.get_by_label("Bahn ab", exact=True)
    rule.wait_for()
    box = rule.bounding_box()
    assert box is not None and 0 <= box["y"] < 844


def test_planner_leads_nowhere_without_shipments(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen")
    page.get_by_text("Alle Sendungen entfernen").click()
    page.get_by_text("Noch keine Sendungen").wait_for()
    result = page.get_by_role("button", name="Weiter zu den Regeln")
    assert result.is_disabled()
    page.get_by_role("button", name="Beispieldaten laden").click()
    page.get_by_text("2.266 gültig").wait_for()
    assert result.is_enabled()


def test_planner_lists_rows_with_errors_and_drops_them(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen")
    page.get_by_text("Datei oder Excel").click()
    page.get_by_label("Aus Excel einfügen").fill("01.02.2026;70173;55116;200\n02.02.2026;70173;Atlantis;50")
    page.get_by_role("button", name="Zeilen übernehmen").click()
    page.get_by_text("1 Zeile mit Fehler").wait_for()
    page.get_by_role("button", name="Fehlerhafte entfernen").click()
    page.get_by_text("1 fehlerhafte Zeile entfernt").wait_for()
    page.get_by_text("1 gültig").wait_for()
    assert page.get_by_role("button", name="Fehlerhafte entfernen").is_hidden()


def test_rule_slider_number_and_reset_stay_in_step(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen?schritt=2")
    slider = page.get_by_role("slider", name="Bahn ab")
    slider.wait_for()
    number = page.get_by_label("Bahn ab", exact=True)
    slider.locator("[tabindex='0']").focus()
    page.keyboard.press("ArrowRight")
    page.get_by_text("1 Regel geändert").wait_for()
    assert number.input_value() == "510"
    number.fill("300")
    page.wait_for_function("document.querySelector('.tk-rule [role=slider]').ariaValueNow === '300'")
    page.get_by_role("button", name="Auf Standard zurücksetzen").click()
    page.get_by_text("1 Regel geändert").wait_for(state="hidden")
    assert number.input_value() == "500"
    assert slider.get_attribute("aria-valuenow") == "500"


@pytest.mark.usefixtures("planned")
def test_old_step_links_still_lead_somewhere(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/rechnen?schritt=3")
    page.wait_for_url("**/ergebnis")


def test_all_checks_are_listed(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/info?tab=pruefungen")
    page.get_by_text("Eingabezeilen fehlerfrei").first.wait_for()
    assert page.get_by_text("Tourstrecke = Summe der Teilstrecken").count() == 1


@pytest.mark.usefixtures("planned")
def test_tour_shows_unloading_and_rest_per_stop(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    model, result = model_and_result()
    tour = max((t for t in result.tours if t.gebuendelt), key=lambda t: t.stopps)
    stops = tour_stops(result, tour.tour_nr, model.params)
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(f"{app_url}/ergebnis?tab=touren&tour={tour.tour_nr}")
        _scene(page, f"tour{tour.tour_nr}")
        table = page.locator("table.tk-stops:visible")
        places = table.locator("tbody th b").all_inner_texts()
        assert places == [s.place.split(" ", 1)[-1] for s in stops]
        rest = table.locator("tbody tr td:nth-child(4)").all_inner_texts()
        assert len(rest) == len(stops) + 1
        assert rest[0].startswith(fmt.number(tour.gewicht_kg, 1)) and rest[-1].startswith("0,0")
        assert table.evaluate("t => t.scrollWidth <= t.parentElement.clientWidth + 1"), width
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


@pytest.mark.usefixtures("planned")
def test_custom_tour_shows_the_same_stop_table(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    page.goto(f"{app_url}/ergebnis?tab=karte&routen={ROUTES}")
    page.wait_for_selector(".q-chip")
    page.get_by_role("button", name="Eigene Gruppe").click()
    page.get_by_text("Eigene Tour 1", exact=True).wait_for()
    _scene(page, "eigen0")
    table = page.locator("table.tk-stops:visible")
    assert table.locator("tbody tr").count() >= 3
    assert table.locator("tbody tr").last.locator("td").last.inner_text().startswith("0,0")


@pytest.mark.usefixtures("planned")
def test_route_comparison_does_not_scroll_sideways(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    for width in (390, 1440, 1920):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(f"{app_url}/ergebnis?tab=karte&routen={ROUTES}")
        page.wait_for_selector(".q-chip")
        page.wait_for_selector(".tk-two-col canvas, .tk-two-col svg")
        assert page.evaluate("document.documentElement.scrollWidth") <= width, width


@pytest.mark.usefixtures("planned")
def test_type_scale_grows_for_the_projector(page, app_url: str) -> None:  # type: ignore[no-untyped-def]
    size = "s => parseFloat(getComputedStyle(document.querySelector(s)).fontSize)"
    for width, small, value in ((1440, 13, 22), (1920, 14, 30)):
        page.set_viewport_size({"width": width, "height": 1080})
        page.goto(f"{app_url}/ergebnis")
        page.wait_for_selector(".db-rel")
        assert page.evaluate(size, ".db-rel") >= small, width
        assert page.evaluate(size, ".db-tile-l") >= small, width
        assert page.evaluate(size, ".db-tile-v") >= value, width

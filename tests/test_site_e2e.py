"""The built site in a real browser (blueprint sections 7.3 and 8.5).

These tests build the site with the offline map style, serve it on this computer under
/UK-POPS/ (as GitHub Pages does) and drive Chromium with Playwright. The browser is told
to refuse every other host, so nothing here reaches the internet, and OpenFreeMap is
never contacted.

They need 'npm ci' (MapLibre, axe-core and Lighthouse) and Chromium or Chrome. Set
CHROME_PATH to the browser if Playwright cannot find its own. Without them the tests are
skipped, unless UKPOPS_REQUIRE_SITE_TESTS=1 (as in CI), when they fail instead.

Run them with: uv run pytest -q -m e2e
"""

import functools
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect
from site_helpers import need_node_modules, unavailable

from pipeline import build_site

pytestmark = pytest.mark.e2e
ROOT = build_site.ROOT
BASE = build_site.BASE_PATH  # "/UK-POPS/"
FIXTURES = ROOT / "tests" / "fixtures" / "data"
SPACE_PAGE = "spaces/example/example-square/"
COUNCIL_PAGE = "councils/example/"
PAGES = [*(path for _, path, _, _ in build_site.PAGES), SPACE_PAGE, COUNCIL_PAGE]
PHONE = {"width": 412, "height": 823}
WIDE = {"width": 1280, "height": 800}
# Software WebGL for headless Chromium, and no host other than this computer.
BROWSER_ARGS = [
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--no-proxy-server",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
]
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
# Everything on the device that the site must leave empty (blueprint section 8.5).
STORAGE_SCRIPT = """async () => ({
    cookie: document.cookie,
    local: localStorage.length,
    session: sessionStorage.length,
    indexedDB: (await indexedDB.databases()).length,
    caches: (await caches.keys()).length,
    workers: (await navigator.serviceWorker.getRegistrations()).length,
})"""


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    need_node_modules()
    root = tmp_path_factory.mktemp("serve")
    build_site.build(root / BASE.strip("/"), offline_style=True, data=FIXTURES)

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_error(self, code, message=None, explain=None):
            # Serve 404.html for missing pages, as GitHub Pages does.
            if code == 404:
                body = (root / BASE.strip("/") / "404.html").read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().send_error(code, message, explain)

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=root))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}{BASE}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as playwright:
        try:
            chromium = playwright.chromium.launch(
                executable_path=os.environ.get("CHROME_PATH") or None, args=BROWSER_ARGS
            )
        except Error as exc:
            unavailable(f"no browser for Playwright (set CHROME_PATH): {str(exc).splitlines()[0]}")
        yield chromium
        chromium.close()


class Visit:
    """A fresh browser profile that records errors and every request."""

    def __init__(self, browser, site, viewport=WIDE, **options):
        self.origin = f"{urlsplit(site).scheme}://{urlsplit(site).netloc}"
        self.context = browser.new_context(viewport=viewport, locale="en-GB", **options)
        self.page = self.context.new_page()
        self.requests: list[str] = []
        self.errors: list[str] = []
        self.page.on("request", lambda request: self.requests.append(request.url))
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on(
            "console",
            lambda message: message.type == "error" and self.errors.append(message.text),
        )

    def outside(self) -> list[str]:
        return [
            url
            for url in self.requests
            if not url.startswith(self.origin + "/") and not url.startswith(("data:", "blob:"))
        ]

    def close(self):
        self.context.close()


@pytest.fixture
def visit(browser, site):
    visits = []

    def open_visit(**options):
        made = Visit(browser, site, **options)
        visits.append(made)
        return made

    yield open_visit
    for made in visits:
        made.close()


def _wait_for_map(page):
    expect(page.locator("#map-status")).to_have_text(
        "Map loaded. The list beside it shows the spaces on screen.", timeout=20_000
    )


@pytest.mark.parametrize("path", PAGES)
def test_pages_store_nothing_and_contact_no_outside_host(visit, site, path):
    v = visit()
    v.page.goto(site + path)
    if path == "":
        _wait_for_map(v.page)
        v.page.get_by_role("button", name="Zoom in").click()
    v.page.wait_for_load_state("networkidle")
    assert v.context.cookies() == []
    storage = v.page.evaluate(STORAGE_SCRIPT)
    assert storage == {
        "cookie": "",
        "local": 0,
        "session": 0,
        "indexedDB": 0,
        "caches": 0,
        "workers": 0,
    }
    assert v.outside() == []
    assert v.errors == []


def test_the_missing_page_is_served_with_working_links(visit, site):
    v = visit()
    response = v.page.goto(site + "no/such/page/")
    assert response.status == 404
    expect(v.page.get_by_role("heading", level=1)).to_have_text("Page not found")
    v.page.wait_for_load_state("networkidle")
    # The page itself is a 404, which the browser logs; nothing else may fail.
    assert v.errors == [
        "Failed to load resource: the server responded with a status of 404 (Not Found)"
    ]
    sheet = v.page.evaluate("() => document.styleSheets.length")
    assert sheet == 1, "the stylesheet did not load from the site root"
    v.page.get_by_role("link", name="Go to the home page").click()
    expect(v.page).to_have_url(site)


def test_map_buttons_zoom_and_move_the_map(visit, site):
    v = visit(reduced_motion="reduce")
    v.page.goto(site)
    _wait_for_map(v.page)
    expect(v.page).to_have_url(re.compile(r"#12(\.\d+)?/"))
    v.page.get_by_role("button", name="Zoom in").click()
    expect(v.page).to_have_url(re.compile(r"#13(\.\d+)?/"))
    before = v.page.url
    for name in ("Move up", "Move right", "Move down", "Move left"):
        v.page.get_by_role("button", name=name).click()
        expect(v.page).not_to_have_url(before)
        before = v.page.url
    v.page.get_by_role("button", name="Zoom out").click()
    expect(v.page).to_have_url(re.compile(r"#12(\.\d+)?/"))
    assert v.outside() == []
    assert v.errors == []


def test_dark_mode_uses_the_dark_style(visit, site):
    v = visit(color_scheme="dark")
    v.page.goto(site)
    _wait_for_map(v.page)
    assert any(url.endswith("offline-style-dark.json") for url in v.requests)


def test_without_javascript_every_page_still_works(visit, site):
    v = visit(java_script_enabled=False)
    for path in PAGES:
        v.page.goto(site + path)
        expect(v.page.get_by_role("heading", level=1)).to_be_visible()
        expect(v.page.get_by_role("contentinfo")).to_contain_text("not legal advice")
    v.page.goto(site)
    for part in ("#filters", ".map-frame", "#map-status", "#results-panel"):
        expect(v.page.locator(part)).to_be_hidden()
    v.page.get_by_role("link", name="list of all 5 spaces").click()
    expect(v.page.locator("#filters")).to_be_hidden()
    assert len(_shown(v.page)) == 5


@pytest.mark.parametrize("path", ["", "spaces/", "spaces/example/example-square/"])
def test_nothing_jumps_while_a_page_loads(visit, site, path):
    v = visit()
    v.page.add_init_script(
        "window.moved = 0; new PerformanceObserver((list) => { for (const e of list.getEntries())"
        " if (!e.hadRecentInput) window.moved += e.value })"
        ".observe({ type: 'layout-shift', buffered: true })"
    )
    v.page.goto(site + path)
    if path == "":
        _wait_for_map(v.page)
        expect(v.page.locator("#results-count")).to_contain_text("on this part of the map")
    v.page.wait_for_timeout(300)
    assert v.page.evaluate("() => window.moved") < 0.02


def test_what_is_typed_while_the_page_loads_is_not_lost(visit, site):
    v = visit()
    waiting = []
    v.page.route("**/space-index.json*", waiting.append)
    v.page.goto(site + "spaces/", wait_until="commit")
    v.page.get_by_label("Search name, postcode or area").fill("sky park")
    v.page.wait_for_function("() => true")
    expect(v.page.locator("#filter-count")).to_have_text("All 5 spaces")
    while not waiting:
        v.page.wait_for_timeout(20)
    waiting[0].continue_()
    expect(v.page.locator("#filter-count")).to_have_text("1 of 5 spaces")
    assert _shown(v.page) == ["example/example-gardens"]


def test_keyboard_skip_link_comes_first_and_every_control_is_reachable(visit, site):
    v = visit()
    v.page.goto(site)
    _wait_for_map(v.page)
    v.page.keyboard.press("Tab")
    focused = v.page.evaluate("() => document.activeElement.textContent.trim()")
    assert focused == "Skip to main content"
    v.page.keyboard.press("Enter")
    assert v.page.evaluate("() => document.activeElement.id") == "main"

    expected = v.page.evaluate(
        "() => Array.from(document.querySelectorAll('a[href], button:not([disabled])'))"
        ".filter(e => e.checkVisibility()).length"  # not those inside the closed key
    )
    reached = set()
    v.page.keyboard.press("Home")
    v.page.evaluate("() => document.activeElement.blur()")
    for _ in range(expected + 20):
        v.page.keyboard.press("Tab")
        handle = v.page.evaluate(
            "() => { const e = document.activeElement;"
            " return e && e.matches('a[href], button') ? e.outerHTML : null }"
        )
        if handle:
            reached.add(handle)
    assert len(reached) >= expected


@pytest.mark.parametrize("viewport", [PHONE, WIDE], ids=["phone", "wide"])
@pytest.mark.parametrize("path", [*PAGES, "no/such/page/"])
def test_axe_finds_no_wcag_22_aa_problems(visit, site, path, viewport):
    # axe is added as an inline script, which the page's own policy blocks, so this
    # profile alone bypasses the Content Security Policy.
    v = visit(viewport=viewport, bypass_csp=True)
    v.page.goto(site + path)
    if path == "":
        _wait_for_map(v.page)
    v.page.add_script_tag(path=str(ROOT / "node_modules" / "axe-core" / "axe.min.js"))
    results = v.page.evaluate(
        "tags => axe.run(document, { runOnly: { type: 'tag', values: tags } })", AXE_TAGS
    )
    problems = [
        f"{item['id']}: {item['help']} ({len(item['nodes'])} element(s): "
        f"{item['nodes'][0]['target']})"
        for item in results["violations"]
    ]
    assert problems == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("viewport", [PHONE, WIDE], ids=["phone", "wide"])
def test_axe_with_the_key_the_filters_and_a_card_open(visit, site, viewport, scheme):
    v = visit(viewport=viewport, bypass_csp=True, color_scheme=scheme, reduced_motion="reduce")
    v.page.goto(site + "?space=example/example-square&council=example")
    _wait_for_map(v.page)
    v.page.locator("#filter-toggle").click()
    v.page.locator("#filter-search").fill("example")
    v.page.add_script_tag(path=str(ROOT / "node_modules" / "axe-core" / "axe.min.js"))
    run = "tags => axe.run(document, { runOnly: { type: 'tag', values: tags } })"

    def problems():
        found = v.page.evaluate(run, AXE_TAGS)["violations"]
        return [(item["id"], [node["target"] for node in item["nodes"]]) for item in found]

    expect(v.page.get_by_role("dialog", name="Example Square")).to_be_visible()
    assert problems() == []
    v.page.locator("#map-key summary").click()
    assert problems() == []


def test_reflows_at_320_pixels_without_sideways_scrolling(visit, site):
    v = visit(viewport={"width": 320, "height": 640})
    for path in PAGES:
        v.page.goto(site + path)
        overflow = v.page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"{path} scrolls sideways by {overflow}px"


def test_lighthouse_accessibility_score_on_a_phone(site, tmp_path):
    lighthouse = ROOT / "node_modules" / ".bin" / "lighthouse"
    chrome = os.environ.get("CHROME_PATH")
    if not lighthouse.exists() or not chrome or not shutil.which(chrome):
        unavailable("Lighthouse needs 'npm ci' and CHROME_PATH")
    report = tmp_path / "lighthouse.json"
    flags = " ".join(["--headless=new", "--no-sandbox", *BROWSER_ARGS[:3], f"'{BROWSER_ARGS[3]}'"])
    result = subprocess.run(
        [
            str(lighthouse),
            site,
            "--only-categories=accessibility",
            "--form-factor=mobile",
            "--output=json",
            f"--output-path={report}",
            f"--chrome-flags={flags}",
            "--quiet",
        ],
        env={**os.environ, "CHROME_PATH": chrome},
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    data = json.loads(report.read_text())
    score = data["categories"]["accessibility"]["score"]
    failed = [
        audit_id
        for audit_id, audit in data["audits"].items()
        if audit.get("score") == 0 and audit.get("scoreDisplayMode") == "binary"
    ]
    assert score >= 0.95, f"score {score}; failed audits: {failed}"


def _shown(page) -> list[str]:
    return page.locator(".space-item[data-id]:visible").evaluate_all(
        "items => items.map(item => item.dataset.id)"
    )


def _filters(page):
    """Open the panel that holds the filters without a chip."""
    button = page.get_by_role("button", name=re.compile("^Filters"))
    if button.get_attribute("aria-expanded") == "false":
        button.click()


def test_hide_customers_only_filters_the_list_and_the_address(visit, site):
    v = visit()
    v.page.goto(site + "spaces/")
    expect(v.page.locator("#filter-count")).to_have_text("All 5 spaces")
    assert len(_shown(v.page)) == 5
    _filters(v.page)
    v.page.get_by_label('Hide "Customers only" places').check()
    expect(v.page.locator("#filter-count")).to_have_text("4 of 5 spaces")
    assert "example/example-cafe-terrace" not in _shown(v.page)
    expect(v.page).to_have_url(re.compile(r"spaces/\?hide=customers_only$"))
    # The link to the map keeps the filters.
    link = v.page.get_by_role("link", name="See on the map")
    assert link.get_attribute("href") == "../?hide=customers_only"
    # The address keeps the filter, so a shared link opens the same view.
    v.page.reload()
    expect(v.page.locator("#filter-count")).to_have_text("4 of 5 spaces")
    _filters(v.page)
    expect(v.page.get_by_label('Hide "Customers only" places')).to_be_checked()
    v.page.get_by_role("button", name="Clear all").click()
    expect(v.page.locator("#filter-count")).to_have_text("All 5 spaces")
    expect(v.page.get_by_role("button", name="Clear all")).to_be_hidden()
    assert v.errors == []


def test_a_search_of_the_list_shows_the_best_matches_first(visit, site):
    v = visit()
    filters = (ROOT / "site/assets/js/filters.js").read_text(encoding="utf-8")
    v.page.route(
        "**/filters.js*",
        lambda route: route.fulfill(
            body=filters.replace("SUGGESTIONS = 6", "SUGGESTIONS = 2"),
            content_type="text/javascript",
        ),
    )
    v.page.goto(site + "spaces/")
    best = v.page.locator("#best")
    expect(best).to_be_hidden()
    v.page.get_by_label("Search name, postcode or area").fill("example square")
    expect(v.page.locator("#filter-count")).to_have_text("1 of 5 spaces")
    expect(best).to_be_hidden()  # one match needs no list of its own
    v.page.get_by_label("Search name, postcode or area").fill("example")
    expect(best.get_by_role("link")).to_have_count(2)
    expect(v.page.locator('.area-list a[href="#council-example"] + span')).to_have_text("4")
    v.page.get_by_role("button", name="Clear all").click()
    expect(best).to_be_hidden()
    assert v.errors == []


def test_the_filter_panel_ends_with_a_button_to_the_spaces_found(visit, site):
    v = visit(viewport=PHONE)
    v.page.goto(site)
    _wait_for_map(v.page)
    _filters(v.page)
    v.page.get_by_label("Council area").select_option("example")
    v.page.get_by_role("button", name="Show 4 spaces").click()
    expect(v.page.locator("#filter-panel")).to_be_hidden()
    expect(v.page.locator("#filter-toggle")).to_be_focused()
    expect(v.page.locator("#filter-count")).to_be_in_viewport()
    expect(v.page.locator("#map")).to_be_in_viewport()


def test_controls_the_card_would_cover_are_put_away(visit, site):
    v = visit(viewport={"width": 320, "height": 480})
    v.page.goto(site + "?space=example/example-square")
    _wait_for_map(v.page)
    expect(v.page.locator("#space-details")).to_be_visible()
    card = v.page.locator("#space-details").bounding_box()
    for part in (".map-key", ".map-zoom"):
        box = v.page.locator(part).bounding_box()
        touching = box["y"] + box["height"] > card["y"] and box["x"] < card["x"] + card["width"]
        if touching:
            expect(v.page.locator(part)).to_be_hidden()
    v.page.locator("#space-details-close").click()
    expect(v.page.locator(".map-key")).to_be_visible()
    expect(v.page.locator(".map-zoom")).to_be_visible()


def test_search_and_select_filters(visit, site):
    v = visit()
    v.page.goto(site + "spaces/")
    search = v.page.get_by_label("Search name, postcode or area")
    search.fill("sky park")
    expect(v.page.locator("#filter-count")).to_have_text("1 of 5 spaces")
    assert _shown(v.page) == ["example/example-gardens"]
    search.fill("ex1 1ex")
    assert _shown(v.page) == ["example/example-square"]
    search.fill("")
    _filters(v.page)
    v.page.get_by_label("When it is open").select_option("set")
    assert sorted(_shown(v.page)) == ["example/example-cafe-terrace", "example/example-square"]
    v.page.get_by_label("What is there").select_option("seating")
    assert _shown(v.page) == ["example/example-square"]
    expect(v.page).to_have_url(re.compile(r"hours=set&has=seating"))
    v.page.get_by_label("What is there").select_option("")
    v.page.get_by_label("When it is open").select_option("")
    v.page.get_by_label("Council area").select_option("sample")
    assert _shown(v.page) == ["sample/sample-yard"]
    expect(v.page.locator("#council-example")).to_be_hidden()
    v.page.get_by_label("Council area").select_option("")
    v.page.get_by_label("Level").select_option("raised")
    assert sorted(_shown(v.page)) == [
        "example/example-cafe-terrace",
        "example/example-gardens",
        "example/example-walk",
    ]
    v.page.get_by_label("Who owns it", exact=True).select_option("unknown")
    assert _shown(v.page) == ["example/example-walk"]
    expect(v.page).to_have_url(re.compile(r"owner=unknown"))
    v.page.get_by_label("Who owns it", exact=True).select_option("")
    v.page.get_by_label("Can you visit?").select_option("open")
    v.page.get_by_label("Only places recorded as free to enter").check()
    assert _shown(v.page) == ["example/example-walk"]
    v.page.get_by_label("What keeps it open", exact=True).select_option("customers_only")
    expect(v.page.locator("#no-matches")).to_be_visible()
    expect(v.page).to_have_url(re.compile(r"basis=customers_only"))
    assert v.errors == []


def test_owner_choices_that_join_confirmed_and_likely(visit, site):
    v = visit()
    v.page.goto(site + "spaces/?owner=any_private")
    expect(v.page.locator("#filter-count")).to_have_text("3 of 5 spaces")
    assert sorted(_shown(v.page)) == [
        "example/example-cafe-terrace",
        "example/example-gardens",
        "example/example-square",
    ]


def test_quick_filters_and_the_chips_for_other_choices(visit, site):
    v = visit()
    v.page.goto(site + "spaces/")
    chips = v.page.get_by_role("group", name="Quick filters")
    chip = chips.get_by_role("button", name=re.compile(r"^Open"))
    expect(chip).to_have_text("Open 4")
    chip.click()
    expect(chip).to_have_attribute("aria-pressed", "true")
    expect(v.page.locator("#filter-count")).to_have_text("4 of 5 spaces")
    # The panel and the chip are the same filter.
    assert v.page.locator("#filter-status").input_value() == "open"
    chip.click()
    expect(v.page.locator("#filter-count")).to_have_text("All 5 spaces")
    # A choice made in the panel shows as a chip, and pressing it takes it off.
    _filters(v.page)
    v.page.get_by_label("Council area").select_option("sample")
    chips.get_by_role("button", name="Sample", exact=True).click()
    expect(v.page.locator("#filter-count")).to_have_text("All 5 spaces")
    expect(v.page).to_have_url(re.compile(r"spaces/$"))
    assert v.errors == []


def test_the_map_page_filters_the_map_and_links_to_the_list(visit, site):
    v = visit()
    v.page.goto(site + "?owner=unknown")
    _wait_for_map(v.page)
    expect(v.page.locator("#filter-count")).to_have_text("1 of 5 spaces")
    _filters(v.page)
    v.page.get_by_label("Who owns it", exact=True).select_option("private")
    expect(v.page.locator("#filter-count")).to_have_text("2 of 5 spaces")
    v.page.get_by_role("link", name="See as a list", exact=True).click()
    expect(v.page).to_have_url(re.compile(r"spaces/\?owner=private$"))
    expect(v.page.locator("#filter-count")).to_have_text("2 of 5 spaces")
    assert v.errors == []


def _results(page) -> list[str]:
    return page.locator("#results .space-item").evaluate_all(
        "items => items.map(item => item.dataset.id)"
    )


def test_the_list_beside_the_map_follows_the_map(visit, site):
    v = visit(reduced_motion="reduce")
    v.page.goto(site)
    _wait_for_map(v.page)
    expect(v.page.locator("#results-count")).to_contain_text("5 on this part of the map")
    # Open spaces come first; the only planned one is last.
    assert _results(v.page)[-1] == "example/example-gardens"
    # A place far from every space. The blank page between them stops the first map writing
    # its own position over the address.
    v.page.goto("about:blank")
    v.page.goto(site + "#14/53.9/-2.9")
    _wait_for_map(v.page)
    expect(v.page.locator("#results-count")).to_have_text(
        "None in this part of the map; 5 elsewhere."
    )
    v.page.get_by_role("button", name="Show all spaces").click()
    expect(v.page.locator("#results-count")).to_contain_text("5 on this part of the map")
    v.page.locator("#results").get_by_role("link", name="Example Square").click()
    expect(v.page).to_have_url(site + SPACE_PAGE)
    assert v.outside() == []
    assert v.errors == []


def test_near_me_lists_the_nearest_first_and_keeps_the_position_private(visit, site):
    v = visit(
        reduced_motion="reduce",
        geolocation={"latitude": 53.4801, "longitude": -2.2401, "accuracy": 10},
        permissions=["geolocation"],
    )
    v.page.goto(site + "#13/53.48/-2.24")
    _wait_for_map(v.page)
    v.page.get_by_role("button", name="Near me").click()
    expect(v.page.locator("#results-count")).to_contain_text("Nearest to you first.")
    first = v.page.locator("#results .space-item").first
    expect(first).to_contain_text("Example Square")
    expect(first).to_contain_text("About 50 metres from you")
    expect(v.page.locator("#map-status")).to_contain_text("The map shows where you are.")
    # The address would say where the person is, so the map's position leaves it for good.
    expect(v.page).to_have_url(site)
    v.page.get_by_role("button", name="Zoom out").click()
    v.page.wait_for_timeout(500)
    expect(v.page).to_have_url(site)
    stored = v.page.evaluate(STORAGE_SCRIPT)
    assert not any(stored.values()), stored
    assert not [url for url in v.requests if "53.48" in url.split("#")[0]]
    assert v.outside() == []
    assert v.errors == []


def test_near_me_says_so_when_it_cannot_help(visit, site):
    refused = visit(reduced_motion="reduce")
    refused.page.goto(site)
    _wait_for_map(refused.page)
    refused.page.get_by_role("button", name="Near me").click()
    status = refused.page.locator("#map-status")
    expect(status).to_have_text(
        "Your browser did not share where you are. Search for a postcode instead."
    )
    expect(status).to_be_visible()
    # In London, more than 50 miles from every fictional space.
    far = visit(
        reduced_motion="reduce",
        geolocation={"latitude": 51.5, "longitude": -0.12},
        permissions=["geolocation"],
    )
    far.page.goto(site)
    _wait_for_map(far.page)
    far.page.get_by_role("button", name="Near me").click()
    expect(far.page.locator("#map-status")).to_contain_text("miles from you, so the map has not")
    expect(far.page.locator("#results-count")).to_contain_text("5 on this part of the map")
    assert refused.errors == [] and far.errors == []


def test_every_file_a_page_loads_has_a_fingerprint(visit, site):
    # So that a browser never pairs a new page with styles or scripts it kept from before.
    v = visit()
    v.page.goto(site)
    _wait_for_map(v.page)
    v.page.goto(site + "spaces/")
    own = {url for url in v.requests if url.startswith(site) and "offline-style" not in url}
    loaded = {url for url in own if re.search(r"\.(css|js|mjs|json|geojson)(\?|$)", url)}
    assert len(loaded) >= 9, loaded
    assert [url for url in loaded if not re.search(r"\?v=[0-9a-f.]+$", url)] == []


def test_choosing_an_area_moves_the_map_to_it(visit, site):
    v = visit(reduced_motion="reduce")
    v.page.goto(site + "#14/53.9/-2.9")
    _wait_for_map(v.page)
    _filters(v.page)
    v.page.get_by_label("Council area").select_option("sample")
    expect(v.page.locator("#results-count")).to_contain_text("1 on this part of the map")
    assert _results(v.page) == ["sample/sample-yard"]
    # A link with a filter and no place opens on what it found.
    v.page.goto(site + "?council=sample")
    _wait_for_map(v.page)
    expect(v.page.locator("#results-count")).to_contain_text("1 on this part of the map")


def test_search_offers_matches_that_open_on_the_map(visit, site):
    v = visit(viewport=PHONE, reduced_motion="reduce")
    v.page.goto(site)
    _wait_for_map(v.page)
    v.page.get_by_label("Search name, postcode or area").fill("example")
    matches = v.page.get_by_role("list", name="Best matches")
    expect(matches.get_by_role("button")).to_have_count(4)
    v.page.keyboard.press("Escape")
    expect(matches).to_be_hidden()
    v.page.get_by_label("Search name, postcode or area").fill("sky")
    matches.get_by_role("button", name="Example Podium Gardens").click()
    card = v.page.get_by_role("dialog", name="Example Podium Gardens")
    expect(card).to_be_visible()
    expect(card).to_contain_text("Approved plan")
    expect(matches).to_be_hidden()
    expect(v.page).to_have_url(re.compile(r"space=example/example-gardens"))
    assert v.outside() == []
    assert v.errors == []


def test_a_link_to_a_space_opens_its_card(visit, site):
    v = visit(reduced_motion="reduce")
    v.page.goto(site + "?space=example/example-square")
    _wait_for_map(v.page)
    card = v.page.get_by_role("dialog", name="Example Square")
    expect(card).to_be_visible()
    expect(v.page).to_have_url(re.compile(r"#16(\.\d+)?/53\.48"))
    card.get_by_role("button", name="Close").click()
    expect(card).to_be_hidden()
    expect(v.page).not_to_have_url(re.compile(r"space="))
    # An id that does not exist is ignored.
    v.page.goto(site + "?space=example/nowhere")
    _wait_for_map(v.page)
    expect(v.page.get_by_role("dialog")).to_be_hidden()
    assert v.errors == []


def test_a_route_drawn_as_a_line_can_be_selected(visit, site):
    v = visit(reduced_motion="reduce")

    def with_line(route):
        data = route.fetch().json()
        for feature in data["features"]:
            if feature["id"] == "outline:example/example-walk":
                line = [[-2.2450, 53.4700], [-2.2350, 53.4700]]
                feature["geometry"] = {"type": "LineString", "coordinates": line}
        route.fulfill(json=data)

    v.page.route("**/osm-geometry.geojson*", with_line)
    v.page.goto(site + "#17/53.4700/-2.2400")
    _wait_for_map(v.page)
    v.page.wait_for_timeout(500)
    _click_middle(v.page)
    expect(v.page.get_by_role("dialog", name="Example Riverside Walk")).to_be_visible()
    assert v.errors == []


def test_without_a_map_the_list_shows_every_match(visit, site):
    v = visit()
    v.page.route("**/maplibre-gl.mjs*", lambda route: route.abort())
    v.page.goto(site)
    expect(v.page.locator("#map-status")).to_have_text("The map could not be loaded.")
    expect(v.page.locator("#results-count")).to_have_text("5 spaces match.")
    assert len(_results(v.page)) == 5
    expect(v.page.locator(".map-frame")).to_be_hidden()


def _click_middle(page):
    canvas = page.locator("#map canvas")
    canvas.scroll_into_view_if_needed()
    box = canvas.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def test_the_key_opens_over_the_map(visit, site):
    v = visit()
    v.page.goto(site)
    _wait_for_map(v.page)
    key = v.page.get_by_role("region", name="Key to the map symbols")
    expect(key).to_be_hidden()
    v.page.get_by_text("Key", exact=True).click()
    expect(key).to_be_visible()
    expect(key).to_contain_text("Letter ?: Owner not yet known")
    # The panel sits inside the map's frame.
    frame = v.page.locator(".map-frame").bounding_box()
    box = key.bounding_box()
    assert frame["y"] <= box["y"] < frame["y"] + frame["height"]
    v.page.get_by_text("Key", exact=True).click()
    expect(key).to_be_hidden()


def test_selecting_a_symbol_opens_a_card_that_closes_on_escape(visit, site):
    v = visit(reduced_motion="reduce")
    # Example Square sits at the centre of the map at this position.
    v.page.goto(site + "#16/53.48/-2.24")
    _wait_for_map(v.page)
    v.page.wait_for_timeout(500)  # let the symbols draw
    _click_middle(v.page)
    card = v.page.get_by_role("dialog", name="Example Square")
    expect(card).to_be_visible()
    expect(card).to_contain_text("Access secured by a planning agreement")
    expect(card).to_contain_text("Private owner")
    link = card.get_by_role("link", name="Full details of Example Square")
    assert link.get_attribute("href").endswith(BASE + SPACE_PAGE)
    # The card is not modal: the rest of the page stays in use.
    v.page.get_by_role("button", name="Zoom out").click()
    expect(card).to_be_visible()
    v.page.keyboard.press("Escape")
    expect(card).to_be_hidden()
    assert v.outside() == []
    assert v.errors == []


def test_focus_goes_into_the_card_and_back(visit, site):
    v = visit(viewport=PHONE, reduced_motion="reduce")
    v.page.goto(site)
    _wait_for_map(v.page)
    search = v.page.get_by_label("Search name, postcode or area")
    search.fill("square")
    first = v.page.get_by_role("list", name="Best matches").get_by_role("button").first
    v.page.keyboard.press("ArrowDown")
    expect(first).to_be_focused()
    v.page.keyboard.press("ArrowUp")
    expect(search).to_be_focused()
    v.page.keyboard.press("Tab")
    expect(first).to_be_focused()
    v.page.keyboard.press("Enter")
    expect(v.page.get_by_role("dialog", name="Example Square")).to_be_visible()
    assert v.page.evaluate("() => document.activeElement.closest('dialog') !== null")
    v.page.keyboard.press("Escape")
    assert v.page.evaluate("() => document.activeElement !== document.body")


def test_the_map_hides_filtered_spaces(visit, site):
    v = visit(reduced_motion="reduce")
    v.page.goto(site + "?hide=customers_only#17/53.479/-2.238")
    _wait_for_map(v.page)
    v.page.wait_for_timeout(500)
    _click_middle(v.page)
    v.page.wait_for_timeout(300)
    expect(v.page.get_by_role("dialog")).to_be_hidden()
    _filters(v.page)
    v.page.get_by_label('Hide "Customers only" places').uncheck()
    v.page.wait_for_timeout(500)
    _click_middle(v.page)
    expect(v.page.get_by_role("dialog", name="Example Cafe Terrace")).to_be_visible()


def test_selecting_a_shaded_area_opens_its_card(visit, site):
    v = visit(reduced_motion="reduce")
    # The middle of the second, smaller part of Example Square's outline, away from its
    # symbol.
    v.page.goto(site + "#18/53.47985/-2.2395")
    _wait_for_map(v.page)
    v.page.wait_for_timeout(500)
    _click_middle(v.page)
    expect(v.page.get_by_role("dialog", name="Example Square")).to_be_visible()
    v.page.keyboard.press("Escape")
    # Filtering the space out hides its area too.
    v.page.goto(site + "?owner=unknown#18/53.47985/-2.2395")
    _wait_for_map(v.page)
    v.page.wait_for_timeout(500)
    _click_middle(v.page)
    v.page.wait_for_timeout(300)
    expect(v.page.get_by_role("dialog")).to_be_hidden()
    assert v.outside() == []
    assert v.errors == []

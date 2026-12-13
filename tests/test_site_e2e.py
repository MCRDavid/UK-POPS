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
PAGES = [path for _, path, _, _ in build_site.PAGES]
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
    build_site.build(root / BASE.strip("/"), offline_style=True)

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
        "Map preview loaded. It shows no spaces yet.", timeout=20_000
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
        ".filter(e => e.offsetParent !== null).length"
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

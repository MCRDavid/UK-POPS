"""Tests for pipeline.build_site and the site's static files (blueprint task 3)."""

import json
import re
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest
from site_helpers import need_node_modules

from pipeline import build_site

ROOT = build_site.ROOT
PAGE_PATHS = [path for _, path, _, _ in build_site.PAGES]
FOOTER_LINKS = [
    "privacy/",
    "accessibility/",
    "disclaimer/",
    "data-licences/",
    "corrections/",
    "security/",
]
# Browser storage and offline interfaces the site must never use (blueprint section 8.5).
STORAGE = re.compile(
    r"localStorage|sessionStorage|indexedDB|document\.cookie|serviceWorker|caches\.\w+\("
)


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    need_node_modules()
    out = tmp_path_factory.mktemp("build")
    build_site.build(out, offline_style=True)
    return out


@pytest.fixture(scope="module")
def live(tmp_path_factory) -> Path:
    need_node_modules()
    out = tmp_path_factory.mktemp("live")
    build_site.build(out)
    return out


class Page(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []
        self.data: dict[str, str] = {}
        self._in: list[str] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self._in.append(tag)

    def handle_endtag(self, tag):
        if tag in self._in:
            self._in.remove(tag)

    def handle_data(self, data):
        if "script" in self._in:
            self.data["script"] = self.data.get("script", "") + data
        if "style" in self._in:
            self.data["style"] = self.data.get("style", "") + data

    def all(self, tag: str) -> list[dict]:
        return [attrs for name, attrs in self.tags if name == tag]


def pages(out: Path):
    for path in [*PAGE_PATHS, "404.html"]:
        file = out / path if path.endswith(".html") else out / path / "index.html"
        yield path, file.read_text(encoding="utf-8")


def _words(text: str) -> str:
    return " ".join(text.replace(">", " ").split())


def test_every_page_has_the_required_parts(built):
    for path, html in pages(built):
        page = Page(html)
        assert '<html lang="en-GB">' in html, path
        assert len(page.all("h1")) == 1, path
        for landmark in ("header", "main", "footer", "nav"):
            assert page.all(landmark), f"{path} has no {landmark}"
        metas = {m.get("http-equiv") or m.get("name"): m.get("content") for m in page.all("meta")}
        assert metas["Content-Security-Policy"] == build_site.csp(None), path
        assert metas["referrer"] == "strict-origin", path
        assert page.all("a")[0]["href"].startswith("#"), f"{path}: skip link is not first"
        assert build_site.DISCLAIMER.replace('"', "&#34;") in html, path
        hrefs = [a.get("href", "") for a in page.all("a")]
        for link in FOOTER_LINKS:
            assert any(h.endswith(link) for h in hrefs), f"{path} has no link to {link}"


def test_no_inline_scripts_or_styles(built):
    for path, html in pages(built):
        page = Page(html)
        assert "script" not in page.data, f"{path} has an inline script"
        assert "style" not in page.data, f"{path} has an inline style element"
        assert not any("style" in attrs for _, attrs in page.tags), f"{path}: style attribute"
        for script in page.all("script"):
            assert script.get("src") and script.get("type") == "module", path


def test_links_inside_the_site_point_at_pages_that_exist(built):
    for path, html in pages(built):
        if path == "404.html":
            continue
        folder = built / path
        for tag in Page(html).tags:
            href = tag[1].get("href") or tag[1].get("src")
            if not href or href.startswith(("#", "http")):
                continue
            target = (folder / href).resolve()
            if target.is_dir():
                target = target / "index.html"
            assert target.exists(), f"{path} links to {href}, which is missing"


def test_the_live_build_allows_only_openfreemap(live):
    config = json.loads((live / "assets" / "config.json").read_text())
    assert config["origins"] == [build_site.TILE_HOST]
    assert config["style"].startswith(build_site.TILE_HOST)
    metas = Page((live / "index.html").read_text()).all("meta")
    assert {
        "http-equiv": "Content-Security-Policy",
        "content": build_site.csp(build_site.TILE_HOST),
    } in metas
    hosts = set(re.findall(r"https://[^\s;'\"]+", build_site.csp(build_site.TILE_HOST)))
    assert hosts == {build_site.TILE_HOST}


def test_the_offline_build_contacts_no_outside_host(built):
    config = json.loads((built / "assets" / "config.json").read_text())
    assert config["origins"] == []
    assert not config["style"].startswith("http")
    assert (built / "assets" / config["style"]).exists()
    assert (built / "assets" / config["darkStyle"]).exists()


def test_text_is_escaped(built):
    env = build_site.environment()
    for name in env.list_templates():
        assert env.get_template(name).environment.autoescape is not False
    html = env.from_string("<p>{{ name }}</p>").render(name="<script>alert(1)</script>")
    assert html == "<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>"


def test_maplibre_and_its_licences_are_served_from_the_site(built):
    vendor = built / "vendor" / "maplibre-gl"
    for name in [*build_site.MAPLIBRE_FILES, "LICENSE.txt", "THIRD_PARTY_NOTICES.txt"]:
        assert (vendor / name).stat().st_size > 0, name


def test_maplibre_needs_no_file_that_is_not_copied(built):
    main = (built / "vendor" / "maplibre-gl" / "maplibre-gl.mjs").read_text(encoding="utf-8")
    needed = set(re.findall(r"maplibre-gl-[a-z-]+\.mjs", main)) - {"maplibre-gl-worker-dev.mjs"}
    assert needed <= set(build_site.MAPLIBRE_FILES)


def test_no_storage_interfaces_in_site_or_maplibre_code(built):
    """Blueprint 8.3 and 8.5: repeat after each MapLibre update (this test does)."""
    files = [*(built / "assets").rglob("*.js"), *(built / "vendor").rglob("*.mjs")]
    assert files
    for file in files:
        found = STORAGE.findall(file.read_text(encoding="utf-8"))
        assert not found, f"{file.relative_to(built)} mentions {sorted(set(found))}"


def test_sitemap_lists_every_page(built):
    sitemap = (built / "sitemap.xml").read_text()
    for path in PAGE_PATHS:
        assert f"<loc>{build_site.SITE_URL}{path}</loc>" in sitemap


def test_404_links_from_the_site_root(built):
    html = (built / "404.html").read_text()
    assert f'href="{build_site.BASE_PATH}assets/app.css"' in html


def test_refuses_to_build_into_the_site_folder():
    with pytest.raises(build_site.BuildError):
        build_site.build(build_site.SITE)
    with pytest.raises(build_site.BuildError):
        build_site.build(build_site.SITE / "templates")


def test_disclaimer_is_the_same_everywhere():
    expected = _words(build_site.DISCLAIMER)
    for name in ("README.md", "DISCLAIMER.md"):
        assert expected in _words((ROOT / name).read_text(encoding="utf-8")), name


def test_security_txt_has_more_than_30_days_left():
    text = (ROOT / "site" / ".well-known" / "security.txt").read_text(encoding="utf-8")
    expires = datetime.fromisoformat(re.search(r"^Expires: (.+)$", text, re.M).group(1))
    now = datetime.now(UTC)
    assert expires - now > timedelta(days=30), "renew Expires in security.txt"
    assert expires - now < timedelta(days=366), "Expires must be less than a year away"


def test_data_licence_is_odbl_everywhere(built):
    page = (built / "data-licences" / "index.html").read_text(encoding="utf-8")
    assert f'href="{build_site.DATA_LICENCE_URL}"' in page
    assert "ODbL" in page
    for name in ("README.md", "DATA_LICENCES.md", "data/LICENCE.md"):
        assert "ODbL" in (ROOT / name).read_text(encoding="utf-8"), name

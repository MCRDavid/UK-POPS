"""Tests for pipeline.build_site and the site's static files (blueprint task 3)."""

import csv
import io
import json
import re
import shutil
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest
from site_helpers import need_node_modules

from pipeline import build_site, osm_details
from schema.models import Feature

ROOT = build_site.ROOT
FIXTURES = Path(__file__).parent / "fixtures" / "data"
# Every page made from templates, plus the space and council pages of the fixtures.
PAGE_PATHS = [
    *(path for _, path, _, _ in build_site.PAGES),
    "spaces/example/example-square/",
    "spaces/example/example-walk/",
    "spaces/example/example-gardens/",
    "spaces/example/example-cafe-terrace/",
    "spaces/sample/sample-yard/",
    "councils/example/",
    "councils/sample/",
]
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
    build_site.build(out, offline_style=True, data=FIXTURES)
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


# Facts for search engines. Browsers treat this type as data and never run it.
DATA_BLOCK = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def test_no_inline_scripts_or_styles(built):
    for path, html in pages(built):
        page = Page(DATA_BLOCK.sub("", html))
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
            target = (folder / href.split("#")[0].split("?")[0]).resolve()
            if target.is_dir():
                target = target / "index.html"
            assert target.exists(), f"{path} links to {href}, which is missing"


def test_an_update_cannot_mix_with_files_a_browser_kept(built, tmp_path):
    """Every page and script asks for its files with the same fingerprint, and it changes
    when any of them does."""
    code = build_site.fingerprint(built)
    loaded = re.compile(r'"[^"]*?(?:assets|vendor|data)/[^"]*?\.(?:css|js|json|geojson)(\?[^"]*)?"')
    seen = 0
    for path, html in pages(built):
        # Links to downloads, and facts that name them, are not loaded by the page.
        head = re.sub(r"<a [^>]*>", "", DATA_BLOCK.sub("", html))
        for match in loaded.finditer(head):
            assert match.group(1) == f"?v={code}", f"{path}: {match.group(0)}"
            seen += 1
    assert seen > len(PAGE_PATHS)
    for script in (built / "assets" / "js").glob("*.js"):
        for used in re.findall(r'"(\.\.?/[^"]+js[^"]*)"', script.read_text(encoding="utf-8")):
            assert used.endswith(f"?v={code}"), f"{script.name} imports {used}"
    copy = tmp_path / "site"
    shutil.copytree(built, copy)
    with (copy / "assets" / "app.css").open("a", encoding="utf-8") as styles:
        styles.write("p { color: red; }")
    assert build_site.fingerprint(copy) != code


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


def test_sitemap_says_when_the_facts_on_a_page_were_last_reviewed(built):
    sitemap = (built / "sitemap.xml").read_text()
    for path, day in (
        ("", "2026-12-13"),
        ("spaces/example/example-walk/", "2026-12-01"),
        ("councils/sample/", "2026-12-13"),
    ):
        assert f"<loc>{build_site.SITE_URL}{path}</loc><lastmod>{day}</lastmod>" in sitemap, path
    assert f"<loc>{build_site.SITE_URL}privacy/</loc></url>" in sitemap


def _head(html: str) -> tuple[str, dict, list[str]]:
    """A page's title, its named meta tags and its canonical addresses."""
    page = Page(html)
    title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
    metas = {m["name"]: m["content"] for m in page.all("meta") if "name" in m}
    return title, metas, [k["href"] for k in page.all("link") if k.get("rel") == "canonical"]


def test_search_engines_get_one_address_title_and_description_for_each_page(live):
    titles, descriptions = set(), set()
    files = sorted(live.rglob("index.html"))
    for file in files:
        title, metas, canonical = _head(file.read_text(encoding="utf-8"))
        path = file.parent.relative_to(live).as_posix()
        address = build_site.SITE_URL + ("" if path == "." else f"{path}/")
        assert canonical == [address], path
        assert "robots" not in metas, path
        titles.add(title)
        descriptions.add(metas["description"])
    assert len(files) == len(titles) == len(descriptions)


def test_the_missing_page_is_kept_out_of_search_results(built):
    _, metas, canonical = _head((built / "404.html").read_text(encoding="utf-8"))
    assert metas["robots"] == "noindex"
    assert canonical == []


def test_search_titles_and_descriptions():
    assert build_site.search_title("Example Square", "Salford") == "Example Square, Salford"
    assert build_site.search_title("Salford Example Square", "Salford") == "Salford Example Square"
    short = "A square by the river. It opened in 2020. " + "It is a long story. " * 8
    found = build_site.search_description(short.strip())
    assert found.startswith("A square by the river. It opened in 2020. It is a long story.")
    assert found.endswith("story.") and len(found) <= build_site.SEARCH_LENGTH
    long = f"{'Long words ' * 30}end. Another sentence."
    assert build_site.search_description(long) == build_site.intro(long)


def test_facts_for_search_engines(built):
    found = {path: DATA_BLOCK.findall(html) for path, html in pages(built)}
    with_facts = {path for path, blocks in found.items() if blocks}
    assert with_facts == {"data/", *(p for p in PAGE_PATHS if re.match(r"(spaces|councils)/.", p))}
    trail = json.loads(found["spaces/sample/sample-yard/"][0])
    assert trail["@type"] == "BreadcrumbList"
    assert [
        step["item"].removeprefix(build_site.SITE_URL) for step in trail["itemListElement"]
    ] == [
        "spaces/",
        "councils/sample/",
        "spaces/sample/sample-yard/",
    ]
    facts, shapes = json.loads(found["data/"][0])["@graph"]
    assert facts["license"] == build_site.DATA_LICENCE_URL
    assert shapes["license"] == build_site.OSM_LICENCE_URL
    for dataset in (facts, shapes):
        assert 50 <= len(dataset["description"]) <= 5000  # Google's limits
        for file in dataset["distribution"]:
            assert (built / file["contentUrl"].removeprefix(build_site.SITE_URL)).exists()


def test_facts_for_search_engines_cannot_end_their_block():
    env = build_site.environment()
    html = env.from_string("{{ facts | tojson }}").render(facts={"name": "</script><b>"})
    assert "<" not in html and json.loads(html) == {"name": "</script><b>"}


def test_the_google_verification_tag_is_only_on_the_home_page(tmp_path, monkeypatch):
    need_node_modules()
    monkeypatch.setattr(build_site, "GOOGLE_SITE_VERIFICATION", "example-code")
    build_site.build(tmp_path, offline_style=True, data=FIXTURES)
    with_tag = [
        path
        for path, html in pages(tmp_path)
        if _head(html)[1].get("google-site-verification") == "example-code"
    ]
    assert with_tag == [""]


def test_404_links_from_the_site_root(built):
    html = (built / "404.html").read_text()
    assert f'href="{build_site.BASE_PATH}assets/app.css?v=' in html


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


def test_both_data_licences_are_named_everywhere(built):
    for page in ("data-licences", "data"):
        html = (built / page / "index.html").read_text(encoding="utf-8")
        assert f'href="{build_site.DATA_LICENCE_URL}"' in html, page
        assert f'href="{build_site.OSM_LICENCE_URL}"' in html, page
    for name in ("README.md", "DATA_LICENCES.md", "data/LICENCE.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "CC BY-NC 4.0" in text and "ODbL" in text, name


def test_every_space_and_council_has_a_page(built):
    sitemap = (built / "sitemap.xml").read_text()
    for path in PAGE_PATHS:
        assert (built / path / "index.html").exists(), path
        assert f"<loc>{build_site.SITE_URL}{path}</loc>" in sitemap, path


def test_geojson_has_one_point_per_space_and_the_licence(built):
    data = json.loads((built / "data" / "spaces.geojson").read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["licence_url"] == build_site.DATA_LICENCE_URL
    features = {feature["id"]: feature for feature in data["features"]}
    assert len(features) == 5
    square = features["example/example-square"]
    assert square["geometry"] == {"type": "Point", "coordinates": [-2.24, 53.48]}
    assert square["properties"]["marker"] == "secured-private"
    assert square["properties"]["owner_label"] == "Private owner, confirmed by a document"
    # Placed from OpenStreetMap: no point among our facts, only the element it came from.
    assert features["example/example-gardens"]["geometry"] is None
    gardens = features["example/example-gardens"]["properties"]
    assert gardens["osm_point"] == "node/1"
    assert gardens["marker"] == "secured-likely_private-hollow"
    assert gardens["owner_group"] == "likely_private"
    assert gardens["ownership_how_known"] == "applicant"
    assert features["example/example-cafe-terrace"]["properties"]["marker"] == "customers-private"
    yard = features["sample/sample-yard"]["properties"]
    assert yard["basis_group"] == "open"
    assert yard["marker"] == "open-public"
    walk = features["example/example-walk"]["properties"]
    assert walk["marker"] == "unknown-unknown"
    assert walk["owner_label"] == "Owner not yet known"
    assert features["example/example-walk"]["properties"]["access_basis_label"] == (
        "Not yet confirmed"
    )


def test_csv_has_a_row_per_space(built):
    rows = list(csv.DictReader(io.StringIO((built / "data" / "spaces.csv").read_text())))
    assert [row["id"] for row in rows] == [
        "example/example-cafe-terrace",
        "example/example-gardens",
        "example/example-walk",
        "example/example-square",
        "sample/sample-yard",
    ]
    assert rows[3]["longitude"] == "-2.24"
    assert rows[3]["page"] == build_site.SITE_URL + "spaces/example/example-square/"


@pytest.mark.parametrize("value", ["=SUM(A1)", "+1", "-1", "@cmd", "\tx"])
def test_csv_text_cannot_start_a_formula(value):
    assert build_site.spreadsheet_safe(value) == "'" + value
    assert build_site.spreadsheet_safe("Example Square") == "Example Square"


def test_every_marker_is_written(built):
    names = build_site.marker_names()
    assert len(names) == len(build_site.BASIS_GROUPS) * len(build_site.OWNER_GROUPS) * 3
    for name in names:
        svg = (built / "assets" / "markers" / f"{name}.svg").read_text()
        owner = name.split("-")[1]
        group = build_site.OWNER_GROUPS[owner]
        assert svg.startswith("<svg") and group["colour"] in svg
        assert f">{group['letter']}</text>" in svg


def test_every_ownership_type_has_a_group():
    from schema.models import APPLICANT_TYPES, Ownership

    types = Ownership.model_fields["type"].annotation.__args__
    for ownership_type in types:
        sources = [] if ownership_type == "unknown" else ["s1"]
        assert build_site.owner_group(Ownership(type=ownership_type, sources=sources))
    for ownership_type in APPLICANT_TYPES:
        ownership = Ownership(type=ownership_type, how_known="applicant", sources=["s1"])
        assert build_site.owner_group(ownership).startswith("likely_")


def test_a_likely_owner_is_explained_on_its_page(built):
    html = (built / "spaces" / "example" / "example-gardens" / "index.html").read_text()
    assert "Likely private: the planning applicant is not a public body" in html
    assert "An applicant does not have to own the land" in html


def test_land_registry_use_carries_its_attribution(built):
    html = (built / "spaces" / "sample" / "sample-yard" / "index.html").read_text()
    assert "Information produced by HM Land Registry. © Crown copyright 2026." in html
    licences = (built / "data-licences" / "index.html").read_text(encoding="utf-8")
    assert "Information produced by HM Land Registry" in licences


def test_the_legend_names_every_symbol_in_words(built):
    html = (built / "index.html").read_text(encoding="utf-8").replace("&#39;", "'")
    for group in build_site.BASIS_GROUPS.values():
        assert f"{group['shape'].capitalize()}: {group['label']}" in html
    for group in build_site.OWNER_GROUPS.values():
        letter = "Small letter" if group.get("applicant") else "Letter"
        assert f"{letter} {group['letter']}: {group['label']}" in html
    for words in ("Filled: open", "Pale with a solid edge", "White with a dashed edge"):
        assert words in html


def test_the_index_holds_what_the_map_and_the_filters_need(built):
    index = json.loads((built / "assets" / "space-index.json").read_text(encoding="utf-8"))
    by_id = {entry["id"]: entry for entry in index["spaces"]}
    assert len(by_id) == 5
    terrace = by_id["example/example-cafe-terrace"]
    assert (terrace["basis"], terrace["basis_group"]) == ("customers_only", "customers")
    assert terrace["level"] == "raised"
    assert terrace["free"] == "no"
    assert terrace["owner"] == "private"
    assert by_id["sample/sample-yard"]["owner"] == "public"
    assert by_id["example/example-walk"]["owner"] == "unknown"
    gardens = by_id["example/example-gardens"]
    assert gardens["status_group"] == "not_yet"
    assert "Example Sky Park" in gardens["also"]
    # Every code has its words.
    for entry in index["spaces"]:
        for key in ("council", "type", "status", "basis", "owner"):
            assert index["labels"][key][entry[key]], (entry["id"], key)
        assert (built / entry["page"] / "index.html").exists()
        assert (built / "assets" / "markers" / f"{entry['marker']}.svg").exists()
    for groups in index["sets"]["owner"].values():
        assert set(groups) <= set(build_site.OWNER_GROUPS)


def test_the_index_holds_no_openstreetmap_points(built):
    # Our facts are CC BY-NC 4.0 and OpenStreetMap's points ODbL 1.0, so they stay apart.
    index = json.loads((built / "assets" / "space-index.json").read_text(encoding="utf-8"))
    by_id = {entry["id"]: entry for entry in index["spaces"]}
    assert "point" not in by_id["example/example-gardens"]
    assert by_id["example/example-square"]["point"] == [-2.24, 53.48]


def test_the_list_has_every_space_in_the_index(built):
    index = json.loads((built / "assets" / "space-index.json").read_text(encoding="utf-8"))
    items = [
        attrs["data-id"]
        for tag, attrs in Page((built / "spaces" / "index.html").read_text()).tags
        if tag == "li" and "data-id" in attrs
    ]
    assert sorted(items) == sorted(entry["id"] for entry in index["spaces"])


def test_the_map_page_has_its_parts_in_order(built):
    html = (built / "index.html").read_text(encoding="utf-8")
    order = [
        'id="filters"',
        '<details class="map-key"',
        'id="map"',
        'id="results"',
        "about-heading",
    ]
    places = [html.index(part) for part in order]
    assert places == sorted(places)
    assert 'data-index="./assets/space-index.json?v=' in html
    # The list starts with the open spaces nearest the middle; the full one has its own page.
    first = re.findall(r'data-id="([^"]+)"', html)
    assert first[0] == "example/example-square" and len(first) <= build_site.FIRST_LIST
    assert "All 5 spaces" in html
    assert 'data-value="open" aria-pressed="false">Open <span data-count>4</span>' in html


def test_filters_that_could_change_nothing_are_left_out(built):
    choices = build_site.filter_choices([])
    assert not choices["customers"] and not choices["free"] and choices["levels"] == []
    spaces = build_site.validate(FIXTURES).spaces.values()
    assert build_site.filter_choices(list(spaces))["customers"] is True
    without = [space for space in spaces if space.access.basis != "customers_only"]
    assert build_site.filter_choices(without)["customers"] is False
    html = (built / "spaces" / "index.html").read_text(encoding="utf-8")
    assert 'id="filter-hide-customers"' in html and 'id="filter-free"' in html


@pytest.mark.parametrize(
    ("name", "short"),
    [
        ("Bolton Metropolitan Borough Council", "Bolton"),
        ("Manchester City Council", "Manchester"),
        ("Example Council", "Example"),
        ("City of London Corporation", "City of London Corporation"),
    ],
)
def test_short_council_names(name, short):
    assert build_site.council_short(name) == short


def test_the_first_sentence_introduces_a_space():
    intro = build_site.intro
    assert intro("A square by St. Peter's Church. It opened in 2020.") == (
        "A square by St. Peter's Church."
    )
    assert intro("A park of 6.5 acres. More follows.") == "A park of 6.5 acres."
    assert intro("One sentence only") == "One sentence only."
    long = intro("A square " + "with trees " * 40 + "and more.")
    assert len(long) <= build_site.INTRO_LENGTH + 3 and long.endswith("trees...")


def test_every_label_colour_is_in_the_style_sheet(built):
    css = (build_site.SITE / "assets" / "app.css").read_text()
    for key, group in build_site.OWNER_GROUPS.items():
        rule = css.split(f".tag-owner-{key}")[1].split("}")[0]
        assert group["colour"] in rule, key
    for name in [*build_site.BASIS_GROUPS, *(f"status-{k}" for k in build_site.STATUS_GROUPS)]:
        assert f".tag-{name}" in css, name


def test_space_page_shows_sources_dates_and_the_out_of_date_note(built):
    html = (built / "spaces" / "example" / "example-gardens" / "index.html").read_text()
    assert "Condition 12" in html
    assert 'href="https://example.invalid/planning/EX-0001-2025"' in html
    assert "15 January 2024" in html and "may be out of date" in html
    square = (built / "spaces" / "example" / "example-square" / "index.html").read_text()
    assert "may be out of date" not in square
    assert "December 2026" in square  # the site visit, by month only


def space_html(built, space_id):
    return (built / "spaces" / space_id / "index.html").read_text(encoding="utf-8")


def test_space_page_starts_with_the_answers_and_numbers_its_sources(built):
    html = space_html(built, "example/example-square")
    glance = html.split('<dl class="glance">')[1].split("</dl>")[0]
    for text in (
        "Yes, as far as the sources show.",
        "07:00 to 23:00 every day.",
        "Public access secured by a planning agreement.",
        "Example Estate Management Ltd.",
        "<li>Seating: Benches along the north side</li>",
        "<li>Art</li>",
        "What is there",
    ):
        assert text in glance, text
    assert '<a class="ref" href="#source-s2"><span class="visually-hidden">Source </span>2</a>' in (
        glance
    )
    assert 'id="source-s2"' in html
    assert 'href="../../../?space=example/example-square"' in html
    assert "destination=53.48000%2C-2.24000" in html
    walk = space_html(built, "example/example-walk")
    assert "Partly. Steps at the west end; a ramp at the east end." in walk
    assert "Above ground level" in walk or build_site.LEVEL_LABELS["elevated"] in walk


def test_what_keeps_a_space_open_cites_only_what_can_prove_it(built):
    rows = space_html(built, "example/example-square").split('<dl class="glance">')[1]
    row = {part.split("</dt>")[0]: part for part in rows.split("</dl>")[0].split("<dt>")[1:]}
    # The sign gives the hours. Only the agreement can say what keeps the space open.
    assert "#source-s1" in row["Hours"] and "#source-s2" in row["Hours"]
    assert "#source-s1" in row["What keeps it open"]
    assert "#source-s2" not in row["What keeps it open"]


@pytest.mark.parametrize(
    "kind, note, planned, text",
    [
        ("play", "Play area with sensory equipment", False, "Play area with sensory equipment"),
        ("seating", "benches", False, "Seating: Benches"),
        ("planting", "A lawn and 16 new trees", False, "A lawn and 16 new trees"),
        ("water", "Beside the canal", False, "Water: Beside the canal"),
        ("lighting", None, False, "Lighting"),
        ("lighting", "Planned, not built yet", True, "Lighting"),
        ("lighting", "Planned, not built yet", False, "Lighting: Planned, not built yet"),
        ("play", "Planned: natural play along the paths", True, "Natural play along the paths"),
        ("seating", "As planned in 2014", True, "Seating: As planned in 2014"),
        ("seating", "Two seats (planned)", True, "Two seats"),
    ],
)
def test_what_is_there_does_not_repeat_itself(kind, note, planned, text):
    feature = Feature(kind=kind, note=note, source="s1")
    assert build_site.feature_text(feature, planned) == text


def test_a_source_shared_by_everything_in_a_space_is_cited_once(built):
    glance = space_html(built, "example/example-square").split('<dl class="glance">')[1]
    row = glance.split("What is there")[1].split("</div>")[0]
    assert row.count("#source-s2") == 1


def test_space_page_says_once_what_is_not_known(built):
    walk = space_html(built, "example/example-walk")
    assert "<strong>Not yet known:</strong> who owns it, what keeps it open, " in walk
    assert "its opening hours, who looks after it." in walk
    square = space_html(built, "example/example-square")
    assert "<strong>Not yet known:</strong> whether it is step-free." in square
    assert "Not known." not in square


def test_a_step_free_note_shows_when_the_answer_is_not_known(built):
    html = space_html(built, "example/example-square")
    glance = html.split('<dl class="glance">')[1].split("</dl>")[0]
    assert "Step-free access" in glance
    assert "The 2019 plans show a ramp. Not checked on site." in glance


def test_a_planned_space_has_no_directions_or_missing_hours():
    space = build_site.validate(FIXTURES).spaces["example/example-walk"]
    planned = space.model_copy(update={"status": "approved"})
    assert build_site.not_yet_known(planned) == ["who owns it", "what keeps it open"]
    assert "may not be built" in build_site.visit_answer(planned)


def test_rules_for_a_council_area_show_on_its_page_and_its_spaces(built):
    council = (built / "councils" / "example" / "index.html").read_text(encoding="utf-8")
    space = space_html(built, "example/example-walk")
    for html in (council, space):
        assert "Keep dogs on a lead on roads." in html
        assert 'href="https://example.invalid/council/dogs"' in html
        assert "in force until 1 October 2029" in html
    assert "Rules across Example: dogs" in space
    assert "Rules across" not in space_html(built, "sample/sample-yard")


def test_nearby_spaces_and_distances(built):
    assert build_site.about_distance(20) == "less than 100 metres"
    assert build_site.about_distance(212) == "about 200 metres"
    assert build_site.about_distance(990) == "about 1 kilometre"
    html = space_html(built, "example/example-square")
    assert "Close by" in html and "About 150 metres away" in html


def test_the_about_page_explains_every_label_and_counts_the_facts(built):
    html = (built / "about" / "index.html").read_text(encoding="utf-8")
    assert set(build_site.BASIS_MEANINGS) == set(build_site.BASIS_LABELS)
    for basis, label in build_site.BASIS_LABELS.items():
        assert label.replace("'", "&#39;") in html, basis
        assert build_site.BASIS_MEANINGS[basis].replace("'", "&#39;") in html, basis
    facts = dict(build_site.facts_known(list(build_site.validate(FIXTURES).spaces.values())))
    assert facts["Whether it is open, planned or closed"] == 5
    assert facts["Whether it is step-free"] == 2
    assert facts["Its outline on the map"] == 2
    walk = space_html(built, "example/example-walk")
    assert 'href="../../../about/#words"' in walk and 'id="words"' in html


def test_a_council_page_links_to_its_parts(built):
    html = (built / "councils" / "example" / "index.html").read_text(encoding="utf-8")
    for part in ("open", "not_yet", "rules", "documents"):
        assert f'href="#{part}"' in html and f'id="{part}"' in html, part


def test_where_a_space_is_in_words_and_in_the_search(built):
    square = space_html(built, "example/example-square")
    assert (
        "Near EX1 1EX, in Example Central ward. The nearest stop is Example Cross tram stop, "
        "about 250 metres away."
    ) in square
    index = json.loads((built / "assets" / "space-index.json").read_text(encoding="utf-8"))
    near = {space["id"]: space.get("near") for space in index["spaces"]}
    assert near["example/example-square"] == "EX1 1EX Example Central Example Cross"
    # Looked up for a point the walk no longer has.
    assert near["example/example-walk"] is None
    assert "Moved Since" not in space_html(built, "example/example-walk")


def test_a_summary_becomes_short_paragraphs_with_no_words_changed():
    summary = "A square by St. Peter's Church. " + "It has seats and trees. " * 20 + "The end."
    parts = build_site.paragraphs(summary)
    assert len(parts) > 1 and all(len(p) <= build_site.PARAGRAPH_LENGTH for p in parts)
    assert " ".join(parts) == summary


def test_text_from_data_is_escaped_in_pages(tmp_path):
    need_node_modules()
    data = tmp_path / "data"
    shutil.copytree(FIXTURES, data)
    path = data / "spaces" / "example" / "example-walk.yaml"
    path.write_text(
        path.read_text().replace("name: Example Riverside Walk", 'name: Walk "A" & B'),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    build_site.build(out, offline_style=True, data=data)
    assert ">Walk &#34;A&#34; &amp; B</a>" in (out / "spaces" / "index.html").read_text()
    page = (out / "spaces" / "example" / "example-walk" / "index.html").read_text()
    assert "<h1>Walk &#34;A&#34; &amp; B</h1>" in page


def test_a_data_problem_stops_the_build(tmp_path):
    need_node_modules()
    data = tmp_path / "data"
    shutil.copytree(FIXTURES, data)
    (data / "spaces" / "example" / "broken.yaml").write_text("id: [unclosed\n")
    with pytest.raises(build_site.BuildError, match="data has problems"):
        build_site.build(tmp_path / "out", offline_style=True, data=data)


def test_long_dates():
    assert build_site.long_date("2026-12") == "December 2026"
    assert build_site.long_date("2026-12-03") == "3 December 2026"


def test_space_page_links_to_the_correction_form_for_that_space(built):
    html = (built / "spaces" / "example" / "example-square" / "index.html").read_text()
    link = build_site.correction_link(
        build_site.SITE_URL + "spaces/example/example-square/", "Example Square"
    )
    assert f'href="{link.replace("&", "&amp;")}"' in html


def test_osm_geometry_holds_openstreetmap_points_and_outlines_only(built):
    data = json.loads((built / "data" / "osm-geometry.geojson").read_text(encoding="utf-8"))
    assert data["licence_url"] == build_site.OSM_LICENCE_URL
    assert "© OpenStreetMap contributors" in data["attribution"]
    features = {feature["id"]: feature for feature in data["features"]}
    assert set(features) == {
        "point:example/example-gardens",
        "outline:example/example-square",
        "outline:example/example-walk",
    }
    point = features["point:example/example-gardens"]
    assert point["geometry"] == {"type": "Point", "coordinates": [-2.242, 53.4815]}
    assert point["properties"] == {
        "id": "example/example-gardens",
        "kind": "point",
        "osm": ["node/1"],
    }
    square = features["outline:example/example-square"]
    assert square["geometry"]["type"] == "MultiPolygon"
    assert square["properties"] == {
        "id": "example/example-square",
        "kind": "outline",
        "osm": ["way/1", "way/2"],
        "from": "OpenStreetMap",
        "shows": ["lit", "steps", "seats"],
    }
    walk = features["outline:example/example-walk"]["properties"]
    assert walk["from"] == "Drawn by hand from a visit"
    assert "shows" not in walk  # looked up for an outline that has changed since
    points = json.loads((built / "data" / "spaces.geojson").read_text(encoding="utf-8"))
    has = {f["id"]: f["properties"]["has_outline"] for f in points["features"]}
    assert has["example/example-square"] is True and has["example/example-gardens"] is False


def test_space_page_says_what_openstreetmap_shows_with_its_credit(built):
    glance = (
        space_html(built, "example/example-square")
        .split('<dl class="glance">')[1]
        .split("</dl>")[0]
    )
    row = glance.split("<dt>On OpenStreetMap</dt>")[1]
    assert "Most paths lit, steps, benches. Volunteers mapped these." in row
    assert "© OpenStreetMap contributors</a>, read 24 December 2026." in row
    assert "On OpenStreetMap" not in space_html(built, "example/example-walk")
    for file in ("assets/space-index.json", "data/spaces.geojson", "data/spaces.csv"):
        assert "most paths lit" not in (built / file).read_text(encoding="utf-8").lower()


def test_every_kind_of_mapped_thing_has_words():
    assert set(build_site.MAPPED_LABELS) == set(osm_details.KINDS)
    assert build_site.mapped_there(None) == build_site.mapped_there({"shows": []}) == ""


def test_csv_leaves_openstreetmap_points_out(built):
    rows = {
        r["id"]: r for r in csv.DictReader(io.StringIO((built / "data" / "spaces.csv").read_text()))
    }
    assert rows["example/example-gardens"]["longitude"] == ""
    assert rows["example/example-gardens"]["osm_point"] == "node/1"
    assert rows["example/example-square"]["longitude"] == "-2.24"


def test_space_page_credits_a_point_from_openstreetmap(built):
    html = (built / "spaces/example/example-gardens/index.html").read_text(encoding="utf-8")
    assert 'href="https://www.openstreetmap.org/node/1"' in html
    assert "Latitude 53.48150, longitude -2.24200" in html


def test_csv_says_which_spaces_have_an_outline(built):
    rows = list(csv.DictReader(io.StringIO((built / "data" / "spaces.csv").read_text())))
    assert {row["id"]: row["has_outline"] for row in rows}["example/example-square"] == "yes"
    assert {row["id"]: row["has_outline"] for row in rows}["sample/sample-yard"] == "no"


def test_the_map_config_gives_outline_colours_and_the_key_has_an_area(built):
    config = json.loads((built / "assets" / "config.json").read_text())
    assert config["outlines"]["colours"] == {
        key: group["colour"] for key, group in build_site.OWNER_GROUPS.items()
    }
    assert 0 < config["outlines"]["fillOpacity"] < 1
    assert set(config["outlines"]["darkColours"]) == set(config["outlines"]["colours"])
    for name in ("area", "area-hollow", "dots"):
        assert (built / "assets" / "markers" / f"{name}.svg").read_text().startswith("<svg")
    html = (built / "index.html").read_text(encoding="utf-8")
    assert 'data-osm="./data/osm-geometry.geojson?v=' in html
    assert "A shaded area or thick line in the owner" in html


def test_space_pages_say_how_the_outline_was_drawn(built):
    square = (built / "spaces/example/example-square/index.html").read_text(encoding="utf-8")
    assert 'href="https://www.openstreetmap.org/way/1"' in square
    assert "© OpenStreetMap contributors" in square
    walk = (built / "spaces/example/example-walk/index.html").read_text(encoding="utf-8")
    assert "never traced from a council plan" in walk
    yard = (built / "spaces/sample/sample-yard/index.html").read_text(encoding="utf-8")
    assert "the map shows only the point" in yard


def test_every_file_the_deploy_checks_is_built(live):
    # A renamed file once broke the deploy (PR 28); this keeps the check in step.
    workflow = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
    block = workflow.split("for file in ", 1)[1].split("; do", 1)[0]
    files = block.replace("\\", " ").split()
    assert "data/osm-geometry.geojson" in files
    for name in files:
        assert (live / name).is_file() and (live / name).stat().st_size, name

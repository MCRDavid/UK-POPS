"""Build the website into a separate folder (blueprint task 3).

    npm ci                                              # installs MapLibre
    uv run python -m pipeline.build_site --out build

renders the Jinja2 templates in site/templates (autoescaping on, so any text from data is
shown as text, never as markup), copies site/assets and site/.well-known, adds MapLibre GL
JS from node_modules with its licence and the notices of the packages it bundles, and
writes assets/config.json and sitemap.xml. The committed site/ folder is never written to.

--offline-style points the map at a plain local style instead of OpenFreeMap. Tests and
CI use it, because OpenFreeMap's terms forbid automated collection and tests must never
contact an outside host.
"""

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
TEMPLATES = SITE / "templates"
NODE_MODULES = ROOT / "node_modules"

SITE_NAME = "UK-POPS"
# Expected address (blueprint section 6.5); confirmed after the first deploy.
SITE_URL = "https://mcrdavid.github.io/UK-POPS/"
BASE_PATH = urlsplit(SITE_URL).path
REPOSITORY_URL = "https://github.com/MCRDavid/UK-POPS"
# GitHub issue forms in .github/ISSUE_TEMPLATE (blueprint section 6.6). A form opens at
# issues/new?template=<file name>; other query keys fill the form field with that id
# (GitHub's "Creating an issue" and "Syntax for GitHub's form schema" pages, read
# 13 December 2026). tests/test_issue_forms.py checks the files and field ids exist.
ISSUE_FORM_URL = f"{REPOSITORY_URL}/issues/new?template="
CORRECTION_FORM = f"{ISSUE_FORM_URL}correction.yml"
SUGGESTION_FORM = f"{ISSUE_FORM_URL}suggest-a-space.yml"
PRIVACY_FORM = f"{ISSUE_FORM_URL}privacy.yml"
OTHER_FORM = f"{ISSUE_FORM_URL}other.yml"
DESCRIPTION = (
    "A free, open map and directory of privately owned public spaces in the UK, "
    "starting with Manchester and Salford."
)
# Blueprint section 9.7. README.md and DISCLAIMER.md carry the same words (a test checks).
DISCLAIMER = (
    "UK-POPS is a personal, experimental project for learning about AI tools. Much of its "
    "code and text is written with an AI assistant, and it will contain mistakes. It says "
    "what published documents say about public access to privately owned spaces; it is "
    'not legal advice. Everything is provided "as is", with no warranty. Always follow '
    "the signs and rules on site."
)
PRIVACY_UPDATED = "13 December 2026"
# Decision D1 (ADR 0003). Address from Open Data Commons' summary page, 13 December 2026.
DATA_LICENCE_URL = "https://opendatacommons.org/licenses/odbl/1-0/"
ACCESSIBILITY_TESTED = "13 December 2026"

_PACKAGE_JSON = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
MAPLIBRE_VERSION = _PACKAGE_JSON["dependencies"]["maplibre-gl"]
# MapLibre 6.22.0 ships maplibre-gl-shared.mjs as an empty file that nothing imports, so
# only the main module, its worker and the CSS are copied. A test checks that the main
# module imports no other file.
MAPLIBRE_FILES = (
    "maplibre-gl.mjs",
    "maplibre-gl-worker.mjs",
    "maplibre-gl.css",
)
TILE_HOST = "https://tiles.openfreemap.org"
STYLE_URL = f"{TILE_HOST}/styles/liberty"
DARK_STYLE_URL = f"{TILE_HOST}/styles/dark"
# Longitude and latitude limits the map can be moved within: the UK with a margin, as
# schema/models.py. The map opens on the point of the blueprint's example (section 3.2).
MAX_BOUNDS = [[-11.5, 48.5], [4.5, 61.5]]
CENTRE = [-2.24, 53.48]
ZOOM = 12
OFFLINE_STYLE = {
    "version": 8,
    "name": "Offline style for tests",
    "sources": {},
    "layers": [
        {"id": "background", "type": "background", "paint": {"background-color": "#e4ebef"}}
    ],
}
OFFLINE_DARK_STYLE = {
    "version": 8,
    "name": "Offline dark style for tests",
    "sources": {},
    "layers": [
        {"id": "background", "type": "background", "paint": {"background-color": "#1f2428"}}
    ],
}


def csp(outside_host: str | None) -> str:
    """Content Security Policy for the meta tag (GitHub Pages cannot send headers)."""
    extra = f" {outside_host}" if outside_host else ""
    return (
        "default-src 'none'; script-src 'self'; worker-src 'self'; "
        f"connect-src 'self'{extra}; img-src 'self' data: blob:{extra}; "
        "style-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'"
    )


# Each page: its template, its folder in the build ("" is the home page), its title and
# its description. The 404 page is served for any missing address, at any depth, so it
# links from the site's root path instead of relative to its own folder.
PAGES = [
    ("index.html.j2", "", None, DESCRIPTION),
    ("pages/about.html.j2", "about/", "About", "What UK-POPS is and how it checks facts."),
    (
        "pages/privacy.html.j2",
        "privacy/",
        "Privacy and cookies",
        "No cookies and nothing stored on your device: who else sees your visit.",
    ),
    (
        "pages/accessibility.html.j2",
        "accessibility/",
        "Accessibility statement",
        "How UK-POPS meets WCAG 2.2 AA, known problems and how to report a barrier.",
    ),
    (
        "pages/disclaimer.html.j2",
        "disclaimer/",
        "Disclaimer",
        "UK-POPS is an experimental hobby project and not legal advice.",
    ),
    (
        "pages/data-licences.html.j2",
        "data-licences/",
        "Data licences and credits",
        "Every source used by UK-POPS, its licence and how it is credited.",
    ),
    (
        "pages/corrections.html.j2",
        "corrections/",
        "Corrections and suggestions",
        "How to ask for a correction or suggest a space, and how requests are handled.",
    ),
    (
        "pages/security.html.j2",
        "security/",
        "Security",
        "How to report a security problem or personal data published by mistake.",
    ),
]


def correction_link(page_url: str, name: str) -> str:
    """The Correction form with the space's page and name already filled in."""
    query = urlencode({"space": page_url, "title": f"Correction: {name}"}, quote_via=quote)
    return f"{CORRECTION_FORM}&{query}"


class BuildError(Exception):
    """The site cannot be built as asked."""


def _package(name: str) -> dict:
    path = NODE_MODULES / name / "package.json"
    if not path.exists():
        raise BuildError(f"{name} is not installed; run 'npm ci' first")
    return json.loads(path.read_text(encoding="utf-8"))


def third_party_notices() -> str:
    """The licence of every package MapLibre depends on, as npm installed them."""
    maplibre = _package("maplibre-gl")
    parts = [
        f"Third-party notices for MapLibre GL JS {maplibre['version']} and the packages "
        "bundled into it.\n\nEach licence text below comes from the version npm installed "
        "alongside MapLibre. The bundled code may come from a slightly different version.\n"
    ]
    for name in sorted(maplibre.get("dependencies", {})):
        package = _package(name)
        heading = f"{name} {package.get('version')} ({package.get('license', 'not stated')})"
        folder = NODE_MODULES / name
        texts = [
            path.read_text(encoding="utf-8", errors="replace").strip()
            for path in sorted(folder.iterdir())
            if path.is_file() and path.name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))
        ] or [f"No licence file is shipped; package.json declares {package.get('license')}."]
        parts.append(f"{'=' * 72}\n{heading}\n{'=' * 72}\n\n" + "\n\n".join(texts) + "\n")
    return "\n".join(parts)


def environment() -> Environment:
    # Autoescaping for every template, including .j2 files, so text is never markup.
    return Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(default=True, default_for_string=True),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def sitemap(paths: list[str]) -> str:
    urls = "".join(f"  <url><loc>{SITE_URL}{path}</loc></url>\n" for path in paths)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n"
    )


def build(out: Path, *, offline_style: bool = False) -> list[str]:
    """Write the site into out. Returns a line for each step."""
    target, site = out.resolve(), SITE.resolve()
    if target == site or target.is_relative_to(site) or site.is_relative_to(target):
        raise BuildError("build into a separate folder, not site/ or a folder around it")
    version = _package("maplibre-gl")["version"]
    if version != MAPLIBRE_VERSION:
        raise BuildError(
            f"node_modules has maplibre-gl {version}, but {MAPLIBRE_VERSION} is pinned; "
            "run 'npm ci'"
        )
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SITE / "assets", out / "assets", dirs_exist_ok=True)
    shutil.copytree(SITE / ".well-known", out / ".well-known", dirs_exist_ok=True)

    vendor = out / "vendor" / "maplibre-gl"
    vendor.mkdir(parents=True, exist_ok=True)
    for name in MAPLIBRE_FILES:
        shutil.copy2(NODE_MODULES / "maplibre-gl" / "dist" / name, vendor / name)
    shutil.copy2(NODE_MODULES / "maplibre-gl" / "LICENSE.txt", vendor / "LICENSE.txt")
    (vendor / "THIRD_PARTY_NOTICES.txt").write_text(third_party_notices(), encoding="utf-8")

    config = {
        "style": STYLE_URL,
        "darkStyle": DARK_STYLE_URL,
        # The only hosts besides this site the map may contact (map.js enforces it).
        "origins": [TILE_HOST],
        "center": CENTRE,
        "zoom": ZOOM,
        "maxBounds": MAX_BOUNDS,
        "maplibre": MAPLIBRE_VERSION,
    }
    if offline_style:
        for name, style in [
            ("offline-style.json", OFFLINE_STYLE),
            ("offline-style-dark.json", OFFLINE_DARK_STYLE),
        ]:
            (out / "assets" / name).write_text(json.dumps(style, indent=2) + "\n", "utf-8")
        config.update(style="offline-style.json", darkStyle="offline-style-dark.json", origins=[])
    (out / "assets" / "config.json").write_text(json.dumps(config, indent=2) + "\n", "utf-8")

    env = environment()
    common = {
        "site_name": SITE_NAME,
        "site_url": SITE_URL,
        "repository": REPOSITORY_URL,
        "disclaimer": DISCLAIMER,
        "csp": csp(None if offline_style else TILE_HOST),
        "privacy_updated": PRIVACY_UPDATED,
        "accessibility_tested": ACCESSIBILITY_TESTED,
        "maplibre_version": MAPLIBRE_VERSION,
        "data_licence_url": DATA_LICENCE_URL,
        "correction_form": CORRECTION_FORM,
        "suggestion_form": SUGGESTION_FORM,
        "privacy_form": PRIVACY_FORM,
        "other_form": OTHER_FORM,
    }
    written = []
    for template, path, title, description in PAGES:
        root = "../" * path.count("/") or "./"
        html = env.get_template(template).render(
            **common, path=path, root=root, title=title, description=description
        )
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(html, encoding="utf-8")
        written.append(path)
    html = env.get_template("pages/404.html.j2").render(
        **common, path="404.html", root=BASE_PATH, title="Page not found", description=DESCRIPTION
    )
    (out / "404.html").write_text(html, encoding="utf-8")
    (out / "robots.txt").write_text(
        env.get_template("robots.txt.j2").render(site_url=SITE_URL) + "\n", encoding="utf-8"
    )
    (out / "sitemap.xml").write_text(sitemap(written), encoding="utf-8")
    return [
        f"built {len(written)} pages and 404.html in {out}",
        f"added MapLibre GL JS {version} to {vendor.relative_to(out)}",
        f"map style: {config['style']}",
        f"wrote sitemap.xml listing {len(written)} pages ({date.today().isoformat()})",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.build_site", description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="build folder (not site/)")
    parser.add_argument(
        "--offline-style",
        action="store_true",
        help="use a plain local map style instead of OpenFreeMap (tests, CI)",
    )
    args = parser.parse_args(argv)
    try:
        lines = build(args.out, offline_style=args.offline_style)
    except BuildError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

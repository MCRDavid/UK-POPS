"""Build the website into a separate folder (blueprint task 3).

    npm ci                                              # installs MapLibre
    uv run python -m pipeline.build_site --out build

checks data/ with pipeline.validate (a build with any data problem stops), renders the
Jinja2 templates in site/templates (autoescaping on, so any text from data is shown as
text, never as markup), writes a page for every space, the list of spaces on the home page
and the downloads (spaces.geojson and spaces.csv, our facts; osm-geometry.geojson, the
OpenStreetMap points and outlines), copies
site/assets and site/.well-known, adds MapLibre GL JS from node_modules with its licence
and the notices of the packages it bundles, and writes assets/config.json and
sitemap.xml. The committed site/ folder is never written to.

--data builds from another data folder (the tests use the fictional fixtures).

--offline-style points the map at a plain local style instead of OpenFreeMap. Tests and
CI use it, because OpenFreeMap's terms forbid automated collection and tests must never
contact an outside host.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from pipeline import osm_details, places
from pipeline.outlines import CREDIT as OSM_CREDIT
from pipeline.places import metres
from pipeline.validate import DATA, validate
from schema.models import BASIS_LABELS, LEGAL_BASES, PRIMARY_KINDS, Ownership, Space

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
    "starting with Greater Manchester."
)
# Blueprint section 9.7. README.md and DISCLAIMER.md carry the same words (a test checks).
DISCLAIMER = (
    "UK-POPS is a personal, experimental project for learning about AI tools. Much of its "
    "code and text is written with an AI assistant, and it will contain mistakes. It says "
    "what published documents say about public access to privately owned spaces; it is "
    'not legal advice. Everything is provided "as is", with no warranty. Always follow '
    "the signs and rules on site."
)
# The code in the "HTML tag" that Google Search Console gives the owner, to show who runs the
# site. Public by design and only on the home page; empty leaves the tag out.
GOOGLE_SITE_VERIFICATION = ""
PRIVACY_UPDATED = "24 December 2026"
# Our own facts (the space and council files, spaces.geojson, spaces.csv) are under CC BY-NC
# 4.0 (address and name read on creativecommons.org, 21 December 2026). Points and outlines
# from OpenStreetMap are kept apart, in osm-geometry.geojson, under ODbL 1.0 (address from
# Open Data Commons' summary page, 13 December 2026).
DATA_LICENCE = "Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)"
DATA_LICENCE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
OSM_LICENCE = "Open Database License (ODbL) 1.0"
OSM_LICENCE_URL = "https://opendatacommons.org/licenses/odbl/1-0/"
ACCESSIBILITY_TESTED = "24 December 2026"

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
    ("index.html.j2", "", "Map of privately owned public spaces, Greater Manchester", DESCRIPTION),
    (
        "pages/spaces.html.j2",
        "spaces/",
        "List of privately owned public spaces",
        "Every privately owned public space listed so far, by council, with filters.",
    ),
    (
        "pages/about.html.j2",
        "about/",
        "About privately owned public spaces (POPS)",
        "What a privately owned public space (POPS) is, what UK-POPS covers and how each fact is "
        "checked against published documents.",
    ),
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
    (
        "pages/data.html.j2",
        "data/",
        "Download data on privately owned public spaces",
        "Every space on UK-POPS as GeoJSON and CSV, free to reuse for non-commercial purposes.",
    ),
]

# Map and legend groups for the access basis (blueprint section 6.2). The shape of a
# symbol shows what keeps the space open; its colour and the letter inside show who owns
# it (the owner asked on 13 December 2026 for ownership to show on the map, unknown
# included). The key says every shape, colour and letter in words, so colour is never the
# only cue.
BASIS_GROUPS = {
    "secured": {
        "label": "Public access secured by a legal duty (agreement, condition, highway, lease)",
        "short": "Public access secured",
        "shape": "circle",
    },
    "open": {
        "label": "Owned by a public body, or open by the owner's choice",
        "short": "Public land or open by choice",
        "shape": "square",
    },
    "customers": {"label": "Customers only", "short": "Customers only", "shape": "triangle"},
    "unknown": {
        "label": "Described as public space in a document; what keeps it open not yet confirmed",
        "short": "Not yet confirmed",
        "shape": "diamond",
    },
}
# What each reason means, for the about page. The evidence each one needs is in blueprint
# section 3.3.
BASIS_MEANINGS = {
    "public_highway": "The council's record shows the route is a highway: a road or path that "
    "everyone has the right to use.",
    "planning_obligation": "A legal agreement made with planning permission, often called a "
    "section 106 agreement, says the public must be able to use the space.",
    "planning_condition": "A condition of a planning permission says the public must be able "
    "to use the space.",
    "lease_or_licence": "A lease or licence of the land says the public must be able to use it.",
    "public_land": "A council or other public body owns the land.",
    "permissive": "The space is open, and no legal duty to keep it open was found. The owner "
    "could change that.",
    "customers_only": "The place says it is for its customers.",
    "unknown": "No document has been read that settles it. This does not mean the space is "
    "closed, or that nobody has a right to use it.",
}
# Ownership groups. Each colour has a contrast of at least 4.5:1 with white (the letter
# and the ring round each symbol) and at least 3:1 with the light map background.
OWNER_GROUPS = {
    "private": {
        "label": "Private owner, confirmed by a document",
        "short": "Private owner",
        "letter": "P",
        "colour": "#6a1b9a",
        "types": frozenset({"private"}),
    },
    # "Likely" groups come from who applied for planning permission, not from a document
    # naming the owner (the owner asked on 20 December 2026; ADR 0010). They have their
    # own colour and a small letter, so a likely owner never reads as a confirmed one.
    "likely_private": {
        "label": "Likely private: the planning applicant is not a public body",
        "short": "Likely private owner",
        "letter": "p",
        "colour": "#9c27b0",
        "types": frozenset({"private"}),
        "applicant": True,
    },
    "public": {
        "label": "Council or other public body, confirmed by a document",
        "short": "Council or public owner",
        "letter": "C",
        "colour": "#1d4e89",
        "types": frozenset({"public_body"}),
    },
    "likely_public": {
        "label": "Likely council: the council applied for planning permission",
        "short": "Likely council owner",
        "letter": "c",
        "colour": "#1565c0",
        "types": frozenset({"public_body"}),
        "applicant": True,
    },
    "mixed": {
        "label": "Public and private partnership",
        "short": "Public and private partnership",
        "letter": "M",
        "colour": "#00695c",
        "types": frozenset({"public_private_partnership"}),
    },
    "nonprofit": {
        "label": "Charity or university",
        "short": "Charity or university",
        "letter": "N",
        "colour": "#8a4b00",
        "types": frozenset({"charity", "university"}),
    },
    "unknown": {
        "label": "Owner not yet known",
        "short": "Owner not yet known",
        "letter": "?",
        # Pink rather than grey (the owner asked on 18 December 2026 for more colour).
        "colour": "#c2185b",
        "types": frozenset({"unknown"}),
    },
}
# Shapes on a 24 by 24 grid, shared by the map, its key and the list.
MARKER_SHAPES = {
    "circle": '<circle cx="12" cy="12" r="8"/>',
    "square": '<rect x="4.5" y="4.5" width="15" height="15"/>',
    "triangle": '<polygon points="12,3 21.5,19.5 2.5,19.5"/>',
    "diamond": '<polygon points="12,2 22,12 12,22 2,12"/>',
}
# Statuses where the space can be visited now. Others get a hollow, dashed symbol.
OPEN_STATUSES = frozenset({"open", "partly_open"})
# Filter groups (blueprint section 6.3): level is ground or above street level.
LEVEL_GROUPS = {
    "ground": ("Ground level", frozenset({"ground"})),
    "raised": (
        "Above street level (podium, walkway or rooftop)",
        frozenset({"podium", "elevated", "rooftop"}),
    ),
    "indoor": ("Indoors", frozenset({"indoor"})),
    "unknown": ("Not known", frozenset({"unknown"})),
}
STATUS_GROUPS = {
    "open": ("Open or partly open", OPEN_STATUSES),
    "not_yet": (
        "Planned or being built",
        frozenset({"proposed", "approved", "under_construction"}),
    ),
    "closed": ("Closed", frozenset({"closed"})),
    "unknown": ("Not known if open", frozenset({"unknown"})),
}
# Filter choices that join groups, so nobody has to pick "confirmed" and "likely" in turn.
OWNER_SETS = {
    "any_private": ("Private, confirmed or likely", ("private", "likely_private")),
    "any_public": ("Council or public, confirmed or likely", ("public", "likely_public")),
}
SPACE_TYPE_LABELS = {
    "square": "Square or plaza",
    "park": "Park or garden",
    "route": "Walkway or route",
    "courtyard": "Courtyard",
    "terrace": "Terrace",
    "roof_garden": "Roof garden",
    "viewing_gallery": "Viewing gallery",
    "atrium": "Indoor atrium",
    "community_garden": "Community garden",
    "waterside": "Waterside space",
    "nature": "Woodland or nature site",
    "other": "Other open space",
}
STATUS_LABELS = {
    "open": "Open",
    "partly_open": "Partly open",
    "under_construction": "Under construction",
    "approved": "Approved plan, may not be built yet",
    "proposed": "Proposed plan",
    "closed": "Closed",
    "unknown": "Not known",
}
# The short labels on lists and the map's summary card.
STATUS_SHORT = {
    "open": "Open",
    "partly_open": "Partly open",
    "under_construction": "Being built",
    "approved": "Approved plan",
    "proposed": "Proposed plan",
    "closed": "Closed",
    "unknown": "Not known if open",
}
BASIS_SHORT = {
    "public_highway": "Public highway",
    "planning_obligation": "Access secured by a planning agreement",
    "planning_condition": "Access required by a planning condition",
    "lease_or_licence": "Access set by a lease or licence",
    "public_land": "Public land",
    "permissive": "Open by the owner's choice",
    "customers_only": "Customers only",
    "unknown": "Not yet confirmed",
}
LEVEL_LABELS = {
    "ground": "Ground level",
    "podium": "Podium (raised, above street level)",
    "elevated": "Elevated walkway or bridge",
    "rooftop": "Rooftop",
    "indoor": "Indoors",
    "unknown": "Not known: the sources do not say",
}
VERIFICATION_LABELS = {
    "unverified": "Not yet checked against a primary document",
    "document_checked": "Checked against the documents listed below",
    "site_checked": "Checked against the documents below and on a site visit",
}
OWNERSHIP_ANSWERS = {
    "private": "A private owner, confirmed by a document",
    "public_private_partnership": "A public and private partnership, confirmed by a document",
    "public_body": "A council or other public body, confirmed by a document",
    "charity": "A charity, confirmed by a document",
    "university": "A university, confirmed by a document",
}
OWNERSHIP_LABELS = {
    "private": "Private",
    "public_private_partnership": "Public and private partnership",
    "public_body": "Public body",
    "charity": "Charity",
    "university": "University",
    "unknown": "Not yet confirmed",
}
SOURCE_KIND_LABELS = {
    "s106_agreement": "Section 106 agreement",
    "unilateral_undertaking": "Unilateral undertaking",
    "decision_notice": "Decision notice",
    "committee_report": "Committee report",
    "planning_application": "Planning application",
    "management_plan": "Management plan",
    "regeneration_framework": "Regeneration framework",
    "council_report": "Council report",
    "listing": "Listing",
    "research": "Research",
    "news": "News",
    "site_visit": "Site visit",
    "openstreetmap": "OpenStreetMap",
    "land_registry": "HM Land Registry data",
    "other": "Other",
}
HOURS_LABELS = {
    "always": "Open at all times",
    "daylight": "Open in daylight",
    "set": "Open at set hours",
    "unknown": "Not known",
}
FEATURE_LABELS = {
    "seating": "Seating",
    "lighting": "Lighting",
    "toilets": "Toilets",
    "play": "Play area",
    "sport": "Sport",
    "food_and_drink": "Food and drink",
    "water": "Water",
    "planting": "Trees and planting",
    "art": "Art",
    "events": "Events",
    "cycle_parking": "Cycle parking",
}
# The choices of the "Has" filter: step-free access, then the features.
HAS_LABELS = {"step_free": "Step-free access", **FEATURE_LABELS}
ANSWER_LABELS = {"yes": "Yes", "no": "No", "partly": "Partly", "unknown": "Not known"}
BOOKING_LABELS = {
    "none": "Not needed",
    "required": "Required",
    "recommended": "Recommended",
    "unknown": "Not known",
}
CSV_FIELDS = (
    "id",
    "name",
    "council",
    "status",
    "space_type",
    "level",
    "longitude",
    "latitude",
    "osm_point",
    "access_basis",
    "access_basis_label",
    "free_to_enter",
    "hours_kind",
    "hours",
    "step_free",
    "features",
    "ownership_type",
    "ownership_how_known",
    "manager",
    "verification_level",
    "last_reviewed",
    "has_outline",
    "page",
)


def basis_group(basis: str) -> str:
    if basis in LEGAL_BASES:
        return "secured"
    if basis in {"public_land", "permissive"}:
        return "open"
    if basis == "customers_only":
        return "customers"
    return "unknown"


def group_of(groups: dict, value: str) -> str:
    return next(key for key, (_, values) in groups.items() if value in values)


def owner_group(ownership: Ownership) -> str:
    """The map's owner group: by type, and "likely" when the type comes only from who
    applied for planning permission (ADR 0010)."""
    from_applicant = ownership.how_known == "applicant"
    return next(
        key
        for key, group in OWNER_GROUPS.items()
        if ownership.type in group["types"] and group.get("applicant", False) == from_applicant
    )


# How a symbol is filled: solid when the space is open, pale with a solid edge when it is
# not known whether it is open, white with a dashed edge when it is planned, being built or
# closed.
FILLS = ("", "-pale", "-hollow")
PALE_TINT = 0.18

# Where the letter sits inside each shape (the triangle's centre is low).
LETTER_Y = {"circle": 16, "square": 16, "triangle": 18.5, "diamond": 16}


def marker_fill(space: Space) -> str:
    if space.status in OPEN_STATUSES:
        return ""
    return "-pale" if space.status == "unknown" else "-hollow"


def marker_svg(group: str, owner: str | None = "unknown", fill: str = "") -> str:
    """One map symbol as SVG: the shape for the access basis group, the colour and letter
    for the owner, and one of FILLS for whether the space is open."""
    # owner None draws the shape alone, in the text colour, for the key.
    colour = OWNER_GROUPS[owner]["colour"] if owner else "#1b1f23"
    letter = OWNER_GROUPS[owner]["letter"] if owner else ""
    shape_name = BASIS_GROUPS[group]["shape"]
    shape = MARKER_SHAPES[shape_name]
    ring = f'<g fill="#ffffff" stroke="#ffffff" stroke-width="4">{shape}</g>'
    if fill:
        # The letter keeps a contrast of at least 4.5:1 on the pale tint.
        tint = PALE_TINT if fill == "-pale" else 0
        dash = "" if fill == "-pale" else ' stroke-dasharray="3 2"'
        body = (
            f'<g fill="{colour}" fill-opacity="{tint}">{shape}</g>'
            f'<g fill="none" stroke="{colour}" stroke-width="2"{dash}>{shape}</g>'
        )
        ink = colour
    else:
        body = f'<g fill="{colour}" stroke="{colour}" stroke-width="1">{shape}</g>'
        ink = "#ffffff"
    text = (
        f'<text x="12" y="{LETTER_Y[shape_name]}" text-anchor="middle" font-size="11" '
        'font-weight="700" font-family="system-ui, -apple-system, Segoe UI, Roboto, '
        f'Arial, sans-serif" fill="{ink}">{letter}</text>'
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="56" height="56" '
        f'viewBox="0 0 24 24">{ring}{body}{text}</svg>\n'
    )


# How a space's outline is drawn on the map: a see-through fill in the owner's colour (or a
# thick line for a route), under its symbol, with a solid edge for open spaces and a dashed
# edge for the rest. The symbol stays in the middle, so shape and letter still say everything
# in more than colour.
OUTLINE_FILL_OPACITY = 0.25
OUTLINE_EDGE_WIDTH = 2
OUTLINE_ROUTE_WIDTH = 7  # a walkway drawn as a line


def area_svg(hollow: bool = False) -> str:
    """The key's sample of a shaded area, in the colour of an unknown owner."""
    colour = OWNER_GROUPS["unknown"]["colour"]
    dash = ' stroke-dasharray="3 2"' if hollow else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="56" height="56" viewBox="0 0 24 24">'
        f'<polygon points="3,5 19,3 21,18 6,21" fill="{colour}" '
        f'fill-opacity="{OUTLINE_FILL_OPACITY}" stroke="{colour}" stroke-width="1.5"{dash}/>'
        "</svg>\n"
    )


def lighter(colour: str) -> str:
    """The same colour half way to white, for lines on the dark map."""
    parts = (int(colour[start : start + 2], 16) for start in (1, 3, 5))
    return "#" + "".join(f"{(part + 255) // 2:02x}" for part in parts)


def dots_svg() -> str:
    """The key's sample of the dots shown when the map is zoomed out."""
    colours = [OWNER_GROUPS[key]["colour"] for key in ("private", "public", "unknown")]
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="3.5" fill="{colour}" stroke="#ffffff"/>'
        for colour, (x, y) in zip(colours, ((7, 8), (17, 9), (11, 17)), strict=True)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="56" height="56" viewBox="0 0 24 24">'
        f"{dots}</svg>\n"
    )


def marker_names() -> list[str]:
    return [
        f"{group}-{owner}{fill}"
        for group in BASIS_GROUPS
        for owner in OWNER_GROUPS
        for fill in FILLS
    ]


def marker_name(space: Space) -> str:
    group = basis_group(space.access.basis)
    return f"{group}-{owner_group(space.ownership)}{marker_fill(space)}"


def spreadsheet_safe(value: str) -> str:
    """Stop spreadsheet programs reading a cell as a formula (CSV injection)."""
    return f"'{value}" if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def space_path(space: Space) -> str:
    return f"spaces/{space.id}/"


def council_path(council_id: str) -> str:
    return f"councils/{council_id}/"


def space_properties(space: Space) -> dict:
    """What the map and the GeoJSON downloads say about a space."""
    return {
        "id": space.id,
        "name": space.name,
        "council": space.council,
        "status": space.status,
        "status_label": STATUS_LABELS[space.status],
        "open": space.status in OPEN_STATUSES,
        "space_type": space.space_type,
        "level": space.level,
        "access_basis": space.access.basis,
        "access_basis_label": BASIS_LABELS[space.access.basis],
        "basis_group": basis_group(space.access.basis),
        "marker": marker_name(space),
        "ownership_type": space.ownership.type,
        "ownership_how_known": space.ownership.how_known,
        "owner_group": owner_group(space.ownership),
        "owner_label": OWNER_GROUPS[owner_group(space.ownership)]["label"],
        "free_to_enter": space.access.free_to_enter,
        "hours_kind": space.access.hours_kind,
        "step_free": space.access.step_free,
        "features": [feature.kind for feature in space.features],
        "verification_level": space.verification.level,
        "last_reviewed": space.verification.last_reviewed.isoformat(),
        "has_outline": space.location.outline is not None,
        "page": space_path(space),
    }


def council_short(name: str) -> str:
    """Bolton for "Bolton Metropolitan Borough Council", for lists and the map."""
    return re.sub(
        r"\s+(?:(?:Metropolitan |London )?Borough |City |County |District )?Council$", "", name
    )


# The end of a sentence: a full stop after a word, a number or a closing bracket, then a
# capital letter. Short forms such as "St. Peter's" are not an end.
SENTENCE_END = re.compile(r"(?<=[a-z0-9)])(?<!\bSt)(?<!\bNo)(?<!\bapprox)\.\s+(?=[A-Z])")
INTRO_LENGTH = 200


def intro(summary: str) -> str:
    """The first sentence of a summary, cut at a word if it is very long."""
    first = SENTENCE_END.split(summary, maxsplit=1)[0].rstrip(".")
    if len(first) <= INTRO_LENGTH:
        return first + "."
    return first[:INTRO_LENGTH].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def sentences(text: str) -> list[str]:
    ends = [match.end() for match in SENTENCE_END.finditer(text)] + [len(text)]
    return [text[start:end].strip() for start, end in zip([0, *ends[:-1]], ends, strict=True)]


SEARCH_LENGTH = 160  # about as much as a search result shows


def search_description(summary: str) -> str:
    """What search results and shared links say about a space: its intro, then as many more
    whole sentences as fit."""
    found = intro(summary)
    for sentence in sentences(summary)[1:]:
        if len(found) + 1 + len(sentence) > SEARCH_LENGTH:
            break
        found += f" {sentence}"
    return found


def search_title(name: str, council: str) -> str:
    """A space's name with its area, unless the name already says it."""
    return name if council.lower() in name.lower() else f"{name}, {council}"


# Said on the map's card and the space's page when the point is not on the space itself.
LOCATION_NOTES = {
    "nearby": "The point on the map is beside this space, not on it.",
    "rough": "The point on the map shows only the general area.",
}


def has(space: Space) -> list[str]:
    """The keys of HAS_LABELS that a source says are true of a space."""
    found = ["step_free"] if space.access.step_free == "yes" else []
    return found + [feature.kind for feature in space.features]


def index_entry(space: Space, place: dict | None = None) -> dict:
    """What the map, the filters and the lists beside them need to know about a space. A
    point from OpenStreetMap is not here: it stays in osm-geometry.geojson (ODbL)."""
    entry = {
        "id": space.id,
        "name": space.name,
        "also": list(space.other_names),
        "council": space.council,
        "type": space.space_type,
        "status": space.status,
        "status_group": group_of(STATUS_GROUPS, space.status),
        "open": space.status in OPEN_STATUSES,
        "level": group_of(LEVEL_GROUPS, space.level),
        "basis": space.access.basis,
        "basis_group": basis_group(space.access.basis),
        "owner": owner_group(space.ownership),
        "free": space.access.free_to_enter,
        "hours": space.access.hours or "",
        "marker": marker_name(space),
        "page": space_path(space),
        "intro": intro(space.summary),
        "text": space.summary,
    }
    if space.access.hours_kind != "unknown":
        entry["hours_kind"] = space.access.hours_kind
    if has(space):
        entry["has"] = has(space)
    if place:
        words = [place.get("postcode"), place.get("ward"), place.get("stop", {}).get("name")]
        entry["near"] = " ".join(word for word in words if word)
    if space.location.accuracy in LOCATION_NOTES:
        entry["where"] = LOCATION_NOTES[space.location.accuracy]
    if space.location.accuracy == "rough":
        entry["rough"] = True
    if space.location.point:
        entry["point"] = list(space.location.point)
    return entry


def space_index(spaces: list[Space], councils: list, near: dict[str, dict]) -> dict:
    """assets/space-index.json: every space, and the words for the codes in it."""
    return {
        "labels": {
            "council": {council.id: council_short(council.name) for council in councils},
            "type": SPACE_TYPE_LABELS,
            "status": STATUS_SHORT,
            "basis": BASIS_SHORT,
            "owner": {key: group["short"] for key, group in OWNER_GROUPS.items()},
        },
        "sets": {"owner": {key: list(groups) for key, (_, groups) in OWNER_SETS.items()}},
        "spaces": [index_entry(space, near.get(space.id)) for space in spaces],
    }


def filter_choices(spaces: list[Space]) -> dict:
    """The filters worth showing: a filter that could not change anything is left out, and
    comes back by itself once a space has the fact it looks for."""
    bases = {space.access.basis for space in spaces}
    levels = {group_of(LEVEL_GROUPS, space.level) for space in spaces}
    owners = {owner_group(space.ownership) for space in spaces}
    return {
        "types": [key for key in SPACE_TYPE_LABELS if any(s.space_type == key for s in spaces)],
        "bases": [key for key in BASIS_LABELS if key in bases],
        "secured": len(bases & LEGAL_BASES) > 1,
        "levels": [key for key in LEVEL_GROUPS if key in levels] if len(levels) > 1 else [],
        "statuses": [
            key
            for key, (_, values) in STATUS_GROUPS.items()
            if any(space.status in values for space in spaces)
        ],
        "owners": [key for key in OWNER_GROUPS if key in owners],
        "owner_sets": [key for key, (_, groups) in OWNER_SETS.items() if owners >= set(groups)],
        "hours": [
            key
            for key in HOURS_LABELS
            if key != "unknown" and any(space.access.hours_kind == key for space in spaces)
        ],
        "has": [key for key in HAS_LABELS if any(key in has(space) for space in spaces)],
        "customers": "customers_only" in bases,
        "free": any(space.access.free_to_enter == "yes" for space in spaces),
    }


def _collection(
    features: list[dict],
    attribution: str,
    licence: str = DATA_LICENCE,
    licence_url: str = DATA_LICENCE_URL,
) -> dict:
    return {
        "type": "FeatureCollection",
        "licence": licence,
        "licence_url": licence_url,
        "attribution": attribution,
        "features": features,
    }


def spaces_geojson(spaces: list[Space]) -> dict:
    """Our facts as GeoJSON: one feature for each space. A space placed from OpenStreetMap
    has no geometry here, only the OpenStreetMap element in osm_point; its point is in
    osm-geometry.geojson. The map joins the two files by space id."""
    features = []
    for space in spaces:
        point = space.location.point
        properties = space_properties(space)
        properties["osm_point"] = space.location.osm_point or ""
        features.append(
            {
                "type": "Feature",
                "id": space.id,
                "geometry": {"type": "Point", "coordinates": list(point)} if point else None,
                "properties": properties,
            }
        )
    return _collection(features, f"{SITE_NAME}, {SITE_URL}")


def osm_geojson(
    spaces: list[Space],
    points: dict[str, tuple[float, float]],
    outlines: dict[str, dict],
    mapped: dict[str, dict],
) -> dict:
    """OpenStreetMap data only: the points of spaces placed from OpenStreetMap, the outlines
    and what is mapped inside them, each with the space id it belongs to and nothing else of
    ours."""
    features = []
    for space in spaces:
        if space.location.osm_point and space.id in points:
            features.append(
                {
                    "type": "Feature",
                    "id": f"point:{space.id}",
                    "geometry": {"type": "Point", "coordinates": list(points[space.id])},
                    "properties": {
                        "id": space.id,
                        "kind": "point",
                        "osm": [space.location.osm_point],
                    },
                }
            )
    for space in spaces:
        if space.id in outlines:
            outline = space.location.outline
            features.append(
                {
                    "type": "Feature",
                    "id": f"outline:{space.id}",
                    "geometry": outlines[space.id]["geometry"],
                    "properties": {
                        "id": space.id,
                        "kind": "outline",
                        "osm": list(outline.osm),
                        "from": OUTLINE_FROM[bool(outline.osm)],
                    }
                    | ({"shows": entry["shows"]} if (entry := mapped.get(space.id)) else {}),
                }
            )
    return _collection(features, OSM_CREDIT, OSM_LICENCE, OSM_LICENCE_URL)


OUTLINE_FROM = {True: "OpenStreetMap", False: "Drawn by hand from a visit"}


def spaces_csv(spaces: list[Space]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    for space in spaces:
        longitude, latitude = space.location.point or ("", "")
        row = {
            "id": space.id,
            "name": space.name,
            "council": space.council,
            "status": space.status,
            "space_type": space.space_type,
            "level": space.level,
            "longitude": longitude,
            "latitude": latitude,
            "osm_point": space.location.osm_point or "",
            "access_basis": space.access.basis,
            "access_basis_label": BASIS_LABELS[space.access.basis],
            "free_to_enter": space.access.free_to_enter,
            "hours_kind": space.access.hours_kind,
            "hours": space.access.hours or "",
            "step_free": space.access.step_free,
            "features": "; ".join(feature.kind for feature in space.features),
            "ownership_type": space.ownership.type,
            "ownership_how_known": space.ownership.how_known,
            "manager": space.ownership.manager or "",
            "verification_level": space.verification.level,
            "last_reviewed": space.verification.last_reviewed.isoformat(),
            "has_outline": "yes" if space.location.outline else "no",
            "page": SITE_URL + space_path(space),
        }
        # Coordinates are numbers; only text can be mistaken for a formula.
        writer.writerow(
            {k: spreadsheet_safe(v) if isinstance(v, str) else v for k, v in row.items()}
        )
    return buffer.getvalue()


def fingerprint(out: Path) -> str:
    """A short code for the contents of every file the pages load. It goes on the end of
    their addresses. Browsers keep files for ten minutes, so without it a page from a new
    build could be shown with the styles or scripts of the one before."""
    files = [
        *(out / "assets").glob("*.css"),
        *(out / "assets").glob("*.json"),
        *(out / "assets" / "js").glob("*.js"),
        out / "data" / "osm-geometry.geojson",
    ]
    found = hashlib.sha256(MAPLIBRE_VERSION.encode())
    for file in sorted(files):
        found.update(file.name.encode())
        # Without the fingerprints already on it, so the answer stays the same.
        found.update(re.sub(rb"\?v=[0-9a-f]{10}", b"", file.read_bytes()))
    return found.hexdigest()[:10]


def stamp_scripts(folder: Path, code: str) -> None:
    """Put the fingerprint on the scripts that the site's own scripts import."""
    for file in folder.glob("*.js"):
        text = file.read_text(encoding="utf-8")
        text = re.sub(r'"(\.\.?/[^"?]+\.m?js)"', rf'"\1?v={code}"', text)
        file.write_text(text, encoding="utf-8")


def feature_text(feature, planned: bool = False) -> str:
    """One thing in a space, in words. The note stands alone when it already uses a word of
    the label ("Stone benches and seats", not "Seating: Stone benches and seats"). Under the
    heading "What is planned", a note need not say so again."""
    label, note = FEATURE_LABELS[feature.kind], feature.note or ""
    if planned:
        note = re.sub(r"^(As p|P)lanned(, not built yet)?$|^Planned: | \(planned\)$", "", note)
    if not note:
        return label
    note = note[0].upper() + note[1:]
    stems = [re.sub(r"(ing|s)$", "", word) for word in label.lower().split() if word != "and"]
    if re.search(rf"\b({'|'.join(stems)})", note.lower()):
        return note
    return f"{label}: {note}"


def basis_sources(space: Space) -> list[str]:
    """The sources that prove what keeps a space open. The access sources also cover its
    hours and closures; for a legal basis only the documents that can prove one count."""
    kinds = PRIMARY_KINDS.get(space.access.basis)
    if not kinds:
        return space.access.sources
    return [i for i in space.access.sources if space.sources[i].kind in kinds]


def facts_known(spaces: list[Space]) -> list[tuple[str, int]]:
    """How many spaces have each fact, for the about page."""
    return [
        (words, sum(1 for space in spaces if known(space)))
        for words, known in (
            ("Whether it is open, planned or closed", lambda s: s.status != "unknown"),
            (
                "Who owns it, from a document",
                lambda s: s.ownership.type != "unknown" and s.ownership.how_known != "applicant",
            ),
            ("Who is likely to own it", lambda s: s.ownership.how_known == "applicant"),
            ("What keeps it open", lambda s: s.access.basis != "unknown"),
            ("Its opening hours", lambda s: s.access.hours or s.access.hours_kind != "unknown"),
            ("Who looks after it", lambda s: s.ownership.manager),
            ("Whether it is step-free", lambda s: s.access.step_free != "unknown"),
            ("Its outline on the map", lambda s: s.location.outline is not None),
        )
    ]


PARAGRAPH_LENGTH = 260


def paragraphs(summary: str) -> list[str]:
    """A summary split between sentences into short paragraphs, which are easier to read on
    a phone. No words change."""
    found: list[str] = []
    for sentence in sentences(summary):
        if found and len(found[-1]) + len(sentence) <= PARAGRAPH_LENGTH:
            found[-1] += f" {sentence}"
        else:
            found.append(sentence)
    return found


def visit_answer(space: Space) -> str:
    """Whether someone can visit, in a sentence that claims no more than the sources do."""
    return {
        "open": "Yes, as far as the sources show.",
        "partly_open": "In part. The sources show some of it is open.",
        "under_construction": "Not yet. The sources show it is being built.",
        "approved": "Perhaps not yet. It is an approved plan and may not be built.",
        "proposed": "Not yet. It is a proposed plan.",
        "closed": "No. The sources show it is closed.",
        "unknown": "Not known. The sources read do not show if it is open.",
    }[space.status]


def not_yet_known(space: Space) -> list[str]:
    """The facts still missing that matter to a visitor. A space that is not there yet has no
    hours or step-free route to look up, so those are left out for it."""
    here = space.status in OPEN_STATUSES or space.status == "unknown"
    access = space.access
    missing = [
        ("whether it is open", space.status == "unknown"),
        ("who owns it", space.ownership.type == "unknown"),
        ("what keeps it open", access.basis == "unknown"),
        ("its opening hours", here and not access.hours and access.hours_kind == "unknown"),
        ("whether it is step-free", here and access.step_free == "unknown"),
        ("who looks after it", here and not space.ownership.manager),
    ]
    return [words for words, is_missing in missing if is_missing]


NEARBY_LIMIT = 1000  # metres
NEARBY_COUNT = 4


def about_distance(away: float) -> str:
    """A distance as people say it: points are rarely exact, so it is rounded."""
    if away < 75:
        return "less than 100 metres"
    if away < 975:
        return f"about {round(away / 50) * 50} metres"
    return "about 1 kilometre"


def nearby(
    space: Space, spaces: list[Space], points: dict[str, tuple[float, float]]
) -> list[tuple[Space, str]]:
    """The closest other spaces, with how far away each is in a straight line."""
    here = points[space.id]
    found = sorted(
        ((metres(here, points[other.id]), other) for other in spaces if other.id != space.id),
        key=lambda pair: pair[0],
    )
    close = [(away, other) for away, other in found if away <= NEARBY_LIMIT]
    return [(other, f"{about_distance(away)} away") for away, other in close[:NEARBY_COUNT]]


FIRST_LIST = 12  # as many as results.js shows at a time


def first_list(spaces: list[Space], points: dict[str, tuple[float, float]]) -> list[Space]:
    """What the list beside the map holds before the map has loaded: the open spaces nearest
    the middle of it, in the order results.js will use, so nothing jumps when it takes over."""
    return sorted(
        spaces, key=lambda s: (s.status not in OPEN_STATUSES, metres(CENTRE, points[s.id]))
    )[:FIRST_LIST]


def choice_counts(spaces: list[Space]) -> dict[tuple[str, str], int]:
    """How many spaces each quick filter finds, by (filter, value). filters.js keeps the
    counts up to date once it runs."""
    found: dict[tuple[str, str], int] = {}
    for space in spaces:
        for key in (
            ("status", group_of(STATUS_GROUPS, space.status)),
            ("type", space.space_type),
            ("basis", basis_group(space.access.basis)),
        ):
            found[key] = found.get(key, 0) + 1
    return found


# What pipeline/osm_details.py found inside an outline, in words.
MAPPED_LABELS = {
    "lit": "most paths lit",
    "unlit": "most paths not lit",
    "paved": "mostly paved",
    "unpaved": "mostly unpaved",
    "steps": "steps",
    "narrow_gates": "kissing gates or cycle barriers",
    "seats": "benches",
    "picnic_tables": "picnic tables",
    "toilets": "toilets",
    "drinking_water": "drinking water",
    "play": "play area",
    "exercise": "exercise equipment",
    "cycle_parking": "cycle parking",
    "fountain": "fountain",
    "art": "art",
}


def mapped_there(entry: dict | None) -> str:
    """What OpenStreetMap shows inside a space's outline, as part of a sentence. Empty when
    nothing is mapped, which never means that nothing is there."""
    words = ", ".join(MAPPED_LABELS[kind] for kind in (entry or {}).get("shows", []))
    return words[:1].upper() + words[1:]


STOP_LABELS = {"tram": "{} tram stop", "rail": "{} station", "bus": "{} bus stop"}


def where(space: Space, place: dict | None) -> str:
    """Where a space is in words, from data/places.json: near which postcode and stop."""
    if not place or space.location.accuracy == "rough":
        return ""
    parts = []
    if "postcode" in place:
        parts.append(f"Near {place['postcode']}, in {place['ward']} ward.")
    else:
        parts.append(f"In {place['ward']} ward.")
    if stop := place.get("stop"):
        name = STOP_LABELS[stop["kind"]].format(stop["name"])
        parts.append(f"The nearest stop is {name}, {about_distance(stop['metres'])} away.")
    return " ".join(parts)


def directions(point: tuple[float, float]) -> dict[str, str]:
    """Links that open a point in other maps. The address forms were read on Google's "Maps
    URLs" page and OpenStreetMap's wiki on 24 December 2026."""
    longitude, latitude = (f"{value:.5f}" for value in point)
    google = urlencode({"api": 1, "destination": f"{latitude},{longitude}"})
    marker = urlencode({"mlat": latitude, "mlon": longitude})
    return {
        "Google Maps": f"https://www.google.com/maps/dir/?{google}",
        "OpenStreetMap": f"https://www.openstreetmap.org/?{marker}#map=18/{latitude}/{longitude}",
    }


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


def long_date(value: date | str) -> str:
    """13 December 2026, or December 2026 for a month-only date (site visits)."""
    if isinstance(value, str):
        if len(value) == 7:
            year, month = value.split("-")
            return date(int(year), int(month), 1).strftime("%B %Y")
        value = date.fromisoformat(value)
    return f"{value.day} {value.strftime('%B %Y')}"


def environment() -> Environment:
    # Autoescaping for every template, including .j2 files, so text is never markup.
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(default=True, default_for_string=True),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["long_date"] = long_date
    return env


def last_reviewed(spaces: list[Space]) -> date | None:
    return max((space.verification.last_reviewed for space in spaces), default=None)


def breadcrumbs(*trail: tuple[str, str]) -> dict:
    """The page's place in the site, as (name, path) pairs, for search engines (Google's
    "Breadcrumb" structured data page, read 1 January 2027)."""
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": number, "name": name, "item": f"{SITE_URL}{path}"}
            for number, (name, path) in enumerate(trail, start=1)
        ],
    }


def dataset_details(spaces: list[Space]) -> dict:
    """The downloads, for dataset search engines (blueprint section 6.5; Google's "Dataset"
    structured data page, read 1 January 2027). Two datasets, as each has its own licence."""

    def dataset(name, description, licence, creator, files):
        return {
            "@type": "Dataset",
            "name": name,
            "description": description,
            "url": f"{SITE_URL}data/",
            "license": licence,
            "creator": {"@type": "Organization", **creator},
            "isAccessibleForFree": True,
            "spatialCoverage": {"@type": "Place", "name": "Greater Manchester, England"},
            "distribution": [
                {
                    "@type": "DataDownload",
                    "encodingFormat": kind,
                    "contentUrl": f"{SITE_URL}data/{file}",
                }
                for file, kind in files
            ],
        }

    facts = dataset(
        "Privately owned public spaces in Greater Manchester",
        "Places that look public but may be on private land: for each one, its type, whether it "
        "is open, who owns it and what keeps it open to the public, where published documents "
        "say so.",
        DATA_LICENCE_URL,
        {"name": SITE_NAME, "url": SITE_URL},
        [("spaces.csv", "text/csv"), ("spaces.geojson", "application/geo+json")],
    )
    if newest := last_reviewed(spaces):
        facts["dateModified"] = newest.isoformat()
    shapes = dataset(
        "Points and outlines of privately owned public spaces, from OpenStreetMap",
        "The points and outlines of the spaces listed on UK-POPS that were placed from "
        "OpenStreetMap, each with the id of its space and the OpenStreetMap objects used.",
        OSM_LICENCE_URL,
        {"name": "OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"},
        [("osm-geometry.geojson", "application/geo+json")],
    )
    return {"@context": "https://schema.org", "@graph": [facts, shapes]}


def sitemap(pages: dict[str, date | None]) -> str:
    """Every page, with the day its facts were last reviewed where it has one."""
    urls = "".join(
        f"  <url><loc>{SITE_URL}{path}</loc>"
        + (f"<lastmod>{changed.isoformat()}</lastmod>" if changed else "")
        + "</url>\n"
        for path, changed in pages.items()
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n"
    )


def build(
    out: Path, *, offline_style: bool = False, data: Path = DATA, today: date | None = None
) -> list[str]:
    """Write the site into out. Returns a line for each step."""
    target, site = out.resolve(), SITE.resolve()
    if target == site or target.is_relative_to(site) or site.is_relative_to(target):
        raise BuildError("build into a separate folder, not site/ or a folder around it")
    today = today or date.today()
    checked = validate(data, today=today)
    if checked.errors:
        raise BuildError(
            "the data has problems; run 'python -m pipeline.validate':\n"
            + "\n".join(checked.errors)
        )
    councils = checked.councils
    spaces = sorted(checked.spaces.values(), key=lambda s: (councils[s.council].name, s.name))
    near = places.current(places.load(data), checked.points)
    mapped = osm_details.current(osm_details.load(data), checked.spaces, checked.outlines)
    version = _package("maplibre-gl")["version"]
    if version != MAPLIBRE_VERSION:
        raise BuildError(
            f"node_modules has maplibre-gl {version}, but {MAPLIBRE_VERSION} is pinned; "
            "run 'npm ci'"
        )
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SITE / "assets", out / "assets", dirs_exist_ok=True)
    shutil.copytree(SITE / ".well-known", out / ".well-known", dirs_exist_ok=True)

    markers = out / "assets" / "markers"
    markers.mkdir(parents=True, exist_ok=True)
    for group in BASIS_GROUPS:
        for fill in FILLS:
            for owner in OWNER_GROUPS:
                svg = marker_svg(group, owner, fill)
                (markers / f"{group}-{owner}{fill}.svg").write_text(svg, encoding="utf-8")
            # Shapes without a letter, for the key.
            svg = marker_svg(group, None, fill)
            (markers / f"{group}-plain{fill}.svg").write_text(svg, encoding="utf-8")
    for hollow in (False, True):
        name = f"area{'-hollow' if hollow else ''}"
        (markers / f"{name}.svg").write_text(area_svg(hollow), encoding="utf-8")
    (markers / "dots.svg").write_text(dots_svg(), encoding="utf-8")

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
        "outlines": {
            "colours": {key: group["colour"] for key, group in OWNER_GROUPS.items()},
            "darkColours": {key: lighter(group["colour"]) for key, group in OWNER_GROUPS.items()},
            "fillOpacity": OUTLINE_FILL_OPACITY,
            "edgeWidth": OUTLINE_EDGE_WIDTH,
            "routeWidth": OUTLINE_ROUTE_WIDTH,
        },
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
        "google_site_verification": GOOGLE_SITE_VERIFICATION,
        "disclaimer": DISCLAIMER,
        "csp": csp(None if offline_style else TILE_HOST),
        "privacy_updated": PRIVACY_UPDATED,
        "accessibility_tested": ACCESSIBILITY_TESTED,
        "maplibre_version": MAPLIBRE_VERSION,
        "data_licence": DATA_LICENCE,
        "data_licence_url": DATA_LICENCE_URL,
        "osm_licence_url": OSM_LICENCE_URL,
        "labels": {
            "basis": BASIS_LABELS,
            "group": {key: value["label"] for key, value in BASIS_GROUPS.items()},
            "type": SPACE_TYPE_LABELS,
            "status": STATUS_LABELS,
            "level": LEVEL_LABELS,
            "verification": VERIFICATION_LABELS,
            "ownership": OWNERSHIP_LABELS,
            "owner_answer": OWNERSHIP_ANSWERS,
            "kind": SOURCE_KIND_LABELS,
            "basis_meaning": BASIS_MEANINGS,
            "answer": ANSWER_LABELS,
            "booking": BOOKING_LABELS,
            "hours": HOURS_LABELS,
            "feature": FEATURE_LABELS,
            "has": HAS_LABELS,
            "status_short": STATUS_SHORT,
            "basis_short": BASIS_SHORT,
        },
        "groups": BASIS_GROUPS,
        "owner_groups": OWNER_GROUPS,
        "owner_group": owner_group,
        "owner_sets": OWNER_SETS,
        "filters": filter_choices(spaces),
        "council_short": council_short,
        "intro": intro,
        "location_notes": LOCATION_NOTES,
        "paragraphs": paragraphs,
        "visit_answer": visit_answer,
        "not_yet_known": not_yet_known,
        "facts_known": facts_known,
        "basis_sources": basis_sources,
        "feature_text": feature_text,
        "counts": choice_counts(spaces),
        "council_names": {council.id: council_short(council.name) for council in councils.values()},
        "directions": directions,
        "level_groups": LEVEL_GROUPS,
        "status_groups": STATUS_GROUPS,
        "basis_group": basis_group,
        "group_of": group_of,
        "marker_name": marker_name,
        "space_path": space_path,
        "council_path": council_path,
        "correction_form": CORRECTION_FORM,
        "suggestion_form": SUGGESTION_FORM,
        "privacy_form": PRIVACY_FORM,
        "other_form": OTHER_FORM,
        "correction_link": correction_link,
        "outline_from": OUTLINE_FROM,
        "osm_credit": OSM_CREDIT,
    }
    by_council = [
        (council, [space for space in spaces if space.council == council.id])
        for council in sorted(councils.values(), key=lambda c: c.name)
    ]
    data_files = {
        "geojson": json.dumps(spaces_geojson(spaces), indent=2, ensure_ascii=False) + "\n",
        "osm": json.dumps(
            osm_geojson(spaces, checked.points, checked.outlines, mapped),
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
        "csv": spaces_csv(spaces),
    }
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "spaces.geojson").write_text(data_files["geojson"], encoding="utf-8")
    (out / "data" / "osm-geometry.geojson").write_text(data_files["osm"], encoding="utf-8")
    (out / "data" / "spaces.csv").write_text(data_files["csv"], encoding="utf-8")
    # The map, the filters and the search read this file.
    index = space_index(spaces, [council for council, _ in by_council], near)
    (out / "assets" / "space-index.json").write_text(
        json.dumps(index, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8"
    )
    common["fingerprint"] = fingerprint(out)
    stamp_scripts(out / "assets" / "js", common["fingerprint"])

    written: dict[str, date | None] = {}
    lists_spaces = {"", "spaces/", "data/"}
    for template, path, title, description in PAGES:
        root = "../" * path.count("/") or "./"
        html = env.get_template(template).render(
            **common,
            path=path,
            root=root,
            title=title,
            description=description,
            structured=dataset_details(spaces) if path == "data/" else None,
            spaces=spaces,
            by_council=by_council,
            first_list=first_list(spaces, checked.points),
        )
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(html, encoding="utf-8")
        written[path] = last_reviewed(spaces) if path in lists_spaces else None
    template = env.get_template("pages/space.html.j2")
    for space in spaces:
        path = space_path(space)
        council = councils[space.council]
        short = council_short(council.name)
        html = template.render(
            **common,
            path=path,
            root="../" * path.count("/"),
            title=search_title(space.name, short),
            description=search_description(space.summary),
            structured=breadcrumbs(
                ("All spaces", "spaces/"), (short, council_path(council.id)), (space.name, path)
            ),
            space=space,
            point=checked.points[space.id],
            source_numbers={name: number for number, name in enumerate(space.sources, start=1)},
            council=council,
            nearby=nearby(space, spaces, checked.points),
            where=where(space, near.get(space.id)),
            mapped=mapped_there(mapped.get(space.id)),
            mapped_read=mapped.get(space.id, {}).get("read"),
            out_of_date=space.may_be_out_of_date(today),
        )
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(html, encoding="utf-8")
        written[path] = space.verification.last_reviewed
    template = env.get_template("pages/council.html.j2")
    for council, council_spaces in by_council:
        path = council_path(council.id)
        short = council_short(council.name)
        html = template.render(
            **common,
            path=path,
            root="../" * path.count("/"),
            title=f"Privately owned public spaces in {short}",
            description=f"Places in {short} that look public but may be on private land: who owns "
            "each one, what keeps it open and the documents that say so, where known.",
            structured=breadcrumbs(("All spaces", "spaces/"), (short, path)),
            council=council,
            council_spaces=council_spaces,
        )
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(html, encoding="utf-8")
        written[path] = last_reviewed(council_spaces)
    html = env.get_template("pages/404.html.j2").render(
        **common,
        path="404.html",
        root=BASE_PATH,
        title="Page not found",
        description=DESCRIPTION,
        structured=None,
    )
    (out / "404.html").write_text(html, encoding="utf-8")
    (out / "robots.txt").write_text(
        env.get_template("robots.txt.j2").render(site_url=SITE_URL) + "\n", encoding="utf-8"
    )
    (out / "sitemap.xml").write_text(sitemap(written), encoding="utf-8")
    return [
        f"built {len(written)} pages ({len(spaces)} spaces, {len(councils)} councils) and 404.html",
        f"added MapLibre GL JS {version} to {vendor.relative_to(out)}",
        f"map style: {config['style']}",
        f"{len(mapped)} outlines have been looked up (python -m pipeline.osm_details)",
        f"{len(near)} spaces have a nearest postcode and stop (python -m pipeline.places)",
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
    parser.add_argument("--data", type=Path, default=DATA, help="data folder (default: data/)")
    args = parser.parse_args(argv)
    try:
        lines = build(args.out, offline_style=args.offline_style, data=args.data)
    except BuildError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Pydantic models for the data files (blueprint section 3).

A council file lives at data/councils/<council-id>.yaml and a space file at
data/spaces/<council-id>/<slug>.yaml. These models check the shape of each file and the
publication rules that need only one file (sections 3.3 and 3.5). pipeline/validate.py
adds the checks that look across files, such as whether a space's council exists.

Every text field is plain text. The site build escapes it, but the validator also
refuses markup so that nothing is written expecting it to be rendered.
"""

import re
from datetime import date
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)

SLUG = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
SPACE_ID = r"^[a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*$"
SOURCE_ID = r"^[a-z][a-z0-9_]*$"
# Longitude and latitude limits for a point: the UK with a margin (as OEVM's map bounds).
MIN_LONGITUDE, MAX_LONGITUDE = -11.5, 4.5
MIN_LATITUDE, MAX_LATITUDE = 48.5, 61.5
# A space not reviewed for this many months shows a "may be out of date" note (rule 6).
STALE_AFTER_MONTHS = 18

# Access bases that are legal duties. Each needs a primary document with its clause or
# condition number, its address and the date it was checked (section 3.3).
LEGAL_BASES = frozenset(
    {"public_highway", "planning_obligation", "planning_condition", "lease_or_licence"}
)
# Source kinds that can prove a legal basis. News, research, listings, OpenStreetMap and
# site visits never can: a basis is never inferred from coverage or from how a place looks.
PRIMARY_KINDS = {
    "planning_obligation": frozenset({"s106_agreement", "unilateral_undertaking"}),
    "planning_condition": frozenset({"decision_notice"}),
    "public_highway": frozenset({"council_report", "other"}),
    "lease_or_licence": frozenset({"council_report", "committee_report", "other"}),
}
# Ownership taken from who applied for planning permission is only "likely" (ADR 0010):
# a company or person applying suggests a private owner, the council applying suggests a
# public one. It needs a planning source that names the applicant: the register record,
# the decision notice or an officer's report.
APPLICANT_TYPES = frozenset({"private", "public_body"})
APPLICANT_KINDS = frozenset(
    {
        "planning_application",
        "decision_notice",
        "committee_report",
        "council_report",
        "s106_agreement",
        "unilateral_undertaking",
    }
)
# Labels shown on the site for each basis (section 3.3). A legal basis without its
# evidence never reaches the site, because the validator refuses it.
BASIS_LABELS = {
    "public_highway": "Public highway",
    "planning_obligation": "Public access secured by a planning agreement",
    "planning_condition": "Public access required by a planning condition",
    "lease_or_licence": "Public access set by a lease or licence",
    "public_land": "Owned by a public body",
    "permissive": "Open by the owner's choice",
    "customers_only": "Customers only",
    "unknown": "Not yet confirmed",
}

# Rule 4, organisations only. Names cannot be told from organisations by a program, so
# this only catches the most common sign of a person's name: a title in front of it.
# Reviewers still check every name.
PERSON_TITLE = re.compile(
    r"\b(Mr|Mrs|Ms|Miss|Mx|Dr|Sir|Dame|Lord|Lady|Cllr|Councillor)\b\.?\s+[A-Z]"
)
# Rule 5, plain text. Refuses HTML tags and Markdown links, images and emphasis.
MARKUP = re.compile(r"<\s*/?\s*[A-Za-z!]|\]\(|\*\*|__|`|^#{1,6}\s", re.MULTILINE)


def _plain_text(value: str) -> str:
    if MARKUP.search(value):
        raise ValueError("must be plain text, without HTML or Markdown")
    if PERSON_TITLE.search(value):
        raise ValueError(
            "looks like a person's name (a title such as Mr or Dr). Name organisations only"
        )
    if value != value.strip():
        raise ValueError("must not start or end with spaces")
    return value


Text = Annotated[str, Field(min_length=1), AfterValidator(_plain_text)]


def _web_address(value: str) -> str:
    if not re.match(r"^https?://[^\s/]+\.[^\s/]+(/\S*)?$", value):
        raise ValueError("must be a full web address starting with https:// or http://")
    return value


Url = Annotated[str, AfterValidator(_web_address)]


def _yes_no(value: object) -> object:
    # YAML reads an unquoted yes or no as true or false.
    if isinstance(value, bool):
        raise ValueError('write "yes" or "no" in quotes, because YAML reads them as true or false')
    return value


YesNoUnknown = Annotated[Literal["yes", "no", "unknown"], BeforeValidator(_yes_no)]
StepFree = Annotated[Literal["yes", "partly", "no", "unknown"], BeforeValidator(_yes_no)]


def _checked(value: object) -> object:
    # YAML reads 2026-12-13 as a date and 2026-12 as text; keep both as text.
    return value.isoformat() if isinstance(value, date) else value


Checked = Annotated[
    str,
    BeforeValidator(_checked),
    Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?$"),
]


class Model(BaseModel):
    """Unknown keys are refused, so a misspelt field name is caught."""

    model_config = ConfigDict(extra="forbid", frozen=True)


SourceKind = Literal[
    "s106_agreement",
    "unilateral_undertaking",
    "decision_notice",
    "committee_report",
    "planning_application",
    "management_plan",
    "regeneration_framework",
    "council_report",
    "listing",
    "research",
    "news",
    "site_visit",
    "openstreetmap",
    # HM Land Registry's "UK companies that own property" file, used to check an owner type
    # (ADR 0011). Nothing from it is shown; the page carries HM Land Registry's attribution.
    "land_registry",
    "other",
]


class Source(Model):
    kind: SourceKind
    title: Text
    publisher: Text | None = None
    url: Url | None = None
    planning_reference: Text | None = None
    clause: Text | None = Field(
        default=None, description="Clause, schedule paragraph or condition number"
    )
    document_date: date | None = None
    checked: Checked = Field(
        description="YYYY-MM-DD when the source was read; YYYY-MM (month only) for site visits"
    )

    @model_validator(mode="after")
    def _dates(self):
        if self.kind == "site_visit":
            if len(self.checked) != 7:
                raise ValueError("site visits are recorded by month only (YYYY-MM)")
        else:
            if len(self.checked) != 10:
                raise ValueError("checked must be a full date (YYYY-MM-DD)")
            if self.url is None:
                raise ValueError("every source except a site visit needs a url")
        return self


class Rule(Model):
    text: Text
    source: str = Field(pattern=SOURCE_ID)


# Source kinds an outline may be drawn from. Council plans and drawings are their authors'
# copyright, so an outline is never traced from them (ADR 0008): it comes from OpenStreetMap
# (ODbL 1.0, kept apart from the space files) or is drawn from a visit to the space.
OUTLINE_KINDS = frozenset({"openstreetmap", "site_visit"})
OSM_ELEMENT = r"^(way|relation)/[1-9][0-9]*$"


class Outline(Model):
    """The area of a space, or the line of a route. The shape itself is in
    data/outlines/<council>/<slug>.geojson. It is an OpenStreetMap shape fetched by
    pipeline.outlines, an approximate shape worked out from the OpenStreetMap features
    around the space (approximate: true), or drawn by hand after a visit."""

    osm: list[Annotated[str, Field(pattern=OSM_ELEMENT)]] = Field(
        default=[],
        description=(
            "OpenStreetMap ways or relations, such as way/123: the ones that map the space, "
            "or for an approximate outline the ones it was worked out from"
        ),
    )
    source: str = Field(pattern=SOURCE_ID)
    how_drawn: Text
    approximate: bool = Field(
        default=False,
        description=(
            "true when nobody has mapped the space as one shape and the outline was worked "
            "out from the features around it, so its edges are a guide only"
        ),
    )


OSM_POINT = r"^(node|way|relation)/[1-9][0-9]*$"


class Location(Model):
    """Where a space is. A point placed from OpenStreetMap is not kept in the space file:
    it lives in data/points/<council>/<slug>.geojson (ODbL 1.0), and the space file names
    the OpenStreetMap element in osm_point. Every other point (a postcode centre, or placed
    by hand) is given here in point. So the space files hold no OpenStreetMap data and can
    carry their own licence."""

    point: tuple[float, float] | None = Field(
        default=None, description="[longitude, latitude] in WGS84, when not from OpenStreetMap"
    )
    osm_point: str | None = Field(
        default=None,
        pattern=OSM_POINT,
        description="The OpenStreetMap element the point was placed from, such as way/123",
    )
    how_placed: Text
    accuracy: Literal["exact", "nearby", "rough"] | None = Field(
        default=None,
        description=(
            "exact: the point is on the space. nearby: on a building, street or stop beside "
            "it, within about 100 metres. rough: only the general area is known"
        ),
    )
    outline: Outline | None = None

    @model_validator(mode="after")
    def _one_point(self):
        if (self.point is None) == (self.osm_point is None):
            raise ValueError(
                "give either point (not from OpenStreetMap) or osm_point (the point is then "
                "in data/points), not both"
            )
        if self.point is not None:
            check_in_uk(self.point)
        return self


def check_in_uk(point) -> None:
    longitude, latitude = point
    if not (MIN_LONGITUDE <= longitude <= MAX_LONGITUDE) or not (
        MIN_LATITUDE <= latitude <= MAX_LATITUDE
    ):
        raise ValueError("point must be [longitude, latitude] inside the UK; check the order")


class Ownership(Model):
    type: Literal[
        "private",
        "public_private_partnership",
        "public_body",
        "charity",
        "university",
        "unknown",
    ]
    how_known: Literal["document", "applicant"] = Field(
        default="document",
        description=(
            "document: a source names the owner or its type. applicant: the type is only "
            "likely, from who applied for planning permission (ADR 0010)"
        ),
    )
    # No owner names are recorded or shown: only the owner type.
    manager: Text | None = None
    sources: list[Annotated[str, Field(pattern=SOURCE_ID)]] = []

    @model_validator(mode="after")
    def _sourced(self):
        claims = self.type != "unknown" or self.manager
        if claims and not self.sources:
            raise ValueError("ownership claims need at least one source id in sources")
        if self.how_known == "applicant" and self.type not in APPLICANT_TYPES:
            raise ValueError(
                "an owner type from the planning applicant must be private or public_body"
            )
        return self


Basis = Literal[
    "public_highway",
    "planning_obligation",
    "planning_condition",
    "lease_or_licence",
    "public_land",
    "permissive",
    "customers_only",
    "unknown",
]


class Feature(Model):
    """Something a visitor would find there, such as seats or a play area."""

    kind: Literal[
        "seating",
        "lighting",
        "toilets",
        "play",
        "sport",
        "food_and_drink",
        "water",
        "planting",
        "art",
        "events",
        "cycle_parking",
    ]
    note: Text | None = Field(
        default=None, max_length=120, description="A few words more, when they help"
    )
    source: str = Field(pattern=SOURCE_ID)


class Access(Model):
    basis: Basis = "unknown"
    free_to_enter: YesNoUnknown = "unknown"
    booking: Literal["none", "required", "recommended", "unknown"] = "unknown"
    hours_kind: Literal["always", "daylight", "set", "unknown"] = Field(
        default="unknown",
        description="Open at all times, in daylight only, or at set hours. Give the exact "
        "words of the hours in hours, where a source has them",
    )
    hours: Text | None = None
    closures: Text | None = None
    step_free: StepFree = "unknown"
    step_free_note: Text | None = Field(
        default=None,
        max_length=200,
        description="What the source says. Say so when it is a plan or a condition, not "
        "something seen on site",
    )
    step_free_source: str | None = Field(default=None, pattern=SOURCE_ID)
    rules: list[Rule] = []
    sources: list[Annotated[str, Field(pattern=SOURCE_ID)]] = []

    @model_validator(mode="after")
    def _sourced(self):
        claims = (
            self.basis != "unknown" or self.hours or self.hours_kind != "unknown" or self.closures
        )
        if claims and not self.sources:
            raise ValueError(
                "claims about the access basis, hours or closures need a source id in sources"
            )
        if (self.step_free != "unknown" or self.step_free_note) and not self.step_free_source:
            raise ValueError("a claim about step-free access needs step_free_source")
        return self


class Verification(Model):
    level: Literal["unverified", "document_checked", "site_checked"]
    last_reviewed: date


class Space(Model):
    id: str = Field(pattern=SPACE_ID, description="<council-id>/<slug>")
    name: Text
    other_names: list[Text] = []
    council: str = Field(pattern=SLUG)
    status: Literal[
        "open",
        "partly_open",
        "under_construction",
        "approved",
        "proposed",
        "closed",
        "unknown",
    ]
    space_type: Literal[
        "square",
        "park",
        "route",
        "courtyard",
        "terrace",
        "roof_garden",
        "viewing_gallery",
        "atrium",
        "community_garden",
        "waterside",
        "nature",
        "other",
    ]
    level: Literal["ground", "podium", "elevated", "rooftop", "indoor", "unknown"]
    location: Location
    ownership: Ownership
    access: Access
    features: list[Feature] = []
    sources: dict[Annotated[str, Field(pattern=SOURCE_ID)], Source] = Field(min_length=1)
    verification: Verification
    summary: Text = Field(max_length=1200)

    @property
    def slug(self) -> str:
        return self.id.split("/", 1)[1]

    @model_validator(mode="after")
    def _publication_rules(self):
        if self.id.split("/", 1)[0] != self.council:
            raise ValueError(f"id must start with the council id '{self.council}/'")

        # Rule 2: every claim points at a source that exists.
        references = [
            ("ownership.sources", self.ownership.sources),
            ("access.sources", self.access.sources),
            ("access.rules", [rule.source for rule in self.access.rules]),
            ("access.step_free_source", [self.access.step_free_source or ""]),
            ("features", [feature.source for feature in self.features]),
        ]
        for where, ids in references:
            for source_id in ids:
                if source_id and source_id not in self.sources:
                    raise ValueError(f"{where} names source '{source_id}', which is not listed")

        kinds_listed = [feature.kind for feature in self.features]
        if len(set(kinds_listed)) != len(kinds_listed):
            raise ValueError("features lists the same kind twice")

        # ADR 0010: a likely owner type needs a planning source that names the applicant.
        if self.ownership.how_known == "applicant" and not any(
            self.sources[source_id].kind in APPLICANT_KINDS
            and self.sources[source_id].planning_reference
            for source_id in self.ownership.sources
        ):
            raise ValueError(
                "an owner type from the planning applicant needs an ownership source of kind "
                f"{' or '.join(sorted(APPLICANT_KINDS))} with a planning_reference"
            )

        outline = self.location.outline
        if outline is not None:
            if outline.source not in self.sources:
                raise ValueError(
                    f"location.outline names source '{outline.source}', which is not listed"
                )
            kind = self.sources[outline.source].kind
            if kind not in OUTLINE_KINDS:
                raise ValueError(
                    "an outline comes from OpenStreetMap or a site visit, never from a "
                    "council plan or other document (their drawings are copyright)"
                )
            if bool(outline.osm) != (kind == "openstreetmap"):
                raise ValueError(
                    "an outline from OpenStreetMap lists its elements in osm and names a "
                    "source of kind openstreetmap; one drawn on a visit lists none"
                )
            if outline.approximate and not outline.osm:
                raise ValueError(
                    "an approximate outline lists the OpenStreetMap elements it was worked out "
                    "from; one drawn on a visit is not marked approximate"
                )
            if len(set(outline.osm)) != len(outline.osm):
                raise ValueError("location.outline.osm lists an element twice")

        # Rule 1: at least one source with an address or a dated site visit.
        if not any(s.url or s.kind == "site_visit" for s in self.sources.values()):
            raise ValueError("at least one source needs a url, or be a dated site visit")

        # Rule 3 and section 3.3: evidence for the access basis.
        access_sources = [self.sources[source_id] for source_id in self.access.sources]
        basis = self.access.basis
        if basis in LEGAL_BASES:
            kinds = PRIMARY_KINDS[basis]
            if not any(
                s.kind in kinds and s.url and s.clause and len(s.checked) == 10
                for s in access_sources
            ):
                raise ValueError(
                    f"basis '{basis}' needs an access source of kind "
                    f"{' or '.join(sorted(kinds))} with url, clause and checked date; "
                    "otherwise use 'unknown' (shown as Not yet confirmed)"
                )
            if self.verification.level == "unverified":
                raise ValueError(
                    f"basis '{basis}' needs verification level document_checked or site_checked"
                )
        elif basis != "unknown" and not any(s.url for s in access_sources):
            raise ValueError(f"basis '{basis}' needs an access source with a url")

        # Verification levels must match the sources behind them.
        level = self.verification.level
        if level == "document_checked" and not any(
            s.url and s.kind != "site_visit" for s in self.sources.values()
        ):
            raise ValueError("document_checked needs a source document with a url")
        if level == "site_checked" and not any(
            s.kind == "site_visit" for s in self.sources.values()
        ):
            raise ValueError("site_checked needs a site_visit source")
        return self

    def basis_label(self) -> str:
        return BASIS_LABELS[self.access.basis]

    def may_be_out_of_date(self, today: date) -> bool:
        """Rule 6: not reviewed for STALE_AFTER_MONTHS months or more."""
        reviewed = self.verification.last_reviewed
        months = (today.year - reviewed.year) * 12 + (today.month - reviewed.month)
        if today.day < reviewed.day:
            months -= 1
        return months >= STALE_AFTER_MONTHS


class CouncilSource(Model):
    """Where a council file's values were read, and when (CLAUDE.md: look up on the day)."""

    about: Text = Field(description="Which values this source gave")
    url: Url
    checked: date


class AreaRule(Model):
    """A rule that covers a whole council area, such as a public spaces protection order. It
    is written once here and shown on the council's page and on the pages of its spaces."""

    title: Text = Field(description="What the rule is about, in a word or two")
    text: Text = Field(description="The rule in our own words, and where it does not apply")
    url: Url
    checked: date
    until: date | None = Field(default=None, description="The day it ends, when a source says")


class Council(Model):
    id: str = Field(pattern=SLUG)
    name: Text
    nation: Literal["england", "wales", "scotland", "northern_ireland"]
    ons_code: str | None = Field(default=None, pattern=r"^[ENSW]\d{8}$")
    local_planning_authority_code: str | None = Field(default=None, pattern=r"^[ENSW]\d{8}$")
    planning_data_organisation: str | None = Field(default=None, pattern=r"^[a-z-]+:[A-Za-z0-9-]+$")
    planning_register_url: Url | None = None
    document_terms: Text | None = None
    s106_publications: list[Url] = []
    area_rules: list[AreaRule] = []
    notes: Text | None = None
    sources: list[CouncilSource] = Field(min_length=1)

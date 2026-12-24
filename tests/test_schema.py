"""Tests for every publication rule in blueprint sections 3.3 and 3.5.

Each test starts from the fictional Example Square fixture, breaks one thing and checks the
model refuses it with a helpful message.
"""

import copy
import json
from datetime import date
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from pipeline.validate import load_yaml
from schema import export
from schema.models import BASIS_LABELS, LEGAL_BASES, Council, Space

FIXTURES = Path(__file__).parent / "fixtures" / "data"
SQUARE = load_yaml(FIXTURES / "spaces" / "example" / "example-square.yaml")
WALK = load_yaml(FIXTURES / "spaces" / "example" / "example-walk.yaml")


def square() -> dict:
    return copy.deepcopy(SQUARE)


def refused(data: dict, message: str) -> None:
    with pytest.raises(ValidationError) as caught:
        Space.model_validate(data)
    assert message in str(caught.value), str(caught.value)


def test_fixtures_are_valid():
    assert Space.model_validate(SQUARE).basis_label() == (
        "Public access secured by a planning agreement"
    )
    assert Space.model_validate(WALK).basis_label() == "Not yet confirmed"


def test_every_basis_has_a_label():
    basis = Space.model_fields["access"].annotation.model_fields["basis"].annotation
    assert set(BASIS_LABELS) == set(basis.__args__)


# Section 3.5 rule 1: at least one source with a url or a dated site visit.


def test_a_space_needs_a_source():
    data = square()
    data["sources"] = {}
    refused(data, "at least 1 item")


def test_every_document_source_needs_a_url():
    data = square()
    del data["sources"]["s1"]["url"]
    refused(data, "needs a url")


def test_site_visits_are_by_month_only():
    data = square()
    data["sources"]["s2"]["checked"] = date(2026, 12, 3)
    refused(data, "by month only")


def test_documents_need_a_full_checked_date():
    data = square()
    data["sources"]["s1"]["checked"] = "2026-12"
    refused(data, "full date")


# Rule 2: every claim points at a source that exists.


@pytest.mark.parametrize(("section", "field"), [("ownership", "sources"), ("access", "sources")])
def test_claims_name_sources_that_exist(section, field):
    data = square()
    data[section][field] = ["s9"]
    refused(data, "names source 's9'")


def test_rules_name_sources_that_exist():
    data = square()
    data["access"]["rules"][0]["source"] = "s9"
    refused(data, "names source 's9'")


def test_ownership_claims_need_a_source():
    data = square()
    data["ownership"]["sources"] = []
    refused(data, "ownership claims need")


# ADR 0010: an owner type taken from the planning applicant is only "likely".


def likely_private() -> dict:
    data = square()
    data["ownership"] = {"type": "private", "how_known": "applicant", "sources": ["s1"]}
    return data


def test_a_likely_owner_from_the_applicant_is_accepted():
    assert Space.model_validate(likely_private()).ownership.how_known == "applicant"


@pytest.mark.parametrize("make", [likely_private, square])
def test_owner_names_are_never_recorded(make):
    data = make()
    data["ownership"]["owner"] = "Example Estates Ltd"
    refused(data, "Extra inputs are not permitted")


@pytest.mark.parametrize("ownership_type", ["charity", "public_private_partnership", "unknown"])
def test_a_likely_owner_is_private_or_public(ownership_type):
    data = likely_private()
    data["ownership"]["type"] = ownership_type
    refused(data, "must be private or public_body")


def test_a_likely_owner_needs_a_planning_source_with_a_reference():
    data = likely_private()
    del data["sources"]["s1"]["planning_reference"]
    refused(data, "needs an ownership source of kind")
    data = likely_private()
    data["ownership"]["sources"] = ["s2"]
    refused(data, "needs an ownership source of kind")


def test_hours_need_a_source():
    data = copy.deepcopy(WALK)
    data["access"]["hours"] = "Always open"
    refused(data, "hours or closures need")


# Rule 3 and section 3.3: evidence for a legal basis.


@pytest.mark.parametrize("missing", ["url", "clause"])
def test_a_legal_basis_needs_url_and_clause(missing):
    data = square()
    del data["sources"]["s1"][missing]
    if missing == "url":
        data["sources"]["s1"]["kind"] = "s106_agreement"
    refused(data, "needs a url" if missing == "url" else "with url, clause and checked date")


def test_a_legal_basis_needs_a_document_check():
    data = square()
    data["verification"]["level"] = "unverified"
    refused(data, "needs verification level")


@pytest.mark.parametrize("kind", ["news", "research", "listing", "openstreetmap"])
def test_a_legal_basis_is_never_taken_from_news_or_leads(kind):
    data = square()
    data["sources"]["s1"]["kind"] = kind
    refused(data, "needs an access source of kind")


def test_a_planning_condition_needs_a_decision_notice():
    data = square()
    data["access"]["basis"] = "planning_condition"
    refused(data, "decision_notice")
    data["sources"]["s1"]["kind"] = "decision_notice"
    data["sources"]["s1"]["clause"] = "Condition 12"
    assert Space.model_validate(data).access.basis == "planning_condition"


@pytest.mark.parametrize("basis", sorted(LEGAL_BASES))
def test_no_legal_basis_from_a_site_visit_alone(basis):
    data = square()
    data["access"]["basis"] = basis
    data["access"]["sources"] = ["s2"]
    refused(data, "needs an access source of kind")


@pytest.mark.parametrize("basis", ["public_land", "permissive", "customers_only"])
def test_other_bases_need_a_source_with_a_url(basis):
    data = copy.deepcopy(WALK)
    data["access"]["basis"] = basis
    data["access"]["sources"] = ["v1"]
    refused(data, "needs an access source with a url")


def test_unknown_basis_needs_no_evidence():
    assert Space.model_validate(WALK).access.basis == "unknown"


def test_site_checked_needs_a_site_visit():
    data = square()
    data["verification"]["level"] = "site_checked"
    del data["sources"]["s2"]
    data["access"]["rules"] = []
    data["access"]["sources"] = ["s1"]
    data["features"] = []
    refused(data, "site_checked needs a site_visit")


def test_step_free_hours_and_features_need_a_source():
    data = copy.deepcopy(WALK)
    del data["access"]["step_free_source"]
    refused(data, "step-free access needs step_free_source")
    data["access"]["step_free_source"] = "s9"
    refused(data, "access.step_free_source names source 's9'")
    data = copy.deepcopy(WALK)
    data["access"]["hours_kind"] = "always"
    refused(data, "need a source id in sources")
    data = square()
    data["features"][0]["source"] = "s9"
    refused(data, "features names source 's9'")
    data = square()
    data["features"][0]["kind"] = data["features"][1]["kind"]
    refused(data, "features lists the same kind twice")


# Rule 4: organisations only.


@pytest.mark.parametrize("name", ["Mr Smith", "Dr. Jones", "Cllr Example", "Dame Example"])
def test_names_with_personal_titles_are_refused(name):
    data = square()
    data["ownership"]["manager"] = name
    refused(data, "Name organisations only")


# Rule 5: plain text.


@pytest.mark.parametrize(
    "text",
    ["<b>Bold</b>", "<script>alert(1)</script>", "[link](https://example.invalid)", "**bold**"],
)
def test_markup_is_refused(text):
    data = square()
    data["summary"] = text
    refused(data, "plain text")


def test_ordinary_punctuation_is_allowed():
    data = square()
    data["summary"] = "Open 07:00 to 23:00; dogs < 10 kg allowed (as stated)."
    assert Space.model_validate(data).summary.startswith("Open")


# Rule 6: out of date after 18 months.


def test_out_of_date_after_18_months():
    space = Space.model_validate(square())  # last reviewed 2026-12-13
    assert not space.may_be_out_of_date(date(2028, 6, 12))
    assert space.may_be_out_of_date(date(2028, 6, 13))


# Shape checks.


def test_unknown_keys_are_refused():
    data = square()
    data["acess"] = {}
    refused(data, "Extra inputs are not permitted")


def test_unquoted_yes_gets_a_helpful_message():
    data = square()
    data["access"]["free_to_enter"] = True
    refused(data, 'write "yes" or "no" in quotes')


def test_swapped_coordinates_are_refused():
    data = square()
    data["location"]["point"] = [53.48, -2.24]
    refused(data, "inside the UK")


def test_id_must_start_with_the_council():
    data = square()
    data["id"] = "other/example-square"
    refused(data, "must start with the council id")


@pytest.mark.parametrize("slug", ["Example-Square", "example_square", "example--square"])
def test_slugs_are_lower_case_with_single_hyphens(slug):
    data = square()
    data["id"] = f"example/{slug}"
    refused(data, "String should match pattern")


def test_councils_need_a_dated_source():
    council = load_yaml(FIXTURES / "councils" / "example.yaml")
    with pytest.raises(ValidationError):
        Council.model_validate({**council, "sources": []})
    undated = {**council, "sources": [{"about": "Name", "url": "https://example.invalid/"}]}
    with pytest.raises(ValidationError):
        Council.model_validate(undated)


def test_council_codes_have_the_right_shape():
    council = load_yaml(FIXTURES / "councils" / "example.yaml")
    Council.model_validate(council)
    with pytest.raises(ValidationError):
        Council.model_validate({**council, "ons_code": "E0800"})


# JSON Schema export.


def test_exported_schema_is_up_to_date():
    assert export.main(["--check"]) == 0


def test_fixtures_match_the_exported_json_schema():
    for path, folder in [
        (export.ROOT / "schema" / "json" / "space.schema.json", FIXTURES / "spaces"),
        (export.ROOT / "schema" / "json" / "council.schema.json", FIXTURES / "councils"),
    ]:
        schema = json.loads(path.read_text(encoding="utf-8"))
        for file in folder.rglob("*.yaml"):
            # JSON has no dates, so compare as the text YAML would hold.
            data = json.loads(json.dumps(load_yaml(file), default=str))
            jsonschema.validate(data, schema)


# Outlines (ADR 0008): from OpenStreetMap or a visit, never from a council plan.


def test_an_outline_names_a_listed_source():
    data = square()
    data["location"]["outline"]["source"] = "s9"
    refused(data, "location.outline names source 's9'")


@pytest.mark.parametrize("source", ["s1"])
def test_an_outline_is_never_taken_from_a_council_document(source):
    data = square()
    data["location"]["outline"]["source"] = source
    refused(data, "never from a council plan")


def test_an_outline_from_a_visit_lists_no_openstreetmap_elements():
    data = square()
    data["location"]["outline"]["source"] = "s2"
    refused(data, "one drawn on a visit lists none")


def test_an_openstreetmap_outline_lists_its_elements():
    data = square()
    data["location"]["outline"]["osm"] = []
    refused(data, "lists its elements in osm")


@pytest.mark.parametrize("element", ["node/1", "way/0", "way/abc", "relation/"])
def test_only_ways_and_relations_can_be_outlines(element):
    data = square()
    data["location"]["outline"]["osm"] = [element]
    refused(data, "String should match pattern")


def test_an_element_is_listed_once():
    data = square()
    data["location"]["outline"]["osm"] = ["way/1", "way/1"]
    refused(data, "lists an element twice")


def test_an_approximate_outline_lists_the_elements_it_was_worked_out_from():
    data = square()
    data["location"]["outline"]["approximate"] = True
    assert Space.model_validate(data).location.outline.approximate
    data["location"]["outline"].update(osm=[], source="s2")
    refused(data, "one drawn on a visit is not marked approximate")


def test_the_accuracy_of_a_point_uses_three_words():
    data = square()
    assert Space.model_validate(data).location.accuracy is None
    data["location"]["accuracy"] = "nearby"
    assert Space.model_validate(data).location.accuracy == "nearby"
    data["location"]["accuracy"] = "roughly"
    refused(data, "'exact', 'nearby' or 'rough'")

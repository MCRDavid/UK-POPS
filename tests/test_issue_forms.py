"""Tests for the GitHub issue forms and the corrections page (blueprint task 7, section 6.6)."""

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from pipeline import build_site

ROOT = Path(__file__).resolve().parent.parent
FORMS = ROOT / ".github" / "ISSUE_TEMPLATE"
FORM_FILES = sorted(path for path in FORMS.glob("*.yml") if path.name != "config.yml")
PUBLIC_WARNING = "**Issues are public.**"
PRIVATE_ROUTE = "Report a vulnerability"
# The labels the forms may add. They were created on GitHub on 13 December 2026; GitHub
# leaves out a label that does not exist, so a new one must be created there too.
LABELS = {"correction", "suggestion", "privacy"}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_the_three_blueprint_forms_exist():
    names = {load(path)["name"] for path in FORM_FILES}
    assert {"Correction", "Suggest a space", "Privacy question"} <= names


def test_blank_issues_are_off_and_security_goes_to_private_reporting():
    config = load(FORMS / "config.yml")
    assert config["blank_issues_enabled"] is False
    urls = [link["url"] for link in config["contact_links"]]
    assert f"{build_site.REPOSITORY_URL}/security/advisories/new" in urls
    assert f"{build_site.SITE_URL}corrections/" in urls


@pytest.mark.parametrize("path", FORM_FILES, ids=lambda p: p.name)
def test_every_form_warns_that_issues_are_public(path):
    form = load(path)
    assert "Issues are public" in form["description"]
    intro = " ".join(
        item["attributes"]["value"] for item in form["body"] if item["type"] == "markdown"
    )
    assert PUBLIC_WARNING in intro
    assert "personal information" in intro
    assert PRIVATE_ROUTE in intro or path.name == "suggest-a-space.yml"
    confirm = [item for item in form["body"] if item.get("id") == "public"]
    assert confirm and all(option["required"] for option in confirm[0]["attributes"]["options"])


@pytest.mark.parametrize("path", FORM_FILES, ids=lambda p: p.name)
def test_every_form_has_unique_ids_and_known_labels(path):
    form = load(path)
    ids = [item["id"] for item in form["body"] if "id" in item]
    assert len(ids) == len(set(ids))
    assert set(form.get("labels", [])) <= LABELS


def test_site_form_links_name_forms_that_exist():
    for url in (
        build_site.CORRECTION_FORM,
        build_site.SUGGESTION_FORM,
        build_site.PRIVACY_FORM,
        build_site.OTHER_FORM,
    ):
        template = parse_qs(urlsplit(url).query)["template"][0]
        assert (FORMS / template).is_file(), url


def test_correction_link_fills_fields_the_form_has():
    url = build_site.correction_link(
        f"{build_site.SITE_URL}spaces/example/fictional-square/", "Fictional Square & Co"
    )
    query = parse_qs(urlsplit(url).query)
    assert query["template"] == ["correction.yml"]
    assert query["space"] == [f"{build_site.SITE_URL}spaces/example/fictional-square/"]
    assert query["title"] == ["Correction: Fictional Square & Co"]
    ids = {item.get("id") for item in load(FORMS / "correction.yml")["body"]}
    assert "space" in ids

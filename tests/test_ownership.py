"""Tests for reading who owns a site from ownership certificates and agreements.
All text here is invented."""

from leads import ownership
from leads.register import file_kind

CERT_A = "Planning application form\nCertificate Of Ownership - Certificate A\nI certify that..."
CERT_B = (
    "Agent details\nCompany: Sample Agents Ltd\n"
    "Certificate Of Ownership - Certificate B\nOwnership Certificate details\n"
    "Name of Owner: Example Estates Limited\nAddress: 1 Sample Street\n"
    "Name of Owner: Jane Example\nAddress: 2 Sample Street\n"
    "Notice given to the Local Planning Authority\n"
)
AGREEMENT = (
    'THIS DEED is dated\nBY:\n(1) EXAMPLE CITY COUNCIL of Town Hall (the "Council")\n'
    "(2) EXAMPLE (NORTH) LIMITED (company number 00000001) whose registered office is at\n"
    '1 Sample Street (the "Owner")\n'
    '(3) Sample Bank PLC (the "Mortgagee")\n(4) John Example of 3 Sample Road\nRECITALS\n'
    "A. The Owner is the registered proprietor of the freehold of the Site under title "
    "number EX000. B. The Council is the local planning authority."
)


def test_certificate_a_is_read():
    rows = ownership.facts([CERT_A], "ownership certificate or application form")
    assert rows[0]["topic"] == "certificate A"
    assert "only owner" in rows[0]["detail"]


def test_certificate_from_the_file_description_when_the_text_has_none():
    rows = ownership.facts([""], "ownership certificate or application form", "Certificate B.pdf")
    assert rows[0]["topic"] == "certificate B"


def test_the_heading_wins_over_notes_that_mention_other_letters():
    text = "Notes: use Certificate A if the applicant is the sole owner.\n" + CERT_B
    assert ownership.certificate([text]) == "B"


def test_forms_do_not_list_the_owner_definition_as_an_owner_sentence():
    text = CERT_A + "\n'owner' means a person having a freehold interest in the land."
    topics = [
        r["topic"] for r in ownership.facts([text], "ownership certificate or application form")
    ]
    assert topics == ["certificate A"]


def test_certificate_b_keeps_organisations_and_leaves_people_out():
    rows = ownership.facts([CERT_B], "ownership certificate or application form")
    owners = next(r for r in rows if r["topic"] == "owners given notice")
    assert owners["organisations"] == "Example Estates Limited"
    assert "Jane" not in str(rows)


def test_older_forms_label_owners_only_name_after_the_heading():
    text = (
        "Applicant\nName Other Example Ltd\n"
        "Certificate of Ownership - Certificate B\nNotice recipient\n"
        "  Name          Example Homes Ltd c/o Someone\n"
    )
    assert ownership.owners_on_certificate([text]) == ["Example Homes Ltd"]


def test_agreement_parties_are_organisations_only():
    rows = ownership.facts([AGREEMENT], "legal agreement")
    party_row = next(r for r in rows if r["topic"] == "parties to the agreement")
    named = party_row["organisations"].split("; ")
    assert "EXAMPLE (NORTH) LIMITED (Owner)" in named
    assert "Sample Bank PLC (Mortgagee)" in named
    assert not any("John" in name for name in named)


def test_agreement_owner_sentence_is_found_with_its_page():
    rows = ownership.facts(["cover page", AGREEMENT], "legal agreement")
    owner = next(r for r in rows if r["topic"] == "who owns the land")
    assert owner["page"] == 2
    assert "registered proprietor" in owner["detail"]


def test_other_kinds_give_nothing():
    assert ownership.facts([AGREEMENT], "decision notice") == []


def test_the_register_flags_certificates_and_forms():
    for description in ("Certificate B [PP-1]_Redacted.pdf", "ApplicationFormRedacted.pdf"):
        file = {"description": description, "date": "1/1/2026", "format": "PDF"}
        assert file_kind(file) == "ownership certificate or application form"

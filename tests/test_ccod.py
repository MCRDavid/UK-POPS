"""Tests for the HM Land Registry companies file reader, with an invented file."""

import zipfile
from pathlib import Path

import pytest

from leads import ccod

FIXTURES = Path(__file__).parent / "fixtures" / "data"
HEADER = (
    "Title Number,Tenure,Property Address,District,County,Region,Postcode,"
    "Multiple Address Indicator,Price Paid,Proprietor Name (1),"
    "Company Registration No. (1),Proprietorship Category (1),Proprietor (1) Address (1)\n"
)
ROWS = (
    "EX1,Freehold,Example Square and 1 Sample Street,X,X,X,EX1 1AA,N,,"
    "Example Estates Limited,00000001,Limited Company or Public Limited Company,Somewhere\n"
    "EX2,Leasehold,Unit 3 Other Road,X,X,X,EX1 1AA,N,,"
    "Example Borough Council,,Local Authority,Town Hall\n"
    "EX3,Freehold,Far Away House,X,X,X,EX9 9ZZ,N,,Elsewhere Limited,00000002,"
    "Limited Company or Public Limited Company,Somewhere\n"
)


def fake_fetch(url):
    assert url.startswith(ccod.POSTCODES_URL)
    return {"result": [{"postcode": "EX1 1AA"}]}


def write_csv(tmp_path, text=HEADER + ROWS):
    path = tmp_path / "CCOD_FULL_TEST.csv"
    path.write_text(text, encoding="utf-8")
    return path


def test_titles_at_nearby_postcodes_are_listed_name_matches_first(tmp_path):
    targets = [
        {
            "id": "example/example-square",
            "name": "Example Square",
            "other_names": [],
            "point": (-2.24, 53.48),
        }
    ]
    leads = ccod.find(
        ccod.read_rows(write_csv(tmp_path)), targets, fake_fetch, lambda s: None, lambda m: None
    )
    assert [lead["title"] for lead in leads] == ["EX1", "EX2"]
    assert leads[0]["shared_words"] == "example"
    assert leads[1]["category"] == "Local Authority"


def test_a_zip_is_read_too(tmp_path):
    path = tmp_path / "CCOD.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("CCOD_FULL_TEST.csv", HEADER + ROWS)
    assert len(list(ccod.read_rows(path))) == 3


def test_a_changed_header_is_refused_clearly(tmp_path):
    with pytest.raises(ValueError, match="no column for"):
        list(ccod.read_rows(write_csv(tmp_path, "Title,Somewhere\nEX1,X\n")))


def test_spaces_waits_between_postcode_lookups_and_writes_leads(tmp_path):
    waits = []
    targets = ccod.spaces(FIXTURES)
    leads = ccod.find(
        ccod.read_rows(write_csv(tmp_path)), targets, fake_fetch, waits.append, lambda m: None
    )
    assert waits == [ccod.GAP_SECONDS] * (len(targets) - 1)
    path = ccod.write(leads, tmp_path / "out")
    assert path.read_text(encoding="utf-8").startswith("space,space_name,title")


def test_common_words_do_not_count_as_a_match():
    assert ccod.words("The Square, Manchester") == set()
    assert ccod.words("Kampus Square") == {"kampus"}


def test_title_numbers_from_documents_are_listed(tmp_path):
    found = []
    rows = list(ccod.watch_titles(ccod.read_rows(write_csv(tmp_path)), {"EX3"}, found))
    assert len(rows) == 3
    assert [row["title"] for row in found] == ["EX3"]
    path = ccod.write_titles(found, tmp_path / "out")
    assert "Elsewhere Limited" in path.read_text(encoding="utf-8")

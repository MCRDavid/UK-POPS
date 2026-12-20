"""Tests for the HM Land Registry companies file download, with invented answers."""

import io
import zipfile

import pytest

from leads import ccod_fetch

HEADER = "Title Number,Tenure,Property Address,Postcode,Proprietor Name (1)\n"
ROWS = (
    "EX1,Freehold,1 Example Square,M1 1AA,Example Estates Limited\n"
    "EX2,Freehold,2 Example Road,MK1 1AA,Other Limited\n"
    "EX3,Leasehold,3 Example Lane,M50 2ZZ,Sample Limited\n"
    "EX4,Freehold,No postcode,,Blank Limited\n"
)


def test_newest_full_file_is_picked():
    metadata = {
        "result": {
            "resources": [
                {"file_name": "CCOD_COU_2026_12.zip"},
                {"file_name": "CCOD_FULL_2026_11.zip"},
                {"file_name": "CCOD_FULL_2026_12.zip"},
            ]
        }
    }
    assert ccod_fetch.full_file_name(metadata) == "CCOD_FULL_2026_12.zip"


def test_no_full_file_is_an_error():
    with pytest.raises(ccod_fetch.ApiError):
        ccod_fetch.full_file_name({"result": {"resources": [{"file_name": "x.csv"}]}})


def test_download_link_is_read_from_the_answer():
    def get(url):
        assert url == f"{ccod_fetch.API}/datasets/ccod/CCOD_FULL_2026_12.zip"
        return {"success": True, "result": {"download_url": "https://example.invalid/f.zip"}}

    assert ccod_fetch.download_link(get, "CCOD_FULL_2026_12.zip") == "https://example.invalid/f.zip"


def test_refused_download_is_an_error():
    def get(url):
        return {"success": False, "error": "You have not yet signed the licence for this dataset"}

    with pytest.raises(ccod_fetch.ApiError, match="licence"):
        ccod_fetch.download_link(get, "CCOD_FULL_2026_12.zip")


@pytest.mark.parametrize(
    ("postcode", "expected"),
    [("M1 1AA", True), ("m50 2zz", True), ("MK1 1AA", False), ("SK1 1AA", False), ("", False)],
)
def test_postcode_areas(postcode, expected):
    assert ccod_fetch.in_areas(postcode) is expected


def test_only_rows_in_our_areas_are_kept(tmp_path):
    archive = tmp_path / "CCOD_FULL_TEST.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("CCOD_FULL_TEST.csv", HEADER + ROWS)
    out = tmp_path / "out" / ccod_fetch.OUT_NAME
    assert ccod_fetch.filter_zip(archive, out) == (4, 2)
    text = out.read_text(encoding="utf-8")
    assert text.startswith("Title Number,")
    assert "EX1" in text and "EX3" in text and "EX2" not in text


def test_file_without_postcode_column_is_refused():
    with pytest.raises(ValueError):
        ccod_fetch.filter_rows(io.StringIO("Title Number,Tenure\nEX1,Freehold\n"), io.StringIO())


def test_missing_key_stops_before_any_request(monkeypatch, capsys):
    monkeypatch.delenv(ccod_fetch.KEY_VARIABLE, raising=False)
    assert ccod_fetch.main(["--out", "unused"]) == 1
    assert ccod_fetch.KEY_VARIABLE in capsys.readouterr().err

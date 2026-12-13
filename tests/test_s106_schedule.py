"""Tests for the S106 schedule reader. Invented PDFs only; no council site is contacted."""

import csv

import pytest
from pdf_helper import make_pdf

from leads import s106_schedule

# Laid out like Manchester's schedule: a contents page, then one ward per page, each
# agreement starting with its reference and its cells spread over several lines.
PDF = make_pdf(
    [
        [
            "Contents",
            "Example Ward ..................... 2",
            "Other Ward ....................... 4",
        ],
        [
            "Version: 01 January 2026 09:00",
            "Example Ward",
            "Application Location Obligations Trigger Required Received Balance",
            "100001/FO/2020 Example Square",
            "Public Realm (Facilities/Infrastructure) Commencement",
            "Funds Committed (Spend Commenced)",
            "100002/FO/2021 Example Road Affordable Housing Trigger Not Met",
        ],
        [
            "Version: 01 January 2026 09:00",
            "Affordable Housing",
            "100003/JO/2022/C1 Example Yard Walkway and public access Pending",
        ],
        [
            "Version: 01 January 2026 09:00",
            "Other Ward",
            "100004/FO/2022 Example Walk riverside walkway, management plan",
            "Trigger Not Met",
        ],
    ]
)
URL = "https://example.invalid/schedule.pdf"


def test_splits_the_schedule_into_one_record_per_agreement():
    found = s106_schedule.records(PDF)
    assert [(page, ward, ref) for page, ward, ref, _ in found] == [
        (2, "Example Ward", "100001/FO/2020"),
        (2, "Example Ward", "100002/FO/2021"),
        (3, "Example Ward", "100003/JO/2022/C1"),
        (4, "Other Ward", "100004/FO/2022"),
    ]
    assert "Commencement" in found[0][3]  # a cell from a following line joins its record


def test_a_heading_not_in_the_contents_is_not_taken_as_a_ward():
    pages = [page for page, ward, _, _ in s106_schedule.records(PDF) if ward == "Example Ward"]
    assert pages == [2, 2, 3]


def test_lists_agreements_about_public_space_with_their_status():
    matches = s106_schedule.read(PDF, "example", URL)
    assert [(m.reference, m.ward, m.status) for m in matches] == [
        ("100001/FO/2020", "Example Ward", "Funds Committed (Spend Commenced)"),
        ("100003/JO/2022/C1", "Example Ward", "Pending"),
        ("100004/FO/2022", "Other Ward", "Trigger Not Met"),
    ]
    assert matches[0].keywords == ["public realm"]
    assert matches[2].keywords == ["management plan", "walkway"]


def test_lists_schedules_from_council_files(tmp_path):
    (tmp_path / "example.yaml").write_text(f"id: example\ns106_publications:\n  - {URL}\n")
    (tmp_path / "other.yaml").write_text("id: other\n")
    assert s106_schedule.schedules(tmp_path) == [("example", URL)]


def test_the_real_council_files_name_manchesters_schedule():
    assert any(council == "manchester" for council, _ in s106_schedule.schedules())


class Fake:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        return self.responses.pop(0)


def test_downloads_once_then_uses_the_cache(tmp_path):
    fake = Fake((200, {}, PDF))
    first = s106_schedule.download(URL, fake, tmp_path, sleep=lambda s: None)
    again = s106_schedule.download(URL, fake, tmp_path, sleep=lambda s: None)
    assert first == again == PDF
    assert fake.urls == [URL]


def test_waits_at_least_5_seconds_between_requests(tmp_path):
    waits = []
    s106_schedule.download(URL, Fake((200, {}, PDF)), tmp_path, waits.append, first=False)
    assert waits == [5]


@pytest.mark.parametrize("status", [429, 503])
def test_stops_when_the_council_asks(tmp_path, status):
    with pytest.raises(s106_schedule.Stopped):
        s106_schedule.download(URL, Fake((status, {}, b"")), tmp_path, sleep=lambda s: None)
    assert not list(tmp_path.iterdir())


def test_main_writes_the_review_queue(tmp_path):
    councils = tmp_path / "councils"
    councils.mkdir()
    (councils / "example.yaml").write_text(f"id: example\ns106_publications:\n  - {URL}\n")
    code = s106_schedule.main(
        ["--out", str(tmp_path / "out"), "--councils", str(councils), "--cache", str(tmp_path)],
        fetch=Fake((200, {}, PDF)),
        sleep=lambda s: None,
    )
    assert code == 0
    with (tmp_path / "out" / "s106-leads.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["reference"] for row in rows] == [
        "100001/FO/2020",
        "100003/JO/2022/C1",
        "100004/FO/2022",
    ]
    assert rows[0]["status"] == "Funds Committed (Spend Commenced)"
    assert rows[0]["council"] == "example"


def test_main_reads_a_local_pdf(tmp_path):
    pdf = tmp_path / "schedule.pdf"
    pdf.write_bytes(PDF)
    assert s106_schedule.main(["--pdf", str(pdf), "--out", str(tmp_path / "out")]) == 0


def test_main_fails_on_other_errors(tmp_path):
    councils = tmp_path / "councils"
    councils.mkdir()
    (councils / "example.yaml").write_text(f"id: example\ns106_publications:\n  - {URL}\n")
    code = s106_schedule.main(
        ["--out", str(tmp_path / "out"), "--councils", str(councils), "--cache", str(tmp_path)],
        fetch=Fake((404, {}, b"")),
        sleep=lambda s: None,
    )
    assert code == 1


@pytest.mark.parametrize("status", [401, 403])
def test_a_refusal_is_not_retried_and_the_run_carries_on(tmp_path, status):
    councils = tmp_path / "councils"
    councils.mkdir()
    other = "https://example.invalid/other.pdf"
    (councils / "example.yaml").write_text(
        f"id: example\ns106_publications:\n  - {URL}\n  - {other}\n"
    )
    fake = Fake((status, {}, b""), (200, {}, PDF))
    code = s106_schedule.main(
        ["--out", str(tmp_path / "out"), "--councils", str(councils), "--cache", str(tmp_path)],
        fetch=fake,
        sleep=lambda s: None,
    )
    assert code == 0
    assert fake.urls == [URL, other]  # one try each, no retry
    summary = (tmp_path / "out" / "s106-summary.txt").read_text()
    assert f"Refused: {URL} refused the request (HTTP {status})" in summary
    assert "--pdf" in summary

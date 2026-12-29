"""Tests for leads.documents with invented documents (tests/fixtures/README.md)."""

import pytest
from pdf_helper import make_pdf

from leads import documents

NOTICE = [
    [
        "Example Council. Decision notice for EX/0000/2020.",
        "Applicant: A Person",
        "1) The development shall begin within three years.",
        "2) Before first occupation, a scheme for public access to the new square shall be",
        "agreed. The square shall then be open to the public from 07:00 to 23:00.",
    ],
    ["3) Landscaping shall follow the public realm plan.", "Reason: to keep the area tidy."],
]


def settings(**overrides):
    return documents.Settings(**{"gap_seconds": 5, "max_files": 10, **overrides})


def row(url="https://register.invalid/pr/sfc/servlet.shepherd/version/download/1", **extra):
    return {
        "council": "example",
        "reference": "EX/0000/2020",
        "date": "01/06/2020",
        "description": "Decision notice",
        "kind": "decision notice",
        "format": "PDF",
        "url": url,
        **extra,
    }


def test_finds_passages_with_their_condition_and_page():
    found = documents.passages(documents.pdf_pages(make_pdf(NOTICE)))
    topics = [item["topic"] for item in found]
    assert topics[0] == "public access"
    assert "public realm" in topics
    first = found[0]
    assert first["page"] == 1
    assert first["near"] == "numbered item 2"
    assert "public access to the new square" in first["passage"]
    realm = next(item for item in found if item["topic"] == "public realm")
    assert realm["page"] == 2 and realm["near"] == "numbered item 3"


def test_names_a_clause_or_schedule_when_there_is_one():
    text = "SCHEDULE 4\nThe Owner shall permit access by the public to the Walkway at all times."
    found = documents.passages([text])
    assert found[0]["near"] == "Schedule 4"


def test_long_sentences_are_cut_and_names_are_removed():
    text = "Applicant: A Person\n" + "word " * 200 + "public access " + "word " * 200 + "."
    found = documents.passages([text])
    assert len(found[0]["passage"]) <= documents.SNIPPET_LIMIT + 6
    assert "public access" in found[0]["passage"]
    assert all("A Person" not in item["passage"] for item in found)


def test_reads_each_file_once_with_a_gap_and_keeps_no_copy(tmp_path):
    pdf = make_pdf(NOTICE)
    sleeps, logged = [], []
    files = [row(), row(url="https://register.invalid/2", format="DOCX")]
    result = documents.read_all(
        files, lambda url: (200, pdf), settings(), logged.append, sleeps.append
    )
    assert result.read == 1 and result.not_pdf == 1
    assert sleeps == []  # only one PDF, so no gap was needed
    assert result.findings and result.findings[0]["reference"] == "EX/0000/2020"
    assert not any("A Person" in line for line in logged)
    documents.write(result, tmp_path)
    assert not list(tmp_path.glob("*.pdf"))
    assert (tmp_path / "document-findings.csv").read_text().count("\n") > 1


def test_stops_when_refused_and_waits_between_files():
    calls, sleeps = [], []

    def fetch(url):
        calls.append(url)
        return (403, b"") if len(calls) == 2 else (200, make_pdf(NOTICE))

    files = [row(url=f"https://register.invalid/{n}") for n in range(4)]
    result = documents.read_all(files, fetch, settings(), lambda _: None, sleeps.append)
    assert len(calls) == 2
    assert sleeps == [5]
    assert "403" in result.stopped
    assert result.left == 3


def test_scanned_and_broken_files_are_reported_not_fatal(monkeypatch):
    monkeypatch.setattr(documents, "ocr_available", lambda: False)
    blank = make_pdf([[]])
    answers = iter([(200, blank), (200, b"<html>login</html>"), (200, b"%PDF-broken")])
    files = [row(url=f"https://register.invalid/{n}") for n in range(3)]
    result = documents.read_all(
        files, lambda _: next(answers), settings(), lambda _: None, lambda _: None
    )
    assert result.read == 1 and result.no_text == 1 and result.failed == 2


def test_agreements_are_read_first(tmp_path):
    path = tmp_path / "files.csv"
    path.write_text(
        "council,reference,date,description,kind,format,size,url\n"
        "example,A,,Plan,management or public realm plan,PDF,1 MB,https://x.invalid/1\n"
        "example,B,,S106,legal agreement,PDF,1 MB,https://x.invalid/2\n"
        "example,C,,Notice,decision notice,PDF,1 MB,https://x.invalid/3\n",
        encoding="utf-8",
    )
    assert [r["reference"] for r in documents.read_files_csv(path)] == ["B", "C", "A"]


def test_settings_refuse_a_gap_under_the_minimum(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("documents:\n  gap_seconds: 0.5\n", encoding="utf-8")
    try:
        documents.Settings.load(path)
    except ValueError:
        return
    raise AssertionError("a 2 second gap was accepted")


def test_scanned_pages_are_read_with_ocr_and_marked_for_checking():
    scanned = make_pdf([["A page with a text layer."], []])
    calls = []

    def fake_ocr(data, number):
        calls.append(number)
        return documents.Page("12) The square shall be open to the public at all times.", 64.0)

    logged = []
    result = documents.read_all(
        [row()], lambda _: (200, scanned), settings(), logged.append, lambda _: None, fake_ocr
    )
    assert calls == [2]  # only the page without text
    assert result.ocr_files == 1 and result.no_text == 0
    finding = result.findings[0]
    assert finding["page"] == 2
    assert finding["text_from"] == "OCR, mean confidence 64%"
    assert finding["check"].startswith("low OCR confidence")
    assert any("OCR, mean confidence 64%" in line for line in logged)


def test_ocr_page_cap_leaves_the_rest_for_reading_by_eye():
    blank = make_pdf([[], [], []])
    pages, unread = documents.read_pages(
        blank, settings(ocr_max_pages=1), lambda data, n: documents.Page("text", 95.0)
    )
    assert [p.ocr_confidence for p in pages] == [95.0, None, None]
    assert unread == 2


def test_tesseract_tsv_becomes_text_with_a_mean_confidence():
    names = "level page_num block_num par_num line_num word_num left top width height conf text"
    header = names.replace(" ", "\t")
    rows = [
        "5\t1\t1\t1\t1\t1\t0\t0\t1\t1\t90\tPublic",
        "5\t1\t1\t1\t1\t2\t0\t0\t1\t1\t70\taccess.",
        "4\t1\t2\t1\t1\t0\t0\t0\t1\t1\t-1\t",
        "5\t1\t2\t1\t1\t1\t0\t0\t1\t1\t80\tReason",
    ]
    page = documents.tsv_to_page("\n".join([header, *rows]))
    assert page.text == "Public access.\n\nReason"
    assert page.ocr_confidence == 80.0


def test_real_ocr_reads_a_rendered_page():
    if not documents.ocr_available():
        pytest.skip("tesseract and pdftoppm are not installed")
    pdf = make_pdf([["The square shall be open to the public."]])
    page = documents.ocr_page(pdf, 1)
    assert "open to the public" in page.text
    assert page.ocr_confidence > 50


def test_personal_details_mid_line_are_removed():
    # Invented people and details, laid out as a council letter header on one line.
    text = (
        "Address: Example Square Ward(s): Example Ward Applicant: Mr Alex Invented Example "
        "Estates Ltd Agent (if any): Ms Sam Madeup Example Planning LLP Case officer: "
        "Robin Fictional Tel: 0161 000 0000 Email: robin.fictional@example.invalid "
        "Proposal: Change of use of the public realm to an events space. Signed: Jo Notreal."
    )
    found = documents.passages([text])
    joined = " ".join(item["passage"] for item in found)
    for detail in ("Alex", "Invented", "Madeup", "Robin", "Fictional", "0161", "@", "Notreal"):
        assert detail not in joined, detail
    assert "public realm to an events space" in joined


def test_scrub_keeps_ordinary_text():
    sentence = "The square shall be open to the public between 07:00 and 23:00."
    assert documents.scrub(sentence) == sentence


def test_building_works_management_plans_are_not_listed():
    text = (
        "6) The development shall follow the construction management plan.\n\n"
        "7) A management plan for the public square shall be agreed before first use."
    )
    found = documents.passages([text])
    assert [item["near"] for item in found] == ["numbered item 7"]


def test_wider_words_find_plazas_routes_and_hours():
    text = (
        "9) The new plaza shall be completed before first occupation.\n\n"
        "10) The pedestrian through route shall be kept open between 07:00 and 23:00 "
        "and at all times during events.\n\n"
        "11) The pocket park shall not be closed to the public except for maintenance.\n\n"
        "12) The gates shall stay open 24 hours a day."
    )
    topics = {item["topic"] for item in documents.passages([text])}
    assert {"public space", "hours or closures"} <= topics


def test_stock_wording_is_not_listed():
    text = (
        "4) The contact number shall be displayed in a publicly accessible location.\n\n"
        "5) The report shall make information about the heritage interest publicly "
        "accessible.\n\n"
        "6) The site has good access to public transport.\n\n"
        "7) The viability report was uploaded to Public Access.\n\n"
        "Can the site be seen from a public road, public footpath, bridleway or other public "
        "land?\n\n"
        "8) The walkway shall be open to the public at all times."
    )
    found = documents.passages([text])
    assert [item["near"] for item in found if item["topic"] == "public access"] == [
        "numbered item 8"
    ]
    assert not any("be seen from" in item["passage"] for item in found)


def test_files_not_reached_wait_for_the_next_run(tmp_path):
    pdf = make_pdf(NOTICE)
    files = [row(url=f"https://register.invalid/{n}") for n in range(5)]
    limited = settings()
    limited.max_files = 2
    result = documents.read_all(
        files, lambda _: (200, pdf), limited, lambda _: None, lambda _: None
    )
    assert result.read == 2 and result.left == 3
    assert result.waiting == files[2:]
    queue = tmp_path / "cache" / "queue.csv"
    documents.write_queue(result.waiting, queue)
    new = tmp_path / "new.csv"
    documents.write_queue([files[4], row(url="https://register.invalid/new")], new)
    # The queue comes first, and a file in both lists is read once.
    urls = [r["url"].rsplit("/", 1)[1] for r in documents.read_files_csv(queue, new)]
    assert urls == ["2", "3", "4", "new"]
    assert documents.read_files_csv(tmp_path / "none.csv") == []


def test_the_time_limit_keeps_the_rest_for_the_next_run():
    now = [0.0]

    def fetch(_):
        now[0] += 40
        return 200, make_pdf(NOTICE)

    files = [row(url=f"https://register.invalid/{n}") for n in range(4)]
    limited = settings()
    limited.max_minutes = 1
    saved = []
    result = documents.read_all(
        files,
        fetch,
        limited,
        lambda _: None,
        lambda _: None,
        clock=lambda: now[0],
        progress=saved.append,
    )
    assert result.read == 2 and result.waiting == files[2:]
    # Saved before each file, without that file, so one that crashes is not tried forever.
    assert saved == [files[1:], files[2:]]


def test_a_refusal_keeps_the_refused_file_and_the_rest():
    files = [row(url=f"https://register.invalid/{n}") for n in range(3)]
    result = documents.read_all(
        files, lambda _: (429, b""), settings(), lambda _: None, lambda _: None
    )
    assert result.waiting == files and result.left == 3


def test_plans_about_managing_a_space_are_read_before_drawings():
    plan = "management or public realm plan"
    assert documents.reading_order(row(kind="legal agreement")) == 0
    assert documents.reading_order(row(kind="decision notice")) == 1
    assert documents.reading_order(row(kind=plan, description="Landscape Management Plan")) == 2
    assert documents.reading_order(row(kind=plan, description="Landscape layout")) == 3


def test_the_config_keeps_the_reader_inside_the_job():
    config = documents.Settings.load(documents.CONFIG)
    assert config.gap_seconds >= documents.MIN_GAP_SECONDS
    assert 0 < config.max_minutes <= 120

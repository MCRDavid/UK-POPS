"""Tests for leads.documents with invented documents (tests/fixtures/README.md)."""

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


def test_scanned_and_broken_files_are_reported_not_fatal():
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


def test_settings_refuse_a_gap_under_five_seconds(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("documents:\n  gap_seconds: 2\n", encoding="utf-8")
    try:
        documents.Settings.load(path)
    except ValueError:
        return
    raise AssertionError("a 2 second gap was accepted")

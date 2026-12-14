"""Tests for the council register lead finder. Invented pages only; no council site is
contacted. The browser test serves a fictional register from this machine."""

import csv
import functools
import http.server
import os
import shutil
import threading
from pathlib import Path
from typing import ClassVar

import pytest

from leads import register

FIXTURES = Path(__file__).parent / "fixtures" / "register"

RESULTS = """Search results
Planning Applications
View results as a table
Reference
EX/0001/2020
Application type
Full planning permission
Site address
1 Example Square
Exampletown
Description
New public square
Status
Final
Reference
EX/0002/2021
Status
Closed
Planning Appeals

No results found
"""

RECORD = """Back
Application Reference
EX/0001/2020
Description
New public square
Site address
1 Example Square
Exampletown
Details
Application type\t Full planning permission
Applicant\t An Invented Person
Status\t Final
Officer\t Another Invented Person
Decision notice sent date\t 1/9/2020
Wards\t Example Ward
"""

FILES = """Date\tDescription\tDownload
1/9/2020\t100001.pdf\tDownload (PDF, 100KB)
2/3/2020\tSection 106 agreement\tDownload (PDF, 2MB)
2/3/2020\tRE_ about the plan.eml\tDownload (EML, 1MB)
Showing 1 to 3 of 3 results
"""
LINKS = [{"text": f"Download (PDF, {n})", "href": f"https://example.invalid/f{n}"} for n in "abc"]


def test_reads_planning_applications_from_search_results():
    found = register.parse_results(RESULTS)
    assert [item["reference"] for item in found] == ["EX/0001/2020", "EX/0002/2021"]
    assert found[0]["site_address"] == "1 Example Square, Exampletown"
    assert found[1]["status"] == "Closed"


def test_reads_a_record_without_the_names_of_people():
    details = register.parse_details(RECORD)
    assert details["Status"] == "Final"
    assert "Applicant" not in details and "Officer" not in details
    assert register.reference_of(RECORD) == "EX/0001/2020"
    assert register.field_after(RECORD, ("Site address",)) == "1 Example Square, Exampletown"
    assert register.decision_date_of(details) == "1/9/2020"


def test_flags_the_files_that_matter():
    files = register.parse_files(FILES, LINKS)
    assert [f["url"] for f in files] == [link["href"] for link in LINKS]
    kinds = [register.file_kind(f, "1/9/2020") for f in files]
    assert kinds == ["decision notice (by date)", "legal agreement", ""]  # never an email


def test_redact_removes_names_in_free_text():
    assert "Invented" not in str(register.redact({"text": RECORD}))


def test_the_user_agent_names_the_project(monkeypatch):
    monkeypatch.setenv("UKPOPS_CONTACT_EMAIL", "someone@example.invalid")
    agent = register.finder_user_agent()
    assert agent.startswith("UK-POPS-register/")
    assert "https://github.com/MCRDavid/UK-POPS" in agent and "someone@example.invalid" in agent


def test_the_config_is_polite():
    settings = register.Settings.load()
    assert settings.gap_seconds >= register.MIN_GAP_SECONDS
    assert settings.keywords and settings.max_pages <= 300


def test_reads_references_from_lead_files(tmp_path):
    path = tmp_path / "leads.csv"
    path.write_text("area_name,reference\nManchester,EX/1\nSalford,EX/2\n,EX/3\n")
    assert register.references_from(path) == {"manchester": ["EX/1"], "salford": ["EX/2"]}


class Handler(http.server.SimpleHTTPRequestHandler):
    """Serves the invented register: /register, /pr/s/detail/rec1 and its files page."""

    routes: ClassVar[dict[str, str]] = {
        "/register": "register.html",
        "/pr/s/detail/rec1": "rec1.html",
        "/pr/s/detail/rec1/files": "files.html",
    }
    agents: ClassVar[list[str]] = []

    def do_GET(self):  # the name http.server expects
        Handler.agents.append(self.headers.get("User-Agent", ""))
        name = self.routes.get(self.path)
        if not name:
            self.send_error(404)
            return
        body = (FIXTURES / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def _chrome() -> str | None:
    return os.environ.get("CHROME_PATH") or shutil.which("google-chrome")


@pytest.mark.e2e
def test_finds_flags_and_remembers_on_an_invented_register(tmp_path):
    chrome = _chrome()
    if not chrome:
        if os.environ.get("UKPOPS_REQUIRE_SITE_TESTS"):
            pytest.fail("No Chrome found")
        pytest.skip("No Chrome found; set CHROME_PATH")
    from playwright.sync_api import sync_playwright

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    settings = register.Settings(keywords=["public square"], gap_seconds=5, max_pages=20)
    state = register.State()
    lines: list[str] = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=chrome)
            page = browser.new_context(user_agent=register.finder_user_agent()).new_page()
            targets = [("example", f"{base}/register")]
            terms = {"example": ["public square"]}
            waits: list[float] = []
            result = register.find(
                settings, page, targets, terms, state, set(), lines.append, waits.append
            )
            again = register.find(
                settings, page, targets, terms, state, set(), lines.append, waits.append
            )
            browser.close()
    finally:
        server.shutdown()
    assert not result.stopped, result.stopped
    assert [a["reference"] for a in result.applications] == ["EX/0001/2020"]
    application = result.applications[0]
    assert application["site_address"] == "1 Example Square, Exampletown"
    assert application["files"] == 5 and application["flagged_files"] == 3
    assert [f["kind"] for f in result.files] == [
        "decision notice (by date)",
        "legal agreement",
        "management or public realm plan",
    ]
    assert all(w >= 5 for w in waits)
    assert again.skipped == 1 and not again.applications  # read before, so skipped
    assert all(agent.startswith("UK-POPS-register/") for agent in Handler.agents)
    assert "Invented Person" not in "\n".join(lines)
    register.write(result, tmp_path)
    with (tmp_path / "register-files.csv").open(encoding="utf-8") as handle:
        assert len(list(csv.DictReader(handle))) == 3


def test_references_wait_in_a_queue_until_read(tmp_path):
    state = register.State()
    state.add_pending("manchester", ["EX/1", "EX/2"])
    state.add_pending("manchester", ["EX/2", "EX/3"])
    path = tmp_path / "state.json"
    state.save(path)
    assert register.State.load(path).pending == {"manchester": ["EX/1", "EX/2", "EX/3"]}


def test_leads_found_only_by_a_weak_keyword_are_not_queued(tmp_path):
    path = tmp_path / "planit.csv"
    path.write_text(
        'keywords,area_name,reference\n"""management plan""",Manchester,EX/1\n'
        '"""management plan""; walkway",Manchester,EX/2\n'
    )
    found = register.references_from(path, ('"management plan"',))
    assert found == {"manchester": ["EX/2"]}


def test_hand_lookups_are_queued_once(tmp_path):
    state = register.State()
    state.add_lookups({"example": ["EX/1/2020", "EX/2/2020"]})
    assert state.pending["example"] == ["EX/1/2020", "EX/2/2020"]
    state.pending["example"].remove("EX/1/2020")  # read by a run
    path = tmp_path / "state.json"
    state.save(path)
    again = register.State.load(path)
    again.add_lookups({"example": ["EX/1/2020", "EX/2/2020", "EX/3/2020"]})
    assert again.pending["example"] == ["EX/2/2020", "EX/3/2020"]


def test_settings_read_lookups():
    settings = register.Settings.load()
    assert isinstance(settings.lookups, dict)

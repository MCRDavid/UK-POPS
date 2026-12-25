"""Tests for the council register lead finder. Invented pages only; no council site is
contacted. The browser test serves a fictional register from this machine."""

import base64
import csv
import datetime
import functools
import http.server
import json
import os
import shutil
import threading
from pathlib import Path
from typing import ClassVar
from urllib.parse import parse_qs, urlsplit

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
    assert settings.keywords and settings.max_pages <= 2000
    # A time limit inside the workflow job's own limit, so a long run keeps its work.
    assert 0 < settings.max_minutes <= 180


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


def test_references_come_first_and_keyword_searches_are_shuffled():
    searches = [("a", "u", "EX/1"), ("a", "u", "one"), ("a", "u", "two"), ("a", "u", "three")]
    orders = {
        tuple(register.search_order(searches, {"EX/1"}, register.random.Random(seed)))
        for seed in range(20)
    }
    assert all(order[0] == ("a", "u", "EX/1") for order in orders)
    assert len(orders) > 1  # different nights, different orders
    assert all(sorted(order) == sorted(searches) for order in orders)


def test_knows_the_last_page_of_results():
    assert not register._last_results_page({"text": "Showing 1 to 25 of 112 results"})
    assert register._last_results_page({"text": "Showing 101 to 112 of 112 results"})
    assert register._last_results_page({"text": "no count shown"})


def test_where_each_search_stopped_is_remembered(tmp_path):
    state = register.State(cursors={"manchester|public access": 5})
    path = tmp_path / "state.json"
    state.save(path)
    assert register.State.load(path).cursors == {"manchester|public access": 5}


def test_stops_cleanly_at_the_time_limit():
    now = [0.0]
    settings = register.Settings(keywords=[], max_pages=100, max_minutes=10)
    result = register.Result()
    browser = register.Browser(None, settings, result, print, lambda s: None, lambda: now[0])
    browser._before()
    now[0] = 601
    with pytest.raises(register.Stopped, match="time limit"):
        browser._before()
    assert result.capped


def test_reads_planit_references_from_uid_when_reference_is_empty(tmp_path):
    path = tmp_path / "planit-leads.csv"
    path.write_text("reference,uid,area_name\n,EX/0001/2020,Manchester\nEX/2,EX/9,Salford\n")
    assert register.references_from(path) == {
        "manchester": ["EX/0001/2020"],
        "salford": ["EX/2"],
    }


def test_recent_decisions_search_is_an_advanced_search_address():
    url = register.recent_search_url(
        "https://register.example/pr/s/register-view?c__r=Arcus_BE_Public_Register",
        "pocket park",
        datetime.date(2026, 12, 11),
    )
    parts = urlsplit(url)
    assert parts.netloc == "register.example" and parts.path == "/pr/s/register-view"
    query = json.loads(base64.b64decode(parse_qs(parts.query)["c__q"][0]))
    request = query["requests"][0]
    assert request["searchType"] == "advanced"
    assert request["searchName"] == "Planning_Applications"
    values = {f["fieldDeveloperName"]: f["fieldValue"] for f in request["searchFilters"]}
    assert values == {
        "PA_ADV_Proposal": "pocket park",
        "PA_ADV_DecisionNoticeSentDateFrom": "2026-12-11",
    }


def test_recent_decisions_are_off_unless_set():
    assert register.Settings(keywords=["a"]).recent_days == 0
    assert register.Settings.load().recent_days > 0


def test_older_applications_are_searched_by_window_of_valid_dates():
    url = register.window_search_url(
        "https://register.example/pr/s/register-view?c__r=Arcus_BE_Public_Register",
        "walkway",
        datetime.date(2024, 1, 1),
        datetime.date(2024, 12, 31),
    )
    query = json.loads(base64.b64decode(parse_qs(urlsplit(url).query)["c__q"][0]))
    values = [
        (f["fieldDeveloperName"], f["fieldValue"]) for f in query["requests"][0]["searchFilters"]
    ]
    assert values == [
        ("PA_ADV_Proposal", "walkway"),
        ("PA_ADV_DateValidFrom", "2024-01-01"),
        ("PA_ADV_DateValidTo", "2024-12-31"),
    ]


def test_backfill_windows_halve_when_full_and_walk_back_to_the_oldest_date():
    oldest = datetime.date(2005, 10, 1)
    entry = {"end": "2026-12-25", "days": 365}
    assert register.window_start(entry, oldest) == datetime.date(2025, 12, 26)
    # Full: the same window end, half as long, searched again.
    assert register.next_window(entry, 250, oldest, 365) == {"end": "2026-12-25", "days": 182}
    # Not full: the next window ends the day before this one began.
    assert register.next_window(entry, 120, oldest, 365) == {"end": "2025-12-25", "days": 365}
    # Sparse: the next window may be longer again, up to the longest.
    short = {"end": "2020-06-30", "days": 91}
    assert register.next_window(short, 10, oldest, 365) == {"end": "2020-03-31", "days": 182}
    # The window that reaches the oldest date is the last.
    last = {"end": "2006-01-31", "days": 365}
    assert register.window_start(last, oldest) == oldest
    assert register.next_window(last, 30, oldest, 365)["end"] == "done"


def test_backfill_state_is_saved_and_loaded(tmp_path):
    state = register.State(backfill={"manchester|walkway": {"end": "done", "days": 365}})
    path = tmp_path / "state.json"
    state.save(path)
    assert register.State.load(path).backfill == state.backfill


def test_the_config_walks_back_to_when_documents_begin():
    settings = register.Settings.load()
    assert settings.backfill_from == "2005-10-01"
    assert 30 <= settings.backfill_window_days <= 366

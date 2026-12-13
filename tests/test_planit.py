"""Tests for the PlanIt lead finder. Fictional responses only; PlanIt is never contacted."""

import csv
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from leads import planit

FIXTURES = Path(__file__).parent / "fixtures" / "planit"
PAGE1 = (FIXTURES / "page1.json").read_bytes()
PAGE2 = (FIXTURES / "page2.json").read_bytes()
EMPTY = json.dumps({"from": 0, "to": 0, "total": 0, "records": []}).encode()


def settings(**changes) -> planit.Settings:
    values = {
        "areas": ["Example"],
        "keywords": ['"public realm"'],
        "start_date": "2015-01-01",
        "page_size": 2,
        "gap_seconds": 5,
    }
    return planit.Settings(**{**values, **changes})


class FakePlanIt:
    """Answers from a list of responses and records every address asked for."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.urls: list[str] = []

    def __call__(self, url):
        self.urls.append(url)
        return self.responses.pop(0)


def ok(body: bytes):
    return 200, {"Content-Type": "application/json"}, body


def test_the_config_file_loads():
    loaded = planit.Settings.load()
    assert loaded.areas and loaded.keywords
    assert loaded.gap_seconds >= 60  # PlanIt's FAQ
    assert loaded.max_requests <= 300  # PlanIt's daily cap


def test_pages_until_the_total_is_reached():
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2))
    result = planit.find(settings(), fetch=fake, sleep=lambda s: None)
    assert len(fake.urls) == 2
    assert [parse_qs(urlsplit(u).query)["page"] for u in fake.urls] == [["1"], ["2"]]
    assert len(result.leads) == 3
    assert result.totals == {("Example", '"public realm"'): 3}


def test_the_query_asks_only_for_the_fields_needed():
    query = parse_qs(urlsplit(planit.query_url("Example", "walkway", settings(), 1)).query)
    assert query["auth"] == ["Example"]
    assert query["search"] == ["walkway"]
    assert query["start_date"] == ["2015-01-01"]
    assert query["select"] == [",".join(planit.SELECT_FIELDS)]
    assert "n_documents" not in query["select"][0]  # PlanIt refuses it (HTTP 400)
    assert planit.query_url("A", "b", settings(), 1).startswith(planit.API + "?")


def test_one_request_at_a_time_with_a_gap():
    waits = []
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2), ok(EMPTY))
    planit.find(settings(keywords=["a", "b"]), fetch=fake, sleep=waits.append)
    assert waits == [5, 5]  # no wait before the first request


def test_the_same_application_found_twice_is_one_lead():
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2), ok(PAGE1), ok(PAGE2))
    result = planit.find(settings(keywords=["a", "b"]), fetch=fake, sleep=lambda s: None)
    assert len(result.leads) == 3
    assert result.leads["Example/EX/0001/2020"]["keywords"] == ["a", "b"]


@pytest.mark.parametrize("status", [429, 503])
def test_stops_when_asked_and_keeps_what_it_found(status):
    fake = FakePlanIt(ok(PAGE1), (status, {"Retry-After": "30"}, b""))
    result = planit.find(settings(), fetch=fake, sleep=lambda s: None)
    assert result.stopped.status == status
    assert result.stopped.wait_seconds == planit.MIN_WAIT_SECONDS  # at least 10 minutes
    assert len(result.leads) == 2
    assert "Wait at least 10 minutes" in planit.summary_text(result)


def test_a_longer_retry_after_is_respected():
    fake = FakePlanIt((429, {"retry-after": "3600"}, b""))
    assert planit.find(settings(), fetch=fake, sleep=lambda s: None).stopped.wait_seconds == 3600


def test_other_errors_fail_the_run(tmp_path, capsys):
    fake = FakePlanIt((403, {}, b"blocked"))
    with pytest.raises(planit.PlanItError):
        planit.find(settings(), fetch=fake, sleep=lambda s: None)


def test_a_wrong_area_name_is_flagged():
    fake = FakePlanIt(ok(EMPTY))
    result = planit.find(settings(areas=["Nowhere"]), fetch=fake, sleep=lambda s: None)
    assert "no matches at all for 'Nowhere'" in planit.summary_text(result)


def test_writes_the_review_queue(tmp_path):
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2))
    result = planit.find(settings(), fetch=fake, sleep=lambda s: None)
    files = planit.write(result, tmp_path)
    with files[0].open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["reference"] for row in rows] == ["EX/0001/2020", "EX/0002/2021", "EX/0003/2022"]
    assert rows[0]["url"] == "https://example.invalid/planning/EX-0001-2020"
    assert "Distinct applications found: 3" in files[1].read_text()


def test_main_runs_end_to_end_without_the_network(tmp_path, capsys):
    config = tmp_path / "config.yaml"
    config.write_text(
        "planit:\n  areas: [Example]\n  keywords: [walkway]\n  start_date: '2015-01-01'\n"
        "  page_size: 2\n  gap_seconds: 5\n"
    )
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2))
    code = planit.main(
        ["--out", str(tmp_path / "out"), "--config", str(config), "--state", str(tmp_path / "s")],
        fetch=fake,
        sleep=lambda s: None,
    )
    assert code == 0
    assert (tmp_path / "out" / "planit-leads.csv").exists()


def test_the_user_agent_says_who_is_asking(monkeypatch):
    assert planit.USER_AGENT.startswith("UK-POPS/")
    assert "https://github.com/MCRDavid/UK-POPS" in planit.USER_AGENT
    assert planit.user_agent("contact@example.invalid").endswith("; contact@example.invalid)")
    monkeypatch.setenv(planit.CONTACT_VARIABLE, "someone@example.invalid")
    assert "someone@example.invalid" in planit.user_agent()
    monkeypatch.delenv(planit.CONTACT_VARIABLE)
    assert "@" not in planit.user_agent()


def test_stops_at_the_request_cap():
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2))
    result = planit.find(
        settings(keywords=["a", "b"], max_requests=1), fetch=fake, sleep=lambda s: None
    )
    assert result.requests == 1
    assert result.capped
    assert "limit of requests" in planit.summary_text(result)


def test_the_output_folder_is_not_committed():
    gitignore = (planit.ROOT / ".gitignore").read_text()
    assert "leads/output/" in gitignore


def test_logs_progress_and_an_estimate_as_it_goes():
    lines = []
    fake = FakePlanIt(ok(PAGE1), ok(PAGE2), ok(EMPTY))
    planit.find(settings(keywords=["a", "b"]), fetch=fake, sleep=lambda s: None, log=lines.append)
    assert lines[0].startswith("Starting: 2 searches")
    assert lines[2].startswith("[1/60] search 1 of 2: Example | a, page 1 of 2: 2 of 3")
    assert "2 new" in lines[2]
    assert "at least 2 more request(s), about 1 minute(s)" in lines[2]
    assert lines[-1] == "Finished every search."


def test_a_later_run_asks_only_for_changes_and_queues_only_new_or_updated():
    state = planit.State()
    first = planit.find(
        settings(), fetch=FakePlanIt(ok(PAGE1), ok(PAGE2)), sleep=lambda s: None, log=print
    )
    planit.remember(first, state, "2026-12-01")
    assert state.searched == {'Example | "public realm"': "2026-12-01"}

    changed = json.loads(PAGE1)
    changed["records"][0]["n_documents"] = 9  # new documents on the council's page
    fake = FakePlanIt(ok(json.dumps(changed).encode()), ok(PAGE2))
    second = planit.find(settings(), fetch=fake, sleep=lambda s: None, state=state, log=print)
    assert parse_qs(urlsplit(fake.urls[0]).query)["different_start"] == ["2026-12-01"]
    changes = {key: lead["change"] for key, lead in second.leads.items()}
    assert changes["Example/EX/0001/2020"] == "updated"
    assert list(changes.values()).count("unchanged") == 2


def test_a_search_cut_short_runs_in_full_next_time():
    state = planit.State()
    fake = FakePlanIt(ok(PAGE1), (429, {}, b""))
    result = planit.find(settings(), fetch=fake, sleep=lambda s: None, log=print)
    planit.remember(result, state, "2026-12-01")
    assert state.searched == {}
    assert len(state.seen) == 2


def test_the_state_keeps_only_identifiers_and_dates(tmp_path):
    state = planit.State()
    result = planit.find(
        settings(), fetch=FakePlanIt(ok(PAGE1), ok(PAGE2)), sleep=lambda s: None, log=print
    )
    planit.remember(result, state, "2026-12-01")
    path = tmp_path / "state.json"
    state.save(path)
    text = path.read_text()
    assert "Example Square" not in text  # no addresses or descriptions
    assert planit.State.load(path).seen == state.seen
    assert set(next(iter(state.seen.values()))) == {"last_different", "n_documents"}


def test_main_saves_state_and_the_next_run_queues_nothing_unchanged(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "planit:\n  areas: [Example]\n  keywords: [walkway]\n  start_date: '2015-01-01'\n"
        "  page_size: 2\n  gap_seconds: 5\n"
    )
    args = ["--out", str(tmp_path / "out"), "--config", str(config)]
    args += ["--state", str(tmp_path / "state.json")]
    for _ in range(2):
        code = planit.main(
            args, fetch=FakePlanIt(ok(PAGE1), ok(PAGE2)), sleep=lambda s: None, today="2026-12-01"
        )
        assert code == 0
    with (tmp_path / "out" / "planit-leads.csv").open(encoding="utf-8") as handle:
        assert list(csv.DictReader(handle)) == []
    summary = (tmp_path / "out" / "planit-summary.txt").read_text()
    assert "Left out as unchanged since an earlier run: 3" in summary
    assert "no matches at all" not in summary

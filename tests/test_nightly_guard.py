"""Tests for the nightly guard. GitHub is never contacted."""

from datetime import UTC, datetime

from leads import nightly_guard as guard

NIGHT = datetime(2026, 12, 13, 21, 13, tzinfo=UTC)  # 21:13 UK time in winter
DAY = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)
SUMMER_EVENING = datetime(2026, 7, 1, 17, 30, tzinfo=UTC)  # 18:30 UK time


def run(id_, conclusion="success", updated="2026-12-13T20:00:00Z", branch="main"):
    return {"id": id_, "conclusion": conclusion, "updated_at": updated, "head_branch": branch}


def test_a_run_by_hand_always_goes_ahead():
    assert guard.decide("hand", DAY, [run(1)], 2)[0]


def test_automatic_runs_keep_to_planits_overnight_window():
    assert not guard.decide("timer", DAY, [], 2)[0]
    assert guard.decide("schedule", NIGHT, [], 2)[0]
    assert guard.in_window(SUMMER_EVENING)  # UK summer time is counted


def test_a_second_automatic_run_in_a_night_is_skipped():
    ok, reason = guard.decide("schedule", NIGHT, [run(1)], 2)
    assert not ok and "run 1" in reason


def test_failed_old_or_other_branch_runs_do_not_count():
    runs = [
        run(1, conclusion="failure"),
        run(3, updated="2026-12-12T20:00:00Z"),
        run(4, branch="claude/x"),
        run(2),  # this run itself
    ]
    assert guard.decide("timer", NIGHT, runs, 2)[0]


def test_if_github_cannot_be_asked_the_run_goes_ahead():
    assert guard.decide("timer", NIGHT, None, 2)[0]

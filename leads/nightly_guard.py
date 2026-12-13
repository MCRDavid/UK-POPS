"""Decide whether an automatic run of "Find leads" should go ahead (ADR 0005).

    python -m leads.nightly_guard --started-by timer

Uses Python's standard library only, so it runs before anything is installed.

A run started by hand always goes ahead. A run started by the Cloudflare timer or by
GitHub's schedule goes ahead only if:
- it is inside PlanIt's overnight window, 18:00 to 06:00 UK time (PlanIt's FAQ, read
  13 December 2026); and
- no other run of Find leads on main has finished successfully in the last 12 hours, so
  the timer and the backup schedule never run the finders twice in a night.

If GitHub cannot be asked, the run goes ahead: the finders only ask for changes, so a
second run costs little, while a missed night costs a day.

Writes "run=true" or "run=false" and a reason to $GITHUB_OUTPUT (or prints them).
"""

import argparse
import json
import os
import sys
import urllib.request
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
WINDOW_START_HOUR = 18
WINDOW_END_HOUR = 6
REPEAT_HOURS = 12


def in_window(now: datetime) -> bool:
    hour = now.astimezone(UK).hour
    return hour >= WINDOW_START_HOUR or hour < WINDOW_END_HOUR


def recent_success(runs: list[dict], now: datetime, this_run: int) -> dict | None:
    """The newest successful run of Find leads on main in the last 12 hours, if any."""
    for run in runs:
        if run.get("id") == this_run or run.get("conclusion") != "success":
            continue
        if run.get("head_branch") != "main":
            continue
        updated = datetime.fromisoformat(run["updated_at"].replace("Z", "+00:00"))
        if now - updated < timedelta(hours=REPEAT_HOURS):
            return run
    return None


def decide(started_by: str, now: datetime, runs: list[dict] | None, this_run: int) -> tuple:
    if started_by == "hand":
        return True, "started by hand"
    if not in_window(now):
        return False, "outside PlanIt's 18:00 to 06:00 window (UK time)"
    if runs is None:
        return True, "could not ask GitHub about earlier runs, so running"
    earlier = recent_success(runs, now, this_run)
    if earlier:
        return False, f"run {earlier['id']} already finished successfully tonight"
    return True, "no successful run in the last 12 hours"


def fetch_runs() -> list[dict] | None:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token:
        return None
    url = (
        f"https://api.github.com/repos/{repository}/actions/workflows/find-leads.yml/runs"
        "?branch=main&per_page=20"
    )
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read())["workflow_runs"]
    except (OSError, ValueError, KeyError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.nightly_guard", description=__doc__)
    parser.add_argument("--started-by", choices=("hand", "timer", "schedule"), required=True)
    args = parser.parse_args(argv)
    now = datetime.now(UTC)
    runs = None if args.started_by == "hand" else fetch_runs()
    this_run = int(os.environ.get("GITHUB_RUN_ID") or 0)
    run, reason = decide(args.started_by, now, runs, this_run)
    lines = f"run={'true' if run else 'false'}\nreason={reason}\n"
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(lines)
    print(f"Started by {args.started_by}: {'running' if run else 'skipping'} ({reason}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

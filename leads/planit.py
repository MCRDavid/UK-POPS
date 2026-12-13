"""Find candidate spaces in PlanIt (blueprint section 5.2, Phase 2).

    uv run python -m leads.planit --out leads/output

searches PlanIt (https://www.planit.org.uk/api/) for planning applications in each area
of leads/config.yaml whose description mentions one of the keywords, and writes a review
queue to leads/output/ (gitignored): planit-leads.csv and planit-summary.txt. It logs each
request as it goes: which search, how many results, how many are new, and an estimate of
the requests and minutes left.

Later runs only ask for what changed. A small state file (cache/planit-state.json,
gitignored; kept between runs in GitHub's Actions cache) records when each search last
finished and, for each application seen, PlanIt's "last_different" time (when the
council's page last changed) and its number of documents. A search that finished before
asks PlanIt only for applications whose council page changed since then (the
"different_start" filter). The review queue lists only applications that are new or have
changed (for example, new documents). The state holds no descriptions or addresses.

Leads are not evidence. PlanIt states no licence for its records, so they are never
committed, published or cited. A lead worth checking becomes a GitHub issue that links to
the council's own page for the application (the "url" field), and the facts come from the
council's documents (blueprint sections 3.3 and 5.3).

Polite access (blueprint section 5.4): an honest User-Agent, one request at a time with a
gap between requests, and a stop on HTTP 429 or 503. On a stop, the leads found so far are
kept and the run says how long PlanIt asked it to wait (at least 10 minutes). The tests
use recorded, fictional responses and never contact PlanIt.
"""

import argparse
import csv
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "leads" / "config.yaml"
STATE = ROOT / "cache" / "planit-state.json"
API = "https://www.planit.org.uk/api/applics/json"
VERSION = "0.3.0"
# PlanIt asks for a contact email address in the User-Agent. It is read from the
# UKPOPS_CONTACT_EMAIL environment variable (an Actions secret, so logs mask it),
# so no address is written in the code.
CONTACT_VARIABLE = "UKPOPS_CONTACT_EMAIL"


def user_agent(contact: str | None = None) -> str:
    contact = contact if contact is not None else os.environ.get(CONTACT_VARIABLE, "")
    parts = ["+https://github.com/MCRDavid/UK-POPS"]
    if contact.strip():
        parts.append(contact.strip())
    return f"UK-POPS/{VERSION} ({'; '.join(parts)})"


USER_AGENT = user_agent("")
MIN_WAIT_SECONDS = 600
# Only the fields the review needs (see docs/research/planit-api.md).
FIELDS = (
    "name",
    "reference",
    "uid",
    "area_name",
    "address",
    "description",
    "url",
    "link",
    "start_date",
    "decided_date",
    "app_state",
    "location_x",
    "location_y",
    "last_different",
    "n_documents",
)
# PlanIt refused n_documents in "select" on 13 December 2026 (HTTP 400, column does not
# exist), so it is not asked for. It is kept from the record when PlanIt sends it anyway.
SELECT_FIELDS = tuple(name for name in FIELDS if name != "n_documents")
CSV_COLUMNS = ("change", "keywords", *FIELDS)


class Stopped(Exception):
    """PlanIt asked us to stop (HTTP 429 or 503)."""

    def __init__(self, status: int, wait_seconds: int):
        super().__init__(f"PlanIt answered HTTP {status}; wait {wait_seconds} seconds")
        self.status = status
        self.wait_seconds = wait_seconds


class PlanItError(Exception):
    """Any other failed request."""


@dataclass
class Settings:
    areas: list[str]
    keywords: list[str]
    start_date: str
    page_size: int = 500
    gap_seconds: float = 60
    max_requests: int = 60

    @classmethod
    def load(cls, path: Path = CONFIG) -> "Settings":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))["planit"]
        return cls(**data)


@dataclass
class State:
    """What earlier runs saw: identifiers and dates only, never descriptions."""

    # "area | keyword" -> the date that search last finished (YYYY-MM-DD).
    searched: dict[str, str] = field(default_factory=dict)
    # application name -> {"last_different": ..., "n_documents": ...}
    seen: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "State":
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(searched=data.get("searched", {}), seen=data.get("seen", {}))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"searched": self.searched, "seen": self.seen}
        path.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")


def search_key(area: str, keyword: str) -> str:
    return f"{area} | {keyword}"


@dataclass
class Result:
    leads: dict[str, dict] = field(default_factory=dict)
    totals: dict[tuple[str, str], int] = field(default_factory=dict)
    requests: int = 0
    stopped: Stopped | None = None
    capped: bool = False
    # Searches that finished in this run, and since when each asked for changes.
    finished: list[str] = field(default_factory=list)
    since: dict[str, str] = field(default_factory=dict)

    def count(self, change: str) -> int:
        return sum(1 for lead in self.leads.values() if lead["change"] == change)


Fetch = Callable[[str], tuple[int, dict[str, str], bytes]]


def http_fetch(url: str) -> tuple[int, dict[str, str], bytes]:
    """One GET request with the project's User-Agent. Returns status, headers and body."""
    request = urllib.request.Request(
        url, headers={"User-Agent": user_agent(), "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers or {}), exc.read() or b""


def query_url(
    area: str, keyword: str, settings: Settings, page: int, since: str | None = None
) -> str:
    query = {
        "auth": area,
        "search": keyword,
        "start_date": settings.start_date,
        "pg_sz": settings.page_size,
        "page": page,
        "select": ",".join(SELECT_FIELDS),
        "sort": "-start_date",
    }
    if since:
        # Only applications whose council page changed on or after this date.
        query["different_start"] = since
    return f"{API}?{urllib.parse.urlencode(query)}"


def _log(message: str) -> None:
    print(message, flush=True)


def _estimate(requests_left: int, settings: Settings, used: int) -> str:
    requests_left = min(requests_left, settings.max_requests - used)
    minutes = math.ceil(requests_left * settings.gap_seconds / 60)
    return f"at least {requests_left} more request(s), about {minutes} minute(s)"


def _wait_seconds(headers: dict[str, str]) -> int:
    for name, value in headers.items():
        if name.lower() == "retry-after":
            try:
                return max(int(value), MIN_WAIT_SECONDS)
            except ValueError:
                break
    return MIN_WAIT_SECONDS


def find(
    settings: Settings,
    fetch: Fetch = http_fetch,
    sleep: Callable[[float], None] = time.sleep,
    state: State | None = None,
    log: Callable[[str], None] = _log,
) -> Result:
    """Search every area and keyword, page by page, one request at a time."""
    state = state or State()
    result = Result()
    searches = [(area, keyword) for area in settings.areas for keyword in settings.keywords]
    repeat = sum(1 for a, k in searches if search_key(a, k) in state.searched)
    log(
        f"Starting: {len(searches)} searches ({len(settings.areas)} area(s) x "
        f"{len(settings.keywords)} keyword(s)), {settings.gap_seconds:g} seconds between "
        f"requests, at most {settings.max_requests} requests. {repeat} search(es) ran "
        "before and will only ask for changes since then."
    )
    log(f"Estimate: {_estimate(len(searches), settings, 0)}.")
    for number, (area, keyword) in enumerate(searches, start=1):
        key = search_key(area, keyword)
        since = state.searched.get(key)
        if since:
            result.since[key] = since
        page = 1
        while True:
            if result.requests >= settings.max_requests:
                result.capped = True
                log(f"Stopped at the limit of {settings.max_requests} requests.")
                return result
            if result.requests:
                sleep(settings.gap_seconds)
            status, headers, body = fetch(query_url(area, keyword, settings, page, since))
            result.requests += 1
            if status in (429, 503):
                result.stopped = Stopped(status, _wait_seconds(headers))
                log(f"PlanIt answered HTTP {status}. Stopping and keeping what was found.")
                return result
            if status != 200:
                raise PlanItError(f"HTTP {status} for {area} {keyword}: {body[:200]!r}")
            data = json.loads(body)
            total = int(data.get("total") or 0)
            result.totals[(area, keyword)] = total
            records = data.get("records", [])
            changes = [_add(result.leads, record, keyword, state) for record in records]
            pages = max(1, math.ceil(total / settings.page_size))
            done = not data.get("records") or int(data.get("to", 0)) >= total
            left = (0 if done else pages - page) + len(searches) - number
            log(
                f"[{result.requests}/{settings.max_requests}] search {number} of "
                f"{len(searches)}: {area} | {keyword}"
                + (f" (changes since {since})" if since else "")
                + f", page {page} of {pages}: {len(changes)} of {total} result(s), "
                f"{changes.count('new')} new, {changes.count('updated')} updated. "
                f"Leads so far: {result.count('new')} new, {result.count('updated')} "
                f"updated. Left: {_estimate(left, settings, result.requests)}."
            )
            if done:
                result.finished.append(key)
                break
            page += 1
    log("Finished every search.")
    return result


def _add(leads: dict[str, dict], record: dict, keyword: str, state: State) -> str:
    """Add a record to the leads and say whether it is new, updated or unchanged."""
    key = record.get("name") or f"{record.get('area_name')}/{record.get('uid')}"
    if key not in leads:
        lead = {name: record.get(name) for name in FIELDS}
        before = state.seen.get(key)
        now = {"last_different": lead["last_different"], "n_documents": lead["n_documents"]}
        if before is None:
            lead["change"] = "new"
        elif before != now:
            lead["change"] = "updated"
        else:
            lead["change"] = "unchanged"
        lead["keywords"] = []
        leads[key] = lead
    lead = leads[key]
    if keyword not in lead["keywords"]:
        lead["keywords"].append(keyword)
    return lead["change"]


def remember(result: Result, state: State, today: str) -> None:
    """Update the state after a run: every application seen, and the searches that
    finished. A search cut short by a stop or the cap is run again in full next time."""
    for key, lead in result.leads.items():
        state.seen[key] = {
            "last_different": lead["last_different"],
            "n_documents": lead["n_documents"],
        }
    for key in result.finished:
        state.searched[key] = today


def write(result: Result, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    rows = sorted(
        (lead for lead in result.leads.values() if lead["change"] != "unchanged"),
        key=lambda lead: (str(lead.get("area_name")), str(lead.get("start_date")) or ""),
    )
    leads_file = out / "planit-leads.csv"
    with leads_file.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for lead in rows:
            writer.writerow({**lead, "keywords": "; ".join(lead["keywords"])})
    summary = out / "planit-summary.txt"
    summary.write_text(summary_text(result), encoding="utf-8")
    return [leads_file, summary]


def summary_text(result: Result) -> str:
    lines = [
        "PlanIt lead finder. Leads only: never evidence, never published.",
        f"Requests made: {result.requests}",
        f"Distinct applications found: {len(result.leads)}",
        f"In the review queue: {result.count('new')} new, {result.count('updated')} updated "
        "(new documents or other changes on the council's page)",
        f"Left out as unchanged since an earlier run: {result.count('unchanged')}",
        "",
        "Total matches reported by PlanIt for each area and keyword:",
    ]
    for (area, keyword), total in result.totals.items():
        since = result.since.get(search_key(area, keyword))
        note = f" (changed since {since})" if since else ""
        lines.append(f"  {area} | {keyword}: {total}{note}")
    areas = {area for area, _ in result.totals}
    for area in sorted(areas):
        searches = [k for a, k in result.totals if a == area]
        found = sum(result.totals[(area, k)] for k in searches)
        repeats = any(search_key(area, k) in result.since for k in searches)
        if not found and not repeats:
            lines.append(f"Warning: no matches at all for '{area}'. Check the area name.")
    if result.capped:
        lines.append(
            "Stopped at the limit of requests for one run. Searches not reached are missing."
        )
    if result.stopped:
        minutes = result.stopped.wait_seconds // 60
        lines.append(
            f"Stopped early: PlanIt answered HTTP {result.stopped.status}. "
            f"Wait at least {minutes} minutes before running again."
        )
    return "\n".join(lines) + "\n"


def main(
    argv: list[str] | None = None,
    fetch: Fetch = http_fetch,
    sleep=time.sleep,
    today: str | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.planit", description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument(
        "--state", type=Path, default=STATE, help="what earlier runs saw (gitignored)"
    )
    parser.add_argument("--fresh", action="store_true", help="ignore earlier runs")
    args = parser.parse_args(argv)
    settings = Settings.load(args.config)
    state = State() if args.fresh else State.load(args.state)
    try:
        result = find(settings, fetch=fetch, sleep=sleep, state=state)
    except (PlanItError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    remember(result, state, today or datetime.now(UTC).date().isoformat())
    state.save(args.state)
    write(result, args.out)
    print(summary_text(result), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())

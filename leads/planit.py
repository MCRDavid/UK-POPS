"""Find candidate spaces in PlanIt (blueprint section 5.2, Phase 2).

    uv run python -m leads.planit --out leads/output

searches PlanIt (https://www.planit.org.uk/api/) for planning applications in each area
of leads/config.yaml whose description mentions one of the keywords, and writes a review
queue to leads/output/ (gitignored): planit-leads.csv and planit-summary.txt.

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
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "leads" / "config.yaml"
API = "https://www.planit.org.uk/api/applics/json"
VERSION = "0.2.0"
# PlanIt asks for a contact email address in the User-Agent. It is read from the
# UKPOPS_CONTACT_EMAIL environment variable (a repository variable in GitHub Actions),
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
)
CSV_COLUMNS = ("keywords", *FIELDS)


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
class Result:
    leads: dict[str, dict] = field(default_factory=dict)
    totals: dict[tuple[str, str], int] = field(default_factory=dict)
    requests: int = 0
    stopped: Stopped | None = None
    capped: bool = False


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


def query_url(area: str, keyword: str, settings: Settings, page: int) -> str:
    query = {
        "auth": area,
        "search": keyword,
        "start_date": settings.start_date,
        "pg_sz": settings.page_size,
        "page": page,
        "select": ",".join(FIELDS),
        "sort": "-start_date",
    }
    return f"{API}?{urllib.parse.urlencode(query)}"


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
) -> Result:
    """Search every area and keyword, page by page, one request at a time."""
    result = Result()
    for area in settings.areas:
        for keyword in settings.keywords:
            page = 1
            while True:
                if result.requests >= settings.max_requests:
                    result.capped = True
                    return result
                if result.requests:
                    sleep(settings.gap_seconds)
                status, headers, body = fetch(query_url(area, keyword, settings, page))
                result.requests += 1
                if status in (429, 503):
                    result.stopped = Stopped(status, _wait_seconds(headers))
                    return result
                if status != 200:
                    raise PlanItError(f"HTTP {status} for {area} {keyword}: {body[:200]!r}")
                data = json.loads(body)
                result.totals[(area, keyword)] = int(data.get("total") or 0)
                for record in data.get("records", []):
                    _add(result.leads, record, keyword)
                if not data.get("records") or int(data.get("to", 0)) >= int(data.get("total", 0)):
                    break
                page += 1
    return result


def _add(leads: dict[str, dict], record: dict, keyword: str) -> None:
    key = record.get("name") or f"{record.get('area_name')}/{record.get('uid')}"
    lead = leads.setdefault(key, {name: record.get(name) for name in FIELDS})
    lead.setdefault("keywords", [])
    if keyword not in lead["keywords"]:
        lead["keywords"].append(keyword)


def write(result: Result, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    rows = sorted(
        result.leads.values(),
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
        "",
        "Total matches reported by PlanIt for each area and keyword:",
    ]
    lines += [f"  {area} | {keyword}: {total}" for (area, keyword), total in result.totals.items()]
    areas = {area for area, _ in result.totals}
    for area in sorted(areas):
        if not any(total for (a, _), total in result.totals.items() if a == area):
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


def main(argv: list[str] | None = None, fetch: Fetch = http_fetch, sleep=time.sleep) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.planit", description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--config", type=Path, default=CONFIG)
    args = parser.parse_args(argv)
    settings = Settings.load(args.config)
    try:
        result = find(settings, fetch=fetch, sleep=sleep)
    except (PlanItError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    write(result, args.out)
    print(summary_text(result), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())

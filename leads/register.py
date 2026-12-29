"""Find leads in the councils' own planning registers (blueprint section 5.2, Phase 2).

    uv run python -m leads.register --out leads/output
    uv run python -m leads.register --references leads/output/planit-leads.csv

For each council in data/councils/*.yaml with a planning_register_url, this types each
search term from leads/config.yaml (and any application references given) into the
register's quick search (after an advanced search for each term among applications decided
in the last recent_days days), opens each planning application found, reads its details and
its list of files, and flags the files most likely to matter: the decision notice, any
section 106 or other legal agreement, and management or public realm plans. Applications
already read, by an earlier run or by hand (leads/already-read.csv and the applications the
space files cite), are not opened again unless they have been decided since. It writes a
review queue to leads/output/ (gitignored): register-applications.csv,
register-files.csv and register-summary.txt. It does not download the files.

How the registers work is in docs/research/council-registers.md. Both are Salesforce
sites built by JavaScript, so a headless browser is used.

Polite access (blueprint section 5.4): an honest User-Agent naming the project and its
contact address; one page at a time with a gap between pages (at least 1 second); a cap
on pages per run; a stop on HTTP 429 or 503; and a stop, never a work-round, if
a page refuses us or shows a bot check. robots.txt on both registers allowed all
crawlers when read on 13 December 2026.

Organisations only: the values of fields that can name a person (applicant, agent,
officer) are removed before anything is logged or saved. Leads are not evidence; the
facts come from the council's documents (blueprint section 3.3).
"""

import argparse
import base64
import contextlib
import csv
import datetime
import json
import os
import random
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urlsplit

import yaml

from leads.planit import user_agent
from pipeline.validate import load_yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "leads" / "config.yaml"
COUNCILS = ROOT / "data" / "councils"
SPACES = ROOT / "data" / "spaces"
ALREADY_READ = ROOT / "leads" / "already-read.csv"
STATE = ROOT / "cache" / "register-state.json"
VERSION = "0.1.0"
MIN_GAP_SECONDS = 1
SETTLE_MS = 4000

# Fields on a register record that can hold a person's name. Their values are removed.
PERSON_FIELDS = re.compile(
    r"^(\s*(?:Applicant|Agent|Officer|Case officer|Contact name|Name)\b[^\t\n]*[\t ]+).*$",
    re.IGNORECASE | re.MULTILINE,
)
PERSON_LABELS = {"applicant", "agent", "officer", "case officer", "contact name", "name"}

# Labels in the quick search results, as the registers showed them on 13 December 2026.
RESULT_LABELS = (
    "Reference",
    "Application type",
    "Site address",
    "Description",
    "Status",
    "Valid Date",
    "Decision date",
)
# These hold one line each. The page's footer follows the last entry with no gap, so any
# line after the first is not part of the value.
ONE_LINE_LABELS = {"Reference", "Application type", "Status", "Valid Date", "Decision date"}
# Statuses of an application that has a decision, as both registers showed them on
# 29 December 2026. Manchester's results give this but not the decision date.
DECIDED_STATUSES = {"final", "decision made", "decided", "closed"}
# Words in a file's description that suggest it matters. First match wins.
FILE_KINDS = (
    ("decision notice", re.compile(r"decision notice|decision letter|\bdecision\b", re.I)),
    (
        "legal agreement",
        re.compile(
            r"s\.?\s?106|section 106|legal agreement|unilateral|undertaking|deed|"
            r"planning obligation",
            re.I,
        ),
    ),
    (
        # Who owns the site: the ownership certificate on the application form
        # (docs/research/free-ownership-sources-2026-12-20.md).
        "ownership certificate or application form",
        re.compile(r"certificate\s*[abcd]\b|ownership certificate|application\s*form", re.I),
    ),
    (
        "management or public realm plan",
        re.compile(
            r"management plan|management strategy|public realm|public access|"
            r"landscap|open space|public space",
            re.I,
        ),
    ),
)
# Files never flagged: emails and comments can hold personal data.
NEVER_FLAG = re.compile(r"\.eml\b|comment|representation|objection|letter from", re.I)
# Plans about building works, waste, traffic or wildlife, planting drawings and superseded
# plans say nothing about public use, so they are not flagged unless their name also says
# they are about public space. In the seven runs to 27 December 2026 plans of every kind
# made up 1,560 of the 3,643 PDFs flagged, and only 20 of them were reached.
NOT_ABOUT_PUBLIC_USE = re.compile(
    r"construction|\bC?EMP\b|\bCMP\b|demolition|waste|refuse|servicing|deliver(?:y|ies)|"
    r"traffic|travel plan|transport|noise|acoustic|dust|drainage|asbestos|ecolog|biodiversity|"
    r"habitat|invasive|arboricultur|\btrees?\b|planting|superseded|consultation response",
    re.I,
)
ABOUT_PUBLIC_USE = re.compile(r"public (?:realm|access|open space|space)|open space", re.I)
FILE_ROW = re.compile(r"^(\d{1,2}/\d{1,2}/\d{4})\t(.*?)\t(Download \((\w+), ([^)]+)\))\s*$")
SHOWING = re.compile(r"Showing \d+ to (\d+) of (\d+)")
BOT_CHECK = re.compile(
    r"verify (that )?you are (a )?human|are you a robot|captcha|access denied|"
    r"unusual traffic|request blocked",
    re.I,
)
APPLICATION_COLUMNS = (
    "council",
    "reference",
    "application_type",
    "site_address",
    "description",
    "status",
    "decision",
    "decision_date",
    "ward",
    "files",
    "flagged_files",
    "found_by",
    "url",
)
FILE_COLUMNS = ("council", "reference", "date", "description", "kind", "format", "size", "url")


class Stopped(Exception):
    """The register refused us, asked us to slow down or showed a bot check."""


def redact(value):
    """Remove the values of fields that can name a person, in every string."""
    if isinstance(value, str):
        return PERSON_FIELDS.sub(lambda m: m.group(1).rstrip() + " [removed]", value)
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


def finder_user_agent() -> str:
    return user_agent().replace("UK-POPS/", f"UK-POPS-register/{VERSION} ", 1)


# ---------------------------------------------------------------------------------------
# Reading the text of the register's pages (pure functions, tested with invented text)


def parse_results(text: str) -> list[dict]:
    """Planning applications from the quick search results text."""
    lines = [line.strip() for line in text.splitlines()]
    try:
        start = lines.index("Planning Applications")
    except ValueError:
        return []
    found: list[dict] = []
    label = None
    for line in lines[start + 1 :]:
        if line in ("Planning Appeals", "Planning Enforcements", "Building Control Applications"):
            break
        if SHOWING.search(line):
            label = None  # the count under the list, not part of the last entry
            continue
        if line in RESULT_LABELS:
            label = line
            if label == "Reference":
                found.append({})
            continue
        if found and label and line:
            key = label.lower().replace(" ", "_")
            if label in ONE_LINE_LABELS and key in found[-1]:
                continue
            found[-1][key] = f"{found[-1].get(key, '')}, {line}".lstrip(", ")
    return [item for item in found if item.get("reference")]


def parse_details(text: str) -> dict[str, str]:
    """The "Label<tab>value" lines of a record page, without fields that name people."""
    details = {}
    for line in text.splitlines():
        if "\t" not in line:
            continue
        label, _, value = line.partition("\t")
        label, value = label.strip(), value.strip()
        if not label or label.lower() in PERSON_LABELS:
            continue
        details.setdefault(label, value)
    return details


def reference_of(text: str) -> str:
    """The application reference shown at the top of a record page."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for label in ("Application Reference", "Planning Application"):
        if label in lines:
            index = lines.index(label)
            if index + 1 < len(lines):
                return lines[index + 1]
    return ""


END_OF_HEADER = {"Details", "Comments", "Files", "Link to Map", "Back", ""}


def field_after(text: str, labels: tuple[str, ...]) -> str:
    """The value under a heading line, such as "Site address", up to the next heading."""
    lines = [line.strip() for line in text.splitlines()]
    for label in labels:
        if label in lines:
            values = []
            for line in lines[lines.index(label) + 1 :]:
                if not line and not values:
                    continue  # blank lines before the value
                if line in END_OF_HEADER or line in labels or line in RESULT_LABELS:
                    break
                values.append(line)
            return ", ".join(values)
    return ""


def parse_files(text: str, links: list[dict]) -> list[dict]:
    """File rows (date, description, format, size) matched in order to their links."""
    rows = [FILE_ROW.match(line.strip("\n")) for line in text.splitlines()]
    rows = [row for row in rows if row]
    downloads = [link["href"] for link in links if link["text"].startswith("Download (")]
    return [
        {
            "date": row.group(1),
            "description": row.group(2).strip(),
            "format": row.group(4),
            "size": row.group(5),
            "url": downloads[number] if number < len(downloads) else "",
        }
        for number, row in enumerate(rows)
    ]


def _day(value: str) -> tuple[int, int, int] | None:
    match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", value.strip())
    return (int(match[3]), int(match[2]), int(match[1])) if match else None


def file_kind(file: dict, decision_date: str = "") -> str:
    """Why a file is worth reading, or "" if it is not flagged."""
    description = file["description"]
    if NEVER_FLAG.search(description):
        return ""
    for kind, pattern in FILE_KINDS:
        if pattern.search(description):
            if (
                kind == "management or public realm plan"
                and NOT_ABOUT_PUBLIC_USE.search(description)
                and not ABOUT_PUBLIC_USE.search(description)
            ):
                return ""
            return kind
    # Some decision notices are named only by a number; the date gives them away.
    if decision_date and _day(file["date"]) == _day(decision_date) and file["format"] == "PDF":
        return "decision notice (by date)"
    return ""


def date_of(value: str) -> datetime.date | None:
    """A date as the registers show it (day/month/year), or None if there is none."""
    day = _day(value or "")
    try:
        return datetime.date(*day) if day else None
    except ValueError:
        return None


def decision_date_of(details: dict[str, str]) -> str:
    for label in ("Decision notice sent date", "Decision date", "Decision issued date"):
        if details.get(label):
            return details[label]
    return ""


# ---------------------------------------------------------------------------------------
# Settings, state and output


@dataclass
class Settings:
    keywords: list[str]
    gap_seconds: float = 10
    max_pages: int = 150
    max_results_per_search: int = 25
    # Result pages read for each keyword search in one run. The next run carries on from
    # the page after the last one read, so over several nights every result is reached.
    results_pages_per_search: int = 4
    # Stop cleanly after this many minutes (0: no limit), well inside the job's own limit,
    # so the results are kept.
    max_minutes: float = 0
    # PlanIt keywords too broad on their own to look up in the register.
    weak_keywords: list[str] = field(default_factory=list)
    # References to look up once, added by hand (for example to find a space's address).
    lookups: dict[str, list[str]] = field(default_factory=dict)
    # Before the keyword searches, search each keyword again among applications decided in
    # the last recent_days days (0: off), so new decisions are read first each night.
    recent_days: int = 0
    # After the other searches, walk back through older applications one window of valid
    # dates at a time, from today to backfill_from (empty: off). The quick search lists only
    # the newest 250 results, so older ones are reached only this way. A window that fills
    # the cap is halved and searched again.
    backfill_from: str = ""
    backfill_window_days: int = 365

    @classmethod
    def load(cls, path: Path = CONFIG) -> "Settings":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))["register"]
        settings = cls(**data)
        settings.gap_seconds = max(settings.gap_seconds, MIN_GAP_SECONDS)
        return settings


@dataclass
class State:
    """What earlier runs did. records: record address -> {"status", "files", "decided"},
    where decided says whether the application had a decision when it was read.
    pending: council -> application references still to look up (from other finders'
    review queues), kept until they are read, so a capped run carries on next time."""

    records: dict[str, dict] = field(default_factory=dict)
    pending: dict[str, list[str]] = field(default_factory=dict)
    # Hand lookups (settings.lookups) already queued once, so they are not read every night.
    looked_up: list[str] = field(default_factory=list)
    # "council|term" -> the result page the next run starts on (1 is the first).
    cursors: dict[str, int] = field(default_factory=dict)
    # "council|term" -> the day a keyword search last reached its last results page.
    walked: dict[str, str] = field(default_factory=dict)
    # "council|term" -> {"end": the last valid date of the next window (or "done"),
    # "days": its length}.
    backfill: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "State":
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            records=data.get("records", {}),
            pending=data.get("pending", {}),
            looked_up=data.get("looked_up", []),
            cursors=data.get("cursors", {}),
            walked=data.get("walked", {}),
            backfill=data.get("backfill", {}),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "records": self.records,
            "pending": self.pending,
            "looked_up": self.looked_up,
            "cursors": self.cursors,
            "walked": self.walked,
            "backfill": self.backfill,
        }
        path.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")

    def add_pending(self, council: str, references: list[str]) -> None:
        queue = self.pending.setdefault(council, [])
        queue += [reference for reference in references if reference not in queue]

    def add_lookups(self, lookups: dict[str, list[str]]) -> None:
        """Queue each hand lookup once; it stays queued until a run reads it."""
        for council, references in lookups.items():
            new = [r for r in references if f"{council}/{r}" not in self.looked_up]
            self.add_pending(council, new)
            self.looked_up += [f"{council}/{r}" for r in new]


@dataclass
class HandRead:
    """An application read outside these runs: the day, and whether it was decided then."""

    day: datetime.date
    decided: bool = True


def already_read(
    listed: Path = ALREADY_READ, spaces: Path = SPACES
) -> dict[str, dict[str, HandRead]]:
    """Applications read outside these runs: council -> reference -> when it was read.

    They come from two places: the planning applications that the space files cite, with the
    day each was checked, and leads/already-read.csv, for those read by hand and not used
    and those that were undecided when read. An application cited by a proposed space counts
    as undecided unless the list says otherwise."""
    found: dict[str, dict[str, HandRead]] = {}
    for path in sorted(spaces.glob("*/*.yaml")):
        space = load_yaml(path) or {}
        for source in space.get("sources", {}).values():
            if not source.get("planning_reference") or len(str(source["checked"])) != 10:
                continue
            read = HandRead(
                datetime.date.fromisoformat(str(source["checked"])),
                space.get("status") != "proposed",
            )
            council = found.setdefault(path.parent.name, {})
            earlier = council.get(source["planning_reference"].upper(), read)
            council[source["planning_reference"].upper()] = HandRead(
                max(read.day, earlier.day), read.decided and earlier.decided
            )
    if listed.exists():
        with listed.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                council = found.setdefault(row["council"], {})
                read = HandRead(
                    datetime.date.fromisoformat(row["read"]), row["decided"].strip() != "no"
                )
                earlier = council.get(row["reference"].upper(), read)
                council[row["reference"].upper()] = HandRead(
                    max(read.day, earlier.day), read.decided
                )
    return found


def listed_as_decided(entry: dict) -> bool:
    """Whether an entry in the results shows that the application has been decided."""
    return bool(date_of(entry.get("decision_date", ""))) or (
        entry.get("status", "").lower() in DECIDED_STATUSES
    )


def worth_opening(
    link: str,
    entry: dict,
    records: dict[str, dict],
    by_hand: dict[str, HandRead],
    decided: bool = False,
) -> bool:
    """False for an application already read, unless it has been decided since: its
    decision notice and any agreement are new.

    entry is what the search results say about it; decided is True when the search itself
    lists only decided applications."""
    decided = decided or listed_as_decided(entry)
    record = records.get(link)
    if record is not None:
        # Entries from before 25 December 2026 have no "decided", only the status.
        then = record.get("status", "").lower() in DECIDED_STATUSES
        return decided and not record.get("decided", then)
    read = by_hand.get(entry.get("reference", "").upper())
    if read is None:
        return True
    decision = date_of(entry.get("decision_date", ""))
    if decision:
        return decision > read.day
    return decided and not read.decided


@dataclass
class Result:
    applications: list[dict] = field(default_factory=list)
    files: list[dict] = field(default_factory=list)
    pages: int = 0
    skipped: int = 0
    # Of those skipped, how many were read by hand rather than by an earlier run.
    skipped_by_hand: int = 0
    stopped: str = ""
    capped: bool = False
    pending: int = 0
    notes: list[str] = field(default_factory=list)


def registers(councils: Path = COUNCILS) -> list[tuple[str, str]]:
    found = []
    for path in sorted(councils.glob("*.yaml")):
        data = load_yaml(path) or {}
        if data.get("planning_register_url"):
            found.append((data["id"], data["planning_register_url"]))
    return found


def references_from(path: Path, weak: tuple[str, ...] = ()) -> dict[str, list[str]]:
    """Application references by council from a lead finder's CSV (PlanIt or S106).
    A row found only by a weak keyword (one that matches many unrelated applications,
    such as construction management plans) is left out."""
    by_council: dict[str, list[str]] = {}
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            keywords = [k.strip() for k in (row.get("keywords") or "").split(";") if k.strip()]
            if keywords and all(k in weak for k in keywords):
                continue
            council = (row.get("council") or row.get("area_name") or "").strip().lower()
            # PlanIt often leaves "reference" empty and gives the council's reference as
            # "uid" (seen in the runs of 18 to 21 December 2026).
            reference = (row.get("reference") or row.get("uid") or "").strip()
            if council and reference:
                by_council.setdefault(council, []).append(reference)
    return by_council


def write(result: Result, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, columns, rows in (
        ("register-applications.csv", APPLICATION_COLUMNS, result.applications),
        ("register-files.csv", FILE_COLUMNS, result.files),
    ):
        with (out / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(redact(rows))
    (out / "register-summary.txt").write_text(summary_text(result), encoding="utf-8")


def summary_text(result: Result) -> str:
    lines = [
        "Council register lead finder. Leads only: never evidence.",
        f"Pages opened: {result.pages}",
        f"Applications read: {len(result.applications)}",
        f"Applications skipped as already read: {result.skipped} "
        f"({result.skipped_by_hand} of them read by hand)",
        f"Files flagged for reading: {len(result.files)}",
        f"References still to look up next time: {result.pending}",
        *result.notes,
    ]
    if result.capped:
        lines.append("Stopped at the limit for one run. The rest is read next time.")
    if result.stopped:
        lines.append(f"Stopped early: {result.stopped}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------
# The browser part


DESCRIBE = """() => {
  const walk = (root, out) => {
    for (const el of root.querySelectorAll('*')) {
      out.push(el);
      if (el.shadowRoot) walk(el.shadowRoot, out);
    }
    return out;
  };
  const links = walk(document, []).filter(el => el.tagName === 'A' && el.href)
    .map(a => ({text: (a.innerText || '').trim(), href: String(a.href)}));
  return {title: document.title, text: document.body ? document.body.innerText : '', links};
}"""


class Browser:
    """One page at a time, with the gap before every page after the first."""

    def __init__(
        self, page, settings: Settings, result: Result, log, sleep=time.sleep, clock=time.monotonic
    ):
        self.page = page
        self.settings = settings
        self.result = result
        self.log = log
        self.sleep = sleep
        self.clock = clock
        self.started = clock()

    def _before(self) -> None:
        if self.result.pages >= self.settings.max_pages:
            self.result.capped = True
            raise Stopped(f"the limit of {self.settings.max_pages} pages for one run")
        minutes = (self.clock() - self.started) / 60
        if self.settings.max_minutes and minutes >= self.settings.max_minutes:
            self.result.capped = True
            raise Stopped(f"the time limit of {self.settings.max_minutes:g} minutes for one run")
        if self.result.pages:
            self.sleep(self.settings.gap_seconds)
        self.result.pages += 1

    def _settle(self) -> dict:
        with contextlib.suppress(Exception):  # a busy page is read as it is
            self.page.wait_for_load_state("networkidle", timeout=30000)
        self.page.wait_for_timeout(SETTLE_MS)
        seen = self.page.evaluate(DESCRIBE)
        if BOT_CHECK.search(seen["title"]) or BOT_CHECK.search(seen["text"][:2000]):
            raise Stopped(f"{self.page.url} showed a bot check; it is not worked round")
        return seen

    def open(self, url: str) -> dict:
        self._before()
        response = self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        status = response.status if response else 0
        if status in (401, 403, 429, 503):
            raise Stopped(f"{url} answered HTTP {status}")
        return self._settle()

    def search(self, term: str) -> dict:
        self._before()
        box = self.page.locator("input[type=text]").first
        box.fill(term)
        box.press("Enter")
        return self._settle()

    def click(self, text: str) -> dict:
        self._before()
        self.page.get_by_role("link", name=text, exact=True).first.click()
        return self._settle()


def _record_links(seen: dict, host: str) -> list[str]:
    skip = ("register-view", "/login", "/subscribe", "#", "nocache=", "tabset-")
    links = []
    for link in seen["links"]:
        href = link["href"]
        wanted = host in href and "/pr/s/" in href and not any(p in href for p in skip)
        if wanted and href not in links:
            links.append(href)
    return links


def listed_applications(seen: dict, host: str) -> list[tuple[str, dict]]:
    """The record links on a results page, each with its entry in the results (its
    reference, status and decision date), or {} if no entry matches the link."""
    entries = {item["reference"].upper(): item for item in parse_results(seen["text"])}
    names = {link["href"]: link["text"].strip().upper() for link in seen["links"] if link["text"]}
    return [(link, entries.get(names.get(link, ""), {})) for link in _record_links(seen, host)]


def read_record(browser: Browser, council: str, url: str, found_by: str, state: State) -> None:
    result = browser.result
    seen = browser.open(url)
    reference = reference_of(seen["text"])
    details = parse_details(seen["text"])
    decision_date = decision_date_of(details)
    files: list[dict] = []
    files_links = [link["href"] for link in seen["links"] if link["text"] == "Files"]
    if files_links:
        page = browser.open(files_links[0])
        files += parse_files(page["text"], page["links"])
        # Files come 20 to a page; follow "Next" up to five more pages.
        for _ in range(5):
            if not re.search(r"Showing \d+ to (\d+) of (\d+)", page["text"]):
                break
            shown, total = map(int, re.findall(r"Showing \d+ to (\d+) of (\d+)", page["text"])[0])
            if shown >= total:
                break
            page = browser.click("Next")
            files += parse_files(page["text"], page["links"])
    flagged = []
    for file in files:
        kind = file_kind(file, decision_date)
        if kind:
            flagged.append({"council": council, "reference": reference, "kind": kind, **file})
    result.files += flagged
    result.applications.append(
        {
            "council": council,
            "reference": reference,
            "application_type": details.get("Application type", ""),
            "site_address": field_after(seen["text"], ("Site address",)),
            "description": field_after(seen["text"], ("Description", "Proposal")),
            "status": details.get("Status", ""),
            "decision": details.get("Decision", ""),
            "decision_date": decision_date,
            "ward": details.get("Wards", details.get("Ward", "")),
            "files": len(files),
            "flagged_files": len(flagged),
            "found_by": found_by,
            "url": url,
        }
    )
    state.records[url] = {
        "status": details.get("Status", ""),
        "files": len(files),
        "decided": bool(decision_date),
    }


# The registers' advanced search keeps its form in the address (c__q, JSON in base64). The
# field names are those both registers used on 25 December 2026: the description of the
# proposal, and the date the decision notice was sent.
REGISTER_NAME = "Arcus_BE_Public_Register"
DESCRIPTION_FIELD = ("arcusbuiltenv__Proposal__c", "PA_ADV_Proposal")
DECIDED_FROM_FIELD = (
    "arcusbuiltenv__Decision_Notice_Sent_Date_Manual__c",
    "PA_ADV_DecisionNoticeSentDateFrom",
)


VALID_FROM_FIELD = ("arcusbuiltenv__Valid_Date__c", "PA_ADV_DateValidFrom")
VALID_TO_FIELD = ("arcusbuiltenv__Valid_Date__c", "PA_ADV_DateValidTo")
# Both registers list at most this many results for one search (checked 25 December 2026).
RESULT_CAP = 250


def advanced_search_url(register_url: str, filters: list[tuple[tuple[str, str], str]]) -> str:
    """The address of an advanced search for planning applications with these filters."""
    parts = urlsplit(register_url)
    query = {
        "register": REGISTER_NAME,
        "requests": [
            {
                "registerName": REGISTER_NAME,
                "searchType": "advanced",
                "searchName": "Planning_Applications",
                "advancedSearchName": "PA_ADV_All",
                "searchFilters": [
                    {"fieldName": name, "fieldValue": value, "fieldDeveloperName": developer}
                    for (name, developer), value in filters
                ],
            }
        ],
    }
    encoded = base64.b64encode(json.dumps(query, separators=(",", ":")).encode()).decode()
    return (
        f"{parts.scheme}://{parts.netloc}/pr/s/register-view?c__r={REGISTER_NAME}"
        f"&c__q={quote(encoded, safe='')}"
    )


def recent_search_url(register_url: str, term: str, since: datetime.date) -> str:
    """Planning applications whose description holds term and whose decision notice was
    sent on or after since."""
    return advanced_search_url(
        register_url, [(DESCRIPTION_FIELD, term), (DECIDED_FROM_FIELD, since.isoformat())]
    )


def window_search_url(
    register_url: str, term: str, start: datetime.date, end: datetime.date
) -> str:
    """Planning applications whose description holds term, made valid from start to end."""
    return advanced_search_url(
        register_url,
        [
            (DESCRIPTION_FIELD, term),
            (VALID_FROM_FIELD, start.isoformat()),
            (VALID_TO_FIELD, end.isoformat()),
        ],
    )


def results_total(seen: dict, host: str) -> int:
    """How many results a search found: the "of N" in "Showing", or the links on a
    page that does not say."""
    match = SHOWING.search(seen["text"])
    return int(match.group(2)) if match else len(_record_links(seen, host))


def next_window(entry: dict, total: int, oldest: datetime.date, longest: int) -> dict:
    """Where a backfill goes after searching a window. A full window (at the cap) is
    halved and searched again; otherwise the next window ends the day before this one
    started, and a sparse window lets the next one be twice as long."""
    days = entry["days"]
    if total >= RESULT_CAP and days > 1:
        return {"end": entry["end"], "days": max(1, days // 2)}
    start = window_start(entry, oldest)
    if start <= oldest:
        return {"end": "done", "days": days}
    if total < RESULT_CAP // 4:
        days = min(longest, days * 2)
    return {"end": (start - datetime.timedelta(days=1)).isoformat(), "days": days}


def window_start(entry: dict, oldest: datetime.date) -> datetime.date:
    end = datetime.date.fromisoformat(entry["end"])
    return max(oldest, end - datetime.timedelta(days=entry["days"] - 1))


def _last_results_page(seen: dict) -> bool:
    """True when a results page is the last (or the register does not say)."""
    match = SHOWING.search(seen["text"])
    if not match:
        return True
    shown, total = map(int, match.groups())
    return shown >= total


def search_order(
    searches: list[tuple[str, str, str]], always: set[str], rng: random.Random
) -> list[tuple[str, str, str]]:
    """References to look up first, in order; then the keyword searches shuffled, so each
    night starts somewhere different and a stopped run does not always miss the same ones."""
    first = [item for item in searches if item[2] in always]
    rest = [item for item in searches if item[2] not in always]
    rng.shuffle(rest)
    return first + rest


class Reader:
    """Opens the applications a search listed, except those already read."""

    def __init__(self, browser, settings, state, by_hand, log, progress):
        self.browser = browser
        self.settings = settings
        self.state = state
        self.by_hand = by_hand
        self.log = log
        self.progress = progress

    def new(self, council: str, listed: list[tuple[str, dict]], decided: bool = False) -> list:
        """The listed applications worth opening."""
        by_hand = self.by_hand.get(council, {})
        return [
            (link, entry)
            for link, entry in listed
            if worth_opening(link, entry, self.state.records, by_hand, decided)
        ]

    def read(
        self,
        council: str,
        listed: list[tuple[str, dict]],
        found_by: str,
        decided: bool = False,
        always: bool = False,
    ) -> None:
        result = self.browser.result
        for link, entry in listed:
            # Checked one at a time: an application can be listed twice in one search.
            if not always and not self.new(council, [(link, entry)], decided):
                result.skipped += 1
                result.skipped_by_hand += link not in self.state.records
                continue
            read_record(self.browser, council, link, found_by, self.state)
            if decided or listed_as_decided(entry):
                # The results say it is decided, even if its own page shows no date for the
                # decision, so it is not opened again every night.
                self.state.records[link]["decided"] = True
            latest = result.applications[-1]
            self.log(
                f"[page {result.pages}/{self.settings.max_pages}] {council} "
                f"{latest['reference']} ({latest['site_address'] or 'address not found'}): "
                f"{latest['files']} file(s), {latest['flagged_files']} flagged. "
                f"Read so far: {len(result.applications)}."
            )
            if self.progress:
                self.progress(result)


def _add_new(records: list[tuple[str, dict]], page: list[tuple[str, dict]]) -> None:
    have = {link for link, _ in records}
    records += [(link, entry) for link, entry in page if link not in have]


def _recent_searches(browser, settings, targets, since, reader, log) -> None:
    """Each keyword among applications decided since a date: few results, nearly all new."""
    result = browser.result
    for council, url in targets:
        host = urlsplit(url).netloc
        for term in settings.keywords:
            seen = browser.open(recent_search_url(url, term, since))
            records: list[tuple[str, dict]] = []
            for read in range(max(1, settings.results_pages_per_search)):
                if read:
                    seen = browser.click("Next")
                _add_new(
                    records, listed_applications(seen, host)[: settings.max_results_per_search]
                )
                if _last_results_page(seen):
                    break
            log(
                f"[page {result.pages}] recent decisions: {council} | {term} | decided since "
                f"{since.isoformat()}: {len(records)} planning application(s) listed."
            )
            reader.read(council, records, f"{term} (recent)", decided=True)


def _backfill(browser, settings, targets, today, reader, log, progress, rng) -> None:
    """Older applications, one window of valid dates at a time, newest first."""
    result, state = browser.result, reader.state
    oldest = datetime.date.fromisoformat(settings.backfill_from)
    work = [(council, url, term) for council, url in targets for term in settings.keywords]
    rng.shuffle(work)
    for council, url, term in work:
        key = f"{council}|{term}"
        host = urlsplit(url).netloc
        entry = state.backfill.get(key) or {
            "end": today.isoformat(),
            "days": settings.backfill_window_days,
        }
        while entry["end"] != "done":
            start = window_start(entry, oldest)
            end = datetime.date.fromisoformat(entry["end"])
            seen = browser.open(window_search_url(url, term, start, end))
            total = results_total(seen, host)
            if total >= RESULT_CAP and entry["days"] > 1:
                entry = next_window(entry, total, oldest, settings.backfill_window_days)
                state.backfill[key] = entry
                continue
            records = listed_applications(seen, host)
            while not _last_results_page(seen):
                seen = browser.click("Next")
                _add_new(records, listed_applications(seen, host))
            log(
                f"[page {result.pages}] older applications: {council} | {term} | valid "
                f"{start.isoformat()} to {end.isoformat()}: {total} listed."
            )
            reader.read(council, records, f"{term} (older)")
            # Only once the window is read, so a stopped run reads it again next time.
            entry = next_window(entry, total, oldest, settings.backfill_window_days)
            state.backfill[key] = entry
            if progress:
                progress(result)


def find(
    settings: Settings,
    page,
    targets: list[tuple[str, str]],
    terms: dict[str, list[str]],
    state: State,
    always: set[str] = frozenset(),
    log: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
    progress: Callable[[Result], None] | None = None,
    clock: Callable[[], float] = time.monotonic,
    today: datetime.date | None = None,
    by_hand: dict[str, dict[str, HandRead]] | None = None,
) -> Result:
    result = Result()
    browser = Browser(page, settings, result, log, sleep, clock)
    reader = Reader(browser, settings, state, by_hand or {}, log, progress)
    day = today or datetime.date.today()
    searches = [(council, url, term) for council, url in targets for term in terms.get(council, [])]
    searches = search_order(searches, set(always), rng or random.Random())
    log(
        f"Starting: {len(searches)} search(es) on {len(targets)} register(s), "
        f"{settings.gap_seconds:g} seconds between pages, at most {settings.max_pages} pages"
        + (f" or {settings.max_minutes:g} minutes." if settings.max_minutes else ".")
    )
    try:
        if settings.recent_days:
            since = day - datetime.timedelta(settings.recent_days)
            _recent_searches(browser, settings, targets, since, reader, log)
        for number, (council, url, term) in enumerate(searches, start=1):
            host = urlsplit(url).netloc
            reference = term in always
            cursor_key = f"{council}|{term}"
            # A reference search reads its first page only. A keyword search carries on
            # from where the last run stopped.
            start = 1 if reference else max(1, state.cursors.get(cursor_key, 1))
            # Results come newest first, so when every page was read lately this run stops
            # at the first page with nothing new on it. Every page is read again after
            # recent_days, to catch older applications decided in the meantime.
            oldest_walk = (day - datetime.timedelta(settings.recent_days)).isoformat()
            top_only = start == 1 and state.walked.get(cursor_key, "") > oldest_walk
            browser.open(url)
            seen = browser.search(term)
            results_page = 1
            while results_page < start and not _last_results_page(seen):
                seen = browser.click("Next")
                results_page += 1
            if results_page < start:  # fewer pages than last time: start again
                state.cursors[cursor_key] = 1
            # Collect the record links from this run's result pages first, then read the
            # records: reading a record leaves the results, and going back costs pages.
            pages_to_read = 1 if reference else max(1, settings.results_pages_per_search)
            records: list[tuple[str, dict]] = []
            for read in range(pages_to_read):
                if read:
                    seen = browser.click("Next")
                    results_page += 1
                listed = parse_results(seen["text"])
                links = listed_applications(seen, host)[: settings.max_results_per_search]
                _add_new(records, links)
                log(
                    f"[page {result.pages}] search {number} of {len(searches)}: {council} | "
                    f"{term} | results page {results_page}: {len(listed)} planning "
                    f"application(s) listed."
                )
                last = _last_results_page(seen)
                nothing_new = top_only and not reader.new(council, links)
                if last or nothing_new:
                    break
            # Keyword searches skip applications already read. A reference search is for a
            # lead that is new or changed (for example new documents), so it is read.
            reader.read(council, records, term, always=reference)
            # Only once its records are read, so a stopped run reads them next time.
            if not reference:
                state.cursors[cursor_key] = 1 if last or nothing_new else results_page + 1
                if last:
                    state.walked[cursor_key] = day.isoformat()
            if reference and term in state.pending.get(council, []):
                state.pending[council].remove(term)
        if settings.backfill_from:
            _backfill(
                browser,
                settings,
                targets,
                day,
                reader,
                log,
                progress,
                rng or random.Random(),
            )
    except Stopped as exc:
        result.stopped = str(exc)
        log(f"Stopped: {exc}")
    else:
        log("Finished every search.")
    result.pending = sum(len(queue) for queue in state.pending.values())
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.register", description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--councils", type=Path, default=COUNCILS)
    parser.add_argument("--state", type=Path, default=STATE)
    parser.add_argument("--fresh", action="store_true", help="ignore earlier runs")
    parser.add_argument(
        "--references",
        type=Path,
        action="append",
        default=[],
        help="a lead CSV with council (or area_name) and reference columns",
    )
    parser.add_argument("--no-keywords", action="store_true", help="search references only")
    parser.add_argument("--max-pages", type=int, help="a lower page limit, for a short test")
    args = parser.parse_args(argv)
    settings = Settings.load(args.config)
    if args.max_pages:
        settings.max_pages = min(args.max_pages, settings.max_pages)
    if args.no_keywords:
        settings.recent_days = 0
        settings.backfill_from = ""
    state = State() if args.fresh else State.load(args.state)
    targets = registers(args.councils)
    for path in args.references:
        for council, references in references_from(path, tuple(settings.weak_keywords)).items():
            state.add_pending(council, references)
    state.add_lookups(settings.lookups)
    # References still to look up come first, then the keyword searches.
    terms: dict[str, list[str]] = {}
    always: set[str] = set()
    for council, _ in targets:
        terms[council] = list(state.pending.get(council, []))
        always.update(terms[council])
        if not args.no_keywords:
            terms[council] += [k for k in settings.keywords if k not in terms[council]]

    from playwright.sync_api import sync_playwright

    def log(message: str) -> None:
        print(redact(message), flush=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        context = browser.new_context(user_agent=finder_user_agent(), locale="en-GB")

        def save_as_we_go(result: Result) -> None:
            # Written after every application, so a run that is stopped keeps its work.
            state.save(args.state)
            write(result, args.out)

        result = find(
            settings,
            context.new_page(),
            targets,
            terms,
            state,
            always,
            log,
            progress=save_as_we_go,
            by_hand=already_read(),
        )
        browser.close()
    state.save(args.state)
    write(result, args.out)
    print(summary_text(result), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())

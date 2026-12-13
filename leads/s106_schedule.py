"""Read published section 106 schedules for leads (blueprint section 5.2, Phase 2).

    uv run python -m leads.s106_schedule --out leads/output
    uv run python -m leads.s106_schedule --pdf schedule.pdf --out leads/output

A section 106 agreement is a legal agreement between a council and a developer, made when
planning permission is granted. Some councils publish a schedule listing their
agreements. This reader takes each schedule named under s106_publications in
data/councils/*.yaml (or a PDF given with --pdf), pulls out the text of every page,
splits it into one record per agreement and lists the records that mention public access
or public space.

How a record is found, from Manchester's "S106 Obligations Schedule 2022" (version dated
3 October 2023, read 13 December 2026 from a copy the owner downloaded): each ward starts
a new page with the ward's name under the "Version:" line; each agreement starts with its
application reference at the start of a line (six digits, two letters, a year, and
sometimes a suffix, such as the form 000000/XX/0000/X0); the cells of a row are spread
over several lines. Columns: Application, Location, Obligations, Trigger, Required,
Received, Balance, Account No, Status, Notes. Text that cannot be put in a record is
ignored, so check the output against the schedule itself.

Leads are not evidence. The output goes to leads/output/ (gitignored); downloaded PDFs
are kept only in cache/ (gitignored) and are never committed or republished (blueprint
section 5.3). Polite access as in section 5.4: an honest User-Agent, one request at a
time, at least 5 seconds apart (decision D7), a stop on HTTP 429 or 503, and no download
of a file already in the cache. Tests use an invented PDF and never contact a council.
"""

import argparse
import csv
import hashlib
import io
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from leads.planit import MIN_WAIT_SECONDS, Fetch, http_fetch
from pipeline.validate import load_yaml

ROOT = Path(__file__).resolve().parent.parent
COUNCILS = ROOT / "data" / "councils"
CACHE = ROOT / "cache" / "s106"
GAP_SECONDS = 5  # decision D7: at least 5 seconds between requests to council sites
KEYWORDS = re.compile(
    r"public realm|public access|public open space|open space|public square|public space|"
    r"walkway|footpath|pedestrian route|roof garden|terrace|viewing|management plan",
    re.IGNORECASE,
)
# A line that starts a record: an application reference as Manchester's schedule writes it.
RECORD_START = re.compile(r"^\s*(\d{6}/[A-Z]{2}/\d{4}(?:/[A-Z0-9]+)?)\b")
# Status phrases seen in Manchester's schedule, longest first.
STATUSES = (
    "Balance of Funds Committed",
    "Funds Committed (Spend Commenced)",
    "Funds Committed",
    "Trigger Not Met",
    "Viability Appraisal",
    "Non-Financial",
    "Reserved",
    "Pending",
)
# A table of contents line: a ward name, a row of dots, a page number.
CONTENTS = re.compile(r"^(.+?)\s*\.{5,}\s*\d+$")
HEADER = "Application Location Obligations"
COLUMNS = ("council", "source", "page", "ward", "reference", "keywords", "status", "text")


class Stopped(Exception):
    def __init__(self, status: int):
        super().__init__(
            f"The council's site answered HTTP {status}. Wait at least "
            f"{MIN_WAIT_SECONDS // 60} minutes before trying again."
        )


class Refused(Exception):
    """The site refused this client (HTTP 401 or 403). It is never retried or worked round:
    a person can download the file in a browser and read it with --pdf instead."""

    def __init__(self, url: str, status: int):
        super().__init__(
            f"{url} refused the request (HTTP {status}). It is not retried. Download the "
            "file in a browser and run the reader with --pdf instead."
        )


@dataclass
class Match:
    council: str
    source: str
    page: int
    ward: str
    reference: str
    keywords: list[str]
    status: str
    text: str


def schedules(councils: Path = COUNCILS) -> list[tuple[str, str]]:
    """(council id, address) for every published schedule in the council files."""
    found = []
    for path in sorted(councils.glob("*.yaml")):
        data = load_yaml(path) or {}
        found += [(data["id"], url) for url in data.get("s106_publications", [])]
    return found


def download(
    url: str,
    fetch: Fetch = http_fetch,
    cache: Path = CACHE,
    sleep: Callable[[float], None] = time.sleep,
    first: bool = True,
) -> bytes:
    """The PDF at url, from the cache if it was downloaded before."""
    cached = cache / (hashlib.sha256(url.encode()).hexdigest()[:16] + ".pdf")
    if cached.exists():
        return cached.read_bytes()
    if not first:
        sleep(GAP_SECONDS)
    status, _headers, body = fetch(url)
    if status in (429, 503):
        raise Stopped(status)
    if status in (401, 403):
        raise Refused(url, status)
    if status != 200:
        raise OSError(f"HTTP {status} for {url}")
    cache.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(body)
    return body


def _ward(lines: list[str], current: str, known: set[str]) -> str:
    """The ward named at the top of a page, or the current one on a continuation page.
    When the schedule has a table of contents, only the names it lists count as wards."""
    for number, line in enumerate(lines):
        if line.startswith("Version:"):
            for following in lines[number + 1 : number + 3]:
                if not following or following.startswith(HEADER) or RECORD_START.match(following):
                    continue
                if known and following not in known:
                    continue
                if len(following) <= 40 and not re.search(r"\d", following):
                    return following
            break
    return current


def _status(text: str) -> str:
    flat = text.lower()
    return next((status for status in STATUSES if status.lower() in flat), "")


def records(pdf: bytes) -> list[tuple[int, str, str, str]]:
    """(page, ward, reference, text) for every agreement in the schedule."""
    found: list[list] = []
    ward = ""
    pages = [
        [" ".join(raw.split()) for raw in (page.extract_text() or "").splitlines()]
        for page in PdfReader(io.BytesIO(pdf)).pages
    ]
    known = {m.group(1).strip() for lines in pages for m in map(CONTENTS.match, lines) if m}
    for number, lines in enumerate(pages, start=1):
        ward = _ward(lines, ward, known)
        for line in lines:
            start = RECORD_START.match(line)
            if start:
                found.append([number, ward, start.group(1), line])
            elif found and found[-1][0] == number and line and not line.startswith(HEADER):
                found[-1][3] += " " + line
    return [tuple(record) for record in found]


def read(pdf: bytes, council: str, source: str) -> list[Match]:
    matches = []
    for page, ward, reference, text in records(pdf):
        words = sorted({m.group(0).lower() for m in KEYWORDS.finditer(text)})
        if words:
            matches.append(
                Match(council, source, page, ward, reference, words, _status(text), text)
            )
    return matches


def write(matches: list[Match], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "s106-leads.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for match in matches:
            writer.writerow({**match.__dict__, "keywords": "; ".join(match.keywords)})
    return path


def main(argv: list[str] | None = None, fetch: Fetch = http_fetch, sleep=time.sleep) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.s106_schedule", description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--pdf", type=Path, help="read this PDF instead of downloading")
    parser.add_argument("--councils", type=Path, default=COUNCILS)
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args(argv)
    matches: list[Match] = []
    notes: list[str] = []
    if args.pdf:
        matches = read(args.pdf.read_bytes(), "local", args.pdf.name)
    else:
        for number, (council, url) in enumerate(schedules(args.councils)):
            try:
                pdf = download(url, fetch, args.cache, sleep, first=number == 0)
            except Stopped as exc:
                print(f"Stopped: {exc}", file=sys.stderr)
                notes.append(f"Stopped: {exc}")
                break
            except Refused as exc:
                print(f"Refused: {exc}", file=sys.stderr)
                notes.append(f"Refused: {exc}")
                continue
            except OSError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            matches += read(pdf, council, url)
    path = write(matches, args.out)
    summary = [f"Wrote {len(matches)} matching agreement(s) to {path.name}", *notes]
    (args.out / "s106-summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(summary[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())

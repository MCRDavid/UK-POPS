"""Read published section 106 schedules for leads (blueprint section 5.2, Phase 2).

    uv run python -m leads.s106_schedule --out leads/output
    uv run python -m leads.s106_schedule --pdf schedule.pdf --out leads/output

A section 106 agreement is a legal agreement between a council and a developer, made when
planning permission is granted. Some councils publish a schedule listing their
agreements. This reader takes each schedule named under s106_publications in
data/councils/*.yaml (or a PDF given with --pdf), pulls out the text of every page and
lists the lines that mention public access or public space, with any planning
references found on the same line.

The layout of Manchester's schedule could not be seen when this was written (13 December
2026), so the reader works line by line and does not assume any columns. Check its output
against the schedule itself.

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
# Anything shaped like a planning reference: letters and digits joined by slashes, with
# at least two slashes and at least one digit. Councils' formats differ, so this is loose.
REFERENCE = re.compile(r"\b(?=[\w/-]*\d)[A-Za-z0-9-]+(?:/[A-Za-z0-9-]+){2,}\b")
COLUMNS = ("council", "source", "page", "references", "keywords", "line")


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
    references: list[str]
    keywords: list[str]
    line: str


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


def read(pdf: bytes, council: str, source: str) -> list[Match]:
    matches = []
    for number, page in enumerate(PdfReader(io.BytesIO(pdf)).pages, start=1):
        for raw in (page.extract_text() or "").splitlines():
            line = " ".join(raw.split())
            words = sorted({m.group(0).lower() for m in KEYWORDS.finditer(line)})
            if words:
                matches.append(Match(council, source, number, REFERENCE.findall(line), words, line))
    return matches


def write(matches: list[Match], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "s106-leads.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for match in matches:
            writer.writerow(
                {
                    **match.__dict__,
                    "references": "; ".join(match.references),
                    "keywords": "; ".join(match.keywords),
                }
            )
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
    summary = [f"Wrote {len(matches)} matching line(s) to {path.name}", *notes]
    (args.out / "s106-summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(summary[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())

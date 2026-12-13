"""Read the files the register finder flagged and point at passages about public access.

    uv run python -m leads.documents --files leads/output/register-files.csv --out leads/output

For each file flagged by leads.register (decision notices, legal agreements, management and
public realm plans), this downloads the PDF from the council's own register, one file at a
time with a gap between files, reads its text in memory and lists the passages that talk
about public access: the page, the nearest condition, clause, schedule or paragraph number,
and the sentence itself. It writes leads/output/document-findings.csv and
document-summary.txt (gitignored) and prints the same to the log, so a person can open the
document on the council's site and check it.

The files are never saved, committed, uploaded or republished: they are held in memory only
while their text is read (CLAUDE.md). Each passage is one sentence, cut to 300 characters,
so the log quotes no more than the rules allow, and values of fields that can name a person
are removed first. A passage is a lead to read the document, never evidence by itself: the
facts and clause numbers on the site come from a person reading the document (blueprint
section 3.3).

Polite access as leads.register: an honest User-Agent with the contact address, a gap
between downloads (at least 5 seconds, decision D7), a cap on files per run, and a stop on
HTTP 401, 403, 429 or 503.
"""

import argparse
import csv
import io
import os
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from pypdf import PdfReader

from leads.register import CONFIG, MIN_GAP_SECONDS, finder_user_agent, redact

ROOT = Path(__file__).resolve().parent.parent
SNIPPET_LIMIT = 300
PASSAGES_PER_FILE = 8

# Words that suggest a passage is about the public's right to use a space. The strong
# ones come first; a file's passages are listed strongest first.
PATTERNS = (
    (
        "public access",
        re.compile(
            r"public(?:ly)?\s+access|access(?:ible)?\s+(?:to|by|for)\s+(?:the\s+)?"
            r"(?:general\s+)?public|open\s+to\s+(?:the\s+)?(?:general\s+)?public|"
            r"publicly\s+accessible|public\s+right\s+of\s+way|permissive\s+(?:path|route|access)",
            re.I,
        ),
    ),
    (
        "public space",
        re.compile(
            r"public\s+(?:square|space|open\s+space|route|walkway|thoroughfare|plaza|garden)",
            re.I,
        ),
    ),
    ("public realm", re.compile(r"public\s+realm", re.I)),
    ("management plan", re.compile(r"management\s+(?:plan|strategy|scheme)", re.I)),
)
# The nearest numbered part of the document before a passage. Decision notices number
# their conditions at the start of a line; agreements use clauses, schedules, paragraphs.
NAMED_PART = re.compile(
    r"\b(Condition\s+\d{1,3}|Schedule\s+\d{1,2}|Clause\s+\d{1,3}(?:\.\d{1,3})*|"
    r"Paragraph\s+\d{1,3}(?:\.\d{1,3})*|Part\s+\d{1,2})\b",
    re.I,
)
NUMBERED_LINE = re.compile(r"(?m)^\s*(\d{1,3}(?:\.\d{1,3})*)[.)]?\s+[A-Z(]")
FINDING_COLUMNS = (
    "council",
    "reference",
    "file_date",
    "file_description",
    "file_kind",
    "url",
    "pages",
    "page",
    "near",
    "topic",
    "passage",
)


class Stopped(Exception):
    """The council refused us or asked us to slow down."""


@dataclass
class Settings:
    gap_seconds: float = 10
    max_files: int = 40
    max_megabytes: float = 30

    @classmethod
    def load(cls, path: Path) -> "Settings":
        config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        settings = cls(**(config.get("documents") or {}))
        if settings.gap_seconds < MIN_GAP_SECONDS:
            raise ValueError(f"documents.gap_seconds must be at least {MIN_GAP_SECONDS}")
        return settings


@dataclass
class Result:
    findings: list[dict] = field(default_factory=list)
    read: int = 0
    no_text: int = 0
    not_pdf: int = 0
    failed: int = 0
    left: int = 0
    stopped: str = ""


# ---------------------------------------------------------------------------------------
# Reading text (pure functions, tested with invented text)


def _flatten(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def sentence_around(text: str, start: int, end: int) -> str:
    """The sentence holding text[start:end], on one line, cut to SNIPPET_LIMIT."""
    ends = (". ", ".\n", "\n\n")
    before = max(text.rfind(mark, 0, start) for mark in ends)
    after_candidates = [i for i in (text.find(mark, end) for mark in ends) if i != -1]
    after = min(after_candidates) + 1 if after_candidates else len(text)
    sentence = _flatten(text[before + 1 : after])
    if len(sentence) > SNIPPET_LIMIT:
        # Keep the match in view: centre the cut on it.
        match_at = len(_flatten(text[before + 1 : start]))
        left = max(0, min(match_at - SNIPPET_LIMIT // 3, len(sentence) - SNIPPET_LIMIT))
        sentence = sentence[left : left + SNIPPET_LIMIT].strip()
        sentence = ("..." if left else "") + sentence + "..."
    return sentence


def nearest_part(text: str, position: int) -> str:
    """The last condition, clause, schedule or paragraph number before position."""
    best, where = "", -1
    for match in NAMED_PART.finditer(text, 0, position):
        best, where = _flatten(match.group(1)).title(), match.start()
    for match in NUMBERED_LINE.finditer(text, 0, position):
        if match.start() > where:
            best, where = f"numbered item {match.group(1)}", match.start()
    return best


def passages(pages: list[str]) -> list[dict]:
    """Passages about public access, strongest topic first, one per sentence."""
    found: list[dict] = []
    seen: set[str] = set()
    for rank, (topic, pattern) in enumerate(PATTERNS):
        for number, page in enumerate(pages, start=1):
            # Names are removed line by line, before sentences are joined onto one line.
            text = redact(page)
            for match in pattern.finditer(text):
                sentence = sentence_around(text, match.start(), match.end())
                if sentence in seen:
                    continue
                seen.add(sentence)
                found.append(
                    {
                        "rank": rank,
                        "page": number,
                        "near": nearest_part(text, match.start()) or "not found",
                        "topic": topic,
                        "passage": sentence,
                    }
                )
    found.sort(key=lambda item: (item["rank"], item["page"]))
    return found[:PASSAGES_PER_FILE]


def pdf_pages(data: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(data))
    return [page.extract_text() or "" for page in reader.pages]


def read_files_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    # Agreements first, then decision notices, then plans: the likeliest evidence first.
    order = {"legal agreement": 0, "decision notice": 1, "decision notice (by date)": 1}
    return sorted(rows, key=lambda row: order.get(row.get("kind", ""), 2))


# ---------------------------------------------------------------------------------------
# Downloading (one file at a time, held in memory only)


def read_all(
    files: list[dict],
    fetch: Callable[[str], tuple[int, bytes]],
    settings: Settings,
    log: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
) -> Result:
    result = Result()
    todo = [row for row in files if (row.get("format") or "PDF").upper() == "PDF"]
    result.not_pdf = len(files) - len(todo)
    result.left = max(0, len(todo) - settings.max_files)
    todo = todo[: settings.max_files]
    log(
        f"Starting: {len(todo)} PDF file(s) to read, {settings.gap_seconds:g} seconds apart "
        f"(about {round(len(todo) * (settings.gap_seconds + 3) / 60)} minute(s)). "
        f"{result.not_pdf} file(s) are not PDFs; {result.left} left for another run."
    )
    for number, row in enumerate(todo, start=1):
        if number > 1:
            sleep(settings.gap_seconds)
        label = f"[{number}/{len(todo)}] {row['council']} {row['reference']}: {row['description']}"
        try:
            status, data = fetch(row["url"])
        except Exception as exc:  # a network error on one file should not end the run
            result.failed += 1
            log(f"{label}: could not download ({type(exc).__name__}).")
            continue
        if status in (401, 403, 429, 503):
            result.stopped = f"{urlsplit(row['url']).netloc} answered HTTP {status}"
            result.left += len(todo) - number + 1
            log(f"Stopped: {result.stopped}. Nothing is worked round.")
            break
        if status != 200 or not data.startswith(b"%PDF"):
            result.failed += 1
            log(f"{label}: not a PDF (HTTP {status}).")
            continue
        if len(data) > settings.max_megabytes * 1024 * 1024:
            result.failed += 1
            log(f"{label}: larger than {settings.max_megabytes:g} MB, skipped.")
            continue
        try:
            pages = pdf_pages(data)
        except Exception as exc:
            result.failed += 1
            log(f"{label}: the PDF could not be read ({type(exc).__name__}).")
            continue
        finally:
            del data  # the document is never kept
        result.read += 1
        if not any(page.strip() for page in pages):
            result.no_text += 1
            log(f"{label}: {len(pages)} page(s), no text layer (scanned); read it by eye.")
            continue
        found = passages(pages)
        log(f"{label}: {len(pages)} page(s), {len(found)} passage(s) about public access.")
        for item in found:
            log(
                f"    page {item['page']}, near {item['near']} ({item['topic']}): {item['passage']}"
            )
            log(f"    file: {row['url']}")
            result.findings.append(
                {
                    "council": row["council"],
                    "reference": row["reference"],
                    "file_date": row.get("date", ""),
                    "file_description": row["description"],
                    "file_kind": row.get("kind", ""),
                    "url": row["url"],
                    "pages": len(pages),
                    **{key: item[key] for key in ("page", "near", "topic", "passage")},
                }
            )
    return result


def summary_text(result: Result) -> str:
    lines = [
        "Document reader. Passages are leads to read the document, never evidence.",
        f"PDFs read: {result.read} ({result.no_text} without a text layer)",
        f"Passages about public access: {len(result.findings)}",
        f"Files not read: {result.failed} failed, {result.not_pdf} not PDFs, "
        f"{result.left} left for another run",
    ]
    if result.stopped:
        lines.append(f"Stopped early: {result.stopped}")
    return "\n".join(lines) + "\n"


def write(result: Result, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "document-findings.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FINDING_COLUMNS)
        writer.writeheader()
        writer.writerows(result.findings)
    (out / "document-summary.txt").write_text(summary_text(result), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.documents", description=__doc__)
    parser.add_argument("--files", type=Path, required=True, help="register-files.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--max-files", type=int, help="a lower file limit, for a short test")
    args = parser.parse_args(argv)
    settings = Settings.load(args.config)
    if args.max_files:
        settings.max_files = min(args.max_files, settings.max_files)
    files = read_files_csv(args.files) if args.files.exists() else []

    from playwright.sync_api import sync_playwright

    def log(message: str) -> None:
        print(redact(message), flush=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        context = browser.new_context(user_agent=finder_user_agent(), locale="en-GB")
        opened: set[str] = set()

        def fetch(url: str) -> tuple[int, bytes]:
            # Open the register's own page once per host first, as a visitor would, so the
            # download link works with the register's ordinary guest session.
            host = urlsplit(url).netloc
            if host not in opened:
                opened.add(host)
                context.new_page().goto(f"https://{host}/pr/s/", wait_until="load")
                time.sleep(settings.gap_seconds)
            response = context.request.get(url, timeout=120_000)
            return response.status, response.body()

        result = read_all(files, fetch, settings, log)
        browser.close()
    write(result, args.out)
    print(summary_text(result), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())

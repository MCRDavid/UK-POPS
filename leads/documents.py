"""Read the files the register finder flagged and point at passages about public access.

    uv run python -m leads.documents --files leads/output/register-files.csv --out leads/output

Files a run does not get to wait in cache/document-queue.csv (--queue) and are read by the
next run, because the register finder does not open their applications again.

For each file flagged by leads.register (decision notices, legal agreements, management and
public realm plans), this downloads the PDF from the council's own register, one file at a
time with a gap between files, reads its text in memory and lists the passages that talk
about public access: the page, the nearest condition, clause, schedule or paragraph number,
and the sentence itself. For ownership certificates and legal agreements it also lists
who the documents say owns the land (leads.ownership) in leads/output/ownership-findings.csv.
It writes leads/output/document-findings.csv and
document-summary.txt (gitignored) and prints the same to the log, so a person can open the
document on the council's site and check it.

The files are never saved, committed, uploaded or republished: they are held in memory only
while their text is read (CLAUDE.md). Each passage is one sentence, cut to 300 characters,
so the log quotes no more than the rules allow, and values of fields that can name a person
are removed first. A passage is a lead to read the document, never evidence by itself: the
facts and clause numbers on the site come from a person reading the document (blueprint
section 3.3).

Scanned documents: a page with no text layer is turned into an image (pdftoppm, from
poppler) and read with Tesseract OCR, in a temporary folder that is deleted straight
after. Each passage says whether it came from the text layer or from OCR, with OCR's mean
word confidence; OCR text below LOW_CONFIDENCE percent is marked for extra checking, and
every OCR passage must be checked against the council's own copy before it is used.

Polite access as leads.register: an honest User-Agent with the contact address, a gap
between downloads (at least 1 second), a cap on files and minutes per run, and a stop on
HTTP 401, 403, 429 or 503.
"""

import argparse
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from pypdf import PdfReader

from leads import ownership
from leads.register import CONFIG, FILE_COLUMNS, MIN_GAP_SECONDS, finder_user_agent, redact

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "cache" / "document-queue.csv"
SNIPPET_LIMIT = 300
PASSAGES_PER_FILE = 10
LOW_CONFIDENCE = 80  # mean OCR word confidence, in per cent
OCR_DPI = 300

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
            r"public\s+(?:square|space|open\s+space|route|walkway|thoroughfare|plaza|garden|"
            r"park|footpath|path)|plaza|piazza|pocket\s+park|pedestrian\s+route|"
            r"through[\s-]+route|linear\s+park|riverside\s+walk",
            re.I,
        ),
    ),
    ("public realm", re.compile(r"public\s+realm", re.I)),
    (
        "hours or closures",
        re.compile(
            r"24\s+hours|at\s+all\s+times|dawn\s+(?:to|until|till)\s+dusk|opening\s+hours|"
            r"hours\s+of\s+(?:public\s+)?(?:access|opening|use)|clos(?:e|ed|ure)\s+to\s+the\s+public",
            re.I,
        ),
    ),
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
# Personal details can sit anywhere in a PDF's text, not only at the start of a line:
# letter headers put "Applicant:", "Agent:" and "Case officer:" mid-line. Each is removed
# with the few words after it, and so are e-mail addresses, phone numbers and titled names.
LABELLED = re.compile(
    r"\b(Applicant|Agent(?:\s*\(if any\))?|Case officer|Officer|Contact(?:\s+name)?|"
    r"Signed|Name|Tel|Telephone|Email|E-mail)\s*:\s*(?:\S+\s*){1,6}",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+44\s?|0)\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4}(?!\d)")
TITLED_NAME = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Sir|Dame|Cllr|Councillor)\.?\s+[A-Z][\w'-]*"
    r"(?:\s+[A-Z][\w'-]*){0,2}"
)
# Letter headers list the people before "Proposal:"; keep only what follows it.
HEADER_END = re.compile(r"\bProposal\s*:", re.IGNORECASE)
# Management plans about building works, waste or traffic say nothing about public use.
NOT_ABOUT_ACCESS = re.compile(
    r"construction (?:environmental )?management|waste management|traffic management|"
    r"dust management|noise management",
    re.IGNORECASE,
)
# Stock wording that uses the same words but says nothing about a space: the contractor's
# phone number "in a publicly accessible location", making heritage records "publicly
# accessible", access to public transport, the council's "Public Access" website, report
# headers ("Part 1: Open to the Public") and application form questions about rights of way.
# Each is checked against the sentence a match is in. Without this, such lines filled the
# passages a file is allowed and pushed out the ones that matter.
STOCK_WORDING = re.compile(
    r"publicly\s+accessible\s+location|"
    r"(?:evidence|information|archive|interest|findings|records?)\b[^.]{0,80}?"
    r"publicly\s+accessible|"
    r"access(?:ible)?\s+(?:to|by|for)\s+public\s+transport|"
    r"(?:uploaded|available|published|viewed|submitted)\s+(?:to|on|via|through)\s+(?:the\s+)?"
    r"(?:council'?s\s+)?public\s+access|public\s+access\s+(?:system|website|portal|site)\b|"
    r"part\s+[1i]\s*:?\s*open\s+to\s+the\s+public|"
    r"(?:alter|divert)\s+a\s+public\s+right\s+of\s+way|"
    r"adjacent\s+to\s+a\s+public\s+right\s+of\s+way|"
    r"can\s+the\s+site\s+be\s+seen\s+from\s*a\s+publ[il1]c|"
    r"genuine\s+public\s+benefits?",
    re.IGNORECASE,
)


def scrub(passage: str) -> str:
    """Remove personal details from a passage that is already on one line."""
    header = HEADER_END.search(passage)
    before = passage[: header.start()] if header else ""
    if header and (LABELLED.search(before) or re.search(r"Particulars", before, re.I)):
        passage = "..." + passage[header.start() :]
    passage = EMAIL.sub("[email removed]", passage)
    passage = LABELLED.sub(lambda m: f"{m.group(1)}: [removed] ", passage)
    passage = PHONE.sub("[phone removed]", passage)
    passage = TITLED_NAME.sub("[name removed]", passage)
    return re.sub(r"\s+", " ", passage).strip()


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
    "text_from",
    "check",
    "passage",
)

OWNERSHIP_COLUMNS = (
    "council",
    "reference",
    "file_date",
    "file_description",
    "file_kind",
    "url",
    "page",
    "topic",
    "organisations",
    "detail",
)


class Stopped(Exception):
    """The council refused us or asked us to slow down."""


@dataclass
class Settings:
    gap_seconds: float = 10
    max_files: int = 40
    # Stop cleanly after this many minutes (0: no limit). What is left waits in the queue.
    max_minutes: float = 0
    max_megabytes: float = 30
    ocr_max_pages: int = 40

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
    ownership: list[dict] = field(default_factory=list)
    read: int = 0
    no_text: int = 0
    ocr_files: int = 0
    not_pdf: int = 0
    failed: int = 0
    left: int = 0
    # The files not reached, for the next run.
    waiting: list[dict] = field(default_factory=list)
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


@dataclass
class Page:
    text: str
    ocr_confidence: float | None = None  # None: the PDF's own text layer

    @property
    def text_from(self) -> str:
        if self.ocr_confidence is None:
            return "text layer"
        return f"OCR, mean confidence {self.ocr_confidence:.0f}%"

    @property
    def check(self) -> str:
        if self.ocr_confidence is None:
            return "read the document"
        if self.ocr_confidence < LOW_CONFIDENCE:
            return "low OCR confidence: check every word against the council's copy"
        return "OCR: check the wording against the council's copy"


def passages(pages: list[Page | str]) -> list[dict]:
    """Passages about public access, strongest topic first, one per sentence."""
    pages = [page if isinstance(page, Page) else Page(page) for page in pages]
    found: list[dict] = []
    seen: set[str] = set()
    for rank, (topic, pattern) in enumerate(PATTERNS):
        for number, whole in enumerate(pages, start=1):
            page = whole.text
            # Names are removed line by line, before sentences are joined onto one line.
            text = redact(page)
            for match in pattern.finditer(text):
                sentence = scrub(sentence_around(text, match.start(), match.end()))
                if topic == "management plan" and NOT_ABOUT_ACCESS.search(sentence):
                    continue
                if STOCK_WORDING.search(sentence):
                    continue
                if sentence in seen:
                    continue
                seen.add(sentence)
                found.append(
                    {
                        "rank": rank,
                        "page": number,
                        "near": nearest_part(text, match.start()) or "not found",
                        "topic": topic,
                        "text_from": whole.text_from,
                        "check": whole.check,
                        "passage": sentence,
                    }
                )
    found.sort(key=lambda item: (item["rank"], item["page"]))
    return found[:PASSAGES_PER_FILE]


def pdf_pages(data: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(data))
    return [page.extract_text() or "" for page in reader.pages]


def ocr_available() -> bool:
    return bool(shutil.which("tesseract") and shutil.which("pdftoppm"))


def tsv_to_page(tsv: str) -> Page:
    """Text and mean word confidence from Tesseract's TSV output."""
    lines: dict[tuple, list[str]] = {}
    confidences = []
    rows = tsv.splitlines()
    for row in rows[1:]:
        parts = row.split("\t")
        if len(parts) < 12 or parts[0] != "5":  # level 5 is a word
            continue
        word, confidence = parts[11].strip(), float(parts[10])
        if not word or confidence < 0:
            continue
        lines.setdefault((parts[2], parts[3], parts[4]), []).append(word)
        confidences.append(confidence)
    # Blocks and paragraphs end with a blank line, so sentences do not run across them.
    text, last_block = [], None
    for (block, paragraph, _line), words in lines.items():
        if last_block is not None and (block, paragraph) != last_block:
            text.append("")
        text.append(" ".join(words))
        last_block = (block, paragraph)
    mean = sum(confidences) / len(confidences) if confidences else 0.0
    return Page("\n".join(text), mean)


def ocr_page(data: bytes, number: int) -> Page:
    """OCR one page (counted from 1) in a temporary folder that is deleted at once."""
    with tempfile.TemporaryDirectory(prefix="ukpops-ocr-") as folder:
        pdf = Path(folder) / "document.pdf"
        pdf.write_bytes(data)
        image = Path(folder) / "page"
        subprocess.run(
            [
                "pdftoppm",
                "-r",
                str(OCR_DPI),
                "-gray",
                "-png",
                "-singlefile",
                "-f",
                str(number),
                "-l",
                str(number),
                str(pdf),
                str(image),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
        done = subprocess.run(
            ["tesseract", f"{image}.png", "stdout", "-l", "eng", "tsv"],
            check=True,
            capture_output=True,
            text=True,
            timeout=180,
        )
    return tsv_to_page(done.stdout)


def read_pages(
    data: bytes, settings: Settings, ocr: Callable[[bytes, int], Page] | None = None
) -> tuple[list[Page], int]:
    """Every page's text, with OCR for pages that have no text layer. Also returns how
    many pages were left unread because OCR is missing or the OCR page cap was reached."""
    pages = [Page(text) for text in pdf_pages(data)]
    if ocr is None and ocr_available():
        ocr = ocr_page
    unread, used = 0, 0
    for index, page in enumerate(pages):
        if page.text.strip():
            continue
        if ocr is None or used >= settings.ocr_max_pages:
            unread += 1
            continue
        used += 1
        try:
            pages[index] = ocr(data, index + 1)
        except (subprocess.SubprocessError, OSError, ValueError):
            unread += 1
    return pages, unread


# The likeliest evidence first: agreements, then decision notices and ownership
# certificates, then plans about managing or using public space, then landscape drawings.
READING_ORDER = {
    "legal agreement": 0,
    "ownership certificate or application form": 1,
    "decision notice": 1,
    "decision notice (by date)": 1,
}
USEFUL_PLAN = re.compile(
    r"manage(?:ment)?|strategy|public (?:realm|access|open space|space)|open space", re.I
)


def reading_order(row: dict) -> int:
    kind = row.get("kind", "")
    if kind in READING_ORDER:
        return READING_ORDER[kind]
    return 2 if USEFUL_PLAN.search(row.get("description", "")) else 3


def read_files_csv(*paths: Path) -> list[dict]:
    """The files listed in these CSVs, each address once, the likeliest evidence first and
    then in the order given (so put the queue from earlier runs first)."""
    rows: dict[str, dict] = {}
    for path in paths:
        if path.exists():
            with path.open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    rows.setdefault(row["url"], row)
    return sorted(rows.values(), key=reading_order)


def write_queue(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FILE_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(redact(rows))


# ---------------------------------------------------------------------------------------
# Downloading (one file at a time, held in memory only)


def read_all(
    files: list[dict],
    fetch: Callable[[str], tuple[int, bytes]],
    settings: Settings,
    log: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
    ocr: Callable[[bytes, int], Page] | None = None,
    clock: Callable[[], float] = time.monotonic,
    progress: Callable[[list[dict]], None] | None = None,
) -> Result:
    """Read the files in order. Before each one, progress is given those after it, so a run
    that is cut off loses one file at most and never tries the same bad file every night."""
    result = Result()
    started = clock()
    todo = [row for row in files if (row.get("format") or "PDF").upper() == "PDF"]
    result.not_pdf = len(files) - len(todo)
    result.waiting = todo[settings.max_files :]
    todo = todo[: settings.max_files]
    log(
        f"Starting: {len(todo)} PDF file(s) to read, {settings.gap_seconds:g} seconds apart "
        f"(about {round(len(todo) * (settings.gap_seconds + 3) / 60)} minute(s)). "
        f"{result.not_pdf} file(s) are not PDFs; {len(result.waiting)} left for another run."
    )
    over = result.waiting
    for number, row in enumerate(todo, start=1):
        result.waiting = todo[number - 1 :] + over  # this file and those after it
        if settings.max_minutes and (clock() - started) / 60 >= settings.max_minutes:
            log(f"Stopped at the time limit of {settings.max_minutes:g} minutes for one run.")
            break
        if progress:
            progress(result.waiting[1:])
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
            pages, unread = read_pages(data, settings, ocr)
        except Exception as exc:
            result.failed += 1
            log(f"{label}: the PDF could not be read ({type(exc).__name__}).")
            continue
        finally:
            del data  # the document is never kept
        result.read += 1
        scanned = sum(1 for page in pages if page.ocr_confidence is not None)
        if scanned:
            result.ocr_files += 1
        note = f" {scanned} scanned page(s) read with OCR." if scanned else ""
        if unread:
            result.no_text += 1
            note += f" {unread} page(s) without text could not be read; read them by eye."
        for fact in ownership.facts(
            [page.text for page in pages], row.get("kind", ""), row["description"]
        ):
            fact["detail"] = scrub(fact["detail"])
            log(f"    ownership ({fact['topic']}): {fact['organisations'] or fact['detail']}")
            result.ownership.append(
                {
                    "council": row["council"],
                    "reference": row["reference"],
                    "file_date": row.get("date", ""),
                    "file_description": row["description"],
                    "file_kind": row.get("kind", ""),
                    "url": row["url"],
                    **fact,
                }
            )
        found = passages(pages)
        log(f"{label}: {len(pages)} page(s), {len(found)} passage(s) about public access.{note}")
        for item in found:
            log(
                f"    page {item['page']}, near {item['near']} ({item['topic']}; "
                f"{item['text_from']}): {item['passage']}"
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
                    **{
                        key: item[key]
                        for key in ("page", "near", "topic", "text_from", "check", "passage")
                    },
                }
            )
    else:
        result.waiting = over
    result.left = len(result.waiting)
    return result


def summary_text(result: Result) -> str:
    lines = [
        "Document reader. Passages are leads to read the document, never evidence.",
        f"PDFs read: {result.read} ({result.ocr_files} with scanned pages read by OCR, "
        f"{result.no_text} with pages that could not be read)",
        f"Passages about public access: {len(result.findings)}",
        f"Ownership facts (certificates, agreement parties, owner sentences): "
        f"{len(result.ownership)}",
        f"Files not read: {result.failed} failed, {result.not_pdf} not PDFs, "
        f"{result.left} waiting for the next run",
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
    with (out / "ownership-findings.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OWNERSHIP_COLUMNS)
        writer.writeheader()
        writer.writerows(result.ownership)
    (out / "document-summary.txt").write_text(summary_text(result), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.documents", description=__doc__)
    parser.add_argument("--files", type=Path, required=True, help="register-files.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument(
        "--queue", type=Path, default=QUEUE, help="files earlier runs did not reach"
    )
    parser.add_argument("--max-files", type=int, help="a lower file limit, for a short test")
    args = parser.parse_args(argv)
    settings = Settings.load(args.config)
    if args.max_files:
        settings.max_files = min(args.max_files, settings.max_files)
    files = read_files_csv(args.queue, args.files)
    # Saved now, so a run that fails before its first file does not lose the new ones.
    write_queue(files, args.queue)
    if not ocr_available():
        print("OCR is not installed (tesseract and pdftoppm): scanned pages will be listed only.")

    from playwright.sync_api import sync_playwright

    def log(message: str) -> None:
        indent = message[: len(message) - len(message.lstrip())]
        print(indent + scrub(redact(message)), flush=True)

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

        result = read_all(
            files,
            fetch,
            settings,
            log,
            progress=lambda waiting: write_queue(waiting, args.queue),
        )
        browser.close()
    write_queue(result.waiting, args.queue)
    write(result, args.out)
    print(summary_text(result), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())

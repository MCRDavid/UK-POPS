"""Look at how a council's online planning register works (a test before building a
register lead finder). Run by hand from the "Probe council registers" workflow.

    uv run python -m leads.register_probe --out leads/output

Opens each register page named in data/councils/*.yaml (planning_register_url) in a
headless browser, one page at a time, 5 seconds apart (decision D7), with an honest
User-Agent that names the project and its contact address. It never pretends to be a
person and never tries to get round a bot check: a check or a refusal is reported and the
run moves on. Both registers' robots.txt allowed all crawlers when read on 13 December
2026 (docs/research/council-registers.md).

It writes leads/output/register-probe.json (gitignored): the page title, the address it
ended on, the labels of the search fields and buttons, the links, the first part of the
visible text, and the addresses (not the contents) of the requests the page made. No
documents, screenshots or personal data are saved.
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from leads.planit import user_agent
from pipeline.validate import load_yaml

ROOT = Path(__file__).resolve().parent.parent
COUNCILS = ROOT / "data" / "councils"
GAP_SECONDS = 5
TEXT_LIMIT = 3000
SETTLE_MS = 8000


def registers(councils: Path = COUNCILS) -> list[tuple[str, str]]:
    found = []
    for path in sorted(councils.glob("*.yaml")):
        data = load_yaml(path) or {}
        url = data.get("planning_register_url")
        if url:
            found.append((data["id"], url))
    return found


def probe_user_agent() -> str:
    return user_agent().replace("UK-POPS/", "UK-POPS-register-probe/", 1)


DESCRIBE = """() => {
  // Salesforce pages build their parts inside shadow roots, so walk into them.
  const walk = (root, out) => {
    for (const el of root.querySelectorAll('*')) {
      out.push(el);
      if (el.shadowRoot) walk(el.shadowRoot, out);
    }
    return out;
  };
  const els = walk(document, []);
  const label = (el) => (el.getAttribute('aria-label') || el.getAttribute('placeholder')
    || el.getAttribute('title') || el.getAttribute('name') || el.innerText || '').trim()
    .slice(0, 80);
  const is = (el, tags) => tags.includes(el.tagName.toLowerCase());
  return {
    title: document.title,
    inputs: els.filter(el => is(el, ['input', 'select', 'textarea'])).map(el =>
      ({tag: el.tagName.toLowerCase(), type: el.type || '', label: label(el)})),
    buttons: els.filter(el => is(el, ['button']) || el.getAttribute('role') === 'button')
      .map(label).filter(Boolean),
    links: els.filter(el => is(el, ['a']) && el.href).map(a =>
      ({text: (a.innerText || '').trim().slice(0, 80), href: String(a.href)})).slice(0, 200),
    text: (document.body ? document.body.innerText : '').slice(0, TEXT_LIMIT),
  };
}""".replace("TEXT_LIMIT", str(TEXT_LIMIT))


# Fields on a register record that can hold a person's name. Their values are removed
# before anything is printed or saved (organisations only; CLAUDE.md).
PERSON_FIELDS = re.compile(
    r"^(\s*(?:Applicant|Agent|Officer|Case officer|Contact|Name)\b[^\t\n]*[\t ]+).*$",
    re.IGNORECASE | re.MULTILINE,
)


def redact(value):
    """Remove the values of fields that can name a person, in every string."""
    if isinstance(value, str):
        return PERSON_FIELDS.sub(lambda m: m.group(1).rstrip() + " [removed]", value)
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


SKIP = ("register-view", "/login", "/subscribe", "#", "nocache=")


def _settle(page, result: dict) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=30000)
    except Exception:
        result["note"] = "the page was still busy after 30 seconds"
    page.wait_for_timeout(SETTLE_MS)


def search(page, term: str, host: str, steps: dict) -> dict:
    """Type a term in the quick search, then open the first record in the results and
    each of its tabs. Returns what each step showed."""
    steps["term"] = term
    box = page.locator("input[type=text]").first
    box.fill(term)
    box.press("Enter")
    _settle(page, steps)
    steps["results"] = page.evaluate(DESCRIBE) | {"url": page.url}
    records = [
        link["href"]
        for link in steps["results"]["links"]
        if host in link["href"]
        and "/pr/s/" in link["href"]
        and not any(x in link["href"] for x in SKIP)
    ]
    steps["record_links"] = records[:10]
    if not records:
        return steps
    time.sleep(GAP_SECONDS)
    page.goto(records[0], wait_until="domcontentloaded", timeout=60000)
    _settle(page, steps)
    steps["record"] = page.evaluate(DESCRIBE) | {"url": page.url}
    files = [link["href"] for link in steps["record"]["links"] if link["text"] == "Files"]
    if files:
        time.sleep(GAP_SECONDS)
        page.goto(files[0], wait_until="domcontentloaded", timeout=60000)
        _settle(page, steps)
        steps["files"] = page.evaluate(DESCRIBE) | {"url": page.url}
    return steps


def probe(url: str, browser, term: str | None = None) -> dict:
    context = browser.new_context(user_agent=probe_user_agent(), locale="en-GB")
    page = context.new_page()
    requests: list[str] = []
    page.on("request", lambda r: requests.append(f"{r.method} {r.resource_type} {r.url[:200]}"))
    result: dict = {"url": url}
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        result["status"] = response.status if response else None
        _settle(page, result)
        result["final_url"] = page.url
        result.update(page.evaluate(DESCRIBE))
        if term:
            time.sleep(GAP_SECONDS)
            result["search"] = {}
            search(page, term, urlsplit(url).netloc, result["search"])
    except Exception as exc:  # report and move on; never retry or work round
        result["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    finally:
        context.close()
    host = urlsplit(url).netloc
    result["requests_same_host"] = [r for r in requests if host in r][:150]
    result["other_hosts"] = sorted({urlsplit(r.split(" ", 2)[2]).netloc for r in requests} - {host})
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.register_probe", description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "leads" / "output")
    parser.add_argument("--url", action="append", help="probe this address instead")
    parser.add_argument(
        "--search",
        action="append",
        default=[],
        metavar="COUNCIL=TERM",
        help="type TERM in that council's quick search and open the first result",
    )
    args = parser.parse_args(argv)
    targets = [("given", u) for u in args.url] if args.url else registers()
    terms = dict(item.split("=", 1) for item in args.search)
    from playwright.sync_api import sync_playwright

    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        for number, (council, url) in enumerate(targets):
            if number:
                time.sleep(GAP_SECONDS)
            print(f"Probing {council}: {url}", flush=True)
            result = {"council": council, **probe(url, browser, terms.get(council))}
            print(
                f"  status {result.get('status')}, title {result.get('title')!r}, "
                f"{len(result.get('inputs', []))} field(s), {len(result.get('links', []))} "
                f"link(s), {len(result['requests_same_host'])} request(s) to the same host"
                + (f", error {result['error']}" if "error" in result else ""),
                flush=True,
            )
            results.append(redact(result))
        browser.close()
    args.out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(results, indent=1)
    (args.out / "register-probe.json").write_text(text, "utf-8")
    print("Findings:", text, sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

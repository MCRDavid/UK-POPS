"""Find likely owners in HM Land Registry's "UK companies that own property" file.

    uv run python -m leads.ccod --file CCOD_FULL_2026_12.csv --out leads/output

HM Land Registry publishes, free under its own licence, a monthly list of registered titles
in England and Wales whose owner is a company, a local authority or another organisation
(formerly "Commercial and Corporate Ownership Data", CCOD). Private individuals and
charities are not in it. The file needs a free account on HM Land Registry's "Use land and
property data" service, so the owner downloads it by hand (docs/research/
free-ownership-sources-2026-12-20.md); this program never downloads it.

For each space in data/spaces, this lists the titles in the file whose postcode is one of
the postcodes nearest the space's point, and whose address or the space's name share a
word that is not a common one. The nearest postcodes come from postcodes.io (Open
Government Licence data), one request per space, five seconds apart. It writes
leads/output/ccod-leads.csv (gitignored).

These are leads only. A title found by postcode may not cover the space, and the file
shows a title's address, not its shape. Before an owner goes on the site, a person checks
the title (or another document) covers the space, and records the source (blueprint
section 3.3). The rows of the file are never committed or republished.
"""

import argparse
import csv
import io
import json
import re
import sys
import time
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pipeline.points import point_path
from pipeline.validate import DATA, load_yaml

GAP_SECONDS = 5
NEAREST_RADIUS_METRES = 250
NEAREST_LIMIT = 10
POSTCODES_URL = "https://api.postcodes.io/postcodes"
# Columns as the technical specification names them; matched without regard to case or
# spacing, so a small change in the header does not break the reader.
COLUMNS = {
    "title": "title number",
    "tenure": "tenure",
    "address": "property address",
    "postcode": "postcode",
    "proprietor": "proprietor name (1)",
    "category": "proprietorship category (1)",
    "company": "company registration no. (1)",
}
LEAD_COLUMNS = (
    "space",
    "space_name",
    "title",
    "tenure",
    "address",
    "postcode",
    "proprietor",
    "category",
    "company",
    "shared_words",
)
# Words too common in addresses or names to suggest a match by themselves.
COMMON = frozenset(
    [
        "the",
        "and",
        "of",
        "street",
        "st",
        "road",
        "lane",
        "square",
        "place",
        "court",
        "house",
        "building",
        "buildings",
        "land",
        "manchester",
        "salford",
        "walk",
        "way",
        "park",
        "gardens",
        "garden",
        "public",
        "realm",
        "city",
        "centre",
        "at",
        "on",
        "to",
        "unit",
        "units",
        "floor",
        "flat",
        "apartments",
        "block",
        "plot",
        "site",
        "part",
        "new",
        "old",
        "north",
        "south",
        "east",
        "west",
        "upper",
        "lower",
        "greater",
        "quay",
        "quays",
    ]
)


def _key(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if len(w) > 2} - COMMON


def normal_postcode(value: str) -> str:
    return re.sub(r"\s+", "", value).upper()


def read_rows(path: Path) -> Iterable[dict[str, str]]:
    """Rows of the file (CSV, or a ZIP holding one CSV), with our column names."""
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            name = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
            with archive.open(name) as raw:
                yield from _rows(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
    else:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            yield from _rows(handle)


def _rows(handle) -> Iterable[dict[str, str]]:
    reader = csv.reader(handle)
    header = [_key(h) for h in next(reader)]
    missing = [ours for ours, theirs in COLUMNS.items() if theirs not in header]
    if missing:
        raise ValueError(f"the file has no column for {', '.join(missing)}; check its header")
    index = {ours: header.index(theirs) for ours, theirs in COLUMNS.items()}
    for cells in reader:
        if len(cells) < len(header):
            continue
        yield {ours: cells[i].strip() for ours, i in index.items()}


Fetch = Callable[[str], dict]


def http_fetch(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "UK-POPS lead finder"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def nearest_postcodes(point: tuple[float, float], fetch: Fetch) -> list[str]:
    longitude, latitude = point
    query = urlencode(
        {
            "lon": longitude,
            "lat": latitude,
            "radius": NEAREST_RADIUS_METRES,
            "limit": NEAREST_LIMIT,
        }
    )
    answer = fetch(f"{POSTCODES_URL}?{query}")
    return [normal_postcode(item["postcode"]) for item in answer.get("result") or []]


def _point(data: Path, space: dict) -> tuple[float, float]:
    """The space's point: in its file, or in data/points when placed from OpenStreetMap."""
    if space["location"].get("point"):
        return tuple(space["location"]["point"])
    feature = json.loads(point_path(data, space["id"]).read_text(encoding="utf-8"))
    return tuple(feature["geometry"]["coordinates"])


def spaces(data: Path = DATA) -> list[dict]:
    found = []
    for path in sorted((data / "spaces").glob("*/*.yaml")):
        space = load_yaml(path)
        found.append(
            {
                "id": space["id"],
                "name": space["name"],
                "other_names": space.get("other_names", []),
                "point": _point(data, space),
            }
        )
    return found


def find(
    rows: Iterable[dict[str, str]],
    targets: list[dict],
    fetch: Fetch = http_fetch,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> list[dict]:
    by_postcode: dict[str, list[dict]] = {}
    for number, space in enumerate(targets):
        if number:
            sleep(GAP_SECONDS)
        postcodes = nearest_postcodes(space["point"], fetch)
        log(f"{space['id']}: {len(postcodes)} nearby postcode(s)")
        for postcode in postcodes:
            by_postcode.setdefault(postcode, []).append(space)
    leads = []
    for row in rows:
        for space in by_postcode.get(normal_postcode(row["postcode"]), []):
            name_words = words(" ".join([space["name"], *space["other_names"]]))
            shared = sorted(name_words & words(row["address"]))
            leads.append(
                {
                    "space": space["id"],
                    "space_name": space["name"],
                    **{key: row[key] for key in COLUMNS},
                    "shared_words": " ".join(shared),
                }
            )
    # Titles sharing a word with the space's name first, then by space and title.
    leads.sort(key=lambda lead: (lead["space"], not lead["shared_words"], lead["title"]))
    return leads


def write(leads: list[dict], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "ccod-leads.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEAD_COLUMNS)
        writer.writeheader()
        writer.writerows(leads)
    return path


def watch_titles(
    rows: Iterable[dict[str, str]], titles: set[str], found: list[dict]
) -> Iterable[dict[str, str]]:
    """Pass the rows on, keeping a copy of any whose title number is in titles."""
    for row in rows:
        if row["title"].upper() in titles:
            found.append(row)
        yield row


def write_titles(found: list[dict], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "ccod-titles.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(COLUMNS))
        writer.writeheader()
        writer.writerows(found)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.ccod", description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="the CCOD CSV or ZIP")
    parser.add_argument("--out", type=Path, default=Path("leads/output"))
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--space", help="only this space id, such as manchester/angel-square")
    parser.add_argument(
        "--title",
        action="append",
        default=[],
        help="also list this title number (from a document) in ccod-titles.csv; repeatable",
    )
    args = parser.parse_args(argv)
    targets = [s for s in spaces(args.data) if not args.space or s["id"] == args.space]
    if not targets:
        print("No spaces to look for.", file=sys.stderr)
        return 1
    titles = {t.strip().upper() for t in args.title if t.strip()}
    found: list[dict] = []
    leads = find(watch_titles(read_rows(args.file), titles, found), targets)
    path = write(leads, args.out)
    if titles:
        titles_path = write_titles(found, args.out)
        print(f"{len(found)} of {len(titles)} title(s) found; written to {titles_path}")
    matched = len({lead["space"] for lead in leads})
    print(f"{len(leads)} title(s) near {matched} of {len(targets)} space(s); written to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

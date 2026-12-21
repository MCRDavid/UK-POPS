"""Download HM Land Registry's "UK companies that own property" file with an API key.

    UKPOPS_LAND_REGISTRY_API_KEY=... uv run python -m leads.ccod_fetch --out leads/output

The file (formerly CCOD) is free, but HM Land Registry asks each user to create an account on
its "Use land and property data" service and agree to the dataset licence. The account
comes with an API key (https://use-land-property-data.service.gov.uk/api-documentation,
read 20 December 2026). This program:

1. asks the API for the dataset's metadata and picks the newest full file,
2. asks for that file's download link (valid for 10 seconds) and downloads the ZIP to a
   temporary folder,
3. keeps only the rows in the districts we cover (Manchester and Salford) or with an M
   postcode, without the owners' correspondence addresses, and writes them to
   leads/output/ccod-area.csv (gitignored). Many plots of open land have no postcode, so
   the district matters: a postcode filter alone would drop them,
4. deletes the ZIP.

The key is read from the environment, sent only to HM Land Registry, and never printed.
The rows are leads only and are never committed or republished (see leads/ccod.py).
"""

import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from urllib.request import Request, urlopen

API = "https://use-land-property-data.service.gov.uk/api/v1"
KEY_VARIABLE = "UKPOPS_LAND_REGISTRY_API_KEY"
DATASET = "ccod"
# Postcode areas we cover: every Manchester and Salford postcode starts with M.
AREAS = ("M",)
# As the file writes them. A title with no postcode still has its district.
DISTRICTS = ("MANCHESTER", "SALFORD")
OUT_NAME = "ccod-area.csv"
CHUNK = 1024 * 1024

GetJson = Callable[[str], dict]


class ApiError(RuntimeError):
    """HM Land Registry's API refused a request or answered in an unexpected way."""


def api_get(url: str, key: str) -> dict:
    request = Request(
        url,
        headers={"Authorization": key, "Accept": "application/json", "User-Agent": "UK-POPS"},
    )
    try:
        with urlopen(request, timeout=60) as response:
            return json.load(response)
    except Exception as error:  # urllib raises HTTPError with a JSON body
        body = getattr(error, "read", lambda: b"")()
        try:
            message = json.loads(body).get("error", "")
        except ValueError:
            message = ""
        raise ApiError(f"{url}: {message or error}") from None


def full_file_name(metadata: dict) -> str:
    """The newest full file listed in the dataset's metadata, such as CCOD_FULL_2026_12.zip."""
    names = [
        resource.get("file_name", "")
        for resource in (metadata.get("result") or {}).get("resources") or []
    ]
    full = sorted(n for n in names if re.match(rf"{DATASET}_FULL_.*\.zip$", n, re.I))
    if not full:
        raise ApiError("the dataset metadata lists no full file")
    return full[-1]


def download_link(get: GetJson, file_name: str) -> str:
    answer = get(f"{API}/datasets/{DATASET}/{file_name}")
    link = (answer.get("result") or {}).get("download_url")
    if not answer.get("success", True) or not link:
        raise ApiError(answer.get("error") or "no download link in the answer")
    return link


def download(link: str, target: Path) -> int:
    """Stream the file to disk; the link has no key in it, so no Authorization header."""
    size = 0
    request = Request(link, headers={"User-Agent": "UK-POPS"})
    with urlopen(request, timeout=120) as response, target.open("wb") as handle:
        while chunk := response.read(CHUNK):
            handle.write(chunk)
            size += len(chunk)
    return size


def in_areas(postcode: str, areas: Iterable[str] = AREAS) -> bool:
    """True if the postcode's area (its leading letters) is one of ours."""
    match = re.match(r"\s*([A-Za-z]{1,2})\d", postcode)
    return bool(match) and match.group(1).upper() in set(areas)


def filter_rows(source, target, areas: Iterable[str] = AREAS) -> tuple[int, int]:
    """Copy the header and the rows in our districts or postcode areas, leaving out the
    owners' correspondence addresses. Returns (rows read, rows kept)."""
    reader = csv.reader(source)
    writer = csv.writer(target)
    header = next(reader)
    keys = [re.sub(r"\s+", " ", h.strip().lower()) for h in header]
    for column in ("postcode", "district"):
        if column not in keys:
            raise ValueError(f"the file has no {column} column; check its header")
    postcode, district = keys.index("postcode"), keys.index("district")
    wanted = [i for i, key in enumerate(keys) if not re.match(r"proprietor \(\d\) address", key)]
    writer.writerow([header[i] for i in wanted])
    read = kept = 0
    for cells in reader:
        read += 1
        if len(cells) < len(header):
            continue
        if cells[district].strip().upper() in DISTRICTS or in_areas(cells[postcode], areas):
            writer.writerow([cells[i] for i in wanted])
            kept += 1
    return read, kept


def filter_zip(archive_path: Path, out: Path, areas: Iterable[str] = AREAS) -> tuple[int, int]:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
        with archive.open(name) as raw, out.open("w", encoding="utf-8", newline="") as target:
            source = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            return filter_rows(source, target, areas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leads.ccod_fetch", description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("leads/output"))
    parser.add_argument(
        "--zip", type=Path, help="filter a ZIP you downloaded yourself instead of using the API"
    )
    args = parser.parse_args(argv)
    out = args.out / OUT_NAME
    if args.zip:
        read, kept = filter_zip(args.zip, out)
        print(f"{kept} of {read} titles are in the area we cover; written to {out}")
        return 0
    key = os.environ.get(KEY_VARIABLE, "").strip()
    if not key:
        print(f"Set {KEY_VARIABLE} to your Use land and property data API key.", file=sys.stderr)
        return 1

    def get(url: str) -> dict:
        return api_get(url, key)

    try:
        file_name = full_file_name(get(f"{API}/datasets/{DATASET}"))
        print(f"Newest full file: {file_name}")
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / file_name
            size = download(download_link(get, file_name), archive)
            print(f"Downloaded {size / 1e6:.0f} MB")
            read, kept = filter_zip(archive, out)
    except ApiError as error:
        print(f"HM Land Registry's API refused the request: {error}", file=sys.stderr)
        print(
            "Check the key is current and the dataset licence is agreed on the service.",
            file=sys.stderr,
        )
        return 1
    print(f"{kept} of {read} titles are in the area we cover; written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

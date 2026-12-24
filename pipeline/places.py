"""Where each space is in words: the nearest postcode, its ward and the nearest stop.

    uv run python -m pipeline.places            # look up every space again
    uv run python -m pipeline.places --changed  # only new spaces and points that moved

Writes data/places.json, which the site build shows on each space's page and lets people
search by. Two open sources, both read-only and free to use (DATA_LICENCES.md):

- postcodes.io, for the postcode nearest to a point and the ward it lies in.
- NaPTAN, the Department for Transport's list of stops, for the nearest tram stop, railway
  station or bus stop. Its three files for this area (Greater Manchester, railway stations
  and trams) are read into memory and not kept.

Distances are straight lines, rounded to 10 metres. A space whose point is only a rough
guide is left out, because its nearest stop would be a guess. Each entry holds a short
fingerprint of the point it was looked up for. If the point has moved since, the build
leaves the entry out until this is run again. No coordinates are kept here: the points stay
in the files they belong to.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
import urllib.request
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path

from pipeline.validate import DATA, validate
from schema.models import Space

PLACES = "places.json"
USER_AGENT = "nearest-stop-and-postcode-lookup/1.0"
POSTCODES_URL = "https://api.postcodes.io/postcodes"
POSTCODES_AT_ONCE = 100  # the most postcodes.io takes in one request
# NaPTAN's area codes: 180 is Greater Manchester, 910 railway stations, 940 trams and metros.
NAPTAN_URL = "https://naptan.api.dft.gov.uk/v1/access-nodes?dataFormat=csv&atcoAreaCodes={area}"
NAPTAN_AREAS = ("180", "910", "940")
ATTRIBUTION = (
    "Contains public sector information licensed under the Open Government Licence v3.0 "
    "(NaPTAN, Department for Transport). Contains Ordnance Survey data © Crown copyright and "
    "database right. Contains Royal Mail data © Royal Mail copyright and database right. "
    "Contains National Statistics data © Crown copyright and database right."
)

# Only the city's trams: the tram file also lists heritage railways.
TRAM_SUFFIX = " (Manchester Metrolink)"
RAIL_SUFFIX = " Rail Station"
BUS_TYPES = frozenset({"BCT", "BCS", "BCE"})

POSTCODE_WITHIN = 250  # metres; further away it would mislead
STATION_WITHIN = 1000
BUS_WITHIN = 500
EARTH_RADIUS = 6371000

Point = tuple[float, float]  # longitude, latitude
Fetch = Callable[[str, bytes | None], bytes]


def metres(a: Point, b: Point) -> float:
    """Metres between two points, near enough over a city."""
    across = math.radians(b[0] - a[0]) * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(across, math.radians(b[1] - a[1])) * EARTH_RADIUS


def fingerprint(point: Point) -> str:
    """Changes when a point moves by about a metre, and does not give the point away."""
    return hashlib.sha256(f"{point[0]:.5f},{point[1]:.5f}".encode()).hexdigest()[:10]


def fetch(url: str, body: bytes | None = None) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if body:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=90) as answer:
        return answer.read()


def read_stops(files: Iterable[str]) -> list[tuple[str, str, Point]]:
    """(kind, name, point) for each stop in use in NaPTAN's CSV files."""
    stops = []
    for text in files:
        for row in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
            name, kind = row["CommonName"].strip(), row["StopType"]
            if row["Status"] != "active" or not row["Longitude"] or not row["Latitude"]:
                continue
            if kind == "MET" and name.endswith(TRAM_SUFFIX):
                found = ("tram", name.removesuffix(TRAM_SUFFIX))
            elif kind == "RLY":
                found = ("rail", name.removesuffix(RAIL_SUFFIX))
            elif kind in BUS_TYPES:
                found = ("bus", name)
            else:
                continue
            stops.append((*found, (float(row["Longitude"]), float(row["Latitude"]))))
    return stops


def nearest_stop(point: Point, stops: list[tuple[str, str, Point]]) -> dict | None:
    """The closest tram stop or railway station within a walk, or else a bus stop."""
    for kinds, within in ((("tram", "rail"), STATION_WITHIN), (("bus",), BUS_WITHIN)):
        close = [(metres(point, at), name, kind) for kind, name, at in stops if kind in kinds]
        if close and (best := min(close))[0] <= within:
            return {"kind": best[2], "name": best[1], "metres": round(best[0], -1) or 10}
    return None


def postcodes(points: list[Point], get: Fetch) -> list[dict | None]:
    """The nearest postcode to each point, as postcodes.io gives it."""
    found: list[dict | None] = []
    for start in range(0, len(points), POSTCODES_AT_ONCE):
        body = {
            "geolocations": [
                {"longitude": lon, "latitude": lat, "limit": 1, "radius": 1000}
                for lon, lat in points[start : start + POSTCODES_AT_ONCE]
            ]
        }
        answer = json.loads(get(POSTCODES_URL, json.dumps(body).encode()))
        found += [(each["result"] or [None])[0] for each in answer["result"]]
    return found


def look_up(spaces: dict[str, Space], points: dict[str, Point], get: Fetch = fetch) -> dict:
    """The entry of each space, by its id."""
    ids = [i for i, space in spaces.items() if space.location.accuracy != "rough"]
    if not ids:
        return {}
    stops = read_stops(
        get(NAPTAN_URL.format(area=area), None).decode("utf-8") for area in NAPTAN_AREAS
    )
    found = {}
    for space_id, postcode in zip(ids, postcodes([points[i] for i in ids], get), strict=True):
        entry: dict = {"point": fingerprint(points[space_id])}
        if postcode:
            if postcode["distance"] <= POSTCODE_WITHIN:
                entry["postcode"] = postcode["postcode"]
            entry["ward"] = postcode["admin_ward"]
        if stop := nearest_stop(points[space_id], stops):
            stop["metres"] = int(stop["metres"])
            entry["stop"] = stop
        found[space_id] = entry
    return found


def load(data: Path) -> dict[str, dict]:
    path = data / PLACES
    return json.loads(path.read_text(encoding="utf-8"))["places"] if path.is_file() else {}


def current(places: dict[str, dict], points: dict[str, Point]) -> dict[str, dict]:
    """The entries looked up for the points the spaces have now."""
    return {
        space_id: entry
        for space_id, entry in places.items()
        if space_id in points and entry["point"] == fingerprint(points[space_id])
    }


def main(argv: list[str] | None = None, get: Fetch = fetch) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.places", description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument(
        "--changed", action="store_true", help="only spaces that are new or have moved"
    )
    args = parser.parse_args(argv)
    checked = validate(args.data)
    if checked.errors:
        print("the data has problems; run 'python -m pipeline.validate'", file=sys.stderr)
        return 1
    kept = current(load(args.data), checked.points) if args.changed else {}
    kept = {i: e for i, e in kept.items() if checked.spaces[i].location.accuracy != "rough"}
    todo = {i: space for i, space in checked.spaces.items() if i not in kept}
    kept |= look_up(todo, checked.points, get)
    text = json.dumps(
        {
            "about": "Nearest postcode, ward and stop, written by pipeline/places.py",
            "read": date.today().isoformat(),
            "attribution": ATTRIBUTION,
            "places": dict(sorted(kept.items())),
        },
        indent=1,
        ensure_ascii=False,
    )
    (args.data / PLACES).write_text(text + "\n", encoding="utf-8")
    print(f"looked up {len(todo)} spaces; {len(kept)} have an entry")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""What OpenStreetMap shows inside each space's outline: lighting, seats, steps and so on.

    uv run python -m pipeline.osm_details            # look up every outlined space again
    uv run python -m pipeline.osm_details --changed  # only new outlines and ones that changed

Writes data/osm-details.json, which the site build shows as one line on each space's page
(ADR 0014). It is OpenStreetMap data under the ODbL 1.0, so it is kept apart from our own
facts, like the points and outlines.

A thing counts when it is mapped inside the outline, or within a few metres of its edge.
Paths count by how much of them lies inside. Volunteers map these things and nobody has
mapped everything, so the site never says that something is missing. Only spaces that are
open, partly open or not known if open are looked up: a planned space has nothing to map
yet. Each entry holds a fingerprint of the outline it was looked up for, and the build
leaves it out if the outline has changed since.

Requests to Overpass are few (several spaces in each), one at a time, with a pause between
them. Tests never contact it.
"""

import argparse
import itertools
import json
import math
import sys
import time
import urllib.parse
import urllib.request
import zlib
from collections import Counter
from collections.abc import Callable
from datetime import date
from pathlib import Path

from pipeline.outlines import CREDIT, LINES, PAUSE_SECONDS, _inside, _parts, patiently
from pipeline.validate import DATA, validate
from schema.models import Space

DETAILS = "osm-details.json"
# overpass-api.de is the main server; this one also answers from the Claude cloud.
OVERPASS_URL = "https://overpass.openstreetmap.fr/api/interpreter"
USER_AGENT = "osm-details-lookup/1.0"
AT_ONCE = 8  # spaces in one request
STATUSES = frozenset({"open", "partly_open", "unknown"})

# What is kept, in the order it is shown.
KINDS = (
    "lit",
    "unlit",
    "paved",
    "unpaved",
    "steps",
    "narrow_gates",
    "seats",
    "picnic_tables",
    "toilets",
    "drinking_water",
    "play",
    "exercise",
    "cycle_parking",
    "fountain",
    "art",
)
THINGS = {
    ("amenity", "bench"): "seats",
    ("leisure", "picnic_table"): "picnic_tables",
    ("amenity", "toilets"): "toilets",
    ("amenity", "drinking_water"): "drinking_water",
    ("leisure", "playground"): "play",
    ("leisure", "fitness_station"): "exercise",
    ("amenity", "bicycle_parking"): "cycle_parking",
    ("amenity", "fountain"): "fountain",
    ("tourism", "artwork"): "art",
    ("barrier", "kissing_gate"): "narrow_gates",
    ("barrier", "cycle_barrier"): "narrow_gates",
}
PATHS = ("footway", "path", "pedestrian", "cycleway", "steps", "living_street")
NOT_PUBLIC = frozenset({"private", "no", "customers", "residents", "employees", "members"})
LIT = frozenset({"yes", "24/7", "automatic", "sunset-sunrise", "dusk-dawn"})
PAVED = frozenset({"paved", "asphalt", "concrete", "concrete:plates", "concrete:lanes"}) | {
    *("paving_stones", "paving_stones:lanes", "sett", "cobblestone", "unhewn_cobblestone"),
    *("bricks", "brick", "metal", "wood", "tiles", "rubber"),
}
UNPAVED = frozenset({"unpaved", "compacted", "fine_gravel", "gravel", "pebblestone"}) | {
    *("ground", "dirt", "earth", "grass", "mud", "sand", "woodchips", "grass_paver"),
}

EDGE = 3  # metres a mapped thing may lie outside an outline and still belong to it
ROUTE_EDGE = 6  # the same for a route, whose outline is only a line
STEP = 4  # metres between the places where a path is tested
SHORTEST = 10  # metres of path that must lie inside for it to count
MOST = 0.5  # the share of the paths that must be lit, or paved, to say so

Position = list[float] | tuple[float, float]
Fetch = Callable[[str], dict]


def fingerprint(outline: dict) -> int:
    """A number that changes when an outline does."""
    return zlib.crc32(json.dumps(outline["geometry"]).encode())


class Shape:
    """An outline in metres around its first position, to test other places against."""

    def __init__(self, geometry: dict):
        self.route = geometry["type"] in LINES
        parts = _parts(geometry)
        self.origin = parts[0][0][0]
        self.across = math.cos(math.radians(self.origin[1]))
        self.parts = [[[self.metres(p) for p in ring] for ring in part] for part in parts]
        self.edge = ROUTE_EDGE if self.route else EDGE
        flat = [p for part in parts for ring in part for p in ring]
        self.box = (
            min(p[1] for p in flat),
            min(p[0] for p in flat),
            max(p[1] for p in flat),
            max(p[0] for p in flat),
        )

    def metres(self, position: Position) -> tuple[float, float]:
        scale = 111_320  # metres in a degree of latitude
        return (
            (position[0] - self.origin[0]) * scale * self.across,
            (position[1] - self.origin[1]) * scale,
        )

    def has(self, spot: tuple[float, float]) -> bool:
        """Whether a spot (in metres) is inside the outline, or just outside its edge."""
        if not self.route:
            for outer, *holes in self.parts:
                if _inside(spot, outer) and not any(_inside(spot, hole) for hole in holes):
                    return True
        return any(
            _distance(spot, a, b) <= self.edge
            for part in self.parts
            for ring in part
            for a, b in itertools.pairwise(ring)
        )

    def length_inside(self, line: list[tuple[float, float]]) -> tuple[float, float]:
        """How many metres of a line lie inside, and how long it is."""
        inside = total = 0.0
        for a, b in itertools.pairwise(line):
            length = math.dist(a, b)
            pieces = max(1, math.ceil(length / STEP))
            total += length
            for piece in range(pieces):
                at = (piece + 0.5) / pieces
                if self.has((a[0] + (b[0] - a[0]) * at, a[1] + (b[1] - a[1]) * at)):
                    inside += length / pieces
        return inside, total


def _distance(spot: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    """Metres from a spot to the line between a and b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    at = 0.0
    if length:
        at = max(0.0, min(1.0, ((spot[0] - a[0]) * dx + (spot[1] - a[1]) * dy) / length))
    return math.dist(spot, (a[0] + dx * at, a[1] + dy * at))


def query(boxes: list[tuple[float, float, float, float]]) -> str:
    """One Overpass request for everything that could matter inside the boxes."""
    wanted = []
    for south, west, north, east in boxes:
        margin = 0.0001  # about 10 metres
        box = f"({south - margin:.6f},{west - margin:.6f},{north + margin:.6f},{east + margin:.6f})"
        for key in sorted({key for key, _ in THINGS}):
            values = "|".join(sorted(value for k, value in THINGS if k == key))
            wanted.append(f'nw["{key}"~"^({values})$"]{box};')
        wanted.append(f'way["highway"~"^({"|".join(PATHS)})$"]{box};')
    return f"[out:json][timeout:90];({''.join(wanted)});out geom;"


def details(outline: dict, elements: list[dict]) -> list[str]:
    """What the elements show inside one outline, as a list of KINDS."""
    shape = Shape(outline["geometry"])
    found: set[str] = set()
    metres: Counter = Counter()
    for element in elements:
        tags = element.get("tags", {})
        if element["type"] == "node":
            line = [shape.metres((element["lon"], element["lat"]))]
        else:
            line = [shape.metres((p["lon"], p["lat"])) for p in element.get("geometry", []) if p]
        if not line:
            continue
        for (key, value), kind in THINGS.items():
            if tags.get(key) == value and tags.get("access") not in NOT_PUBLIC:
                middle = tuple(sum(p[i] for p in line) / len(line) for i in (0, 1))
                if shape.has(middle):
                    found.add(kind)
        if element["type"] != "way" or tags.get("highway") not in PATHS:
            continue
        if tags.get("access") in ("private", "no") or tags.get("foot") in ("private", "no"):
            continue
        inside, total = shape.length_inside(line)
        if tags["highway"] == "steps":
            if inside >= total / 2:
                found.add("steps")
            continue
        if inside < min(SHORTEST, total * 0.6):
            continue
        metres["all"] += inside
        if tags.get("lit") in LIT:
            metres["lit"] += inside
        elif tags.get("lit") == "no":
            metres["unlit"] += inside
        if tags.get("surface") in PAVED:
            metres["paved"] += inside
        elif tags.get("surface") in UNPAVED:
            metres["unpaved"] += inside
    for kind in ("lit", "unlit", "paved", "unpaved"):
        if metres["all"] and metres[kind] >= metres["all"] * MOST:
            found.add(kind)
    return [kind for kind in KINDS if kind in found]


def fetch_overpass(text: str, url: str = OVERPASS_URL) -> dict:
    """The only network access in this module."""
    body = urllib.parse.urlencode({"data": text}).encode()
    request = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as answer:
        return json.load(answer)


def wanted(spaces: dict[str, Space], outlines: dict[str, dict]) -> dict[str, dict]:
    return {i: outlines[i] for i in sorted(outlines) if spaces[i].status in STATUSES}


def look_up(outlines: dict[str, dict], get: Fetch, pause: float = PAUSE_SECONDS) -> dict:
    """The entry of each outlined space, by its id."""
    found = {}
    for number, batch in enumerate(map(dict, itertools.batched(outlines.items(), AT_ONCE))):
        if number and pause:
            time.sleep(pause)
        answer = get(query([Shape(o["geometry"]).box for o in batch.values()]))
        if answer.get("remark"):  # Overpass ran out of time or memory
            raise OSError(answer["remark"])
        read = answer["osm3s"]["timestamp_osm_base"][:10]
        for space_id, outline in batch.items():
            found[space_id] = {
                "outline": fingerprint(outline),
                "read": read,
                "shows": details(outline, answer["elements"]),
            }
    return found


def load(data: Path) -> dict[str, dict]:
    path = data / DETAILS
    return json.loads(path.read_text(encoding="utf-8"))["spaces"] if path.is_file() else {}


def current(entries: dict, spaces: dict[str, Space], outlines: dict[str, dict]) -> dict[str, dict]:
    """The entries looked up for the outlines the spaces have now."""
    return {
        space_id: entries[space_id]
        for space_id, outline in wanted(spaces, outlines).items()
        if space_id in entries and entries[space_id]["outline"] == fingerprint(outline)
    }


def main(
    argv: list[str] | None = None, get: Fetch | None = None, pause: float = PAUSE_SECONDS
) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.osm_details", description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--changed", action="store_true", help="only new or changed outlines")
    parser.add_argument("--server", default=OVERPASS_URL, help="Overpass address to ask")
    args = parser.parse_args(argv)
    checked = validate(args.data)
    if checked.errors:
        print("the data has problems; run 'python -m pipeline.validate'", file=sys.stderr)
        return 1
    kept = {}
    if args.changed:
        kept = current(load(args.data), checked.spaces, checked.outlines)
    all_wanted = wanted(checked.spaces, checked.outlines)
    todo = {i: outline for i, outline in all_wanted.items() if i not in kept}
    get = get or patiently(lambda text: fetch_overpass(text, args.server))
    try:
        kept |= look_up(todo, get, pause)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(
        {
            "about": "What OpenStreetMap shows inside each outline, by pipeline/osm_details.py",
            "written": date.today().isoformat(),
            "attribution": CREDIT,
            "spaces": dict(sorted(kept.items())),
        },
        indent=1,
        ensure_ascii=False,
    )
    (args.data / DETAILS).write_text(text + "\n", encoding="utf-8")
    shown = sum(bool(entry["shows"]) for entry in kept.values())
    print(f"looked up {len(todo)} outlines; {shown} of {len(kept)} spaces have something to show")
    return 0


if __name__ == "__main__":
    sys.exit(main())

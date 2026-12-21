"""Outlines: the area of a space, shaded on the map (ADR 0008).

    uv run python -m pipeline.outlines                  # fetch every OpenStreetMap outline
    uv run python -m pipeline.outlines --space manchester/exchange-square
    uv run python -m pipeline.outlines --out DIR        # write somewhere else (the workflow)

A space file may give `location.outline` with the OpenStreetMap ways or relations that
map the space. This module fetches their shapes from the Overpass API, the read-only
service for OpenStreetMap data, and writes one GeoJSON file for each space at
data/outlines/<council-id>/<slug>.geojson. The OpenStreetMap editing API is not used: its
usage policy says it is for editing, not for read-only use (read 14 December 2026, see
docs/research/outlines-2026-12-14.md).

An outline drawn by hand from a visit is written as the same kind of file, on an open base
map, never traced from a council plan or drawing (those are copyright).

The same file is checked by pipeline.validate (check_outline) and read by the site build.
Requests are rare and one at a time, with a pause between them. Tests never contact
Overpass: they pass their own fetch function.
"""

import argparse
import itertools
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import date
from pathlib import Path

from schema.models import MAX_LATITUDE, MAX_LONGITUDE, MIN_LATITUDE, MIN_LONGITUDE, Space

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "UK-POPS outline fetcher (https://github.com/MCRDavid/UK-POPS)"
PAUSE_SECONDS = 5
# Overpass answers 429, 502, 503 or 504 when it is busy. Each request is tried this many
# times, waiting longer each time.
BUSY_CODES = frozenset({429, 502, 503, 504})
TRIES = 3
RETRY_SECONDS = 30
# Coordinates keep 7 decimal places, as OpenStreetMap stores them (about 1 cm).
DECIMALS = 7
# Every part of the outline must come within this many degrees of the point (about
# 300 metres north to south in Manchester). A larger gap means the point or the outline
# is for another place.
NEAR = 0.003
CREDIT = "© OpenStreetMap contributors, Open Database License (ODbL) 1.0"


class OutlineError(Exception):
    """An outline cannot be made from what OpenStreetMap returned."""


def outline_path(data: Path, space_id: str) -> Path:
    council, slug = space_id.split("/", 1)
    return data / "outlines" / council / f"{slug}.geojson"


# Geometry helpers. Positions are [longitude, latitude]; a ring is closed (first == last).


def _signed_area(ring: list[list[float]]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in itertools.pairwise(ring)) / 2


def _inside(point: list[float] | tuple[float, float], ring: list[list[float]]) -> bool:
    """Ray casting: is the point inside the ring?"""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in itertools.pairwise(ring):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _oriented(ring: list[list[float]], outer: bool) -> list[list[float]]:
    """RFC 7946: outer rings anticlockwise, holes clockwise."""
    anticlockwise = _signed_area(ring) > 0
    return ring if anticlockwise == outer else ring[::-1]


def _rounded(ring: list[list[float]]) -> list[list[float]]:
    return [[round(x, DECIMALS), round(y, DECIMALS)] for x, y in ring]


def join_rings(lines: list[list[list[float]]]) -> list[list[list[float]]]:
    """Join the ways of a multipolygon relation into closed rings."""
    pending = [list(line) for line in lines if len(line) >= 2]
    rings = []
    while pending:
        ring = pending.pop(0)
        while ring[0] != ring[-1]:
            for index, line in enumerate(pending):
                if line[0] == ring[-1]:
                    ring.extend(line[1:])
                elif line[-1] == ring[-1]:
                    ring.extend(line[-2::-1])
                elif line[-1] == ring[0]:
                    ring[:0] = line[:-1]
                elif line[0] == ring[0]:
                    ring[:0] = line[:0:-1]
                else:
                    continue
                pending.pop(index)
                break
            else:
                raise OutlineError("the relation's ways do not join into closed rings")
        rings.append(ring)
    return rings


def _positions(geometry: list[dict]) -> list[list[float]]:
    return [[node["lon"], node["lat"]] for node in geometry]


def polygons(element: dict) -> list[list[list[list[float]]]]:
    """One Overpass element (with `out geom`) as a list of polygons, each a list of rings
    with the outer ring first."""
    kind = element.get("type")
    if kind == "way":
        ring = _positions(element.get("geometry", []))
        if len(ring) < 4 or ring[0] != ring[-1]:
            raise OutlineError(f"way {element.get('id')} is a line, not a closed area")
        return [[_oriented(_rounded(ring), outer=True)]]
    if kind == "relation":
        if element.get("tags", {}).get("type") != "multipolygon":
            raise OutlineError(f"relation {element.get('id')} is not a multipolygon")
        members = [m for m in element.get("members", []) if m.get("type") == "way"]
        outers = join_rings([_positions(m["geometry"]) for m in members if m["role"] == "outer"])
        inners = join_rings([_positions(m["geometry"]) for m in members if m["role"] == "inner"])
        result = [[_oriented(_rounded(ring), outer=True)] for ring in outers]
        for hole in inners:
            home = next((p for p in result if _inside(hole[0], p[0])), None)
            if home is None:
                raise OutlineError(f"relation {element.get('id')} has a hole outside its area")
            home.append(_oriented(_rounded(hole), outer=False))
        if not result:
            raise OutlineError(f"relation {element.get('id')} has no outer ring")
        return result
    raise OutlineError(f"cannot make an outline from a {kind}")


def overpass_query(elements: list[str]) -> str:
    parts = "".join(f"{kind}({number});" for kind, number in (e.split("/") for e in elements))
    return f"[out:json][timeout:60];({parts});out geom;"


def fetch_overpass(elements: list[str]) -> dict:
    """Ask Overpass for the elements' shapes. The only network access in this module."""
    body = urllib.parse.urlencode({"data": overpass_query(elements)}).encode()
    request = urllib.request.Request(
        OVERPASS_URL, data=body, headers={"User-Agent": USER_AGENT}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def outline_feature(
    space: Space, answer: dict, fetched: date, point: tuple[float, float] | None = None
) -> dict:
    """The GeoJSON file for one space, from Overpass's answer."""
    outline = space.location.outline
    found = {f"{e['type']}/{e['id']}": e for e in answer.get("elements", [])}
    shapes = []
    for name in outline.osm:
        if name not in found:
            raise OutlineError(f"OpenStreetMap has no {name} (deleted, or a typing mistake)")
        shapes.extend(polygons(found[name]))
    geometry = (
        {"type": "Polygon", "coordinates": shapes[0]}
        if len(shapes) == 1
        else {"type": "MultiPolygon", "coordinates": shapes}
    )
    feature = {
        "type": "Feature",
        "properties": {
            "id": space.id,
            "osm": list(outline.osm),
            "fetched": fetched.isoformat(),
            "osm_data_as_of": answer.get("osm3s", {}).get("timestamp_osm_base", "unknown"),
            "attribution": CREDIT,
        },
        "geometry": geometry,
    }
    problems = check_outline(feature, space, point)
    if problems:
        raise OutlineError("; ".join(problems))
    return feature


def _rings(geometry: dict) -> list[list[list[list[float]]]]:
    if geometry.get("type") == "Polygon":
        return [geometry.get("coordinates", [])]
    if geometry.get("type") == "MultiPolygon":
        return geometry.get("coordinates", [])
    return []


def check_outline(
    feature: object, space: Space, point: tuple[float, float] | None = None
) -> list[str]:
    """Problems with an outline file; an empty list when it is fine."""
    if not isinstance(feature, dict) or feature.get("type") != "Feature":
        return ["must be one GeoJSON Feature"]
    geometry = feature.get("geometry") or {}
    if geometry.get("type") not in ("Polygon", "MultiPolygon"):
        return ["geometry must be a Polygon or MultiPolygon"]
    shapes = _rings(geometry)
    if not shapes or not all(isinstance(p, list) and p for p in shapes):
        return ["geometry has no rings"]
    problems = []
    point = point or space.location.point
    if point is None:
        return problems
    for polygon in shapes:
        for ring in polygon:
            if not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]:
                problems.append("every ring needs at least four positions and must be closed")
                continue
            for position in ring:
                if not (
                    isinstance(position, list)
                    and len(position) == 2
                    and all(isinstance(v, int | float) for v in position)
                    and MIN_LONGITUDE <= position[0] <= MAX_LONGITUDE
                    and MIN_LATITUDE <= position[1] <= MAX_LATITUDE
                ):
                    problems.append("positions must be [longitude, latitude] inside the UK")
                    break
    if problems:
        return sorted(set(problems))
    properties = feature.get("properties") or {}
    if properties.get("id") != space.id:
        problems.append(f"properties.id must be '{space.id}'")
    if properties.get("osm", []) != list(space.location.outline.osm):
        problems.append("properties.osm must match location.outline.osm in the space file")
    if space.location.outline.osm and properties.get("attribution") != CREDIT:
        problems.append(f"properties.attribution must be '{CREDIT}'")
    for polygon in shapes:
        xs = [p[0] for p in polygon[0]]
        ys = [p[1] for p in polygon[0]]
        near = (
            min(xs) - NEAR <= point[0] <= max(xs) + NEAR
            and min(ys) - NEAR <= point[1] <= max(ys) + NEAR
        )
        if not near:
            problems.append("the space's point is far from its outline: is one of them wrong?")
            break
    return problems


def patiently(
    fetch: Callable[[list[str]], dict], tries: int = TRIES, wait: float = RETRY_SECONDS
) -> Callable[[list[str]], dict]:
    """Try a fetch again, after a longer wait each time, while Overpass says it is busy."""

    def fetch_again(elements: list[str]) -> dict:
        for attempt in range(1, tries + 1):
            try:
                return fetch(elements)
            except urllib.error.HTTPError as exc:
                if exc.code not in BUSY_CODES or attempt == tries:
                    raise
            time.sleep(wait * attempt)
        raise AssertionError("unreachable")

    return fetch_again


def fetch_all(
    spaces: list[Space],
    out: Path,
    fetch: Callable[[list[str]], dict] | None = None,
    today: date | None = None,
    pause: float = PAUSE_SECONDS,
    points: dict[str, tuple[float, float]] | None = None,
) -> tuple[list[str], list[str]]:
    """Write an outline file for every space whose outline comes from OpenStreetMap.
    Returns the lines written and the problems found."""
    today = today or date.today()
    fetch = fetch or patiently(fetch_overpass)
    written, problems = [], []
    wanted = [s for s in spaces if s.location.outline and s.location.outline.osm]
    for number, space in enumerate(wanted):
        if number and pause:
            time.sleep(pause)
        try:
            answer = fetch(list(space.location.outline.osm))
            feature = outline_feature(space, answer, today, (points or {}).get(space.id))
        except (OutlineError, OSError, ValueError, KeyError) as exc:
            problems.append(f"{space.id}: {exc}")
            continue
        path = outline_path(out, space.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(feature, indent=1) + "\n", encoding="utf-8")
        written.append(f"{space.id}: {', '.join(space.location.outline.osm)}")
    return written, problems


def main(argv: list[str] | None = None) -> int:
    from pipeline.validate import validate

    parser = argparse.ArgumentParser(prog="python -m pipeline.outlines", description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA, help="data folder (default: data/)")
    parser.add_argument("--out", type=Path, help="folder to write outlines/ into (default: --data)")
    parser.add_argument("--space", action="append", help="only this space id (repeatable)")
    args = parser.parse_args(argv)
    # Validate without the outline files, which are what this run makes.
    result = validate(args.data, check_outlines=False)
    if result.errors:
        print("\n".join(f"Error: {e}" for e in result.errors), file=sys.stderr)
        return 1
    spaces = [s for s in result.spaces.values() if not args.space or s.id in args.space]
    written, problems = fetch_all(spaces, args.out or args.data, points=result.points)
    for line in written:
        print(f"wrote {line}")
    for line in problems:
        print(f"Error: {line}", file=sys.stderr)
    print(f"{len(written)} outline(s) written, {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

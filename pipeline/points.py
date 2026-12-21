"""Points placed from OpenStreetMap, kept apart from the space files.

A space placed at the point OpenStreetMap's search service (Nominatim) gives, or at an
OpenStreetMap object, names that object in `location.osm_point`. The point itself is in
data/points/<council-id>/<slug>.geojson, with OpenStreetMap's credit. These files, like the
outlines, are OpenStreetMap data under the Open Database License (ODbL) 1.0. The space
files hold only our own facts and points from other sources, so the two can carry
different licences (see DATA_LICENCES.md).

The files are checked by pipeline.validate (check_point) and read by the site build.
"""

from pathlib import Path

from pipeline.outlines import CREDIT
from schema.models import Space, check_in_uk


def point_path(data: Path, space_id: str) -> Path:
    council, slug = space_id.split("/", 1)
    return data / "points" / council / f"{slug}.geojson"


def point_feature(space_id: str, osm: str, point: tuple[float, float], read: str) -> dict:
    return {
        "type": "Feature",
        "properties": {"id": space_id, "osm": osm, "read": read, "attribution": CREDIT},
        "geometry": {"type": "Point", "coordinates": [point[0], point[1]]},
    }


def check_point(feature: object, space: Space) -> list[str]:
    """Problems with a point file, or an empty list."""
    if not isinstance(feature, dict) or feature.get("type") != "Feature":
        return ["must be a GeoJSON Feature"]
    geometry = feature.get("geometry") or {}
    coordinates = geometry.get("coordinates")
    if geometry.get("type") != "Point" or not (
        isinstance(coordinates, list)
        and len(coordinates) == 2
        and all(isinstance(c, int | float) for c in coordinates)
    ):
        return ["geometry must be a Point with [longitude, latitude]"]
    problems = []
    try:
        check_in_uk(coordinates)
    except ValueError as exc:
        problems.append(str(exc))
    properties = feature.get("properties") or {}
    if properties.get("id") != space.id:
        problems.append(f"properties.id must be '{space.id}'")
    if properties.get("osm") != space.location.osm_point:
        problems.append("properties.osm must match location.osm_point in the space file")
    if properties.get("attribution") != CREDIT:
        problems.append(f"properties.attribution must be '{CREDIT}'")
    return problems

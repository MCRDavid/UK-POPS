"""Tests for pipeline.outlines: building outlines from Overpass answers, never the network."""

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from pipeline import outlines, validate
from schema.models import Space

FIXTURES = Path(__file__).parent / "fixtures" / "data"
TODAY = date(2026, 12, 13)
SQUARE = Space.model_validate(
    validate.load_yaml(FIXTURES / "spaces" / "example" / "example-square.yaml")
)


def nodes(*points):
    return [{"lon": x, "lat": y} for x, y in points]


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


# Fictional Overpass answers shaped like `[out:json]; ...; out geom;`.
WAY_1 = {"type": "way", "id": 1, "geometry": nodes(*box(-2.2405, 53.4797, -2.2398, 53.4803))}
# Drawn clockwise, so the fetcher must turn it round.
WAY_2 = {
    "type": "way",
    "id": 2,
    "geometry": nodes(*box(-2.2397, 53.4797, -2.2393, 53.4800)[::-1]),
}
ANSWER = {"osm3s": {"timestamp_osm_base": "2026-12-13T00:00:00Z"}, "elements": [WAY_1, WAY_2]}


@pytest.fixture
def data(tmp_path) -> Path:
    shutil.copytree(FIXTURES, tmp_path / "data")
    return tmp_path / "data"


def test_two_ways_make_a_multipolygon_matching_the_fixture():
    feature = outlines.outline_feature(SQUARE, ANSWER, TODAY)
    fixture = json.loads(
        (FIXTURES / "outlines" / "example" / "example-square.geojson").read_text("utf-8")
    )
    assert feature == fixture
    for polygon in feature["geometry"]["coordinates"]:
        assert outlines._signed_area(polygon[0]) > 0  # outer rings anticlockwise


def test_a_relation_joins_its_ways_and_keeps_its_hole():
    outer = box(-2.2405, 53.4797, -2.2393, 53.4803)
    # The outer ring is split into two ways, one of them reversed.
    relation = {
        "type": "relation",
        "id": 5,
        "tags": {"type": "multipolygon"},
        "members": [
            {"type": "way", "role": "outer", "geometry": nodes(*outer[:3])},
            {"type": "way", "role": "outer", "geometry": nodes(*outer[2:][::-1])},
            {
                "type": "way",
                "role": "inner",
                "geometry": nodes(*box(-2.2401, 53.4799, -2.2399, 53.4801)),
            },
        ],
    }
    [polygon] = outlines.polygons(relation)
    assert len(polygon) == 2
    assert polygon[0][0] == polygon[0][-1]
    assert outlines._signed_area(polygon[0]) > 0
    assert outlines._signed_area(polygon[1]) < 0  # holes clockwise


def test_an_open_way_is_refused():
    line = {"type": "way", "id": 3, "geometry": nodes((-2.24, 53.48), (-2.239, 53.48))}
    with pytest.raises(outlines.OutlineError, match="is a line, not a closed area"):
        outlines.polygons(line)


def test_open_ways_make_lines_for_a_route():
    first = {"type": "way", "id": 1, "geometry": nodes((-2.24, 53.48), (-2.239, 53.48))}
    second = {"type": "way", "id": 2, "geometry": nodes((-2.239, 53.48), (-2.238, 53.481))}
    assert outlines.element_geometry([first]) == {
        "type": "LineString",
        "coordinates": [[-2.24, 53.48], [-2.239, 53.48]],
    }
    feature = outlines.outline_feature(SQUARE, {"elements": [first, second]}, TODAY)
    assert feature["geometry"]["type"] == "MultiLineString"
    assert outlines.check_outline(feature, SQUARE) == []
    with pytest.raises(outlines.OutlineError, match="is a line, not a closed area"):
        outlines.element_geometry([first, WAY_2])


def test_an_approximate_outline_is_not_fetched_and_its_file_says_so(tmp_path):
    raw = validate.load_yaml(FIXTURES / "spaces" / "example" / "example-square.yaml")
    raw["location"]["outline"]["approximate"] = True
    space = Space.model_validate(raw)

    def never(elements):
        raise AssertionError("an approximate outline is not fetched")

    assert outlines.fetch_all([space], tmp_path, fetch=never, today=TODAY) == ([], [])
    feature = outlines.outline_feature(SQUARE, ANSWER, TODAY)
    assert any("properties.approximate" in p for p in outlines.check_outline(feature, space))
    feature["properties"]["approximate"] = True
    assert outlines.check_outline(feature, space) == []


def test_ways_that_do_not_join_are_refused():
    with pytest.raises(outlines.OutlineError, match="do not join"):
        outlines.join_rings([[[0, 0], [1, 0]], [[5, 5], [6, 6]]])


def test_a_missing_element_is_reported():
    answer = {"elements": [WAY_1]}
    with pytest.raises(outlines.OutlineError, match="OpenStreetMap has no way/2"):
        outlines.outline_feature(SQUARE, answer, TODAY)


def test_an_outline_far_from_the_point_is_refused():
    far = {"type": "way", "id": 1, "geometry": nodes(*box(-2.30, 53.40, -2.29, 53.41))}
    answer = {"elements": [far, WAY_2]}
    with pytest.raises(outlines.OutlineError, match="far from its outline"):
        outlines.outline_feature(SQUARE, answer, TODAY)


def test_the_query_asks_for_shapes():
    assert outlines.overpass_query(["way/1", "relation/22"]) == (
        "[out:json][timeout:60];(way(1);relation(22););out geom;"
    )


def test_fetch_all_writes_files_and_reports_problems(tmp_path):
    asked = []

    def fake_fetch(elements):
        asked.append(elements)
        return ANSWER

    written, problems = outlines.fetch_all([SQUARE], tmp_path, fetch=fake_fetch, today=TODAY)
    assert asked == [["way/1", "way/2"]]
    assert problems == []
    assert written == ["example/example-square: way/1, way/2"]
    assert (tmp_path / "outlines" / "example" / "example-square.geojson").exists()

    def broken(elements):
        raise OSError("no network")

    written, problems = outlines.fetch_all([SQUARE], tmp_path, fetch=broken, today=TODAY)
    assert written == [] and problems == ["example/example-square: no network"]


def test_the_fixture_outlines_pass_validation(data):
    result = validate.validate(data, today=TODAY)
    assert result.errors == []
    assert set(result.outlines) == {"example/example-square", "example/example-walk"}


def test_a_missing_outline_file_is_reported(data):
    (data / "outlines" / "example" / "example-walk.geojson").unlink()
    errors = validate.validate(data, today=TODAY).errors
    assert any("example-walk.geojson: missing" in e for e in errors)


def test_an_outline_file_without_a_space_is_reported(data):
    shutil.copy(
        data / "outlines" / "example" / "example-walk.geojson",
        data / "outlines" / "example" / "nowhere.geojson",
    )
    errors = validate.validate(data, today=TODAY).errors
    assert any("nowhere.geojson: no space file gives location.outline" in e for e in errors)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda f: f.update(type="FeatureCollection"), "must be one GeoJSON Feature"),
        (
            lambda f: f["geometry"].update(type="Point"),
            "must be a Polygon, MultiPolygon",
        ),
        (lambda f: f["geometry"]["coordinates"][0].pop(), "must be closed"),
        (lambda f: f["properties"].update(id="example/other"), "properties.id"),
        (
            lambda f: f["geometry"]["coordinates"][0].__setitem__(1, [53.48, -2.24]),
            "inside the UK",
        ),
    ],
)
def test_broken_outline_files_are_refused(data, change, message):
    path = data / "outlines" / "example" / "example-walk.geojson"
    feature = json.loads(path.read_text("utf-8"))
    change(feature)
    path.write_text(json.dumps(feature), encoding="utf-8")
    errors = validate.validate(data, today=TODAY).errors
    assert any(message in e for e in errors), errors


def test_bad_json_is_reported(data):
    (data / "outlines" / "example" / "example-walk.geojson").write_text("{", encoding="utf-8")
    errors = validate.validate(data, today=TODAY).errors
    assert any("not valid JSON" in e for e in errors)


def test_a_busy_overpass_is_tried_again():
    import urllib.error

    calls = []

    def busy_then_fine(elements):
        calls.append(elements)
        if len(calls) < 3:
            raise urllib.error.HTTPError("https://example.invalid", 502, "Bad Gateway", {}, None)
        return ANSWER

    assert outlines.patiently(busy_then_fine, wait=0)(["way/1"]) == ANSWER
    assert len(calls) == 3

    def always_busy(elements):
        raise urllib.error.HTTPError("https://example.invalid", 504, "Timeout", {}, None)

    with pytest.raises(urllib.error.HTTPError):
        outlines.patiently(always_busy, tries=2, wait=0)(["way/1"])

    def not_found(elements):
        calls.append("404")
        raise urllib.error.HTTPError("https://example.invalid", 400, "Bad Request", {}, None)

    calls.clear()
    with pytest.raises(urllib.error.HTTPError):
        outlines.patiently(not_found, wait=0)(["way/1"])
    assert calls == ["404"]

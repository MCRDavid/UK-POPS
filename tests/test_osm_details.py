"""Tests for pipeline/osm_details.py, with made-up things to map. Nothing is fetched."""

import json
import shutil
from pathlib import Path

import pytest

from pipeline import osm_details
from pipeline.validate import validate

FIXTURES = Path(__file__).parent / "fixtures" / "data"
SQUARE = "example/example-square"
WALK = "example/example-walk"


def outline(kind="Polygon"):
    """About 66 metres by 67, at the same place as the fixtures' square."""
    ring = [[-2.2405, 53.4797], [-2.2395, 53.4797], [-2.2395, 53.4803], [-2.2405, 53.4803]]
    if kind == "LineString":
        return {"geometry": {"type": kind, "coordinates": ring[:2]}}
    return {"geometry": {"type": kind, "coordinates": [[*ring, ring[0]]]}}


def node(lon, lat, **tags):
    return {"type": "node", "id": 1, "lon": lon, "lat": lat, "tags": tags}


def way(*positions, **tags):
    line = [{"lon": lon, "lat": lat} for lon, lat in positions]
    return {"type": "way", "id": 1, "geometry": line, "tags": tags}


def across(west=-2.2405, east=-2.2395, lat=53.48, **tags):
    return way((west, lat), (east, lat), **({"highway": "footway"} | tags))


def test_things_inside_count_and_things_outside_do_not():
    inside = node(-2.24, 53.48, amenity="bench")
    outside = node(-2.238, 53.48, amenity="toilets")
    assert osm_details.details(outline(), [inside, outside]) == ["seats"]


def test_a_thing_just_outside_the_edge_counts():
    near = node(-2.23947, 53.48, amenity="fountain")  # about 2 metres east
    far = node(-2.23935, 53.48, tourism="artwork")  # about 10 metres east
    assert osm_details.details(outline(), [near, far]) == ["fountain"]


def test_a_hole_is_outside():
    shape = outline()
    hole = [[-2.2403, 53.4798], [-2.2397, 53.4798], [-2.2397, 53.4802], [-2.2403, 53.4802]]
    shape["geometry"]["coordinates"].append([*hole, hole[0]])
    assert osm_details.details(shape, [node(-2.24, 53.48, amenity="bench")]) == []


def test_an_area_counts_by_its_middle():
    ring = [(-2.2401, 53.4799), (-2.2399, 53.4799), (-2.2399, 53.4801), (-2.2401, 53.4801)]
    play = way(*ring, leisure="playground")
    assert osm_details.details(outline(), [play]) == ["play"]


@pytest.mark.parametrize("access", ["private", "customers", "no"])
def test_things_the_public_may_not_use_are_left_out(access):
    toilets = node(-2.24, 53.48, amenity="toilets", access=access)
    assert osm_details.details(outline(), [toilets]) == []


def test_paths_say_lit_or_paved_only_for_half_their_length():
    lit = across(lit="yes", surface="asphalt")
    untagged = across(lat=53.4799)
    assert osm_details.details(outline(), [lit]) == ["lit", "paved"]
    assert osm_details.details(outline(), [lit, untagged]) == ["lit", "paved"]
    assert osm_details.details(outline(), [lit, untagged, across(lat=53.4801)]) == []


def test_unlit_and_unpaved_paths():
    path = across(lit="no", surface="compacted")
    assert osm_details.details(outline(), [path]) == ["unlit", "unpaved"]


def test_a_path_that_only_touches_the_outline_does_not_count():
    past = across(west=-2.2396, east=-2.235, lit="yes")
    assert osm_details.details(outline(), [past]) == []


def test_a_private_path_does_not_count():
    assert osm_details.details(outline(), [across(lit="yes", access="private")]) == []


def test_steps_and_narrow_gates():
    steps = way((-2.24, 53.48), (-2.24, 53.48003), highway="steps", lit="yes")
    gate = node(-2.24, 53.48, barrier="kissing_gate")
    assert osm_details.details(outline(), [gate, steps]) == ["steps", "narrow_gates"]


def test_a_route_takes_what_is_beside_its_line():
    beside = node(-2.24, 53.47974, amenity="bench")  # about 4 metres north
    away = node(-2.24, 53.4799, tourism="artwork")  # about 22 metres north
    assert osm_details.details(outline("LineString"), [beside, away]) == ["seats"]


class Fake:
    """Answers like Overpass and keeps what it was asked."""

    def __init__(self, **more):
        self.asked = []
        self.more = more

    def __call__(self, text):
        self.asked.append(text)
        base = {"timestamp_osm_base": "2026-12-24T08:52:34Z"}
        return {"osm3s": base, "elements": [node(-2.24, 53.48, amenity="bench")]} | self.more


@pytest.fixture
def data(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "data")
    (tmp_path / "data" / osm_details.DETAILS).unlink()
    return tmp_path / "data"


def run(data, fake, *more):
    return osm_details.main(["--data", str(data), *more], fake, pause=0)


def test_every_outline_gets_an_entry_and_no_shapes_are_kept(data):
    fake = Fake()
    assert run(data, fake) == 0
    text = (data / osm_details.DETAILS).read_text(encoding="utf-8")
    entries = json.loads(text)["spaces"]
    assert set(entries) == {SQUARE, WALK}
    assert entries[SQUARE]["shows"] == ["seats"]
    assert entries[SQUARE]["read"] == "2026-12-24"
    assert "OpenStreetMap contributors" in text and "53.48" not in text
    assert len(fake.asked) == 1  # both outlines in one request
    assert '["highway"~' in fake.asked[0] and '["amenity"~' in fake.asked[0]


def test_changed_asks_only_about_new_and_changed_outlines(data):
    run(data, Fake())
    again = Fake()
    assert run(data, again, "--changed") == 0
    assert again.asked == []
    path = data / "outlines" / "example" / "example-square.geojson"
    path.write_text(path.read_text(encoding="utf-8").replace("53.4803", "53.4804"), "utf-8")
    checked = validate(data)
    entries = osm_details.load(data)
    assert set(osm_details.current(entries, checked.spaces, checked.outlines)) == {WALK}
    assert run(data, again, "--changed") == 0
    assert len(again.asked) == 1


def test_a_planned_space_is_left_out(data):
    path = data / "spaces" / "example" / "example-square.yaml"
    text = path.read_text(encoding="utf-8").replace("status: open", "status: approved", 1)
    path.write_text(text, encoding="utf-8")
    run(data, Fake())
    assert set(osm_details.load(data)) == {WALK}


def test_a_server_that_gives_up_writes_nothing(data, capsys):
    assert run(data, Fake(remark="runtime error: Query timed out")) == 1
    assert "timed out" in capsys.readouterr().err
    assert not (data / osm_details.DETAILS).exists()

"""Tests for pipeline/places.py, with made-up stops and postcodes. Nothing is fetched."""

import json
import shutil
from pathlib import Path

import pytest

from pipeline import places
from pipeline.build_site import where
from pipeline.validate import validate

FIXTURES = Path(__file__).parent / "fixtures" / "data"
HEAD = "CommonName,StopType,Status,Longitude,Latitude\n"
STOPS = {
    "180": HEAD
    + "Example Road,BCT,active,-2.2405,53.4800\nClosed Road,BCT,inactive,-2.2400,53.4800\n"
    + "No Place,BCT,active,,\n",
    "910": HEAD + "Example Rail Station,RLY,active,-2.2500,53.4800\n",
    "940": HEAD
    + "Example Square (Manchester Metrolink),MET,active,-2.2440,53.4800\n"
    + "Old Steam (Heritage Railway),MET,active,-2.2401,53.4800\n",
}
POINT = (-2.24, 53.48)


class Fake:
    """Answers like the two services and keeps what it was asked."""

    def __init__(self, distance=20):
        self.distance = distance
        self.asked = []

    def __call__(self, url, body=None):
        if body is None:
            return ("\ufeff" + STOPS[url.rsplit("=", 1)[1]]).encode()
        points = json.loads(body)["geolocations"]
        self.asked += points
        found = {"postcode": "EX1 1EX", "admin_ward": "Example", "distance": self.distance}
        return json.dumps({"result": [{"result": [found]} for _ in points]}).encode()


@pytest.fixture
def data(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "data")
    (tmp_path / "data" / places.PLACES).unlink(missing_ok=True)
    return tmp_path / "data"


def test_distances():
    assert round(places.metres(POINT, (-2.24, 53.489))) == 1001
    assert round(places.metres(POINT, (-2.25, 53.48)), -1) == 660


def test_only_stops_in_use_are_read():
    stops = places.read_stops(STOPS.values())
    assert [(kind, name) for kind, name, _ in stops] == [
        ("bus", "Example Road"),
        ("rail", "Example"),
        ("tram", "Example Square"),
    ]


def test_a_tram_or_train_within_a_walk_comes_before_a_bus():
    stops = places.read_stops(STOPS.values())
    assert places.nearest_stop(POINT, stops) == {
        "kind": "tram",
        "name": "Example Square",
        "metres": 260,
    }
    only_buses = [stop for stop in stops if stop[0] == "bus"]
    assert places.nearest_stop(POINT, only_buses)["name"] == "Example Road"
    assert places.nearest_stop((-2.0, 53.0), stops) is None


def test_every_space_gets_an_entry_and_no_coordinates_are_kept(data):
    fake = Fake()
    assert places.main(["--data", str(data)], fake) == 0
    text = (data / places.PLACES).read_text(encoding="utf-8")
    checked = validate(data)
    assert not checked.errors
    found = places.load(data)
    assert set(found) == set(checked.spaces) and len(fake.asked) == len(found)
    assert found["example/example-square"]["postcode"] == "EX1 1EX"
    assert "53.4" not in text and "Open Government Licence v3.0" in text


def test_a_far_postcode_is_left_out_but_the_ward_stays(data):
    places.main(["--data", str(data)], Fake(distance=900))
    entry = places.load(data)["example/example-square"]
    assert "postcode" not in entry and entry["ward"] == "Example"


def test_a_moved_point_is_left_out_until_it_is_looked_up_again(data):
    places.main(["--data", str(data)], Fake())
    path = data / "spaces" / "example" / "example-square.yaml"
    path.write_text(path.read_text().replace("[-2.2400, 53.4800]", "[-2.2404, 53.4800]"))
    points = validate(data).points
    assert "example/example-square" not in places.current(places.load(data), points)
    fake = Fake()
    places.main(["--data", str(data), "--changed"], fake)
    assert [round(p["longitude"], 4) for p in fake.asked] == [-2.2404]
    assert "example/example-square" in places.current(places.load(data), points)


def test_a_rough_point_gets_no_postcode_or_stop(data):
    path = data / "spaces" / "example" / "example-square.yaml"
    path.write_text(path.read_text().replace("location:\n", "location:\n  accuracy: rough\n"))
    places.main(["--data", str(data)], Fake())
    assert "example/example-square" not in places.load(data)


def test_a_place_in_words():
    space = validate(FIXTURES).spaces["example/example-square"]
    place = {
        "postcode": "EX1 1EX",
        "ward": "Example",
        "stop": {"kind": "tram", "name": "Example Square", "metres": 260},
    }
    assert where(space, place) == (
        "Near EX1 1EX, in Example ward. The nearest stop is Example Square tram stop, "
        "about 250 metres away."
    )
    assert where(space, {"ward": "Example"}) == "In Example ward."
    assert where(space, None) == ""

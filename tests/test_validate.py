"""Tests for pipeline.validate: the checks across files."""

import shutil
from datetime import date
from pathlib import Path

import pytest

from pipeline import validate

FIXTURES = Path(__file__).parent / "fixtures" / "data"
TODAY = date(2026, 12, 13)


@pytest.fixture
def data(tmp_path) -> Path:
    shutil.copytree(FIXTURES, tmp_path / "data")
    return tmp_path / "data"


def errors(data: Path) -> list[str]:
    return validate.validate(data, today=TODAY).errors


def test_fixtures_pass(data):
    result = validate.validate(data, today=TODAY)
    assert result.errors == []
    assert {"example/example-square", "example/example-walk"} <= set(result.spaces)
    assert set(result.councils) == {"example", "sample"}


def test_the_real_data_folder_passes():
    assert validate.main([]) == 0


def test_main_reports_problems(data, capsys):
    (data / "councils" / "example.yaml").unlink()
    assert validate.main(["--data", str(data)]) == 1
    assert "has no council file" in capsys.readouterr().err


def test_space_id_must_match_its_path(data):
    path = data / "spaces" / "example" / "example-square.yaml"
    path.rename(path.with_name("renamed.yaml"))
    assert any("must be 'example/renamed'" in e for e in errors(data))


def test_council_id_must_match_its_file_name(data):
    path = data / "councils" / "example.yaml"
    path.rename(path.with_name("other.yaml"))
    assert any("must match the file name" in e for e in errors(data))


def test_space_files_need_the_right_folder(data):
    shutil.copy(data / "spaces" / "example" / "example-walk.yaml", data / "spaces" / "loose.yaml")
    assert any("data/spaces/<council-id>/<slug>.yaml" in e for e in errors(data))


def test_duplicate_keys_are_refused(data):
    path = data / "spaces" / "example" / "example-walk.yaml"
    path.write_text(path.read_text() + "name: Second name\n")
    assert any("written twice" in e for e in errors(data))


def test_future_dates_are_refused(data):
    path = data / "spaces" / "example" / "example-walk.yaml"
    text = path.read_text().replace("checked: 2026-11", "checked: 2027-01")
    path.write_text(text.replace("last_reviewed: 2026-12-01", "last_reviewed: 2027-01-01"))
    found = errors(data)
    assert any("last_reviewed is in the future" in e for e in found)
    assert any("checked is in the future" in e for e in found)


def test_invalid_yaml_is_reported(data):
    (data / "spaces" / "example" / "broken.yaml").write_text("id: [unclosed\n")
    assert any("not valid YAML" in e for e in errors(data))


def test_a_file_must_be_a_mapping(data):
    (data / "spaces" / "example" / "list.yaml").write_text("- one\n- two\n")
    assert any("must be a YAML mapping" in e for e in errors(data))


def test_model_errors_name_the_file_and_field(data):
    path = data / "spaces" / "example" / "example-walk.yaml"
    path.write_text(path.read_text().replace("status: open", "status: shut"))
    assert any(e.startswith("data/spaces/example/example-walk.yaml: status:") for e in errors(data))


def test_future_council_source_dates_are_refused(data):
    path = data / "councils" / "example.yaml"
    path.write_text(path.read_text().replace("checked: 2026-12-13", "checked: 2027-01-01"))
    assert any(
        "councils/example.yaml: sources.0.checked is in the future" in e for e in errors(data)
    )


GARDENS_POINT = Path("points") / "example" / "example-gardens.geojson"


def test_a_point_from_openstreetmap_is_read_from_data_points(data):
    result = validate.validate(data, today=TODAY)
    assert result.points["example/example-gardens"] == (-2.242, 53.4815)
    assert result.points["example/example-square"] == (-2.24, 53.48)


def test_a_missing_openstreetmap_point_file_is_reported(data):
    (data / GARDENS_POINT).unlink()
    assert any("example-gardens.geojson: missing" in e for e in errors(data))


def test_a_point_file_without_a_space_is_reported(data):
    extra = data / "points" / "example" / "nowhere.geojson"
    extra.write_text((data / GARDENS_POINT).read_text(encoding="utf-8"), encoding="utf-8")
    assert any("no space file gives location.osm_point" in e for e in errors(data))


def test_a_point_file_must_match_its_space(data):
    path = data / GARDENS_POINT
    path.write_text(path.read_text(encoding="utf-8").replace("node/1", "node/2"), "utf-8")
    assert any("properties.osm must match" in e for e in errors(data))


def test_a_space_gives_one_kind_of_point(data):
    path = data / "spaces" / "example" / "example-gardens.yaml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace("  osm_point: node/1\n", "  osm_point: node/1\n  point: [-2.24, 53.48]\n"),
        "utf-8",
    )
    assert any("give either point" in e for e in errors(data))

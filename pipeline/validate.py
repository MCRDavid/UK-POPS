"""Check every data file against the schema and the publication rules (blueprint 3.5).

    uv run python -m pipeline.validate               # checks data/
    uv run python -m pipeline.validate --data PATH   # checks another folder (tests)

Each file is checked on its own by the models in schema/models.py. This module adds the
checks that look across files: file names match ids, each space's council has a council
file, no id is used twice, and each outline file in data/outlines matches a space that
asks for it (pipeline.outlines.check_outline). YAML keys written twice in one file are refused too,
because YAML would otherwise keep the last one silently.

Exits with 0 when everything passes and 1 when anything fails, listing every problem.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml
from pydantic import ValidationError

from pipeline.outlines import check_outline, outline_path
from pipeline.points import check_point, point_path
from schema.models import Council, Space

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


class _UniqueKeyLoader(yaml.SafeLoader):
    """A safe loader that refuses a key written twice in the same mapping."""


def _mapping(loader: _UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"the key '{key}' is written twice", key_node.start_mark
            )
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def load_yaml(path: Path) -> object:
    with path.open(encoding="utf-8") as handle:
        return yaml.load(
            handle, Loader=_UniqueKeyLoader
        )  # a SafeLoader that also refuses repeated keys


@dataclass
class Result:
    councils: dict[str, Council]
    spaces: dict[str, Space]
    errors: list[str]
    outlines: dict[str, dict]
    # The point of every space: from its file, or from data/points for OpenStreetMap ones.
    points: dict[str, tuple[float, float]]


def _describe(exc: ValidationError) -> list[str]:
    lines = []
    for error in exc.errors():
        where = ".".join(str(part) for part in error["loc"]) or "file"
        message = error["msg"].removeprefix("Value error, ")
        lines.append(f"{where}: {message}")
    return lines


def _load(path: Path, model, errors: list[str], root: Path):
    relative = path.relative_to(root)
    try:
        raw = load_yaml(path)
    except yaml.YAMLError as exc:
        errors.append(f"{relative}: not valid YAML: {exc}")
        return None
    if not isinstance(raw, dict):
        errors.append(f"{relative}: must be a YAML mapping (key: value lines)")
        return None
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        errors.extend(f"{relative}: {line}" for line in _describe(exc))
        return None


def _outlines(
    data: Path,
    spaces: dict[str, Space],
    points: dict[str, tuple[float, float]],
    errors: list[str],
) -> dict[str, dict]:
    root = data.parent
    outlines = {}
    wanted = {
        outline_path(data, space.id): space for space in spaces.values() if space.location.outline
    }
    folder = data / "outlines"
    found = sorted(folder.rglob("*")) if folder.exists() else []
    for path in found:
        if path.is_dir() or path.name.startswith(".") or path.name == "README.md":
            continue
        if path not in wanted:
            errors.append(
                f"{path.relative_to(root)}: no space file gives location.outline for this file"
            )
    for path, space in wanted.items():
        relative = path.relative_to(root)
        if not path.exists():
            errors.append(
                f"{relative}: missing; run 'python -m pipeline.outlines --space {space.id}'"
            )
            continue
        try:
            feature = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            errors.append(f"{relative}: not valid JSON: {exc}")
            continue
        if space.id not in points:
            continue  # its point is already reported
        problems = check_outline(feature, space, points[space.id])
        errors.extend(f"{relative}: {problem}" for problem in problems)
        if not problems:
            outlines[space.id] = feature
    return outlines


def _points(
    data: Path, spaces: dict[str, Space], errors: list[str]
) -> dict[str, tuple[float, float]]:
    root = data.parent
    points = {sid: s.location.point for sid, s in spaces.items() if s.location.point}
    wanted = {
        point_path(data, space.id): space for space in spaces.values() if space.location.osm_point
    }
    folder = data / "points"
    found = sorted(folder.rglob("*")) if folder.exists() else []
    for path in found:
        if path.is_dir() or path.name.startswith(".") or path.name == "README.md":
            continue
        if path not in wanted:
            errors.append(
                f"{path.relative_to(root)}: no space file gives location.osm_point for this file"
            )
    for path, space in wanted.items():
        relative = path.relative_to(root)
        if not path.exists():
            errors.append(f"{relative}: missing; location.osm_point needs this point file")
            continue
        try:
            feature = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            errors.append(f"{relative}: not valid JSON: {exc}")
            continue
        problems = check_point(feature, space)
        errors.extend(f"{relative}: {problem}" for problem in problems)
        if not problems:
            points[space.id] = tuple(feature["geometry"]["coordinates"])
    return points


def validate(
    data: Path = DATA, today: date | None = None, *, check_outlines: bool = True
) -> Result:
    today = today or date.today()
    root = data.parent
    errors: list[str] = []
    councils: dict[str, Council] = {}
    spaces: dict[str, Space] = {}

    for path in sorted((data / "councils").glob("*")):
        if path.name.startswith(".") or path.name == "README.md":
            continue
        if path.suffix != ".yaml":
            errors.append(f"{path.relative_to(root)}: council files must end in .yaml")
            continue
        council = _load(path, Council, errors, root)
        if council is None:
            continue
        if council.id != path.stem:
            errors.append(f"{path.relative_to(root)}: id '{council.id}' must match the file name")
            continue
        for number, source in enumerate(council.sources):
            if source.checked > today:
                errors.append(
                    f"{path.relative_to(root)}: sources.{number}.checked is in the future"
                )
        councils[council.id] = council

    spaces_folder = data / "spaces"
    for path in sorted(spaces_folder.rglob("*")):
        if path.is_dir() or path.name.startswith(".") or path.name == "README.md":
            continue
        relative = path.relative_to(root)
        if path.suffix != ".yaml" or path.parent.parent != spaces_folder:
            errors.append(f"{relative}: space files go in data/spaces/<council-id>/<slug>.yaml")
            continue
        space = _load(path, Space, errors, root)
        if space is None:
            continue
        expected = f"{path.parent.name}/{path.stem}"
        if space.id != expected:
            errors.append(f"{relative}: id '{space.id}' must be '{expected}' to match its path")
            continue
        if space.council not in councils:
            errors.append(f"{relative}: council '{space.council}' has no council file")
        if space.verification.last_reviewed > today:
            errors.append(f"{relative}: verification.last_reviewed is in the future")
        for source_id, source in space.sources.items():
            if source.checked > today.isoformat()[: len(source.checked)]:
                errors.append(f"{relative}: sources.{source_id}.checked is in the future")
        spaces[space.id] = space

    points = _points(data, spaces, errors)
    outlines = _outlines(data, spaces, points, errors) if check_outlines else {}
    return Result(councils=councils, spaces=spaces, errors=errors, outlines=outlines, points=points)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.validate", description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA, help="data folder (default: data/)")
    args = parser.parse_args(argv)
    result = validate(args.data)
    for error in result.errors:
        print(f"Error: {error}", file=sys.stderr)
    if result.errors:
        print(f"{len(result.errors)} problem(s) found.", file=sys.stderr)
        return 1
    print(
        f"Checked {len(result.councils)} council(s) and {len(result.spaces)} space(s): all valid."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

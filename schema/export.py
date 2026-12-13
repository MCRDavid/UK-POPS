"""Export JSON Schema files from the Pydantic models.

Run this after changing any model, and commit the files it writes:

    uv run python -m schema.export

CI runs it with --check, which fails if a committed file is out of date. The JSON Schema
describes the shape of each file only. The publication rules (evidence for a legal access
basis, source ids that exist, plain text) are checked by pipeline.validate.
"""

import argparse
import json
import sys
from pathlib import Path

from schema.models import Council, Space

ROOT = Path(__file__).resolve().parent.parent
DIALECT = "https://json-schema.org/draft/2020-12/schema"
OUTPUTS = {
    ROOT / "schema" / "json" / "space.schema.json": Space,
    ROOT / "schema" / "json" / "council.schema.json": Council,
}


def render(model) -> str:
    schema = model.model_json_schema(mode="validation")
    return json.dumps({"$schema": DIALECT, **schema}, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m schema.export", description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write anything; exit with an error if any file is out of date",
    )
    args = parser.parse_args(argv)
    stale = []
    for path, model in OUTPUTS.items():
        text = render(model)
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == text:
            continue
        relative = path.relative_to(ROOT)
        if args.check:
            stale.append(str(relative))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"Wrote {relative}")
    if stale:
        print(
            f"Out of date: {', '.join(stale)}. "
            "Run 'uv run python -m schema.export' and commit the result.",
            file=sys.stderr,
        )
        return 1
    if args.check:
        print("JSON Schema files are up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

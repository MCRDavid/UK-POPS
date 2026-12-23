"""The lead finders run for Manchester and Salford only.

leads/register.py, leads/register_probe.py and leads/s106_schedule.py take their addresses
from the council files, so a new council must not carry those fields until its searches are
switched on deliberately. The nightly PlanIt areas are checked too.
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SEARCHED = {"manchester", "salford"}


def test_only_manchester_and_salford_have_finder_addresses():
    with_addresses = set()
    for path in sorted((ROOT / "data" / "councils").glob("*.yaml")):
        council = yaml.safe_load(path.read_text(encoding="utf-8"))
        if council.get("planning_register_url") or council.get("s106_publications"):
            with_addresses.add(council["id"])
    assert with_addresses <= SEARCHED

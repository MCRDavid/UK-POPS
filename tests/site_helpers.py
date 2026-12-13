"""Shared helpers for the site tests."""

import os

import pytest

from pipeline import build_site

# CI sets this so a missing browser or node_modules fails the run instead of skipping.
REQUIRED = os.environ.get("UKPOPS_REQUIRE_SITE_TESTS") == "1"


def unavailable(reason: str):
    if REQUIRED:
        pytest.fail(reason)
    pytest.skip(reason)


def need_node_modules():
    if not (build_site.NODE_MODULES / "maplibre-gl").exists():
        unavailable("node_modules is missing; run 'npm ci'")

"""Shared pytest fixtures for the smobilpay test suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def load_fixture():
    """Load a canned JSON fixture by filename (with or without .json extension).

    Returns whatever ``json.loads`` yields — typically a dict or a list.
    """

    def _load(name: str) -> Any:
        path = FIXTURES_DIR / (name if name.endswith(".json") else f"{name}.json")
        return json.loads(path.read_text())

    return _load

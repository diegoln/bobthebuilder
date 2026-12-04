"""Shared fixtures. `test_table` points the geometry code at the synthetic
table in tests/fixtures/test_table.json (hand-computed, half-LDU)."""

from __future__ import annotations

from pathlib import Path

import pytest

from bobthebuilder.geometry import table as table_mod

FIXTURES = Path(__file__).parent / "fixtures"
TEST_TABLE = FIXTURES / "test_table.json"


@pytest.fixture
def test_table():
    table_mod.use_table(TEST_TABLE)
    try:
        yield table_mod.load_table()
    finally:
        table_mod.use_table(None)

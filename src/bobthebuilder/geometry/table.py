"""The committed per-part geometry table, data/geometry/table.json.

Pure Python: the table is written by scripts/extract_geometry.py (pyldraw3)
and only read here.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from bobthebuilder.geometry.types import PartGeometry

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
DEFAULT_TABLE = DATA_DIR / "geometry" / "table.json"


class GeometryTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    inputs: dict[str, str] = Field(default_factory=dict, description="fingerprints of the inputs")
    example: PartGeometry | None = Field(default=None, description="schema example, not a part")
    parts: dict[str, PartGeometry]

    def get(self, ldraw_id: str) -> PartGeometry | None:
        return self.parts.get(ldraw_id)

    def __contains__(self, ldraw_id: str) -> bool:
        return ldraw_id in self.parts


@lru_cache(maxsize=8)
def _load(path: Path) -> GeometryTable:
    return GeometryTable.model_validate_json(path.read_text())


def load_table(path: Path | str | None = None) -> GeometryTable:
    """Load (once per path) the table at `path`, or the default one.

    Tests point the default elsewhere with `use_table(path)`.
    """
    return _load(Path(path) if path is not None else _default_path)


_default_path: Path = DEFAULT_TABLE


def use_table(path: Path | str | None) -> None:
    """Make load_table() read `path` by default (None restores the committed table)."""
    global _default_path
    _default_path = Path(path) if path is not None else DEFAULT_TABLE


def geometry_fingerprint(path: Path | str | None = None) -> str:
    """SHA-256 of the table file, recorded in the model.mpd header."""
    p = Path(path) if path is not None else _default_path
    return hashlib.sha256(p.read_bytes()).hexdigest()

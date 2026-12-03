"""Spike: which catalog parts have connection data in the LDCad shadow library.

Usage: python coverage.py <repo>/data/parts.json <ldcadshadowlibrary>
The shadow library only adds snap info; the official LDraw part files add the
rest (holes defined by primitives). See README.md.
"""
import json
import sys
from pathlib import Path

catalog, shadow = Path(sys.argv[1]), Path(sys.argv[2])
data = json.loads(catalog.read_text())
parts = data["parts"] if isinstance(data, dict) and "parts" in data else data
have, missing = [], []
for p in parts:
    pid = p["ldraw_id"] if isinstance(p, dict) else p
    f = shadow / "parts" / f"{pid}.dat"
    (have if f.exists() else missing).append(pid)
print(f"{len(have)} of {len(have) + len(missing)} catalog parts have a shadow file")
print("missing:", " ".join(sorted(missing)))

"""scripts/extract_geometry.py: `collect` on a tiny synthetic library (runs
everywhere), and the checks on the committed files (marked ldraw_library)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("extract_geometry", ROOT / "scripts" / "extract_geometry.py")
xg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(xg)

ID = "1 16 0 0 0 1 0 0 0 1 0 0 0 1"


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture
def mini(tmp_path):
    lib, shadow = tmp_path / "ldraw", tmp_path / "shadow"
    _write(lib, "LDConfig.ldr", "0 colours\n")
    _write(lib, "CAreadme.txt", "readme\n")
    _write(lib, "parts/32524.dat", f"0 Beam 7\n{ID} s\\32524s01.dat\n{ID} peghole.dat\n")
    _write(lib, "parts/s/32524s01.dat", f"0 sub\n{ID} 48\\4-4cyli.dat\n")
    _write(lib, "p/peghole.dat", "0 hole\n")
    _write(lib, "p/48/4-4Cyli.dat", "0 cyl\n")  # case differs from the reference
    _write(lib, "parts/2780.dat", f"0 Pin\n{ID} peghole.dat\n")
    _write(lib, "parts/9999.dat", "0 not in the lock\n")
    _write(shadow, "offLib/parts/32524.dat", "0 !LDCAD SNAP_INCL [ref=connhole.dat] [pos=0 0 0]\n")
    _write(shadow, "offLib/p/connhole.dat", "0 !LDCAD SNAP_CYL [gender=F]\n")
    _write(shadow, "LICENSE", "CC BY-SA 4.0\n")
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({
        "schema_version": 1, "pyldraw3": "1.7.0",
        "ldraw": {"release": None, "archive_sha256": None}, "shadow": {"commit": None},
        "parts": {"32524": "beam", "2780": "pin"},
    }))
    return lib, shadow, lock, tmp_path / "out"


def test_closure_follows_references_case_insensitively(mini):
    lib, shadow, _, _ = mini
    official, shadowed, missing = xg.closure(lib, shadow, ["32524", "2780"])
    assert missing == []
    assert sorted(official) == ["p/48/4-4cyli.dat", "p/peghole.dat", "parts/2780.dat", "parts/32524.dat", "parts/s/32524s01.dat"]
    assert sorted(shadowed) == ["p/connhole.dat", "parts/32524.dat"]


def test_collect_copies_closure_writes_manifest_and_pins(mini, tmp_path):
    lib, shadow, lock, out = mini
    archive = tmp_path / "complete.zip"
    archive.write_bytes(b"zip")
    assert xg.collect(lib, shadow, out=out, lock_path=lock, release="2026-01", archive=archive, shadow_commit="abc") == 0
    assert (out / "library/parts/32524.dat").exists()
    assert (out / "library/LDConfig.ldr").exists() and (out / "library/CAreadme.txt").exists()
    assert (out / "shadow/p/connhole.dat").exists() and (out / "shadow/LICENSE").exists()
    assert not (out / "library/parts/9999.dat").exists()
    assert xg.check_manifest(out) == []
    pins = json.loads(lock.read_text())
    assert pins["ldraw"] == {"release": "2026-01", "archive_sha256": xg._sha256(archive)}
    assert pins["shadow"]["commit"] == "abc"


def test_manifest_catches_edits(mini):
    lib, shadow, lock, out = mini
    xg.collect(lib, shadow, out=out, lock_path=lock)
    (out / "library/p/peghole.dat").write_text("edited\n")
    (out / "library/extra.dat").write_text("x\n")
    assert xg.check_manifest(out) == ["not in manifest: library/extra.dat", "changed: library/p/peghole.dat"]


def test_collect_refuses_missing_references(mini):
    lib, shadow, lock, out = mini
    (lib / "p/peghole.dat").unlink()
    assert xg.collect(lib, shadow, out=out, lock_path=lock) == 1
    assert not out.exists()


def test_extract_needs_collected_files(tmp_path):
    assert xg.extract(out=tmp_path / "nothing") == 1


@pytest.mark.ldraw_library
def test_committed_library_matches_manifest():
    assert xg.check_manifest(xg.OUT) == []


def test_pyldraw3_reads_a_partial_shadow_tree(tmp_path):
    """Risk check from the design: pyldraw3 reads shadow files laid out as
    collect copies them (shadow/parts, shadow/p), with SNAP_INCL and grids."""
    ldraw = pytest.importorskip("ldraw.connection_metadata", reason="pyldraw3 is not installed")
    _write(tmp_path, "parts/32524.dat",
           "0 !LDCAD SNAP_INCL [ref=connhole.dat] [pos=0 0 0] [ori=1 0 0 0 0 -1 0 1 0] [grid=C 7 1 20 20]\n")
    _write(tmp_path, "p/connhole.dat",
           "0 !LDCAD SNAP_CYL [id=connhole] [gender=F] [caps=none] [secs=R 8 2 R 6 16 R 8 2] [center=true]\n")
    result = ldraw.LDCadShadowLibrary(tmp_path).connections_for("32524")
    assert not result.diagnostics
    assert [f.kind for f in result.features] == ["pin_hole"] * 7
    assert sorted(f.position.x for f in result.features) == [-60, -40, -20, 0, 20, 40, 60]

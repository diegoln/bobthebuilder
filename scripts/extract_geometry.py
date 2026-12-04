"""Collect the LDraw files the step-1 parts need, and extract the geometry table.

Not a runtime module (docs/design/01-geometry.md, "The committed library
files"). Two modes:

    python scripts/extract_geometry.py collect --library DIR --shadow DIR
        [--release NAME] [--archive complete.zip] [--shadow-commit SHA]

        Run by the owner, on a machine with a full LDraw library (unzipped
        complete.zip) and a clone of the LDCad shadow library. Copies the
        dependency closure of the parts in data/geometry/lock.json into
        data/ldraw/, writes data/ldraw/MANIFEST.json, copies the licence files,
        and records the pins in lock.json.

    python scripts/extract_geometry.py extract

        Any session. Reads only data/ldraw/ and data/overrides/, checks the
        manifest hashes, and writes data/geometry/table.json. Needs the
        `geometry` extra (pyldraw3).

data/ldraw/ layout:

    library/LDConfig.ldr, library/parts/..., library/p/...   official files
    shadow/...                                               LDCad shadow files
    MANIFEST.json                                            path, size, SHA-256
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOCK = DATA / "geometry" / "lock.json"
OUT = DATA / "ldraw"

# Where a reference in a type-1 line is looked up, in order (LDraw spec).
SEARCH_DIRS = ("parts", "p")
LICENCE_FILES = ("CAreadme.txt", "CAlicense.txt", "CAlicense4.txt", "LICENSE", "LICENSE.md", "README.md")
_SNAP_INCL_REF = re.compile(r"\[ref=([^\]]+)\]", re.IGNORECASE)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _norm(name: str) -> str:
    """LDraw names are case-insensitive and may use backslashes."""
    return name.strip().replace("\\", "/").lower()


class Tree:
    """A case-insensitive index of a library tree: lower-case relative path ->
    real path."""

    def __init__(self, root: Path):
        self.root = root
        self.files: dict[str, Path] = {}
        for p in root.rglob("*"):
            if p.is_file():
                self.files[_norm(str(p.relative_to(root)))] = p

    def find(self, rel: str) -> tuple[str, Path] | None:
        key = _norm(rel)
        hit = self.files.get(key)
        return (key, hit) if hit else None

    def resolve(self, ref: str, prefixes: tuple[str, ...] = SEARCH_DIRS) -> tuple[str, Path] | None:
        """A reference from a type-1 line, looked up under each search dir."""
        for d in prefixes:
            hit = self.find(f"{d}/{ref}")
            if hit:
                return hit
        return None


def _type1_refs(text: str) -> list[str]:
    refs = []
    for line in text.splitlines():
        tok = line.split()
        if len(tok) >= 15 and tok[0] == "1":
            refs.append(" ".join(tok[14:]))
    return refs


def _shadow_refs(text: str) -> list[str]:
    refs = []
    for line in text.splitlines():
        if line.lstrip().startswith("0 !LDCAD SNAP_INCL"):
            refs += _SNAP_INCL_REF.findall(line)
    return refs


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def shadow_root(shadow: Path) -> Path:
    """The shadow library mirrors the official tree, under offLib/ in its repo."""
    return shadow / "offLib" if (shadow / "offLib").is_dir() else shadow


def closure(library: Path, shadow: Path, parts: list[str]) -> tuple[dict[str, Path], dict[str, Path], list[str]]:
    """Official files and shadow files the parts need, and what is missing.

    Returns ({rel: src} official, {rel: src} shadow, [missing references]).
    """
    lib, sh = Tree(library), Tree(shadow_root(shadow))
    official: dict[str, Path] = {}
    shadowed: dict[str, Path] = {}
    missing: list[str] = []

    queue: list[tuple[str, Path]] = []
    for pid in parts:
        hit = lib.find(f"parts/{pid}.dat")
        if hit is None:
            missing.append(f"parts/{pid}.dat")
        else:
            queue.append(hit)
    while queue:
        rel, src = queue.pop()
        if rel in official:
            continue
        official[rel] = src
        for ref in _type1_refs(_read(src)):
            hit = lib.resolve(ref)
            if hit is None:
                missing.append(f"{ref} (from {rel})")
            elif hit[0] not in official:
                queue.append(hit)

    # Shadow files for every official file that has one, and what they include.
    squeue = [h for h in (sh.find(rel) for rel in official) if h]
    while squeue:
        rel, src = squeue.pop()
        if rel in shadowed:
            continue
        shadowed[rel] = src
        for ref in _shadow_refs(_read(src)):
            hit = sh.resolve(ref)
            if hit is None:
                missing.append(f"shadow {ref} (from {rel})")
            elif hit[0] not in shadowed:
                squeue.append(hit)
    return official, shadowed, sorted(set(missing))


def write_manifest(out: Path) -> dict:
    files = {}
    for p in sorted(out.rglob("*")):
        rel = p.relative_to(out).as_posix()
        if p.is_file() and rel != "MANIFEST.json":
            files[rel] = {"size": p.stat().st_size, "sha256": _sha256(p)}
    manifest = {"schema_version": 1, "files": files}
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return manifest


def check_manifest(out: Path) -> list[str]:
    """Files that differ from MANIFEST.json, or are missing or extra."""
    mpath = out / "MANIFEST.json"
    if not mpath.exists():
        return [f"{mpath} is missing: run collect first"]
    want = json.loads(mpath.read_text())["files"]
    problems = []
    have = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} - {"MANIFEST.json"}
    for rel in sorted(set(want) - have):
        problems.append(f"missing: {rel}")
    for rel in sorted(have - set(want)):
        problems.append(f"not in manifest: {rel}")
    for rel in sorted(have & set(want)):
        if _sha256(out / rel) != want[rel]["sha256"]:
            problems.append(f"changed: {rel}")
    return problems


def _git_head(path: Path) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return r.stdout.strip() or None


def collect(
    library: Path,
    shadow: Path,
    out: Path = OUT,
    lock_path: Path = LOCK,
    release: str | None = None,
    archive: Path | None = None,
    shadow_commit: str | None = None,
) -> int:
    lock = json.loads(lock_path.read_text())
    parts = sorted(lock["parts"])
    official, shadowed, missing = closure(library, shadow, parts)
    if missing:
        print("These references were not found; nothing was written:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 1

    for sub in ("library", "shadow"):  # a fresh copy, so removed parts leave no files
        if (out / sub).exists():
            shutil.rmtree(out / sub)
    for rel, src in official.items():
        dst = out / "library" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for rel, src in shadowed.items():
        dst = out / "shadow" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    ldconfig = Tree(library).find("LDConfig.ldr")
    if ldconfig:
        shutil.copy2(ldconfig[1], out / "library" / "LDConfig.ldr")
    licences = []
    for name in LICENCE_FILES:
        for src_root, sub in ((library, "library"), (shadow, "shadow")):
            src = src_root / name
            if src.is_file():
                shutil.copy2(src, out / sub / name)
                licences.append(f"{sub}/{name}")
    write_manifest(out)

    lock["ldraw"]["release"] = release or lock["ldraw"].get("release")
    if archive is not None:
        lock["ldraw"]["archive_sha256"] = _sha256(archive)
    lock["shadow"]["commit"] = shadow_commit or _git_head(shadow) or lock["shadow"].get("commit")
    lock_path.write_text(json.dumps(lock, indent=1) + "\n")

    print(f"Copied {len(official)} official files and {len(shadowed)} shadow files into {out}.")
    print(f"Licence files copied: {', '.join(licences) or 'none found'}.")
    unpinned = [k for k, v in (("ldraw release", lock["ldraw"]["release"]),
                               ("ldraw archive_sha256", lock["ldraw"]["archive_sha256"]),
                               ("shadow commit", lock["shadow"]["commit"])) if not v]
    if unpinned:
        print(f"Not pinned yet: {', '.join(unpinned)} (pass --release, --archive, --shadow-commit).")
    print("Check data/ldraw/NOTICE.md against the licence files, then commit data/ldraw and lock.json.")
    return 0


def extract(out: Path = OUT) -> int:
    problems = check_manifest(out)
    if problems:
        print("data/ldraw does not match its manifest:", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    try:
        import ldraw  # noqa: F401  (pyldraw3, the geometry extra)
    except ImportError:
        print("extract needs pyldraw3: run `uv sync --extra geometry` first.", file=sys.stderr)
        return 2
    # The extractor proper (shadow connectors through pyldraw3, then hole
    # primitives, then overrides; boxes from triangles and box splits) is
    # written against the collected files, which are not in the repo yet.
    print("extract: the table writer is not built yet; it needs the collected files in data/ldraw.", file=sys.stderr)
    return 3


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    c = sub.add_parser("collect", help="copy the parts' closure from a full library (owner)")
    c.add_argument("--library", type=Path, required=True, help="unzipped LDraw complete.zip (the folder with parts/ and p/)")
    c.add_argument("--shadow", type=Path, required=True, help="clone of the LDCad shadow library")
    c.add_argument("--release", help="LDraw release name, e.g. 2026-01")
    c.add_argument("--archive", type=Path, help="the complete.zip the library came from, to pin its SHA-256")
    c.add_argument("--shadow-commit", help="shadow library commit, if --shadow is not a git clone")
    sub.add_parser("extract", help="write data/geometry/table.json from data/ldraw")
    args = ap.parse_args(argv)
    if args.mode == "collect":
        return collect(args.library, args.shadow, release=args.release, archive=args.archive,
                       shadow_commit=args.shadow_commit)
    return extract()


if __name__ == "__main__":
    sys.exit(main())

"""Stage S1b check (SPEC AC5, AC6; DECISIONS D-101, D-102): set B of the simulator.

C1, set A unchanged: every file under ``data/processed/val/`` and ``configs/variants/``
has the SHA-256 recorded in ``scratch/s1b_before.sha256`` at the start of the stage
(and that snapshot agrees with the committed ``MANIFEST.sha256`` and ``build.json``),
and the twelve frozen sets, rebuilt in a temporary folder from their variants, hold
arrays whose contents have the same SHA-256 as the stored files. Array contents are
compared, not file bytes, because a rebuilt ``.npz`` can differ in its file metadata.

Command line::

    ./run python -m vnoise.checks.s1b rebuild    # C1 only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from vnoise.io import paths
from vnoise.io.checksums import file_digest, parse_sums

BEFORE_REL = "scratch/s1b_before.sha256"
VAL_REL = "data/processed/val"
VARIANTS_REL = "configs/variants"
SET_A_FOLDERS = (VAL_REL, VARIANTS_REL)


# --- C1: set A unchanged ----------------------------------------------------------------------


def _array_digest(array: np.ndarray) -> str:
    array = np.ascontiguousarray(array)
    digest = hashlib.sha256(f"{array.dtype.str}|{array.shape}|".encode())
    digest.update(array.tobytes())
    return digest.hexdigest()


def array_digests(path: Path) -> dict[str, str]:
    """``{array name: SHA-256 of its dtype, shape and C-order bytes}`` of an ``.npz`` file."""
    with np.load(path, allow_pickle=False) as data:
        return {name: _array_digest(data[name]) for name in sorted(data.files)}


def file_hashes(root: Path, folders: Iterable[str] = SET_A_FOLDERS) -> dict[str, str]:
    """``{path relative to root: SHA-256}`` of every file under the given folders."""
    root = Path(root)
    found = {}
    for folder in folders:
        for path in sorted((root / folder).rglob("*")):
            if path.is_file():
                found[path.relative_to(root).as_posix()] = file_digest(path)
    return found


def before_problems(
    before: Mapping[str, str],
    current: Mapping[str, str],
    manifest: Mapping[str, str],
    build: Mapping[str, Any],
) -> list[str]:
    """Differences between the start-of-stage snapshot and the files now, and between the
    snapshot and what git froze with set A (``MANIFEST.sha256``, ``build.json``)."""
    problems = []
    for path in sorted(set(before) | set(current)):
        if path not in current:
            problems.append(f"{path}: missing now (it is in the snapshot)")
        elif path not in before:
            problems.append(f"{path}: not in the snapshot (a file was added)")
        elif before[path] != current[path]:
            problems.append(f"{path}: SHA-256 changed since the snapshot")
    for name, digest in manifest.items():
        if before.get(f"{VAL_REL}/{name}") != digest:
            problems.append(f"snapshot of {VAL_REL}/{name} differs from {VAL_REL}/MANIFEST.sha256")
    for variant_id, record in build["variants"].items():
        rel = f"{VARIANTS_REL}/{variant_id}.yaml"
        if before.get(rel) != record["config_sha256"]:
            problems.append(f"snapshot of {rel} differs from {VAL_REL}/build.json")
    return problems


def rebuild_problems(
    variants: Sequence[str],
    stored_root: Path,
    tmp: Path,
    *,
    build: Callable[..., Mapping[str, Any]] | None = None,
) -> tuple[list[str], int]:
    """Rebuild the frozen sets of ``variants`` under ``tmp``; compare every array with the
    stored set. Returns the problems and the number of sets compared."""
    if build is None:
        from vnoise import eval as ev

        build = ev.build_val_sets
    record = build(list(variants), root=Path(tmp), require_clean=False)
    stored_root = Path(stored_root)
    problems, compared = [], 0
    rebuilt = set()
    for entry in record["sets"]:
        rebuilt.add(entry["file"])
        stored_path = stored_root / entry["file"]
        if not stored_path.is_file():
            problems.append(f"{entry['file']}: rebuilt, but no stored set")
            continue
        fresh, stored = array_digests(Path(tmp) / entry["file"]), array_digests(stored_path)
        differing = sorted(k for k in fresh.keys() | stored.keys() if fresh.get(k) != stored.get(k))
        if differing:
            problems.append(f"{entry['file']}: arrays differ after the rebuild: {differing}")
        compared += 1
    stored_sets = json.loads((stored_root / "build.json").read_text())["sets"]
    for entry in stored_sets:
        if entry["file"] not in rebuilt:
            problems.append(f"{entry['file']}: stored, but not rebuilt")
    return problems, compared


def set_a_unchanged(lines: list[str], problems: list[str], root: Path = paths.ROOT) -> None:
    """C1 on the real repository: the snapshot comparison and the full rebuild of set A."""
    from vnoise import eval as ev
    from vnoise.sim import variants as registry

    root = Path(root)
    snapshot = root / BEFORE_REL
    if not snapshot.is_file():
        problems.append(f"{BEFORE_REL} is missing (the snapshot taken at the start of S1b)")
    else:
        before = parse_sums(snapshot.read_text())
        current = file_hashes(root)
        manifest = parse_sums((root / VAL_REL / "MANIFEST.sha256").read_text())
        build = json.loads((root / VAL_REL / "build.json").read_text())
        found = before_problems(before, current, manifest, build)
        problems.extend(found)
        lines.append(
            f"set A files: {len(current)} under {VAL_REL}/ and {VARIANTS_REL}/, "
            f"{len(before)} in {BEFORE_REL}: {'all identical' if not found else 'DIFFERENT'}"
        )
    with tempfile.TemporaryDirectory(prefix="s1b-rebuild-") as tmp:
        found, compared = rebuild_problems(registry.list_variants(), ev.VAL_ROOT, Path(tmp))
    problems.extend(found)
    lines.append(
        f"set A rebuilt in a temporary folder: {compared} sets, "
        + ("every array identical to the stored file" if not found else "ARRAYS DIFFER")
    )


# --- command line -------------------------------------------------------------------------------


def _report(name: str, lines: list[str], problems: list[str]) -> int:
    for line in lines:
        print(line)
    for problem in problems:
        print(f"  PROBLEM: {problem}")
    print(f"[{'PASS' if not problems else 'FAIL'}] {name}")
    return 0 if not problems else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.checks.s1b")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rebuild", help="C1 only: set-A files and rebuilt arrays unchanged")
    args = parser.parse_args(argv)
    if args.command == "rebuild":
        lines: list[str] = []
        problems: list[str] = []
        set_a_unchanged(lines, problems)
        return _report("s1b rebuild", lines, problems)
    return 2


if __name__ == "__main__":
    sys.exit(main())

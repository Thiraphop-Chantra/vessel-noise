"""Rebuild every table, every figure and ``RESULTS.md`` of the write-up evidence (stage W1).

    ./run python writeup/code/run_all.py                    # rebuild, compare with MANIFEST.csv
    ./run python writeup/code/run_all.py --write-manifest   # rebuild and write MANIFEST.csv
    ./run python writeup/code/run_all.py --refresh-sources --write-manifest
                                                            # read the ledger and git again first

Inputs: the cache under ``artifacts/writeup/`` (models, simulated sets, real windows and
predictions, built by ``build_cache.py`` and listed with SHA-256 in
``writeup/results/cache_manifest.csv``), the snapshot of upload scores and of the PC1
timeline (``evidence_sources.py``), and files that are in git. Neither ``data/`` nor
``scratch/`` is read, and nothing is trained, simulated or predicted here.

Steps: check the cache against its manifest; build the tables; draw the figures; write
``RESULTS.md``; then compare the SHA-256 of every output with ``writeup/MANIFEST.csv``
(exit code 1 on any difference) or write that file.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path

import pandas as pd
from evidence_paths import CACHE, CACHE_MANIFEST, FIGURES, MANIFEST, MODEL_RECORD, RESULTS, ROOT
from evidence_paths import RESULTS_MD as DOCUMENT

SNAPSHOT_FILES = (
    "public_scores.csv",
    "pc1_timeline.csv",
    "variants_frozen_check.json",
    "sources.json",
)
KEPT = {*SNAPSHOT_FILES, CACHE_MANIFEST.name}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check_cache() -> list[str]:
    """Cache files that are missing or differ from ``cache_manifest.csv``."""
    if not CACHE_MANIFEST.is_file():
        return [f"{CACHE_MANIFEST.relative_to(ROOT)} is missing: run build_cache.py manifest"]
    problems = []
    for row in pd.read_csv(CACHE_MANIFEST).to_dict("records"):
        path = CACHE / str(row["path"])
        if not path.is_file():
            problems.append(f"cache file missing: {row['path']}")
        elif sha256(path) != row["sha256"]:
            problems.append(f"cache file differs from its manifest: {row['path']}")
    return problems


def outputs() -> list[Path]:
    """Every file the manifest covers: results, figures, the document and the model record."""
    files = [p for folder in (RESULTS, FIGURES) for p in folder.rglob("*") if p.is_file()]
    files += [DOCUMENT, MODEL_RECORD]
    return sorted((p for p in files if p.name != ".DS_Store"), key=lambda p: p.as_posix())


def clear_outputs() -> None:
    """Remove earlier outputs, so a table or figure that is no longer made cannot linger."""
    for path in RESULTS.glob("*"):
        if path.is_file() and path.name not in KEPT:
            path.unlink()
    for path in FIGURES.glob("*"):
        if path.is_file():
            path.unlink()


def manifest_table() -> pd.DataFrame:
    rows = [{"path": p.relative_to(ROOT).as_posix(), "sha256": sha256(p)} for p in outputs()]
    return pd.DataFrame(rows, columns=["path", "sha256"])


def compare(current: pd.DataFrame) -> list[str]:
    """Differences between the outputs just built and ``MANIFEST.csv``."""
    if not MANIFEST.is_file():
        return [f"{MANIFEST.relative_to(ROOT)} is missing: run with --write-manifest"]
    recorded = pd.read_csv(MANIFEST)
    old = dict(zip(recorded["path"], recorded["sha256"], strict=True))
    new = dict(zip(current["path"], current["sha256"], strict=True))
    problems = [f"not in the manifest: {path}" for path in sorted(set(new) - set(old))]
    problems += [f"in the manifest but not built: {path}" for path in sorted(set(old) - set(new))]
    problems += [
        f"differs from the manifest: {path}"
        for path in sorted(set(old) & set(new))
        if old[path] != new[path]
    ]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/code/run_all.py")
    parser.add_argument(
        "--write-manifest",
        action="store_true",
        help="write writeup/MANIFEST.csv instead of comparing with it",
    )
    parser.add_argument(
        "--refresh-sources",
        action="store_true",
        help="read the ledger and the git history again before building",
    )
    args = parser.parse_args(argv)
    start = time.perf_counter()

    problems = check_cache()
    if problems:
        print("\n".join(problems))
        return 1
    print(f"cache: every file matches {CACHE_MANIFEST.relative_to(ROOT)}", flush=True)

    import evidence_figures
    import evidence_results_md
    import evidence_sources
    import evidence_tables

    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    if args.refresh_sources or not all((RESULTS / name).is_file() for name in SNAPSHOT_FILES):
        record = evidence_sources.snapshot(RESULTS)
        print(f"sources: snapshot of {len(record['uploads'])} uploads written", flush=True)
    else:
        print("sources: using the snapshot files in writeup/results", flush=True)
    clear_outputs()
    evidence_tables.build_all()
    print(f"tables: done after {time.perf_counter() - start:.0f} s", flush=True)
    evidence_figures.build_all()
    print(f"figures: done after {time.perf_counter() - start:.0f} s", flush=True)
    evidence_results_md.write()

    current = manifest_table()
    if args.write_manifest:
        current.to_csv(MANIFEST, index=False, lineterminator="\n")
        print(f"MANIFEST: wrote {len(current)} files to {MANIFEST.relative_to(ROOT)}")
        return 0
    problems = compare(current)
    for problem in problems:
        print(problem)
    if problems:
        print(f"MANIFEST: {len(problems)} differences")
        return 1
    print(f"MANIFEST: all {len(current)} files match {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

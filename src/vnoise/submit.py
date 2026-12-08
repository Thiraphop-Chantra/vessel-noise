"""Submission files: validation (SPEC AC1), writing, and the constant candidate (SPEC I5).

Command line::

    ./run python -m vnoise.submit validate <submission.csv>
    ./run python -m vnoise.submit constant --share 0.1 --score 0.5 --out candidates/c00-constant

A valid file has exactly the columns ``ID,share_added_vessel,score_added_vessel``,
1,500 rows, the IDs of ``sample_submission.csv`` (each once, any order) and two
finite values in [0, 1] per row. This module reads only the sample submission;
the scored windows are never opened here.
"""

from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from vnoise.io.checksums import file_digest
from vnoise.io.paths import ROOT, SAMPLE_SUBMISSION

COLUMNS = ("ID", "share_added_vessel", "score_added_vessel")
N_ROWS = 1500
CARD_FIELDS = (
    "cid",
    "created_utc",
    "git_commit",
    "variant_ids",
    "family",
    "seeds",
    "train_data",
    "val_scores",
    "calibration_split",
    "infer_cmd",
    "submission_sha256",
)


def sample_ids(sample_path: Path = SAMPLE_SUBMISSION) -> list[str]:
    """The window IDs of the sample submission, in its order."""
    return pd.read_csv(sample_path, usecols=["ID"], dtype={"ID": str})["ID"].tolist()


def _parse(cell: str) -> float | None:
    try:
        return float(cell)
    except ValueError:
        return None


def validate(path: Path, *, sample_path: Path = SAMPLE_SUBMISSION) -> list[str]:
    """Return the problems of a submission file; an empty list means it is valid."""
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    except (OSError, ValueError) as exc:
        return [f"cannot read {path}: {exc}"]
    if list(frame.columns) != list(COLUMNS):
        return [f"columns are {list(frame.columns)}, expected {list(COLUMNS)}"]

    problems = []
    if len(frame) != N_ROWS:
        problems.append(f"{len(frame):,} rows, expected {N_ROWS:,}")
    ids = frame["ID"]
    duplicated = ids[ids.duplicated()]
    if len(duplicated):
        problems.append(f"{len(duplicated)} duplicate ID(s), for example {duplicated.iloc[0]!r}")
    expected = set(sample_ids(sample_path))
    unknown, missing = set(ids) - expected, expected - set(ids)
    if unknown or missing:
        problems.append(
            f"IDs differ from the sample submission: {len(unknown)} unknown, {len(missing)} missing"
        )
    for column in COLUMNS[1:]:
        parsed = [_parse(cell) for cell in frame[column]]
        numbers = [value for value in parsed if value is not None]
        not_numbers = len(parsed) - len(numbers)
        not_finite = sum(not math.isfinite(value) for value in numbers)
        outside = sum(math.isfinite(value) and not 0.0 <= value <= 1.0 for value in numbers)
        if not_numbers:
            problems.append(f"{column}: {not_numbers} cell(s) are not a number")
        if not_finite:
            problems.append(f"{column}: {not_finite} value(s) not finite")
        if outside:
            problems.append(f"{column}: {outside} value(s) outside [0, 1]")
    return problems


def write_submission(
    ids: Sequence[str],
    share: Sequence[float],
    score: Sequence[float],
    out_path: Path,
    *,
    sample_path: Path = SAMPLE_SUBMISSION,
) -> str:
    """Write a submission in the sample's row order and return its SHA-256.

    The file is validated before it gets its final name; invalid predictions
    raise ``ValueError`` and leave nothing behind.
    """
    ids = [str(value) for value in ids]
    order = sample_ids(sample_path)
    if len(set(ids)) != len(ids) or set(ids) != set(order):
        raise ValueError("the IDs must be exactly the IDs of the sample submission, each once")
    if not len(ids) == len(share) == len(score):
        raise ValueError("ids, share and score must have the same length")
    frame = pd.DataFrame(
        {
            COLUMNS[0]: ids,
            COLUMNS[1]: np.asarray(share, dtype=np.float64),
            COLUMNS[2]: np.asarray(score, dtype=np.float64),
        }
    )
    frame = frame.set_index(COLUMNS[0]).loc[order].reset_index()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scratch = out_path.with_name(out_path.name + ".tmp")
    frame.to_csv(scratch, index=False)
    problems = validate(scratch, sample_path=sample_path)
    if problems:
        scratch.unlink()
        raise ValueError("refusing to write an invalid submission: " + "; ".join(problems))
    os.replace(scratch, out_path)
    return file_digest(out_path)


def _git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return result.stdout.strip()


def _display(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).name


def write_constant_candidate(
    out_dir: Path,
    share: float = 0.1,
    score: float = 0.5,
    *,
    sample_path: Path = SAMPLE_SUBMISSION,
) -> dict:
    """Write ``submission.csv`` and ``card.yaml`` of a constant-value candidate (SPEC I5)."""
    out_dir = Path(out_dir)
    ids = sample_ids(sample_path)
    digest = write_submission(
        ids,
        np.full(len(ids), share),
        np.full(len(ids), score),
        out_dir / "submission.csv",
        sample_path=sample_path,
    )
    card = {
        "cid": out_dir.name,
        "created_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(),
        "variant_ids": [],
        "family": "constant",
        "seeds": [],
        "train_data": "none: constant values, no model and no training data",
        "val_scores": {},
        "calibration_split": "none",
        "infer_cmd": (
            f"./run python -m vnoise.submit constant --share {share} --score {score} "
            f"--out {_display(out_dir)}"
        ),
        "submission_sha256": digest,
        "notes": (
            "Constant baseline with the starter notebook's values, kept to test the upload "
            "path. Only sample_submission.csv is read (for the IDs); the scored windows "
            "are not read."
        ),
    }
    (out_dir / "card.yaml").write_text(yaml.safe_dump(card, sort_keys=False, allow_unicode=True))
    return card


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.submit")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate", help="check a submission file against SPEC AC1")
    check.add_argument("path", type=Path)
    check.add_argument("--sample", type=Path, default=SAMPLE_SUBMISSION)
    constant = sub.add_parser("constant", help="write a constant-value candidate")
    constant.add_argument("--share", type=float, default=0.1)
    constant.add_argument("--score", type=float, default=0.5)
    constant.add_argument("--out", type=Path, required=True)
    constant.add_argument("--sample", type=Path, default=SAMPLE_SUBMISSION)
    args = parser.parse_args(argv)

    if args.command == "constant":
        card = write_constant_candidate(args.out, args.share, args.score, sample_path=args.sample)
        print(f"wrote {_display(args.out)}: submission_sha256={card['submission_sha256']}")
        return 0

    problems = validate(args.path, sample_path=args.sample)
    if problems:
        print(f"FAIL {args.path}")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print(f"PASS {args.path} rows={N_ROWS} sha256={file_digest(args.path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

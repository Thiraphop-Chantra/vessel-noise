"""Reproduction check of stage S2 (criterion C2, SPEC AC7).

For every candidate of stage S2 (a card with a decision; the constant candidate of S0
has no weights), the submission is generated again from the saved weights on CPU
through ``vnoise.predict`` into a temporary file and compared with
``candidates/<cid>/submission.csv``: same IDs in the same order, and every value of
both columns within ``TOLERANCE``.

    ./run python -m vnoise.checks repro          # every S2 candidate, PASS or FAIL per cid
    ./run python -m vnoise.checks.repro <cid>... # the named candidates only

(The check runner of S0 passes no argument to a check, so the per-candidate form runs
this module directly; DECISIONS D-020.)
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from vnoise.checks import CheckResult
from vnoise.io.paths import CANDIDATES

TOLERANCE = 1e-6
VALUE_COLUMNS = ("share_added_vessel", "score_added_vessel")


def s2_candidates(candidates: Path = CANDIDATES) -> list[str]:
    """Ids of the candidates whose card names a decision (written by stage S2), sorted."""
    found = []
    for card_path in sorted(Path(candidates).glob("*/card.yaml")):
        card = yaml.safe_load(card_path.read_text(encoding="utf-8")) or {}
        if card.get("decision"):
            found.append(card_path.parent.name)
    return found


def compare(original: Path, regenerated: Path) -> tuple[bool, str]:
    """Whether two submission files agree within ``TOLERANCE``, and a one-line summary."""
    first = pd.read_csv(original, dtype={"ID": str})
    second = pd.read_csv(regenerated, dtype={"ID": str})
    if list(first.columns) != list(second.columns):
        return False, f"columns differ: {list(first.columns)} vs {list(second.columns)}"
    if len(first) != len(second) or not (first["ID"].to_numpy() == second["ID"].to_numpy()).all():
        return False, "IDs or their order differ"
    worst = 0.0
    for column in VALUE_COLUMNS:
        a = first[column].to_numpy(dtype=np.float64)
        b = second[column].to_numpy(dtype=np.float64)
        if not (np.isfinite(a).all() and np.isfinite(b).all()):
            return False, f"{column}: values that are not finite"
        worst = max(worst, float(np.max(np.abs(a - b))) if len(a) else 0.0)
    ok = worst <= TOLERANCE
    return ok, f"{len(first)} rows, largest difference {worst:.3g} (tolerance {TOLERANCE:g})"


def reproduce(cid: str, *, candidates: Path = CANDIDATES, **predict_options) -> tuple[bool, str]:
    """Generate the candidate's submission again from its weights and compare (see module)."""
    from vnoise.predict import predict_candidate

    original = Path(candidates) / cid / "submission.csv"
    if not original.is_file():
        return False, f"{original} is missing"
    with tempfile.TemporaryDirectory(prefix=f"repro-{cid}-") as folder:
        regenerated = Path(folder) / "submission.csv"
        try:
            predict_candidate(cid, out=regenerated, candidates=candidates, **predict_options)
        except Exception as exc:  # a failing regeneration is a failed check, never a pass
            return False, f"regeneration failed: {exc!r}"
        return compare(original, regenerated)


def run(cids: list[str] | None = None) -> CheckResult:
    names = s2_candidates() if cids is None else cids
    lines: list[str] = []
    ok = True
    if not names:
        lines.append("no candidate of stage S2 yet")
    for cid in names:
        passed, summary = reproduce(cid)
        ok = ok and passed
        lines.append(f"{'PASS' if passed else 'FAIL'} {cid}: {summary}")
    return CheckResult("repro", ok, lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.checks.repro")
    parser.add_argument("cids", nargs="*", help="candidate ids (default: every S2 candidate)")
    args = parser.parse_args(argv)
    result = run(args.cids or None)
    for line in result.lines:
        print(line)
    print(f"[{'PASS' if result.ok else 'FAIL'}] repro")
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())

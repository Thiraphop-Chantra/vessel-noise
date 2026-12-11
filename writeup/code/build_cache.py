"""Build the cache that the write-up evidence is computed from (stage W1).

Everything slow happens here, once, and is stored under ``artifacts/writeup/``;
``run_all.py`` then rebuilds every table and figure from that cache in a few minutes.

    ./run python writeup/code/build_cache.py train      # held-out model (about 35 min, CPU)

``train`` reads the recipe from ``writeup/MODEL.txt`` and the held-out design from
``vnoise.analysis.holdout`` (DECISIONS D-036). It refuses to run while the code, the
configurations, the decision file or the write-up folder hold uncommitted changes, so the
commit recorded in each ``run.json`` contains the declaration of the design.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml
from evidence_paths import HOLDOUT, MODEL_RECORD

DIRTY_PATHS = ("src", "configs", "chain/DECISIONS.md", "writeup")


def recipe() -> dict[str, Any]:
    """The recipe of the write-up's model with the candidate's lambda (``writeup/MODEL.txt``)."""
    record = yaml.safe_load(MODEL_RECORD.read_text(encoding="utf-8"))
    return {
        **record["recipe"],
        "lambda": float(record["calibration"]["lambda"]),
        "lambda_source": str(record["calibration"]["lambda_source"]),
    }


def cmd_train(args: argparse.Namespace) -> int:
    from vnoise import train as stage2
    from vnoise.analysis import fit

    if not args.allow_dirty:
        dirty = stage2.git_dirty(*DIRTY_PATHS)
        if dirty:
            print(f"commit first; uncommitted changes:\n{dirty}")
            return 1
    model = fit.train_holdout_model(
        Path(args.root),
        recipe(),
        steps=args.steps,
        windows=args.windows,
        members_only=args.members_only,
    )
    print(f"held-out model: {model}" + (" (members only)" if args.members_only else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/code/build_cache.py")
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="train the held-out model of DECISIONS D-036")
    train.add_argument("--root", default=str(HOLDOUT), help="folder of the held-out model")
    train.add_argument("--steps", type=int, default=None, help="network steps (smoke runs)")
    train.add_argument("--windows", type=int, default=None, help="tree windows (smoke runs)")
    train.add_argument("--members-only", action="store_true", help="leave the ensemble for later")
    train.add_argument("--allow-dirty", action="store_true", help="smoke runs only")
    train.set_defaults(run=cmd_train)
    args = parser.parse_args(argv)
    return int(args.run(args))


if __name__ == "__main__":
    sys.exit(main())

"""Frozen validation sets, metrics and cluster-bootstrap intervals (SPEC I4, FACTS F-04).

Sets: one per (variant, split) at ``data/processed/val/<variant>/<split>.npz``, built
by ``make_batch(variant, VAL_N, split, val_seed(variant, split), components=True)``
for the splits ``period`` (held-out weeks of training stations) and ``station``
(held-out stations), both with validation hulls only. ``build.json`` records the
commit, sizes, seeds and the SHA-256 of every variant file; ``MANIFEST.sha256``
lists the SHA-256 of every set and of ``build.json``.

Metrics (F-04): RMSE and 1 - RMSE of ``share_added_vessel`` with every window
weighted equally, and ROC AUC of ``score_added_vessel`` against whether observed
energy was added. Intervals: 95% percentile intervals of a two-way (pigeonhole)
cluster bootstrap: each resample draws background clusters (station, recorder,
export-clock day) and vessel hulls with replacement, and a window's weight is the
product of its clusters' draw counts (windows without an addition: background count
only). Windows that share a day of background or a hull are not independent, so
resampling clusters keeps the interval honest about repeated observations.

Command line::

    ./run python -m vnoise.eval build | build-b       # freeze set A | set B (val-b)
    ./run python -m vnoise.eval summary [--generate N]
    ./run python -m vnoise.eval baselines [--report PATH] [--report-b PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vnoise.io.checksums import write_manifest
from vnoise.io.paths import ROOT
from vnoise.sim import make_batch
from vnoise.sim import variants as registry

VAL_ROOT = ROOT / "data" / "processed" / "val"
VAL_SPLITS = ("period", "station")
VAL_N = 2000
BOOTSTRAP_B = 1000
BOOTSTRAP_SEED = 20261208
CONFIDENCE = 0.95
MANIFEST = "MANIFEST.sha256"
BUILD = "build.json"
META_PREFIX = "meta__"

Predictor = Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]
_VARIANT_NUMBER = re.compile(r"^v([1-9])-")


def val_seed(variant_id: str, split: str) -> int:
    """Seed of a frozen set: 1,000,000 + 1000 x (variant number) + (1 period | 2 station)."""
    match = _VARIANT_NUMBER.match(variant_id)
    if match is None:
        raise ValueError(f"variant id {variant_id!r} does not start with v<1-9>-")
    if split not in VAL_SPLITS:
        raise ValueError(f"validation split must be one of {VAL_SPLITS}, got {split!r}")
    return 1_000_000 + 1000 * int(match.group(1)) + VAL_SPLITS.index(split) + 1


# --- metrics ------------------------------------------------------------------------------------


def _weights(w: Any, n: int) -> np.ndarray:
    return np.ones(n) if w is None else np.asarray(w, dtype=np.float64)


def rmse(y: Any, p: Any, w: Any = None) -> float:
    """Weighted root mean squared error (equal weights by default, as F-04 scores)."""
    y, p = np.asarray(y, dtype=np.float64), np.asarray(p, dtype=np.float64)
    weights = _weights(w, y.size)
    return float(np.sqrt(np.sum(weights * (y - p) ** 2) / np.sum(weights)))


class _Ranks:
    """Score ranks computed once, so weighted AUC per bootstrap resample is O(n)."""

    def __init__(self, labels: Any, score: Any):
        self.labels = np.asarray(labels, dtype=bool)
        values, self.inverse = np.unique(np.asarray(score, dtype=np.float64), return_inverse=True)
        self.n_values = values.size

    def auc(self, w: np.ndarray) -> float:
        pos_w = np.where(self.labels, w, 0.0)
        neg_w = np.where(self.labels, 0.0, w)
        total_pos, total_neg = pos_w.sum(), neg_w.sum()
        if total_pos <= 0.0 or total_neg <= 0.0:
            return float("nan")
        neg_per_value = np.bincount(self.inverse, weights=neg_w, minlength=self.n_values)
        below = np.cumsum(neg_per_value) - neg_per_value
        credit = below[self.inverse] + 0.5 * neg_per_value[self.inverse]
        return float(np.sum(pos_w * credit) / (total_pos * total_neg))


def roc_auc(labels: Any, score: Any, w: Any = None) -> float:
    """Weighted ROC AUC; ties count one half; NaN when a class has no weight."""
    ranks = _Ranks(labels, score)
    return ranks.auc(_weights(w, ranks.labels.size))


def _codes(values: Any, *, empty_is_none: bool = False) -> tuple[np.ndarray, int]:
    values = np.asarray(values).astype(str)
    uniques, codes = np.unique(values, return_inverse=True)
    if empty_is_none and "" in set(uniques.tolist()):
        empty = int(np.flatnonzero(uniques == "")[0])
        codes = np.where(codes == empty, -1, codes - (codes > empty))
        return codes, uniques.size - 1
    return codes, uniques.size


def bootstrap(
    y_share: Any,
    y_added: Any,
    share_pred: Any,
    score_pred: Any,
    bg_cluster: Any,
    hull_cluster: Any,
    *,
    b: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Two-way cluster bootstrap intervals for 1 - RMSE and ROC AUC (see module docstring)."""
    y = np.asarray(y_share, dtype=np.float64)
    p = np.asarray(share_pred, dtype=np.float64)
    squared = (y - p) ** 2
    ranks = _Ranks(np.asarray(y_added).astype(bool), score_pred)
    bg, n_bg = _codes(bg_cluster)
    hull, n_hull = _codes(hull_cluster, empty_is_none=True)
    rng = np.random.default_rng(seed)
    scores, aucs = [], []
    for _ in range(int(b)):
        bg_count = np.bincount(rng.integers(0, n_bg, n_bg), minlength=n_bg).astype(np.float64)
        hull_count = (
            np.bincount(rng.integers(0, n_hull, n_hull), minlength=n_hull).astype(np.float64)
            if n_hull
            else np.zeros(0)
        )
        weight = bg_count[bg] * np.where(hull >= 0, hull_count[np.maximum(hull, 0)], 1.0)
        if weight.sum() <= 0.0:
            continue
        scores.append(1.0 - float(np.sqrt(np.sum(weight * squared) / np.sum(weight))))
        aucs.append(ranks.auc(weight))
    tail = 100.0 * (1.0 - CONFIDENCE) / 2.0

    def interval(values: list[float]) -> tuple[float, float]:
        finite = np.asarray(values)[np.isfinite(values)]
        if finite.size == 0:
            return (float("nan"), float("nan"))
        low, high = np.percentile(finite, [tail, 100.0 - tail])
        return (float(low), float(high))

    return {
        "one_minus_rmse_ci": interval(scores),
        "auc_ci": interval(aucs),
        "resamples": len(scores),
    }


# --- frozen sets ----------------------------------------------------------------------------------


@dataclass
class ValSet:
    variant: str
    split: str
    seed: int
    X: np.ndarray
    y_share: np.ndarray
    y_added: np.ndarray
    meta: pd.DataFrame
    background_db: np.ndarray
    added: np.ndarray


def _git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def _meta_arrays(meta: pd.DataFrame) -> dict[str, np.ndarray]:
    arrays = {}
    for column in meta.columns:
        values = meta[column]
        if values.dtype == object or pd.api.types.is_string_dtype(values):
            arrays[META_PREFIX + column] = values.astype(str).to_numpy(dtype=str)
        else:
            arrays[META_PREFIX + column] = values.to_numpy()
    return arrays


def build_val_sets(
    variants: Sequence[str] | None = None,
    splits: Sequence[str] = VAL_SPLITS,
    n: int = VAL_N,
    root: Path = VAL_ROOT,
    *,
    make: Callable[..., Any] = make_batch,
    require_clean: bool = True,
) -> dict[str, Any]:
    """Build every (variant, split) set, ``build.json`` and ``MANIFEST.sha256``; return the record.

    With ``require_clean`` the build refuses to run while ``configs/variants``,
    ``configs/variants-b`` or ``src/vnoise`` has uncommitted changes, so every set comes
    from a committed state.
    """
    variants = list(registry.list_variants() if variants is None else variants)
    specs = {variant: registry.load_variant(variant) for variant in variants}
    if require_clean:
        dirty = _git(
            "status", "--porcelain", "--", "configs/variants", "configs/variants-b", "src/vnoise"
        )
        if dirty:
            raise RuntimeError(f"uncommitted changes; commit before building:\n{dirty}")
    try:
        commit = _git("rev-parse", "HEAD")
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "created_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": commit,
        "n": int(n),
        "splits": list(splits),
        "sets": [],
        "variants": {
            variant: {"decision": spec.decision, "config_sha256": registry.config_sha256(variant)}
            for variant, spec in specs.items()
        },
    }
    written = []
    for variant in variants:
        for split in splits:
            seed = val_seed(variant, split)
            batch = make(variant, n, split, seed, components=True)
            with np.errstate(divide="ignore", invalid="ignore"):
                background_db = (10.0 * np.log10(batch.background)).astype(np.float32)
            path = root / variant / f"{split}.npz"
            path.parent.mkdir(parents=True, exist_ok=True)
            arrays: dict[str, Any] = {
                "X": batch.X,
                "y_share": batch.y_share,
                "y_added": batch.y_added,
                "background_db": background_db,
                "added": batch.added.astype(np.float32),
                **_meta_arrays(batch.meta),
            }
            np.savez_compressed(path, **arrays)
            written.append(path)
            record["sets"].append(
                {
                    "variant": variant,
                    "split": split,
                    "seed": seed,
                    "n": int(n),
                    "file": path.relative_to(root).as_posix(),
                    "zero_fraction": float(1.0 - batch.y_added.mean()) if n else 0.0,
                    "mean_share": float(batch.y_share.mean()) if n else 0.0,
                }
            )
    build_path = root / BUILD
    build_path.write_text(json.dumps(record, indent=2) + "\n")
    write_manifest([*written, build_path], root, root / MANIFEST)
    return record


# --- set B (stage S1b; DECISIONS D-101, D-102, D-029) -------------------------------------------

VAL_B_ROOT = ROOT / "data" / "processed" / "val-b"


def val_root(variant_id: str) -> Path:
    """Folder of a variant's frozen sets: ``val-b`` for a set-B variant, else ``val``."""
    return VAL_B_ROOT if variant_id in registry.list_variants_b() else VAL_ROOT


def load_val(variant: str, split: str, root: Path | None = None) -> ValSet:
    """Load one frozen set, from ``root`` or else from the variant's folder (``val_root``)."""
    path = Path(val_root(variant) if root is None else root) / variant / f"{split}.npz"
    with np.load(path, allow_pickle=False) as data:
        meta = pd.DataFrame(
            {
                key[len(META_PREFIX) :]: data[key]
                for key in data.files
                if key.startswith(META_PREFIX)
            }
        )
        return ValSet(
            variant=variant,
            split=split,
            seed=val_seed(variant, split),
            X=data["X"],
            y_share=data["y_share"],
            y_added=data["y_added"],
            meta=meta,
            background_db=data["background_db"],
            added=data["added"],
        )


def frozen_sets(root: Path = VAL_ROOT) -> list[tuple[str, str]]:
    """(variant, split) pairs listed in ``build.json``."""
    build = json.loads((Path(root) / BUILD).read_text())
    return [(entry["variant"], entry["split"]) for entry in build["sets"]]


def _checked(values: Any, n: int, name: str) -> np.ndarray:
    array = np.asarray(values, dtype=np.float64)
    if array.shape != (n,):
        raise ValueError(f"{name} has shape {array.shape}, expected ({n},)")
    if not np.isfinite(array).all():
        raise ValueError(f"{name} holds values that are not finite")
    return array


def evaluate(
    predict: Predictor | Mapping[str, Predictor],
    *,
    sets: Sequence[tuple[str, str]] | None = None,
    root: Path | None = None,
    b: int = BOOTSTRAP_B,
) -> pd.DataFrame:
    """Score a predictor on frozen sets: one row per (variant, split).

    ``predict(X) -> (share, score)`` sees only the windows. A mapping gives one
    predictor per variant id (used by the constant baseline). Without ``sets``, the sets
    of ``root``'s ``build.json`` are scored (set A when ``root`` is not given); a set is
    read from ``root``, or from its variant's folder (``val_root``) when ``root`` is None.
    """
    rows = []
    for variant, split in sets if sets is not None else frozen_sets(root or VAL_ROOT):
        valset = load_val(variant, split, root=root)
        function = predict[variant] if isinstance(predict, Mapping) else predict
        share_pred, score_pred = function(valset.X)
        n = len(valset.y_share)
        share_pred = _checked(share_pred, n, "share prediction")
        score_pred = _checked(score_pred, n, "score prediction")
        error = rmse(valset.y_share, share_pred)
        auc = roc_auc(valset.y_added.astype(bool), score_pred)
        interval = bootstrap(
            valset.y_share,
            valset.y_added,
            share_pred,
            score_pred,
            valset.meta["bg_cluster"],
            valset.meta["hull_id"],
            b=b,
        )
        rows.append(
            {
                "variant": variant,
                "split": split,
                "n": n,
                "one_minus_rmse": 1.0 - error,
                "ci_low": interval["one_minus_rmse_ci"][0],
                "ci_high": interval["one_minus_rmse_ci"][1],
                "rmse": error,
                "auc": auc,
                "auc_low": interval["auc_ci"][0],
                "auc_high": interval["auc_ci"][1],
            }
        )
    return pd.DataFrame(rows)


def evaluate_by_station(
    predict: Predictor | Mapping[str, Predictor],
    *,
    sets: Sequence[tuple[str, str]] | None = None,
    root: Path | None = None,
) -> pd.DataFrame:
    """Scores per station inside every frozen set: one row per (variant, split, station).

    Shows how much of a set's score rests on each background station; there is no
    interval here because a station's windows often come from very few days. Sets are
    found as in ``evaluate``.
    """
    rows = []
    for variant, split in sets if sets is not None else frozen_sets(root or VAL_ROOT):
        valset = load_val(variant, split, root=root)
        function = predict[variant] if isinstance(predict, Mapping) else predict
        share_pred, score_pred = function(valset.X)
        n = len(valset.y_share)
        share_pred = _checked(share_pred, n, "share prediction")
        score_pred = _checked(score_pred, n, "score prediction")
        sites = valset.meta["site_id"].to_numpy().astype(int)
        for site in sorted(set(sites.tolist())):
            mask = sites == site
            error = rmse(valset.y_share[mask], share_pred[mask])
            rows.append(
                {
                    "variant": variant,
                    "split": split,
                    "site_id": site,
                    "n": int(mask.sum()),
                    "one_minus_rmse": 1.0 - error,
                    "rmse": error,
                    "auc": roc_auc(valset.y_added[mask].astype(bool), score_pred[mask]),
                }
            )
    return pd.DataFrame(rows)


def _counts(meta: pd.DataFrame, column: str, *, numeric: bool = False) -> dict[str, int]:
    counts = meta[column].astype(str).value_counts()
    keys = sorted(counts.index, key=(lambda key: int(key)) if numeric else str)
    return {str(key): int(counts[key]) for key in keys}


def describe(valset: Any) -> dict[str, Any]:
    """Summary of a set or batch: size, zero fraction, share quantiles and draw mixes."""
    meta = valset.meta
    added = np.asarray(valset.y_added).astype(bool)
    shares = np.asarray(valset.y_share)[added]
    observed = np.isfinite(np.asarray(valset.X)).mean()
    return {
        "n": int(len(meta)),
        "zero_fraction": float(1.0 - added.mean()) if len(meta) else 0.0,
        "mean_share": float(np.mean(valset.y_share)) if len(meta) else 0.0,
        "share_q10_q50_q90_added": [float(q) for q in np.percentile(shares, [10, 50, 90])]
        if shares.size
        else [],
        "observed_fraction": float(observed),
        "stations": _counts(meta, "site_id", numeric=True),
        "trajectories": _counts(meta, "trajectory"),
        "channels": _counts(meta, "channel"),
        "missing": _counts(meta, "missing"),
        "rounding": _counts(meta, "rounding"),
        "passage_minutes_median": float(np.nanmedian(meta["passage_minutes"]))
        if np.isfinite(meta["passage_minutes"].to_numpy(dtype=float)).any()
        else float("nan"),
    }


def format_table(table: pd.DataFrame) -> str:
    """Fixed-width text of an ``evaluate`` table, one line per row (a ``baseline`` column first)."""
    lead = "baseline" in table.columns
    header = (
        f"{'variant':<15} {'split':<8} {'n':>5} {'1-RMSE':>7} {'95% CI':>17} "
        f"{'RMSE':>7} {'AUC':>6} {'AUC 95% CI':>15}"
    )
    lines = [(f"{'baseline':<9} " if lead else "") + header]
    for row in table.to_dict("records"):
        text = (
            f"{row['variant']:<15} {row['split']:<8} {int(row['n']):>5d} "
            f"{row['one_minus_rmse']:7.4f} [{row['ci_low']:.4f}, {row['ci_high']:.4f}] "
            f"{row['rmse']:7.4f} {row['auc']:6.3f} [{row['auc_low']:.3f}, {row['auc_high']:.3f}]"
        )
        lines.append((f"{row['baseline']:<9} " if lead else "") + text)
    return "\n".join(lines)


# --- command line -------------------------------------------------------------------------------


def _print_summary(title: str, summary: dict[str, Any]) -> None:
    print(f"{title}: " + json.dumps(summary, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.eval")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="build and freeze the validation sets")
    sub.add_parser("build-b", help="build and freeze the set-B validation sets (val-b)")
    summary = sub.add_parser("summary", help="describe the frozen sets")
    summary.add_argument("--generate", type=int, default=0, help="describe N fresh train windows")
    baselines = sub.add_parser("baselines", help="score both baselines on every frozen set")
    baselines.add_argument("--report", type=Path, default=None)
    baselines.add_argument("--report-b", type=Path, default=None, help="set-B report")
    args = parser.parse_args(argv)

    if args.command in ("build", "build-b"):
        root = VAL_ROOT if args.command == "build" else VAL_B_ROOT
        if args.command == "build":
            record = build_val_sets()
        else:
            if (VAL_B_ROOT / MANIFEST).exists():
                print(f"set B is already frozen ({VAL_B_ROOT / MANIFEST}); refusing to overwrite")
                return 1
            record = build_val_sets(registry.list_variants_b(), root=VAL_B_ROOT)
        for entry in record["sets"]:
            print(
                f"{entry['file']}: n={entry['n']} seed={entry['seed']} "
                f"zero_fraction={entry['zero_fraction']:.3f} mean_share={entry['mean_share']:.3f}"
            )
        print(f"commit {record['git_commit']}; manifest {root / MANIFEST}")
        return 0
    if args.command == "summary":
        if args.generate:
            for variant in registry.list_variants():
                batch = make_batch(variant, args.generate, "train", 1)
                _print_summary(f"{variant} train (generated, seed 1)", describe(batch))
            return 0
        for variant, split in frozen_sets():
            valset = load_val(variant, split)
            _print_summary(f"{variant}/{split} seed {valset.seed}", describe(valset))
        return 0
    from vnoise import baselines as baseline_module  # lazy: baselines imports this module

    return baseline_module.main_report(args.report, args.report_b)


if __name__ == "__main__":
    sys.exit(main())

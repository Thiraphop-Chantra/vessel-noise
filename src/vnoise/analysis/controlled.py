"""Controlled evidence: known additions on held-out backgrounds (stage W1, D-036 items 6, 10).

A controlled set is a batch of simulated windows whose backgrounds and vessel hulls the
held-out model never saw (``vnoise.analysis.holdout``): tier ``station`` draws the
held-out stations, tier ``period`` the held-out weeks of the other stations, and both
draw the held-out hulls. Every frozen simulator variant gets one set per tier, built by
``vnoise.sim.make_batch`` with the seed ``3,000,000 + 1000 x (variant number) + (1 period
| 2 station)``, so the windows differ from the frozen validation sets, which took part in
choosing between candidates. A set stores the windows, the official target, the
background and added energies, and every window's identifiers (station, recorder, start
time, clip and hull), the same layout as the frozen sets of ``vnoise.eval``.

Metrics are those of the challenge (FACTS F-04): RMSE and 1 - RMSE of the share with
every window weighted equally, ROC AUC of the score. ``share_bins`` gives the declared
bins of the true share; ``calibration_curve`` and ``calibration_line`` compare predicted
and true shares.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise.sim import make_batch
from vnoise.sim.sources import Sources

SEED_BASE = 3_000_000
TIERS = ("period", "station")
SET_N = 2000
SHARE_BIN_EDGES = (0.1, 0.3, 0.6, 1.0)  # right ends of the bins of a positive share
SHARE_BIN_LABELS = ("0", "(0, 0.1]", "(0.1, 0.3]", "(0.3, 0.6]", "(0.6, 1]")
CALIBRATION_BINS = 10
META_PREFIX = "meta__"
_VARIANT_NUMBER = re.compile(r"^v([1-9])-")


def set_seed(variant_id: str, tier: str) -> int:
    """Seed of a controlled set: 3,000,000 + 1000 x (variant number) + (1 period | 2 station)."""
    match = _VARIANT_NUMBER.match(variant_id)
    if match is None:
        raise ValueError(f"variant id {variant_id!r} does not start with v<1-9>-")
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}, got {tier!r}")
    return SEED_BASE + 1000 * int(match.group(1)) + TIERS.index(tier) + 1


@dataclass
class ControlledSet:
    """Simulated windows of one variant and tier, with their components and identifiers."""

    variant: str
    tier: str
    seed: int
    X: np.ndarray  # float32 dB [n, 15, 25], NaN at missing cells
    y_share: np.ndarray  # float64 official target
    y_added: np.ndarray  # int8, 1 when observed energy was added
    background_db: np.ndarray  # float32 dB, NaN at missing cells
    added: np.ndarray  # float32 linear energy, NaN at missing cells
    meta: pd.DataFrame


def build_set(variant: str, tier: str, n: int = SET_N, *, sources: Sources) -> ControlledSet:
    """Simulate the controlled set of ``variant`` and ``tier`` from the given pools."""
    seed = set_seed(variant, tier)
    batch = make_batch(variant, n, tier, seed, components=True, sources=sources)
    assert batch.background is not None and batch.added is not None
    with np.errstate(divide="ignore", invalid="ignore"):
        background_db = (10.0 * np.log10(batch.background)).astype(np.float32)
    return ControlledSet(
        variant=variant,
        tier=tier,
        seed=seed,
        X=batch.X,
        y_share=batch.y_share,
        y_added=batch.y_added,
        background_db=background_db,
        added=batch.added.astype(np.float32),
        meta=batch.meta,
    )


def set_path(root: str | Path, variant: str, tier: str) -> Path:
    return Path(root) / f"{variant}__{tier}.npz"


def save_set(controlled_set: ControlledSet, root: str | Path) -> Path:
    """Write a set to ``<root>/<variant>__<tier>.npz`` and return the path."""
    arrays: dict[str, Any] = {
        "variant": np.array(controlled_set.variant),
        "tier": np.array(controlled_set.tier),
        "seed": np.array(controlled_set.seed, dtype=np.int64),
        "X": controlled_set.X,
        "y_share": controlled_set.y_share,
        "y_added": controlled_set.y_added,
        "background_db": controlled_set.background_db,
        "added": controlled_set.added,
        "meta_columns": np.array(list(controlled_set.meta.columns)),
    }
    for column in controlled_set.meta.columns:
        values = controlled_set.meta[column]
        if values.dtype == object or pd.api.types.is_string_dtype(values):
            arrays[META_PREFIX + column] = values.astype(str).to_numpy(dtype=str)
        else:
            arrays[META_PREFIX + column] = values.to_numpy()
    path = set_path(root, controlled_set.variant, controlled_set.tier)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **arrays)
    return path


def load_set(path: str | Path) -> ControlledSet:
    """Read a set written by ``save_set``."""
    with np.load(Path(path), allow_pickle=False) as data:
        columns = [str(name) for name in data["meta_columns"]]
        meta = pd.DataFrame({name: data[META_PREFIX + name] for name in columns})
        return ControlledSet(
            variant=str(data["variant"]),
            tier=str(data["tier"]),
            seed=int(data["seed"]),
            X=data["X"],
            y_share=data["y_share"],
            y_added=data["y_added"],
            background_db=data["background_db"],
            added=data["added"],
            meta=meta,
        )


def share_bins(y_share: Any) -> np.ndarray:
    """Label of the declared bin of every true share: ``0`` or one of four intervals closed
    on the right (D-036 item 10)."""
    y = np.asarray(y_share, dtype=np.float64)
    code = np.searchsorted(np.asarray(SHARE_BIN_EDGES), y, side="left")
    code = np.minimum(code, len(SHARE_BIN_EDGES) - 1) + 1
    code = np.where(y == 0.0, 0, code)
    return np.asarray(SHARE_BIN_LABELS, dtype=object)[code]


def scores(
    y_share: Any, y_added: Any, share_pred: Any, score_pred: Any, w: Any = None
) -> dict[str, float]:
    """RMSE, 1 - RMSE, ROC AUC and the mean error of a prediction, optionally weighted."""
    y = np.asarray(y_share, dtype=np.float64)
    pred = np.asarray(share_pred, dtype=np.float64)
    weights = np.ones(y.size) if w is None else np.asarray(w, dtype=np.float64)
    total = weights.sum()
    error = ev.rmse(y, pred, weights)
    mean_true = float(np.sum(weights * y) / total)
    mean_pred = float(np.sum(weights * pred) / total)
    return {
        "n": int(y.size),
        "rmse": error,
        "one_minus_rmse": 1.0 - error,
        "auc": ev.roc_auc(np.asarray(y_added).astype(bool), score_pred, weights),
        "mean_true": mean_true,
        "mean_pred": mean_pred,
        "bias": mean_pred - mean_true,
    }


def calibration_curve(
    y_share: Any, share_pred: Any, n_bins: int = CALIBRATION_BINS
) -> pd.DataFrame:
    """Mean true share against mean predicted share in quantile bins of the prediction.

    Cut points are observed prediction values, so equal predictions share a bin; an empty
    bin is left out. Columns: ``bin, n, pred_low, pred_high, mean_pred, mean_true``.
    """
    y = np.asarray(y_share, dtype=np.float64)
    pred = np.asarray(share_pred, dtype=np.float64)
    levels = np.arange(1, n_bins) / n_bins
    cuts = np.unique(np.quantile(pred, levels, method="lower"))
    code = np.searchsorted(cuts, pred, side="left")
    rows = []
    for number, value in enumerate(np.unique(code)):
        inside = code == value
        rows.append(
            {
                "bin": number,
                "n": int(inside.sum()),
                "pred_low": float(pred[inside].min()),
                "pred_high": float(pred[inside].max()),
                "mean_pred": float(pred[inside].mean()),
                "mean_true": float(y[inside].mean()),
            }
        )
    return pd.DataFrame(rows)


def calibration_line(y_share: Any, share_pred: Any, w: Any = None) -> tuple[float, float]:
    """Slope and intercept of the least-squares line of the true share on the predicted one
    (1 and 0 for a calibrated prediction), optionally weighted."""
    y = np.asarray(y_share, dtype=np.float64)
    pred = np.asarray(share_pred, dtype=np.float64)
    weights = np.ones(y.size) if w is None else np.asarray(w, dtype=np.float64)
    total = weights.sum()
    mean_pred = np.sum(weights * pred) / total
    mean_true = np.sum(weights * y) / total
    variance = np.sum(weights * (pred - mean_pred) ** 2)
    if variance <= 0.0:
        return (float("nan"), float("nan"))
    slope = float(np.sum(weights * (pred - mean_pred) * (y - mean_true)) / variance)
    return (slope, float(mean_true - slope * mean_pred))


def auc_scorer(y_added: Any, score_pred: Any) -> Callable[[Any], float]:
    """``scorer(w)``: weighted ROC AUC of a fixed score, for many weight vectors.

    The same value as ``vnoise.eval.roc_auc`` (ties count one half; NaN when a class has no
    weight), with the ranking of the scores done once instead of once per resample.
    """
    labels = np.asarray(y_added).astype(bool)
    values, inverse = np.unique(np.asarray(score_pred, dtype=np.float64), return_inverse=True)

    def scorer(w: Any = None) -> float:
        weights = np.ones(labels.size) if w is None else np.asarray(w, dtype=np.float64)
        positive = np.where(labels, weights, 0.0)
        negative = np.where(labels, 0.0, weights)
        total_positive, total_negative = positive.sum(), negative.sum()
        if total_positive <= 0.0 or total_negative <= 0.0:
            return float("nan")
        per_value = np.bincount(inverse, weights=negative, minlength=values.size)
        below = np.cumsum(per_value) - per_value
        credit = below[inverse] + 0.5 * per_value[inverse]
        return float(np.sum(positive * credit) / (total_positive * total_negative))

    return scorer


def largest_errors(y_share: Any, share_pred: Any, n: int = 10) -> np.ndarray:
    """Positions of the ``n`` largest absolute errors, largest first (ties: lowest position)."""
    error = np.abs(np.asarray(share_pred, dtype=np.float64) - np.asarray(y_share, dtype=np.float64))
    return np.argsort(-error, kind="stable")[: int(n)]


def largest_miss(y_share: Any, share_pred: Any) -> int:
    """Position of the largest under-estimate: the true share exceeds the prediction most."""
    shortfall = np.asarray(y_share, dtype=np.float64) - np.asarray(share_pred, dtype=np.float64)
    return int(np.argmax(shortfall))

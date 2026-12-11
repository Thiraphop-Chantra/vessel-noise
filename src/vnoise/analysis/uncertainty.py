"""Bootstrap weights that respect repeated observations (stage W1; FACTS F-38).

Windows are not independent draws. Simulated windows that share a background day or a
vessel hull, and real windows of the same day at a station, repeat part of the same
observation, so resampling single windows would give intervals that are too narrow. Both
schemes here resample whole clusters and return, for every resample, one weight per
window: how often the window is counted. A statistic's interval is the percentile
interval of its values over the resamples (``interval``).

``two_way_weights``
    Simulated windows: background clusters (station, recorder, export-clock day) and
    vessel hulls are drawn with replacement, and a window's weight is the product of its
    two draw counts (background count only for a window without an addition). This is the
    scheme of ``vnoise.eval.bootstrap``; with the same seed it draws the same resamples.
``day_weights``
    Real windows of one station: export-clock days are drawn with replacement and a
    window's weight is the draw count of its day (a block bootstrap with day-long blocks).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

BOOTSTRAP_B = 1000
BOOTSTRAP_SEED = 20261211
CONFIDENCE = 0.95


def _codes(values: Any, *, empty_is_none: bool = False) -> tuple[np.ndarray, int]:
    """Integer code of every value; with ``empty_is_none`` the empty string gets -1."""
    values = np.asarray(values).astype(str)
    uniques, codes = np.unique(values, return_inverse=True)
    if empty_is_none and "" in set(uniques.tolist()):
        empty = int(np.flatnonzero(uniques == "")[0])
        codes = np.where(codes == empty, -1, codes - (codes > empty))
        return codes, uniques.size - 1
    return codes, uniques.size


def two_way_weights(
    bg_cluster: Any, hull_cluster: Any, *, b: int = BOOTSTRAP_B, seed: int = BOOTSTRAP_SEED
) -> np.ndarray:
    """Weights ``[resamples, n]`` of the two-way cluster bootstrap (see the module docstring).

    A resample whose weights sum to zero is left out, as in ``vnoise.eval.bootstrap``.
    """
    bg, n_bg = _codes(bg_cluster)
    hull, n_hull = _codes(hull_cluster, empty_is_none=True)
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(int(b)):
        bg_count = np.bincount(rng.integers(0, n_bg, n_bg), minlength=n_bg).astype(np.float64)
        hull_count = (
            np.bincount(rng.integers(0, n_hull, n_hull), minlength=n_hull).astype(np.float64)
            if n_hull
            else np.zeros(0)
        )
        weight = bg_count[bg] * np.where(hull >= 0, hull_count[np.maximum(hull, 0)], 1.0)
        if weight.sum() > 0.0:
            rows.append(weight)
    return np.asarray(rows, dtype=np.float64).reshape(len(rows), bg.size)


def day_counts(
    day_cluster: Any, *, b: int = BOOTSTRAP_B, seed: int = BOOTSTRAP_SEED
) -> tuple[np.ndarray, np.ndarray]:
    """Draw counts ``[b, days]`` of the day-block bootstrap and every window's day code.

    Each resample draws as many days as there are, with replacement. A window's weight in
    resample ``r`` is ``counts[r, code]``.
    """
    day, n_days = _codes(day_cluster)
    rng = np.random.default_rng(seed)
    counts = np.empty((int(b), n_days), dtype=np.float64)
    for row in range(int(b)):
        counts[row] = np.bincount(rng.integers(0, n_days, n_days), minlength=n_days)
    return counts, day


def day_weights(
    day_cluster: Any, *, b: int = BOOTSTRAP_B, seed: int = BOOTSTRAP_SEED
) -> np.ndarray:
    """Weights ``[b, n]`` of the day-block bootstrap: each resample draws as many days as
    there are, with replacement; a window's weight is the draw count of its day."""
    counts, day = day_counts(day_cluster, b=b, seed=seed)
    return counts[:, day]


def percentile_interval(values: Any, confidence: float = CONFIDENCE) -> tuple[float, float]:
    """Percentile interval of the finite values (NaN, NaN when there is none)."""
    finite = np.asarray(values, dtype=np.float64)
    finite = finite[np.isfinite(finite)]
    if finite.size == 0:
        return (float("nan"), float("nan"))
    tail = 100.0 * (1.0 - confidence) / 2.0
    low, high = np.percentile(finite, [tail, 100.0 - tail])
    return (float(low), float(high))


def interval(
    statistic: Callable[[np.ndarray], float], weights: np.ndarray, confidence: float = CONFIDENCE
) -> tuple[float, float]:
    """Percentile interval of ``statistic(w)`` over the rows ``w`` of ``weights``.

    Rows whose weights sum to zero are skipped (a day resample of a group that holds none
    of the drawn days).
    """
    values = [statistic(w) for w in weights if w.sum() > 0.0]
    return percentile_interval(values, confidence)


def weighted_mean(values: Any, weights: Any) -> float:
    """Mean of ``values`` with every window counted ``weights`` times (NaN without weight)."""
    values = np.asarray(values, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    total = weights.sum()
    return float(np.sum(values * weights) / total) if total > 0.0 else float("nan")


def weighted_quantile(values: Any, q: float, weights: Any) -> float:
    """The smallest value whose cumulative weight reaches ``q`` of the total weight.

    With integer weights this is the ``inverted_cdf`` quantile of the sample in which every
    window is repeated ``weights`` times.
    """
    values = np.asarray(values, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    keep = weights > 0.0
    if not keep.any():
        return float("nan")
    order = np.argsort(values[keep], kind="stable")
    ordered, cumulative = values[keep][order], np.cumsum(weights[keep][order])
    position = int(np.searchsorted(cumulative, q * cumulative[-1] - 1e-12, side="left"))
    return float(ordered[min(position, ordered.size - 1)])

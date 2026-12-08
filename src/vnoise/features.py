"""Fixed per-window transformations of the 15 x 25 dB matrix (stage S2).

Every function here maps each window to numbers using only that window's own cells,
so the same code serves training (simulated windows) and inference: FACTS F-21 allows
fixed per-window transformations of the scored inputs. A blank cell is a missing
observation, never silence (F-01): it stays NaN in the tree features and becomes 0
with a mask in the network inputs.

``window_features``
    About 200 summary features per window for gradient-boosted trees.
``nn_inputs``
    Five channels per cell, two side values per window and the observed-cell mask
    for the network of ``vnoise.models.nn``.
``energy_weights``
    The share of the window's observed energy held by each cell (sum 1 per window).
    The official target is added energy over total energy on the same observed
    cells (F-02, F-28), so it equals the sum of (added fraction of a cell) x (cell
    weight); the network predicts the fractions and combines them with these weights.

Round 2 (DECISIONS D-023) adds level-free variants of both, so a model cannot rest on
the absolute level of a window or on the static shape of its spectrum, which the
released recorders do not fix for unseen stations (F-01, F-09):

``relative_window_features``
    The tree features without the 55 columns that carry an absolute level or a static
    spectral shape (``relative_feature_names``).
``nn_inputs_band_relative``
    Four channels per cell, each a level relative to the cell's own band over the
    window, and the observed fraction as the only side value: a constant offset per
    band, the whole window over, leaves them unchanged.

``nn_input_design`` and ``tree_feature_set`` name these choices for configurations and
saved models, so inference applies the transformation the model was trained with.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache

import numpy as np

from vnoise.reference import BAND_CENTRES_HZ, N_BANDS

N_MINUTES = 15
EXCESS_QUANTILES = (0.0, 0.1, 0.2, 0.3, 0.5, 0.7)
LEVEL_OFFSET_DB = 80.0  # network side input: (window median level - 80 dB) / 10
LEVEL_SCALE_DB = 10.0
NN_CHANNELS = ("level_vs_window", "level_vs_band_min", "level_vs_band_median",
               "minute_vs_window", "observed")  # fmt: skip
NN_SIDE = ("window_level", "observed_fraction")
_COHERENCE_CHUNK = 20_000


@contextmanager
def _quiet() -> Generator[None]:
    """Silence the warnings numpy gives for all-NaN slices (their result is NaN, as wanted)."""
    with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        yield


def _as_windows(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 3 or X.shape[1:] != (N_MINUTES, N_BANDS):
        raise ValueError(f"expected windows of shape [n, {N_MINUTES}, {N_BANDS}], got {X.shape}")
    return X


def _slope(y: np.ndarray, x: np.ndarray, axis: int) -> np.ndarray:
    """Least-squares slope of ``y`` against ``x`` along ``axis``, ignoring NaN entries.

    ``x`` broadcasts against ``y``; the slope is NaN where fewer than two points are finite.
    """
    finite = np.isfinite(y)
    weight = finite.astype(np.float64)
    count = weight.sum(axis=axis, keepdims=True)
    with _quiet():
        x_mean = (weight * x).sum(axis=axis, keepdims=True) / count
        y_mean = np.where(finite, y, 0.0).sum(axis=axis, keepdims=True) / count
        dx = np.where(finite, x - x_mean, 0.0)
        dy = np.where(finite, y - y_mean, 0.0)
        numerator = (dx * dy).sum(axis=axis)
        denominator = (dx * dx).sum(axis=axis)
        return np.where(denominator > 0.0, numerator / denominator, np.nan)


def _quantile_over_minutes(values: np.ndarray, q: float) -> np.ndarray:
    """``np.nanquantile(values, q, axis=1)`` (linear method) for ``[n, 15, 25]``, vectorised.

    numpy evaluates the NaN-aware quantile one slice at a time, which is far too slow
    for hundreds of thousands of windows; sorting puts NaN last, so the finite entries
    of each (window, band) come first and the quantile is read by index.
    """
    ordered = np.sort(values, axis=1)
    count = np.isfinite(values).sum(axis=1)
    position = q * np.maximum(count - 1, 0)
    below = np.floor(position).astype(np.int64)
    above = np.minimum(below + 1, np.maximum(count - 1, 0))
    low = np.take_along_axis(ordered, below[:, None, :], axis=1)[:, 0, :]
    high = np.take_along_axis(ordered, above[:, None, :], axis=1)[:, 0, :]
    weight = position - below
    with _quiet():
        value = np.where(
            weight >= 0.5, high - (high - low) * (1.0 - weight), low + (high - low) * weight
        )
    return np.where(count > 0, value, np.nan)


def excess_shares(X: np.ndarray, quantiles: tuple[float, ...] = EXCESS_QUANTILES) -> np.ndarray:
    """``vnoise.baselines.excess_energy_share`` for several quantiles at once, ``[n, len(q)]``.

    Same definition as the S1 baseline: per band the background is the q-quantile of the
    linear band energy over the window's observed minutes; the share is the energy above
    it over the total observed energy.
    """
    X = _as_windows(X)
    energy = 10.0 ** (X / 10.0)
    finite = np.isfinite(energy)
    total = np.where(finite, energy, 0.0).sum(axis=(1, 2))
    shares = []
    for q in quantiles:
        with _quiet():
            floor = np.nanmin(energy, axis=1) if q == 0.0 else _quantile_over_minutes(energy, q)
        floor = floor[:, None, :]
        excess = np.where(finite & np.isfinite(floor), np.maximum(energy - floor, 0.0), 0.0)
        above = excess.sum(axis=(1, 2))
        with _quiet():
            share = np.where(total > 0.0, above / total, 0.0)
        shares.append(np.clip(share, 0.0, 1.0))
    return np.stack(shares, axis=1)


def _minute_levels(X: np.ndarray) -> np.ndarray:
    """Level of each minute: 10 log10 of the mean linear energy over its observed bands."""
    with _quiet():
        return 10.0 * np.log10(np.nanmean(10.0 ** (X / 10.0), axis=2))


def _lag1(y: np.ndarray) -> np.ndarray:
    """Lag-1 autocorrelation of each row over consecutive finite pairs (NaN if undefined)."""
    with _quiet():
        centred = y - np.nanmean(y, axis=1, keepdims=True)
        pairs = centred[:, :-1] * centred[:, 1:]
        numerator = np.nansum(pairs, axis=1)
        denominator = np.nansum(centred**2, axis=1)
        valid = np.isfinite(pairs).any(axis=1) & (denominator > 0.0)
        return np.where(valid, numerator / denominator, np.nan)


def _pick_rows(X: np.ndarray, minute: np.ndarray) -> np.ndarray:
    """``X[i, minute[i], :]`` for every window (all NaN where ``minute`` is -1)."""
    picked = X[np.arange(X.shape[0]), np.maximum(minute, 0), :]
    return np.where((minute >= 0)[:, None], picked, np.nan)


def _arg(levels: np.ndarray, largest: bool) -> np.ndarray:
    filled = np.where(np.isfinite(levels), levels, -np.inf if largest else np.inf)
    index = filled.argmax(axis=1) if largest else filled.argmin(axis=1)
    return np.where(np.isfinite(levels).any(axis=1), index, -1)


def _coherence(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mean pairwise correlation of the band time series, and the first principal
    component's share of the band-centred variance (NaN when undefined)."""
    n = X.shape[0]
    mean_corr = np.full(n, np.nan)
    pc1 = np.full(n, np.nan)
    for start in range(0, n, _COHERENCE_CHUNK):
        block = X[start : start + _COHERENCE_CHUNK]
        with _quiet():
            centred = block - np.nanmean(block, axis=1, keepdims=True)
        centred = np.where(np.isfinite(centred), centred, 0.0)
        cov = np.einsum("ntb,ntc->nbc", centred, centred)
        var = np.einsum("nbb->nb", cov)
        active = var > 1e-12
        scale = np.where(active, 1.0 / np.sqrt(np.where(active, var, 1.0)), 0.0)
        corr = cov * scale[:, :, None] * scale[:, None, :]
        k = active.sum(axis=1).astype(np.float64)
        off_diagonal = corr.sum(axis=(1, 2)) - k
        with _quiet():
            mean_corr[start : start + block.shape[0]] = np.where(
                k >= 2, off_diagonal / (k * (k - 1.0)), np.nan
            )
            eigen = np.linalg.eigvalsh(cov)
            total = eigen.sum(axis=1)
            pc1[start : start + block.shape[0]] = np.where(
                total > 1e-12, eigen[:, -1] / total, np.nan
            )
    return mean_corr, pc1


def feature_names() -> list[str]:
    """Names of the columns of ``window_features``, in order."""
    names = ["n_observed", "missing_minutes", "missing_bands", "partial_minutes", "window_median"]
    names += [
        "minute_mean", "minute_std", "minute_max_minus_median", "minute_median_minus_min",
        "minute_range", "minute_argmax_position", "minute_slope", "minute_lag1",
    ]  # fmt: skip
    for stat in ("median", "max_minus_median", "median_minus_min", "std", "slope"):
        names += [f"band{b:02d}_{stat}" for b in range(N_BANDS)]
    names += [f"band{b:02d}_relative_median" for b in range(N_BANDS)]
    names += [f"band{b:02d}_loud_minus_quiet" for b in range(N_BANDS)]
    names += [f"excess_share_q{q:.1f}" for q in EXCESS_QUANTILES]
    names += ["spectral_slope_median", "spectral_slope_loudest", "spectral_slope_quietest"]
    names += ["band_coherence", "pc1_fraction"]
    return names


def window_features(X: np.ndarray) -> np.ndarray:
    """Summary features of each window, float32 ``[n, len(feature_names())]``, NaN allowed."""
    X = _as_windows(X)
    n = X.shape[0]
    observed = np.isfinite(X)
    minute_axis = np.arange(N_MINUTES, dtype=np.float64)
    log_centres = np.log10(BAND_CENTRES_HZ)
    columns: list[np.ndarray] = [
        observed.sum(axis=(1, 2)).astype(np.float64),
        (~observed.any(axis=2)).sum(axis=1).astype(np.float64),
        (~observed.any(axis=1)).sum(axis=1).astype(np.float64),
        (observed.any(axis=2) & ~observed.all(axis=2)).sum(axis=1).astype(np.float64),
    ]
    with _quiet():
        columns.append(np.nanmedian(X.reshape(n, -1), axis=1))
        minutes = _minute_levels(X)
        minute_median = np.nanmedian(minutes, axis=1)
        loud, quiet = _arg(minutes, largest=True), _arg(minutes, largest=False)
        columns += [
            np.nanmean(minutes, axis=1),
            np.nanstd(minutes, axis=1),
            np.nanmax(minutes, axis=1) - minute_median,
            minute_median - np.nanmin(minutes, axis=1),
            np.nanmax(minutes, axis=1) - np.nanmin(minutes, axis=1),
            np.where(loud >= 0, loud / (N_MINUTES - 1.0), np.nan),
            _slope(minutes, minute_axis[None, :], axis=1),
            _lag1(minutes),
        ]
        band_median = np.nanmedian(X, axis=1)
        band_max = np.nanmax(X, axis=1)
        band_min = np.nanmin(X, axis=1)
        per_band = [
            band_median,
            band_max - band_median,
            band_median - band_min,
            np.nanstd(X, axis=1),
            _slope(X, minute_axis[None, :, None], axis=1),
            band_median - np.nanmean(band_median, axis=1, keepdims=True),
            _pick_rows(X, loud) - _pick_rows(X, quiet),
        ]
    blocks = [np.stack(columns, axis=1), *per_band]
    blocks.append(excess_shares(X))
    blocks.append(
        np.stack(
            [
                _slope(band_median, log_centres[None, :], axis=1),
                _slope(_pick_rows(X, loud), log_centres[None, :], axis=1),
                _slope(_pick_rows(X, quiet), log_centres[None, :], axis=1),
            ],
            axis=1,
        )
    )
    blocks.append(np.stack(_coherence(X), axis=1))
    features = np.concatenate(blocks, axis=1)
    if features.shape[1] != len(feature_names()):
        raise AssertionError("feature count differs from feature_names()")
    return features.astype(np.float32)


def energy_weights(X: np.ndarray) -> np.ndarray:
    """Each observed cell's share of the window's linear energy, float32 ``[n, 15, 25]``.

    Zero at missing cells; every window with an observed cell sums to 1.
    """
    X = _as_windows(X)
    observed = np.isfinite(X)
    with _quiet():
        top = np.nanmax(X.reshape(X.shape[0], -1), axis=1)
    top = np.where(np.isfinite(top), top, 0.0)
    energy = np.where(
        observed, 10.0 ** ((np.where(observed, X, 0.0) - top[:, None, None]) / 10.0), 0.0
    )
    total = energy.sum(axis=(1, 2), keepdims=True)
    weights = np.divide(energy, total, out=np.zeros_like(energy), where=total > 0.0)
    return weights.astype(np.float32)


def nn_inputs(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Network inputs of each window: ``(cells, side, mask)``.

    ``cells`` float32 ``[n, 15, 25, 5]`` (channels in ``NN_CHANNELS``, levels in
    units of 10 dB): the level minus the window median, minus the band's quietest
    minute, minus the band's median minute; the minute's level minus the median
    minute level (same for every band of a minute); and the observed mask. Missing
    cells are 0 in every channel. ``side`` float32 ``[n, 2]``: (window median level
    - 80 dB) / 10 and the observed fraction of the 375 cells. ``mask`` float32
    ``[n, 15, 25]``: 1 at observed cells.
    """
    X = _as_windows(X)
    n = X.shape[0]
    observed = np.isfinite(X)
    with _quiet():
        window_median = np.nanmedian(X.reshape(n, -1), axis=1)
        band_min = np.nanmin(X, axis=1, keepdims=True)
        band_median = np.nanmedian(X, axis=1, keepdims=True)
        minutes = _minute_levels(X)
        minute_vs_window = minutes - np.nanmedian(minutes, axis=1, keepdims=True)
    channels = [
        X - window_median[:, None, None],
        X - band_min,
        X - band_median,
        np.broadcast_to(minute_vs_window[:, :, None], X.shape),
    ]
    stacked = np.stack([np.where(observed, c, 0.0) / LEVEL_SCALE_DB for c in channels], axis=-1)
    stacked = np.where(np.isfinite(stacked), stacked, 0.0)
    mask = observed.astype(np.float32)
    cells = np.concatenate([stacked.astype(np.float32), mask[..., None]], axis=-1)
    level = np.where(np.isfinite(window_median), window_median, LEVEL_OFFSET_DB)
    side = np.stack(
        [(level - LEVEL_OFFSET_DB) / LEVEL_SCALE_DB, observed.mean(axis=(1, 2))], axis=1
    ).astype(np.float32)
    return cells, side, mask


def cell_fractions(added: np.ndarray, mixture: np.ndarray) -> np.ndarray:
    """Training target of the network: added / mixture energy per observed cell, else 0.

    ``added`` and ``mixture`` are the linear components of ``make_batch(...,
    components=True)`` (NaN at missing cells). float32 ``[n, 15, 25]`` in [0, 1].
    """
    added = np.asarray(added, dtype=np.float64)
    mixture = np.asarray(mixture, dtype=np.float64)
    valid = np.isfinite(mixture) & np.isfinite(added) & (mixture > 0.0)
    fraction = np.divide(
        np.where(valid, added, 0.0), np.where(valid, mixture, 1.0), out=np.zeros_like(mixture)
    )
    return np.clip(fraction, 0.0, 1.0).astype(np.float32)


# --- round 2: level-free inputs (DECISIONS D-023) ------------------------------------------------

NN_BAND_RELATIVE_CHANNELS = ("level_vs_band_min", "level_vs_band_median", "minute_band_excess",
                             "observed")  # fmt: skip
NN_BAND_RELATIVE_SIDE = ("observed_fraction",)
DEFAULT_TREE_FEATURES = "vnoise.features.window_features"
RELATIVE_TREE_FEATURES = "vnoise.features.relative_window_features"


def _absolute_or_shape_columns() -> frozenset[str]:
    """Tree columns that hold an absolute level or the static shape of the spectrum."""
    names = {"window_median", "minute_mean"}
    names |= {f"band{b:02d}_median" for b in range(N_BANDS)}
    names |= {f"band{b:02d}_relative_median" for b in range(N_BANDS)}
    names |= {"spectral_slope_median", "spectral_slope_loudest", "spectral_slope_quietest"}
    return frozenset(names)


@cache
def _relative_columns() -> tuple[tuple[str, ...], tuple[int, ...]]:
    dropped = _absolute_or_shape_columns()
    names = feature_names()
    kept = tuple(name for name in names if name not in dropped)
    return kept, tuple(names.index(name) for name in kept)


def relative_feature_names() -> list[str]:
    """Names of the columns of ``relative_window_features``, in order."""
    return list(_relative_columns()[0])


def relative_window_features(X: np.ndarray) -> np.ndarray:
    """``window_features`` without absolute-level and static-spectral-shape columns.

    float32 ``[n, len(relative_feature_names())]``; every column is unchanged by a
    shift of the whole window's level.
    """
    return window_features(X)[:, list(_relative_columns()[1])]


def nn_inputs_band_relative(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Band-relative network inputs of each window: ``(cells, side, mask)``.

    ``cells`` float32 ``[n, 15, 25, 4]`` (channels in ``NN_BAND_RELATIVE_CHANNELS``,
    levels in units of 10 dB): the level minus the band's quietest minute, the level
    minus the band's median minute, the minute's mean of the latter over its observed
    bands (the same for every band of a minute), and the observed mask. Missing cells
    are 0 in every channel. ``side`` float32 ``[n, 1]``: the observed fraction of the
    375 cells. ``mask`` float32 ``[n, 15, 25]``: 1 at observed cells. Adding any
    constant per band to the whole window leaves all three unchanged.
    """
    X = _as_windows(X)
    observed = np.isfinite(X)
    with _quiet():
        band_min = np.nanmin(X, axis=1, keepdims=True)
        band_median = np.nanmedian(X, axis=1, keepdims=True)
        excess = X - band_median
        minute_excess = np.nanmean(excess, axis=2, keepdims=True)
    channels = [X - band_min, excess, np.broadcast_to(minute_excess, X.shape)]
    stacked = np.stack([np.where(observed, c, 0.0) / LEVEL_SCALE_DB for c in channels], axis=-1)
    stacked = np.where(np.isfinite(stacked), stacked, 0.0)
    mask = observed.astype(np.float32)
    cells = np.concatenate([stacked.astype(np.float32), mask[..., None]], axis=-1)
    side = observed.mean(axis=(1, 2))[:, None].astype(np.float32)
    return cells, side, mask


@dataclass(frozen=True)
class InputDesign:
    """A network input transformation and the sizes the network must have for it."""

    name: str
    function: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray, np.ndarray]]
    channels: tuple[str, ...]
    side: tuple[str, ...]


@dataclass(frozen=True)
class TreeFeatures:
    """A tree feature transformation and the names of its columns."""

    name: str
    function: Callable[[np.ndarray], np.ndarray]
    names: Callable[[], list[str]]


NN_INPUT_DESIGNS = {
    "standard": InputDesign("standard", nn_inputs, NN_CHANNELS, NN_SIDE),
    "band_relative": InputDesign(
        "band_relative", nn_inputs_band_relative, NN_BAND_RELATIVE_CHANNELS, NN_BAND_RELATIVE_SIDE
    ),
}
TREE_FEATURE_SETS = {
    DEFAULT_TREE_FEATURES: TreeFeatures(DEFAULT_TREE_FEATURES, window_features, feature_names),
    RELATIVE_TREE_FEATURES: TreeFeatures(
        RELATIVE_TREE_FEATURES, relative_window_features, relative_feature_names
    ),
}


def nn_input_design(name: str) -> InputDesign:
    """The network input design called ``name`` (``standard`` or ``band_relative``)."""
    if name not in NN_INPUT_DESIGNS:
        raise ValueError(f"unknown input design {name!r}; known: {sorted(NN_INPUT_DESIGNS)}")
    return NN_INPUT_DESIGNS[name]


def tree_feature_set(name: str) -> TreeFeatures:
    """The tree feature set called ``name`` (the dotted name of its function)."""
    if name not in TREE_FEATURE_SETS:
        raise ValueError(f"unknown feature set {name!r}; known: {sorted(TREE_FEATURE_SETS)}")
    return TREE_FEATURE_SETS[name]

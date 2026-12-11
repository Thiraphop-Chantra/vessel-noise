"""Controls: ablated inputs and perturbed additions (stage W1; FACTS F-35, D-036 item 10).

A set of simulated windows stores its background and its added energy, so a window can be
changed and its official target (``vnoise.sim.target.share``) computed again. Only
inference runs on the changed windows: nothing is trained or chosen with them.

Ablations of the inputs (what does the prediction rest on?)

``minute_shuffle``    the 15 minutes of each window in a random order (target unchanged)
``time_average``      every band replaced by its mean energy over the observed minutes: the
                      window keeps its spectrum and its total energy and loses every change
                      over time (target unchanged)
``low_bands_only``    the bands above 1 kHz blanked like missing cells; the target is the
                      share over the remaining cells, as the official definition counts
                      only observed cells (FACTS F-02)
``high_bands_only``   the bands up to 1 kHz blanked, likewise

Perturbed backgrounds and additions (the supplementary probe of stage S2 round 4,
DECISIONS D-033 item 10, moved here unchanged and now covered by tests)

``bg_minute_jitter_<s>``   the background of each minute scaled by its own Normal(0, s dB)
                           gain, the same in every band; the addition is untouched
``bg_cell_jitter_<s>``     the background of each cell scaled by its own Normal(0, s dB) gain
``flat_addition``          the addition replaced, band by band, by its mean over the observed
                           minutes: the same added energy in every minute, the clip's
                           spectrum kept
``flat_matched_addition``  the addition replaced by a constant multiple of the background's
                           median spectrum with the same total added energy: constant over
                           the window and shaped like the background, so it leaves no
                           contrast inside the window

``mask_cells`` blanks any set of cells and recomputes the target; the occlusion analysis of
``vnoise.analysis.interpret`` uses it.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np

from vnoise.reference import BAND_CENTRES_HZ
from vnoise.sim.target import added_present, share

PROBE_SEED = 20261211
# The order fixes each condition's random generator (``probe_rng``); do not reorder.
PROBE_CONDITIONS = (
    "none",
    "minute_shuffle",
    "bg_minute_jitter_1",
    "bg_minute_jitter_3",
    "bg_minute_jitter_6",
    "bg_cell_jitter_1",
    "bg_cell_jitter_3",
    "flat_addition",
    "flat_matched_addition",
)
ABLATIONS = ("none", "minute_shuffle", "time_average", "low_bands_only", "high_bands_only")
LOW_BAND_MAX_HZ = 1000.0
LOW_BANDS = BAND_CENTRES_HZ <= LOW_BAND_MAX_HZ * (1.0 + 1e-9)


def probe_rng(set_index: int, condition: str) -> np.random.Generator:
    """The generator of one probe condition on one set: ``[seed, set index, condition
    index]``, as in the round-4 probe."""
    return np.random.default_rng([PROBE_SEED, int(set_index), PROBE_CONDITIONS.index(condition)])


def levels(mixture: np.ndarray) -> np.ndarray:
    """dB levels on the 0.1 dB grid of the released export (float32, NaN stays NaN)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.round(10.0 * np.log10(mixture), 1).astype(np.float32)


def _components(windows: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Linear background and added energy and the observed mask of stored windows."""
    X = np.asarray(windows.X, dtype=np.float32)
    background = 10.0 ** (np.asarray(windows.background_db, dtype=np.float64) / 10.0)
    added = np.asarray(windows.added, dtype=np.float64)
    return background, added, np.isfinite(X)


def mask_cells(windows: Any, keep: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Blank the cells where ``keep`` is False and compute the target over the rest.

    ``keep`` broadcasts against ``[n, 15, 25]``. Returns ``(X, y_share, y_added)``; a
    window left without an observed cell has a NaN target.
    """
    X = np.asarray(windows.X, dtype=np.float32)
    background, added, observed = _components(windows)
    kept = observed & np.broadcast_to(np.asarray(keep, dtype=bool), X.shape)
    mixture = np.where(kept, background + np.where(kept, added, 0.0), np.nan)
    extra = np.where(kept, added, np.nan)
    y_share = np.asarray(share(extra, mixture), dtype=np.float64)
    y_added = np.asarray(added_present(extra, mixture)).astype(bool)
    return np.where(kept, X, np.nan).astype(np.float32), y_share, y_added


def perturb(
    windows: Any, condition: str, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(X, y_share, y_added)`` of stored windows under one condition.

    ``windows`` has the attributes ``X``, ``y_share``, ``y_added``, ``background_db`` and
    ``added`` (a frozen set of ``vnoise.eval`` or a controlled set). ``y_added`` is
    returned as booleans.
    """
    X = np.asarray(windows.X, dtype=np.float32)
    y = np.asarray(windows.y_share, dtype=np.float64)
    ya = np.asarray(windows.y_added).astype(bool)
    if condition == "none":
        return X, y, ya
    if condition == "minute_shuffle":
        order = np.argsort(rng.random((len(X), X.shape[1])), axis=1)
        return np.take_along_axis(X, order[:, :, None], axis=1), y, ya
    if condition == "low_bands_only":
        return mask_cells(windows, LOW_BANDS[None, None, :])
    if condition == "high_bands_only":
        return mask_cells(windows, ~LOW_BANDS[None, None, :])
    background, added, observed = _components(windows)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        if condition == "time_average":
            mixture = np.where(observed, background + added, np.nan)
            per_band = np.nanmean(mixture, axis=1, keepdims=True)
            flat = np.where(observed, np.broadcast_to(per_band, mixture.shape), np.nan)
            return levels(flat), y, ya
        if condition.startswith("bg_minute_jitter_"):
            sd = float(condition.rsplit("_", 1)[1])
            gain = 10.0 ** (rng.normal(0.0, sd, size=(len(X), X.shape[1], 1)) / 10.0)
            mixture = background * gain + added
        elif condition.startswith("bg_cell_jitter_"):
            sd = float(condition.rsplit("_", 1)[1])
            gain = 10.0 ** (rng.normal(0.0, sd, size=X.shape) / 10.0)
            mixture = background * gain + added
        elif condition == "flat_addition":
            seen = np.where(observed, added, np.nan)
            per_band = np.nan_to_num(np.nanmean(seen, axis=1, keepdims=True))
            added = np.where(observed, np.broadcast_to(per_band, seen.shape), np.nan)
            mixture = background + added
        elif condition == "flat_matched_addition":
            seen = np.where(observed, added, 0.0)
            spectrum = np.nan_to_num(
                np.nanmedian(np.where(observed, background, np.nan), axis=1, keepdims=True)
            )
            shape = np.where(observed, np.broadcast_to(spectrum, seen.shape), 0.0)
            total_added, total_shape = seen.sum(axis=(1, 2)), shape.sum(axis=(1, 2))
            scale = np.divide(
                total_added, total_shape, out=np.zeros_like(total_added), where=total_shape > 0
            )
            added = np.where(observed, shape * scale[:, None, None], np.nan)
            mixture = background + added
        else:
            raise ValueError(f"unknown condition {condition!r}")
    mixture = np.where(observed, mixture, np.nan)
    added = np.where(observed, added, np.nan)
    y_new = np.asarray(share(added, mixture), dtype=np.float64)
    ya_new = np.asarray(added_present(added, mixture)).astype(bool)
    return levels(mixture), y_new, ya_new

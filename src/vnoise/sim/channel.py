"""Relative acoustic channel: per-band gains applied to a passage reference (FACTS F-12).

F-12 says the relative acoustic channel was varied before mixing. The gains are
relative (in dB) because the reference's absolute gain is discarded anyway; the
shapes follow BRIEF §1 rows "Relative channel shape across the 25 bands" (low
frequency roll-off below a corner, broadband tilt, per-band ripple, slow drift) and
"Shallow-water low-frequency cutoff".

``none``  no change.
``mild``  tilt (dB per decade around 1 kHz) plus a smooth ripple, constant in time.
``wide``  tilt, ripple and a low-frequency roll-off; a second independent draw is
          approached linearly over the window by ``drift_fraction``.
"""

from __future__ import annotations

import numpy as np

from vnoise.reference import BAND_CENTRES_HZ
from vnoise.sim.passage import WINDOW_MINUTES, log_uniform
from vnoise.sim.variants import Channel, WideChannel

_LOG_F = np.log10(BAND_CENTRES_HZ / 1000.0)


def _smoothing_matrix(n: int) -> np.ndarray:
    """3-tap [0.25, 0.5, 0.25] smoothing of n bands, edge bands repeated, rows scaled to unit norm.

    With white Gaussian input, every band of the output then has a standard deviation
    of exactly 1, so ``ripple_db`` is the per-band standard deviation of the ripple.
    """
    matrix = np.zeros((n, n))
    for band in range(n):
        for offset, weight in ((-1, 0.25), (0, 0.5), (1, 0.25)):
            matrix[band, min(max(band + offset, 0), n - 1)] += weight
    return matrix / np.sqrt((matrix**2).sum(axis=1, keepdims=True))


_SMOOTH = _smoothing_matrix(BAND_CENTRES_HZ.size)


def _ripple(rng: np.random.Generator, size_db: float) -> np.ndarray:
    return size_db * (_SMOOTH @ rng.standard_normal(BAND_CENTRES_HZ.size))


def _tilt_and_ripple(rng: np.random.Generator, tilt: tuple[float, float], ripple: float):
    slope = rng.uniform(*tilt)
    return slope * _LOG_F + _ripple(rng, ripple)


def _wide_shape(rng: np.random.Generator, params: WideChannel) -> np.ndarray:
    gains = _tilt_and_ripple(rng, params.tilt_db_per_decade, params.ripple_db)
    depth = rng.uniform(*params.rolloff_depth_db)
    corner = log_uniform(rng, *params.rolloff_corner_hz)
    slope = rng.uniform(*params.rolloff_slope_db_per_decade)
    below = BAND_CENTRES_HZ < corner
    loss = np.minimum(depth, slope * np.log10(corner / BAND_CENTRES_HZ[below]))
    gains[below] -= loss
    return gains


def channel_gains_db(rng: np.random.Generator, mode: str, params: Channel) -> np.ndarray:
    """Per-minute, per-band gains in dB, shape ``[15, 25]``."""
    if mode == "none":
        return np.zeros((WINDOW_MINUTES, BAND_CENTRES_HZ.size))
    if mode == "mild":
        gains = _tilt_and_ripple(rng, params.mild.tilt_db_per_decade, params.mild.ripple_db)
        return np.tile(gains, (WINDOW_MINUTES, 1))
    if mode == "wide":
        start = _wide_shape(rng, params.wide)
        end = _wide_shape(rng, params.wide)
        fraction = np.arange(WINDOW_MINUTES)[:, None] / (WINDOW_MINUTES - 1)
        return start[None, :] + fraction * params.wide.drift_fraction * (end - start)[None, :]
    if mode == "relative":  # set B: its gains need the window's background (see below)
        return np.zeros((WINDOW_MINUTES, BAND_CENTRES_HZ.size))
    raise ValueError(f"unknown channel mode {mode!r}")


# --- set B: the background-relative channel (DECISIONS D-101, D-102, D-026) -------------------
#
# Hypothesis H-R of D-102: the relative acoustic channel of F-12 moves the spectral shape of
# the whole reference (passage and its own ambient) toward the shape of the real background
# it is mixed into. ``channel_gains_db`` above returns no gain for this mode and draws
# nothing; ``vnoise.sim.core._addition`` applies ``relative_channel_gains_db`` to the
# reference once the passage is built, because only there is the window's background known.

MINUTE_SEGMENTS = 30  # F-13: a minute is the linear mean of 30 two-second segments


def _level_db(power: np.ndarray) -> np.ndarray:
    """10 log10 of positive, finite powers; NaN where the power is not positive or finite."""
    power = np.asarray(power, dtype=np.float64)
    defined = np.isfinite(power) & (power > 0.0)
    level = np.full(power.shape, np.nan)
    level[defined] = 10.0 * np.log10(power[defined])
    return level


def background_spectrum_db(
    background: np.ndarray, observed: np.ndarray, quantile: float
) -> np.ndarray:
    """L_bg: per band, the ``quantile`` of the window's linear background over its observed
    minutes, in dB, shape ``[25]``; NaN for a band without an observed minute."""
    values = np.where(np.asarray(observed, dtype=bool), background, np.nan)
    power = np.full(values.shape[1], np.nan)
    seen = np.isfinite(values).any(axis=0)
    if seen.any():
        power[seen] = np.nanquantile(values[:, seen], quantile, axis=0)
    return _level_db(power)


def ambient_spectrum_db(segments: np.ndarray, quantile: float) -> np.ndarray:
    """L_amb: per band, the ``quantile`` of the clip's running one-minute means (every run of
    ``MINUTE_SEGMENTS`` consecutive 2-second segments; the whole clip when it is shorter),
    in dB, shape ``[25]``; NaN where that power is not positive."""
    segments = np.asarray(segments, dtype=np.float64)
    width = min(MINUTE_SEGMENTS, segments.shape[0])
    windows = np.lib.stride_tricks.sliding_window_view(segments, width, axis=0)
    return _level_db(np.quantile(windows.mean(axis=-1), quantile, axis=0))


def relative_gains_db(
    background_db: np.ndarray, ambient_db: np.ndarray, alpha: float, deviation_db: np.ndarray
) -> np.ndarray:
    """Per-band gains (dB, shape ``[25]``): alpha * (L_bg - L_amb) + deviation, minus its mean,
    so the mean gain is 0 dB (F-12: the absolute gain is discarded). A band where L_bg or L_amb
    is undefined takes the mean of the defined bands before the deviation is added."""
    ratio = np.asarray(background_db, dtype=np.float64) - np.asarray(ambient_db, dtype=np.float64)
    defined = np.isfinite(ratio)
    fill = ratio[defined].mean() if defined.any() else 0.0
    gains = alpha * np.where(defined, ratio, fill) + np.asarray(deviation_db, dtype=np.float64)
    return gains - gains.mean()


def relative_channel_gains_db(
    rng: np.random.Generator,
    params: Channel,
    background: np.ndarray,
    observed: np.ndarray,
    segments: np.ndarray,
) -> np.ndarray:
    """Per-minute gains ``[15, 25]`` of the background-relative channel for one window.

    ``background``: the window's linear background ``[15, 25]``; ``observed``: its observed
    cells; ``segments``: the clip's 2-second band powers. Draws alpha uniformly from
    ``params.relative.alpha``, then the mild deviation (tilt, then ripple), in that order.
    The gain is the same in every minute.
    """
    relative = params.relative
    if relative is None:
        raise ValueError("the relative channel needs a set-B variant (channel.relative)")
    alpha = float(rng.uniform(*relative.alpha))
    deviation = _tilt_and_ripple(rng, params.mild.tilt_db_per_decade, params.mild.ripple_db)
    gains = relative_gains_db(
        background_spectrum_db(background, observed, relative.quantile),
        ambient_spectrum_db(segments, relative.quantile),
        alpha,
        deviation,
    )
    return np.tile(gains, (WINDOW_MINUTES, 1))

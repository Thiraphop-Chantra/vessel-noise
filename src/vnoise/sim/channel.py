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
_SMOOTH = np.array([0.25, 0.5, 0.25])
# Standard deviation of white noise after the 3-tap smoothing: sqrt(0.25^2 + 0.5^2 + 0.25^2).
_SMOOTH_STD = float(np.sqrt(np.sum(_SMOOTH**2)))


def _ripple(rng: np.random.Generator, size_db: float) -> np.ndarray:
    noise = rng.standard_normal(BAND_CENTRES_HZ.size)
    padded = np.r_[noise[0], noise, noise[-1]]
    return size_db * np.convolve(padded, _SMOOTH, mode="valid") / _SMOOTH_STD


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
    raise ValueError(f"unknown channel mode {mode!r}")

"""Time course of one passage reference inside a 15-minute window (FACTS F-12, F-13, F-14).

The reference bank (I1) holds a clip's band power for every 2-second segment. A
window has 15 minutes x 30 segment slots = 450 slots. A passage is a sequence of
slot energies placed on that grid; each window minute is the linear mean of its 30
slots, the same rule as the reference conversion (F-13: a minute is the linear
mean of its 30 two-second segments). Slots outside the passage add nothing.

Time trajectories (F-12: "time trajectories ... were varied"; F-14: no fixed
passage duration):

``native`` / ``stretch``
    The clip's own segment sequence, resampled in time by a factor (1 for
    ``native``), optionally reversed, and placed at a random start so that it
    overlaps the window by a minimum time (partial passages allowed).
``envelope``
    A closest-point-of-approach (CPA) level curve over the whole window, from
    straight-line motion and spreading loss (BRIEF §1 rows "Range-time geometry
    around CPA", "Spreading exponent N" and "Aspect asymmetry"), applied to the
    clip's spectra with the clip's own slow level trend removed.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.special import expit

from vnoise.sim.variants import Envelope

SLOTS_PER_MINUTE = 30
WINDOW_MINUTES = 15
WINDOW_SLOTS = WINDOW_MINUTES * SLOTS_PER_MINUTE
N_BANDS = 25

# Segments of the moving average that removes a clip's own slow level trend (30 s).
_TREND_SEGMENTS = 15
# Steepness of the smooth step that applies the stern excess after the CPA.
_STERN_STEP = 4.0


def log_uniform(rng: np.random.Generator, low: float, high: float) -> float:
    """A draw that is uniform in log scale between ``low`` and ``high`` (both > 0)."""
    return float(np.exp(rng.uniform(np.log(low), np.log(high))))


def stretch_slots(seg: np.ndarray, factor: float) -> np.ndarray:
    """Resample a segment sequence in time by ``factor`` (> 1 slows the passage down).

    The output has ``max(1, round(n * factor))`` slots; slot ``j`` reads the input at
    position ``(j + 0.5) / factor - 0.5`` (clipped to the clip) by linear
    interpolation of energy. A factor of exactly 1 returns a copy.
    """
    seg = np.asarray(seg, dtype=np.float64)
    if factor <= 0:
        raise ValueError("the stretch factor must be positive")
    if factor == 1.0:
        return seg.copy()
    n = seg.shape[0]
    length = max(1, round(n * factor))
    position = np.clip((np.arange(length) + 0.5) / factor - 0.5, 0.0, n - 1)
    below = np.floor(position).astype(np.int64)
    above = np.minimum(below + 1, n - 1)
    weight = (position - below)[:, None]
    return seg[below] * (1.0 - weight) + seg[above] * weight


def start_slot_range(length: int, min_overlap_slots: int) -> tuple[int, int]:
    """Inclusive range of start slots that keep at least ``min_overlap_slots`` in the window.

    A passage shorter than the minimum overlap is kept entirely inside the window.
    """
    if length >= min_overlap_slots:
        return min_overlap_slots - length, WINDOW_SLOTS - min_overlap_slots
    return 0, WINDOW_SLOTS - length


def place(slots: np.ndarray, start: int) -> np.ndarray:
    """Window slot energies ``[450, bands]`` with the passage starting at slot ``start``."""
    slots = np.asarray(slots, dtype=np.float64)
    window = np.zeros((WINDOW_SLOTS, slots.shape[1]))
    first, last = max(start, 0), min(start + slots.shape[0], WINDOW_SLOTS)
    if first < last:
        window[first:last] = slots[first - start : last - start]
    return window


def to_minutes(window_slots: np.ndarray) -> np.ndarray:
    """Minute energies ``[15, bands]``: the linear mean of each minute's 30 slots (F-13)."""
    window_slots = np.asarray(window_slots, dtype=np.float64)
    if window_slots.shape[0] != WINDOW_SLOTS:
        raise ValueError(f"expected {WINDOW_SLOTS} slots, got {window_slots.shape[0]}")
    return window_slots.reshape(WINDOW_MINUTES, SLOTS_PER_MINUTE, -1).mean(axis=1)


def _flattened_cycle(seg: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """``WINDOW_SLOTS`` segments of the clip with its slow level trend removed.

    Each segment is divided by a 30-second moving average of the band-summed energy
    and multiplied by that average's mean, so spectral shape and short-term
    fluctuation stay while the clip's own passage curve goes. Segments are read in a
    forward-backward cycle (0, 1, ..., n-1, n-2, ..., 1) from a random phase.
    """
    seg = np.asarray(seg, dtype=np.float64)
    total = seg.sum(axis=1)
    trend = uniform_filter1d(total, size=min(_TREND_SEGMENTS, total.size), mode="nearest")
    trend = np.maximum(trend, np.finfo(np.float64).tiny)
    flat = seg / trend[:, None] * trend.mean()
    n = seg.shape[0]
    cycle = np.arange(n) if n < 3 else np.r_[np.arange(n), np.arange(n - 2, 0, -1)]
    phase = int(rng.integers(cycle.size))
    return flat[cycle[(phase + np.arange(WINDOW_SLOTS)) % cycle.size]]


def envelope_slots(
    seg: np.ndarray, rng: np.random.Generator, params: Envelope
) -> tuple[np.ndarray, dict]:
    """A CPA-shaped passage over the whole window; returns ``(slots[450, bands], info)``.

    Draws CPA distance d (log-uniform, km), speed v (m/s), spreading exponent N, CPA
    time t_cpa (minutes from the window start) and stern excess (dB). With
    tau = d / v, the level of slot k (centre t_k) relative to the CPA is
    ``(1 + ((t_k - t_cpa) / tau)^2)^(-N/20)``, i.e. intensity falling as range^(-N/10)
    for transmission loss N log10(range), times a smooth step of the stern excess
    after the CPA (stern aspect louder than bow aspect).
    """
    distance_km = log_uniform(rng, *params.cpa_distance_km)
    speed = rng.uniform(*params.speed_m_s)
    spreading = rng.uniform(*params.spreading_n)
    cpa_min = rng.uniform(*params.cpa_offset_min)
    stern_db = rng.uniform(*params.stern_excess_db)
    tau_min = 1000.0 * distance_km / speed / 60.0
    t = (np.arange(WINDOW_SLOTS) + 0.5) / SLOTS_PER_MINUTE
    rel = (t - cpa_min) / tau_min
    gain = (1.0 + rel**2) ** (-spreading / 20.0) * 10.0 ** (
        stern_db * expit(_STERN_STEP * rel) / 10
    )
    content = _flattened_cycle(seg, rng)
    info = {
        "cpa_offset_min": float(cpa_min),
        "tau_min": float(tau_min),
        "spreading_n": float(spreading),
        "stern_excess_db": float(stern_db),
        "cpa_distance_km": float(distance_km),
        "speed_m_s": float(speed),
    }
    return content * gain[:, None], info

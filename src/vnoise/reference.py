"""Reference conversion from audio to deci-decade band power (FACTS F-13, SPEC I1).

``minute_band_power`` below is copied character for character from the
challenge's starter notebook. It is the organisers' reference conversion and is
never edited here; ``tests/test_reference.py`` pins its text to the notebook
cell by SHA-256.

``segment_band_power`` is this project's sibling of that function. It returns
the same band power for every complete 2-second segment instead of the
30-segment minute means, so the reference bank can keep sub-minute resolution.
``minutes_from_segments`` averages complete groups of 30 segments, which
reproduces the reference output (tested to a relative difference of 1e-9).

Units follow the input: uncalibrated digital samples give uncalibrated
mean-square values, not acoustic pressure.
"""

from __future__ import annotations

import numpy as np

N_BANDS = 25
SEGMENT_SECONDS = 2
SEGMENTS_PER_MINUTE = 30

# Band k has centre 10^(1.5 + 0.1 k) Hz, k = 0..24, and covers
# [centre / 10^0.05, centre * 10^0.05): the base-10 third-octave (deci-decade) grid.
BAND_CENTRES_HZ = 10.0 ** (1.5 + 0.1 * np.arange(N_BANDS))

# Centre labels as they appear in the South African export columns (TOL_<label>)
# and, per FACTS F-06, in the feature names of the scored windows (mNN_TOL_<label>).
BAND_LABELS = (
    "31.6", "39.8", "50.1", "63.1", "79.4", "100", "125.9", "158.5", "199.5", "251.2",
    "316.2", "398.1", "501.2", "631", "794.3", "1000", "1258.9", "1584.9", "1995.3",
    "2511.9", "3162.3", "3981.1", "5011.9", "6309.6", "7943.3",
)  # fmt: skip


# ---------------------------------------------------------------------------
# VERBATIM COPY: do not edit, reformat or lint-fix the function below.
# Source: data/raw/zindi/maritime_starter_notebook.ipynb, code cell index 11
#         ("Optional: preparing features from external audio"), supplied by the
#         organisers of the Zindi French Embassy Underwater Vessel Noise
#         Challenge. SHA-256 of the cell text:
#         38241ef029c3605119f260678f6e518fcfc81d87110cabdf2ceed5dc6380dde3
# The notebook imports numpy as np in its first code cell; so does this module.
# ---------------------------------------------------------------------------
# fmt: off
def minute_band_power(samples, sample_rate_hz):
    """One-channel audio -> complete-minute mean-square values, shape (minutes, 25)."""
    from scipy.signal import periodogram

    samples = np.asarray(samples, dtype=np.float64)
    if samples.ndim != 1 or not np.isfinite(samples).all():
        raise ValueError("Use one channel with finite samples.")
    fs = float(sample_rate_hz)
    if not np.isfinite(fs) or fs <= 0 or not fs.is_integer():
        raise ValueError("Use the actual integer sample rate from the recording.")
    segment_size = int(2 * fs)
    minutes = samples.size // (30 * segment_size)
    if minutes == 0:
        raise ValueError("At least one complete minute is needed.")
    segments = samples[:minutes * 30 * segment_size].reshape(-1, segment_size)
    frequency, psd = periodogram(
        segments, fs=fs, window="hann", detrend="constant",
        return_onesided=True, scaling="density", axis=1,
    )
    centres = 10.0 ** (1.5 + 0.1 * np.arange(25))
    power = np.full((len(segments), 25), np.nan)
    df = frequency[1] - frequency[0]
    for band, centre in enumerate(centres):
        low, high = centre / 10**0.05, centre * 10**0.05
        bins = (frequency >= low) & (frequency < high)
        if high <= fs / 2 and bins.any():
            power[:, band] = psd[:, bins].sum(axis=1) * df
    return power.reshape(minutes, 30, 25).mean(axis=1)
# fmt: on
# ---------------------------------------------------------------------------
# End of verbatim copy.
# ---------------------------------------------------------------------------


def segment_band_power(samples, sample_rate_hz, *, chunk_segments: int = 150) -> np.ndarray:
    """One-channel audio -> band power of every complete 2 s segment, shape (n_seg, 25).

    Same steps as ``minute_band_power`` (same periodogram arguments, same band-bin
    rule, NaN for bands above Nyquist) without the final 30-segment average and
    without dropping the segments that lie beyond the last complete minute:
    ``n_seg = samples.size // int(2 * sample_rate_hz)``. Segments are processed
    ``chunk_segments`` at a time to bound memory; the result does not depend on it.
    """
    from scipy.signal import periodogram

    samples = np.asarray(samples, dtype=np.float64)
    if samples.ndim != 1 or not np.isfinite(samples).all():
        raise ValueError("Use one channel with finite samples.")
    fs = float(sample_rate_hz)
    if not np.isfinite(fs) or fs <= 0 or not fs.is_integer():
        raise ValueError("Use the actual integer sample rate from the recording.")
    segment_size = int(SEGMENT_SECONDS * fs)
    n_seg = samples.size // segment_size
    if n_seg == 0:
        raise ValueError("At least one complete 2-second segment is needed.")
    segments = samples[: n_seg * segment_size].reshape(n_seg, segment_size)
    power = np.full((n_seg, N_BANDS), np.nan)
    for first in range(0, n_seg, chunk_segments):
        block = segments[first : first + chunk_segments]
        frequency, psd = periodogram(
            block,
            fs=fs,
            window="hann",
            detrend="constant",
            return_onesided=True,
            scaling="density",
            axis=1,
        )
        df = frequency[1] - frequency[0]
        for band, centre in enumerate(BAND_CENTRES_HZ):
            low, high = centre / 10**0.05, centre * 10**0.05
            bins = (frequency >= low) & (frequency < high)
            if high <= fs / 2 and bins.any():
                power[first : first + len(block), band] = psd[:, bins].sum(axis=1) * df
    return power


def minutes_from_segments(segments: np.ndarray) -> np.ndarray:
    """Linear mean of each complete group of 30 segments, shape (n_seg // 30, 25)."""
    segments = np.asarray(segments, dtype=np.float64)
    minutes = segments.shape[0] // SEGMENTS_PER_MINUTE
    used = segments[: minutes * SEGMENTS_PER_MINUTE]
    return used.reshape(minutes, SEGMENTS_PER_MINUTE, segments.shape[1]).mean(axis=1)

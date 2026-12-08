"""Reference band conversion (S0 criterion C3, FACTS F-13, SPEC I1)."""

import hashlib
import inspect
import json

import numpy as np
import pytest
from conftest import require_path

from vnoise import reference
from vnoise.io import paths, vtuad

# SHA-256 of the text of cell index 11 of data/raw/zindi/maritime_starter_notebook.ipynb
# (the reference function), with surrounding blank lines normalised to one final newline.
NOTEBOOK_CELL_SHA256 = "38241ef029c3605119f260678f6e518fcfc81d87110cabdf2ceed5dc6380dde3"


def _normalise(text: str) -> str:
    return text.strip("\n") + "\n"


def test_tone_1khz_lands_in_1000hz_band():
    fs = 32000
    t = np.arange(60 * fs) / fs
    power = reference.minute_band_power(np.sin(2 * np.pi * 1000.0 * t), fs)
    assert power.shape == (1, 25)
    assert reference.BAND_LABELS[15] == "1000"
    assert power[0, 15] / np.nansum(power[0]) >= 0.99
    assert abs(power[0, 15] - 0.5) < 1e-6  # mean square of a unit sine


def test_reference_function_is_verbatim():
    source = _normalise(inspect.getsource(reference.minute_band_power))
    assert hashlib.sha256(source.encode()).hexdigest() == NOTEBOOK_CELL_SHA256


def test_reference_function_equals_notebook_cell_when_present():
    if not paths.STARTER_NOTEBOOK.is_file():
        pytest.skip("starter notebook not present")
    cell = json.loads(paths.STARTER_NOTEBOOK.read_text())["cells"][11]
    text = _normalise("".join(cell["source"]))
    assert hashlib.sha256(text.encode()).hexdigest() == NOTEBOOK_CELL_SHA256
    assert _normalise(inspect.getsource(reference.minute_band_power)) == text


@pytest.mark.parametrize(("fs", "first_nan_band"), [(32000, 25), (8000, 21)])
def test_segment_power_matches_reference_on_noise(fs, first_nan_band):
    samples = np.random.default_rng(20261208).standard_normal(197 * fs)
    segments = reference.segment_band_power(samples, fs)
    assert segments.shape == (98, 25)  # 197 s -> 98 complete 2 s segments
    assert segments.dtype == np.float64
    expected = reference.minute_band_power(samples, fs)
    minutes = reference.minutes_from_segments(segments)
    assert minutes.shape == expected.shape == (3, 25)
    assert np.array_equal(np.isnan(minutes), np.isnan(expected))
    assert np.isfinite(expected[:, :first_nan_band]).all()
    assert np.isnan(expected[:, first_nan_band:]).all()  # bands above Nyquist are NaN, not zero
    np.testing.assert_allclose(
        minutes[:, :first_nan_band], expected[:, :first_nan_band], rtol=1e-9, atol=0
    )


def test_segment_power_does_not_depend_on_chunking():
    samples = np.random.default_rng(7).standard_normal(130 * 8000)
    small = reference.segment_band_power(samples, 8000, chunk_segments=7)
    large = reference.segment_band_power(samples, 8000, chunk_segments=1000)
    assert small.shape == large.shape == (65, 25)
    np.testing.assert_allclose(small, large, rtol=1e-12, atol=0, equal_nan=True)


def test_minutes_from_segments_drops_the_incomplete_minute():
    segments = np.arange(65 * 25, dtype=float).reshape(65, 25)
    minutes = reference.minutes_from_segments(segments)
    assert minutes.shape == (2, 25)
    np.testing.assert_allclose(minutes[0], segments[:30].mean(axis=0))
    np.testing.assert_allclose(minutes[1], segments[30:60].mean(axis=0))
    assert reference.minutes_from_segments(segments[:29]).shape == (0, 25)


def test_band_labels_match_centres():
    assert reference.N_BANDS == 25
    assert len(reference.BAND_LABELS) == 25
    assert reference.BAND_CENTRES_HZ.shape == (25,)
    assert reference.BAND_LABELS[0] == "31.6"
    assert reference.BAND_LABELS[-1] == "7943.3"
    for label, centre in zip(reference.BAND_LABELS, reference.BAND_CENTRES_HZ, strict=True):
        assert abs(float(label) - centre) / centre < 0.005


@pytest.mark.parametrize(
    ("samples", "fs"),
    [
        (np.zeros((2, 64000)), 32000),  # two channels
        (np.array([0.0, np.nan] * 32000), 32000),  # non-finite samples
        (np.zeros(64000), 32000.5),  # non-integer sample rate
        (np.zeros(63999), 32000),  # shorter than one segment
    ],
    ids=["two-channels", "non-finite", "fractional-rate", "too-short"],
)
def test_segment_power_rejects_bad_input(samples, fs):
    with pytest.raises(ValueError):
        reference.segment_band_power(samples, fs)


def test_cache_minutes_match_reference_on_5_random_clips():
    # S0 criterion C3 (b): minute means from the bank equal the reference function on the audio.
    require_path(paths.VTUAD_BANK / "bank_index.parquet")
    index = vtuad.load_bank_index()
    rng = np.random.default_rng(20261208)
    picks = index.iloc[np.sort(rng.choice(len(index), size=5, replace=False))]
    for row in picks.itertuples():
        samples, sample_rate = vtuad.read_wav(paths.VTUAD_RAW / row.source_file)
        expected = reference.minute_band_power(samples, sample_rate)
        cached = reference.minutes_from_segments(vtuad.load_clip_segments(row.clip_id))
        assert cached.shape == expected.shape == (row.n_minutes, 25)
        assert np.isfinite(expected).all() and (expected > 0).all()
        worst = float((np.abs(cached - expected) / expected).max())
        assert worst <= 1e-9, (row.clip_id, worst)

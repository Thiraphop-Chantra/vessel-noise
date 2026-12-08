"""Passage time course and relative channel (FACTS F-12, F-13, F-14; BRIEF §1 values)."""

import numpy as np
from simconfig import config

from vnoise.reference import BAND_CENTRES_HZ
from vnoise.sim import channel, passage
from vnoise.sim.variants import parse_variant


def _segments(n=90, seed=0):
    return 10.0 ** np.random.default_rng(seed).uniform(-8.0, -5.0, size=(n, 25))


def _envelope(**pinned):
    values = {
        "cpa_distance_km": [1.0, 1.0],
        "speed_m_s": [5.0, 5.0],
        "spreading_n": [15.0, 15.0],
        "cpa_offset_min": [7.5, 7.5],
        "stern_excess_db": [0.0, 0.0],
    }
    values.update(pinned)
    return parse_variant(config(**{"trajectory.envelope": values}), source="t").trajectory.envelope


def _channel(**changes):
    return parse_variant(config(**changes), source="t").channel


# --- stretch, placement, minutes ---------------------------------------------------------------


def test_unit_stretch_is_identity():
    seg = _segments()
    out = passage.stretch_slots(seg, 1.0)
    assert np.array_equal(out, seg) and out is not seg


def test_stretch_length_and_mean_energy():
    seg = _segments()
    for factor, length in ((2.0, 180), (0.5, 45), (3.0, 270)):
        out = passage.stretch_slots(seg, factor)
        assert out.shape == (length, 25)
        assert abs(out.mean() / seg.mean() - 1.0) < 0.05
        assert np.all(out > 0)


def test_place_and_minutes_use_linear_mean():
    window = passage.place(np.ones((30, 25)), 15)
    assert window.shape == (passage.WINDOW_SLOTS, 25)
    minutes = passage.to_minutes(window)
    assert minutes.shape == (15, 25)
    np.testing.assert_array_equal(minutes[0], 0.5)
    np.testing.assert_array_equal(minutes[1], 0.5)
    assert not minutes[2:].any()


def test_place_keeps_only_the_part_inside_the_window():
    slots = np.arange(1000, dtype=float)[:, None] * np.ones((1, 25))
    window = passage.place(slots, -300)
    np.testing.assert_array_equal(window[:, 0], np.arange(300, 750, dtype=float))
    tail = passage.place(slots, 440)
    assert np.array_equal(tail[440:, 0], np.arange(10, dtype=float)) and not tail[:440].any()


def test_start_range_guarantees_overlap():
    for length in (30, 90, 450, 1110):
        low, high = passage.start_slot_range(length, 30)
        for start in (low, high, (low + high) // 2):
            inside = min(start + length, passage.WINDOW_SLOTS) - max(start, 0)
            assert inside >= 30
        assert low == 30 - length and high == passage.WINDOW_SLOTS - 30


def test_short_passage_stays_inside():
    assert passage.start_slot_range(20, 30) == (0, passage.WINDOW_SLOTS - 20)


# --- envelope -----------------------------------------------------------------------------------


def test_envelope_peaks_at_cpa_and_is_positive():
    slots, info = passage.envelope_slots(np.ones((90, 25)), np.random.default_rng(3), _envelope())
    assert slots.shape == (passage.WINDOW_SLOTS, 25) and np.all(slots > 0)
    assert int(np.argmax(slots[:, 0])) in (224, 225)  # slot centres 7.483 and 7.517 min
    assert abs(info["tau_min"] - 1000.0 / 5.0 / 60.0) < 1e-12
    assert info["cpa_offset_min"] == 7.5 and info["spreading_n"] == 15.0


def test_envelope_symmetric_without_stern_excess():
    slots, _ = passage.envelope_slots(np.ones((90, 25)), np.random.default_rng(3), _envelope())
    np.testing.assert_allclose(slots[224::-1, 0], slots[225:450, 0], rtol=1e-12)


def test_stern_excess_raises_levels_after_cpa():
    params = _envelope(stern_excess_db=[10.0, 10.0])
    slots, _ = passage.envelope_slots(np.ones((90, 25)), np.random.default_rng(3), params)
    before, after = slots[224::-1, 0], slots[225:450, 0]
    assert np.all(after > before)
    assert 9.0 < 10 * np.log10(after[-1] / before[-1]) <= 10.0 + 1e-9


def test_envelope_follows_spreading_law():
    slots, info = passage.envelope_slots(np.ones((90, 25)), np.random.default_rng(3), _envelope())
    t = (np.arange(passage.WINDOW_SLOTS) + 0.5) / passage.SLOTS_PER_MINUTE
    expected = (1.0 + ((t - 7.5) / info["tau_min"]) ** 2) ** (-15.0 / 20.0)
    np.testing.assert_allclose(
        slots[:, 3] / slots[:, 3].max(), expected / expected.max(), rtol=1e-9
    )


def test_envelope_keeps_the_spectral_shape_of_the_clip():
    shape = 10.0 ** np.linspace(-6, -8, 25)
    seg = np.tile(shape, (60, 1)) * np.linspace(1, 50, 60)[:, None]  # rising passage in the clip
    slots, _ = passage.envelope_slots(seg, np.random.default_rng(1), _envelope())
    ratios = slots / slots[:, :1]
    np.testing.assert_allclose(ratios, np.tile(shape / shape[0], (450, 1)), rtol=1e-9)


# --- channel ----------------------------------------------------------------------------------


def test_channel_none_is_zero():
    gains = channel.channel_gains_db(np.random.default_rng(0), "none", _channel())
    assert gains.shape == (15, 25) and not gains.any()


def test_mild_channel_is_a_bounded_tilt_without_ripple():
    params = _channel(**{"channel.mild": {"tilt_db_per_decade": [-3.0, 3.0], "ripple_db": 0.0}})
    x = np.log10(BAND_CENTRES_HZ / 1000.0)
    for seed in range(20):
        gains = channel.channel_gains_db(np.random.default_rng(seed), "mild", params)
        assert np.all(gains == gains[0])  # constant over minutes
        slope = np.polyfit(x, gains[0], 1)[0]
        assert -3.0 - 1e-9 <= slope <= 3.0 + 1e-9
        np.testing.assert_allclose(gains[0], slope * x, atol=1e-9)


def test_mild_ripple_has_the_requested_size():
    params = _channel()
    gains = np.stack(
        [
            channel.channel_gains_db(np.random.default_rng(seed), "mild", params)[0]
            for seed in range(400)
        ]
    )
    x = np.log10(BAND_CENTRES_HZ / 1000.0)
    residual = gains - np.array([np.polyval(np.polyfit(x, g, 1), x) for g in gains])
    assert 0.5 < residual[:, 3:-3].std() < 1.2


def test_wide_rolloff_only_below_corner():
    wide = {
        "tilt_db_per_decade": [0.0, 0.0],
        "ripple_db": 0.0,
        "rolloff_depth_db": [0.0, 30.0],
        "rolloff_corner_hz": [110.0, 110.0],  # between the 100 and 125.9 Hz bands
        "rolloff_slope_db_per_decade": [20.0, 60.0],
        "drift_fraction": 0.0,
    }
    params = _channel(**{"channel.wide": wide})
    for seed in range(20):
        gains = channel.channel_gains_db(np.random.default_rng(seed), "wide", params)[0]
        above = BAND_CENTRES_HZ > 110.0
        assert not gains[above].any()
        assert np.all(gains[~above] <= 0.0) and np.all(gains[~above] >= -30.0)
        assert np.all(np.diff(gains[~above]) >= 0.0)  # deeper towards low frequencies


def test_drift_changes_last_minute_only_when_enabled():
    still = _channel(**{"channel.wide.drift_fraction": 0.0})
    gains = channel.channel_gains_db(np.random.default_rng(5), "wide", still)
    assert np.all(gains == gains[0])
    moving = _channel(**{"channel.wide.drift_fraction": 0.5})
    gains = channel.channel_gains_db(np.random.default_rng(5), "wide", moving)
    assert not np.allclose(gains[0], gains[14])
    np.testing.assert_allclose(gains[7] - gains[0], (gains[14] - gains[0]) * 0.5, atol=1e-9)


def test_ripple_has_the_requested_size_in_every_band():
    params = _channel(**{"channel.mild": {"tilt_db_per_decade": [0.0, 0.0], "ripple_db": 1.0}})
    gains = np.stack(
        [channel.channel_gains_db(np.random.default_rng(s), "mild", params)[0] for s in range(3000)]
    )
    np.testing.assert_allclose(gains.std(axis=0), 1.0, atol=0.06)  # edge bands included

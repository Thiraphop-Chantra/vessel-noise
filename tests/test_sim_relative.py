"""Background-relative channel of set B (stage S1b criterion C2; DECISIONS D-102, D-026).

Per window, the gain of band k (dB) is alpha * (L_bg[k] - L_amb[k]) + d[k], minus its
mean over the 25 bands. L_bg is the q-quantile of the window's linear background over
its observed minutes; L_amb is the q-quantile of the clip's running one-minute (30
segment) means. Expectations below are computed by hand or with an independent
implementation, never with the functions under test.
"""

import numpy as np
import pytest
from simconfig import config, fake_sources

from vnoise.sim import channel, make_batch
from vnoise.sim.variants import parse_variant

RELATIVE = {"alpha": [0.0, 1.0], "quantile": 0.05}
NO_DEVIATION = {"tilt_db_per_decade": [0.0, 0.0], "ripple_db": 0.0}


def _fixed(alpha):
    """Changes that fix alpha and remove the mild deviation."""
    relative = {"alpha": [alpha, alpha], "quantile": 0.05}
    return {"channel.relative": relative, "channel.mild": NO_DEVIATION}


N_BANDS = 25


def _b_variant(**changes):
    data = config(
        **{"channel.modes": {"relative": 1.0}, "channel.relative": dict(RELATIVE), **changes}
    )
    return parse_variant(data, source="test", set_b=True)


@pytest.fixture(scope="module")
def fake():
    return fake_sources()


def _batch(variant, n, seed, fake, **kw):
    return make_batch(variant, n, "train", seed, sources=fake[0], **kw)


def _ambient_by_hand(segments, q):
    """Independent L_amb: running 30-segment means through cumulative sums."""
    seg = np.asarray(segments, dtype=np.float64)
    width = min(30, seg.shape[0])
    cumulative = np.vstack([np.zeros(seg.shape[1]), np.cumsum(seg, axis=0)])
    means = (cumulative[width:] - cumulative[:-width]) / width
    return 10.0 * np.log10(np.quantile(means, q, axis=0))


def _background_by_hand(background, observed, q):
    values = np.where(observed, background, np.nan)
    return 10.0 * np.log10(np.nanquantile(values, q, axis=0))


# --- the gain itself ---------------------------------------------------------------------------


def test_alpha_zero_without_deviation_changes_nothing():
    rng = np.random.default_rng(0)
    background_db, ambient_db = rng.uniform(50, 100, N_BANDS), rng.uniform(-90, -60, N_BANDS)
    assert np.all(channel.relative_gains_db(background_db, ambient_db, 0.0, np.zeros(N_BANDS)) == 0)
    params = _b_variant(**_fixed(0.0)).channel
    background = 10.0 ** rng.uniform(5, 10, (15, N_BANDS))
    segments = 10.0 ** rng.uniform(-8, -5, (120, N_BANDS))
    observed = np.ones((15, N_BANDS), dtype=bool)
    drawn = channel.relative_channel_gains_db(rng, params, background, observed, segments)
    assert drawn.shape == (15, N_BANDS) and np.all(drawn == 0)


def test_alpha_one_without_deviation_matches_background_shape():
    rng = np.random.default_rng(2)
    background = 10.0 ** rng.uniform(4, 9, (15, N_BANDS))
    observed = rng.random((15, N_BANDS)) > 0.2
    assert observed.any(axis=0).all()
    segments = 10.0 ** rng.uniform(-8, -5, (300, N_BANDS)) * np.linspace(1, 50, N_BANDS)
    background_db = channel.background_spectrum_db(background, observed, 0.05)
    ambient_db = channel.ambient_spectrum_db(segments, 0.05)
    gains = channel.relative_gains_db(background_db, ambient_db, 1.0, np.zeros(N_BANDS))
    after = _ambient_by_hand(segments * 10.0 ** (gains / 10.0), 0.05)
    target = _background_by_hand(background, observed, 0.05)
    assert np.max(np.abs((after - after.mean()) - (target - target.mean()))) <= 0.01


def test_gains_have_zero_mean_db():
    rng = np.random.default_rng(3)
    for _ in range(5):
        gains = channel.relative_gains_db(
            rng.uniform(40, 110, N_BANDS),
            rng.uniform(-100, -50, N_BANDS),
            rng.uniform(),
            rng.normal(0.0, 3.0, N_BANDS),
        )
        assert abs(gains.mean()) <= 1e-12
    params = _b_variant().channel
    drawn = channel.relative_channel_gains_db(
        rng,
        params,
        10.0 ** rng.uniform(5, 10, (15, N_BANDS)),
        np.ones((15, N_BANDS), dtype=bool),
        10.0 ** rng.uniform(-8, -5, (90, N_BANDS)),
    )
    assert np.all(np.abs(drawn.mean(axis=1)) <= 1e-12)
    assert np.all(drawn == drawn[0])  # the same gain in every minute


def test_undefined_bands_are_neutral():
    background_db = np.full(N_BANDS, 60.0)
    background_db[20:] = np.nan  # no observed minute in the top five bands
    ambient_db = np.linspace(-80.0, -70.0, N_BANDS)
    ambient_db[3] = np.nan  # a band whose clip power is not positive
    gains = channel.relative_gains_db(background_db, ambient_db, 1.0, np.zeros(N_BANDS))
    defined = np.r_[0:3, 4:20]
    ratio = 60.0 - ambient_db[defined]
    np.testing.assert_allclose(gains[defined], ratio - ratio.mean(), atol=1e-12)
    np.testing.assert_allclose(gains[[3, 20, 21, 22, 23, 24]], 0.0, atol=1e-12)


# --- the two spectra ---------------------------------------------------------------------------


def test_background_spectrum_ignores_unobserved_cells():
    background = np.ones((15, N_BANDS))
    background[:, 0] = np.arange(1.0, 16.0)  # minute m holds m + 1
    background[0, 2] = 1e-9  # quiet, but not observed
    observed = np.ones((15, N_BANDS), dtype=bool)
    observed[:3, 0] = False  # the minutes holding 1, 2 and 3
    observed[0, 2] = False
    observed[:, 1] = False  # band 1 is never observed
    level = channel.background_spectrum_db(background, observed, 0.0)  # q = 0: the minimum
    assert level[0] == pytest.approx(10.0 * np.log10(4.0))
    assert np.isnan(level[1])
    assert level[2] == pytest.approx(0.0)


def test_ambient_spectrum_uses_one_minute_running_means():
    alternating = np.ones((60, N_BANDS))
    alternating[1::2, 0] = 3.0  # 1, 3, 1, 3, ...: every 30-segment mean is 2
    level = channel.ambient_spectrum_db(alternating, 0.05)
    assert level[0] == pytest.approx(10.0 * np.log10(2.0))  # raw 2-s segments would give 0 dB
    assert level[1] == pytest.approx(0.0)
    step = np.ones((60, N_BANDS))
    step[30:] = 3.0  # running means rise from 1 to 3
    assert channel.ambient_spectrum_db(step, 0.0)[0] == pytest.approx(0.0)
    assert channel.ambient_spectrum_db(step, 1.0)[0] == pytest.approx(10.0 * np.log10(3.0))


def test_ambient_guards_non_positive_and_short_clips():
    segments = np.full((10, N_BANDS), 2.0)  # shorter than one minute: one mean of the whole clip
    segments[:, 3] = 0.0
    level = channel.ambient_spectrum_db(segments, 0.05)
    assert np.isnan(level[3])
    np.testing.assert_allclose(np.delete(level, 3), 10.0 * np.log10(2.0))


def test_relative_mode_in_channel_gains_db_draws_nothing():
    rng = np.random.default_rng(5)
    state = rng.bit_generator.state
    gains = channel.channel_gains_db(rng, "relative", _b_variant().channel)
    assert gains.shape == (15, N_BANDS) and not gains.any()
    assert rng.bit_generator.state == state


# --- windows of a set-B variant ------------------------------------------------------------------


def test_relative_mixture_energy_is_background_plus_addition(fake):  # C2
    b = _batch(_b_variant(), 64, 7, fake, components=True)
    observed = np.isfinite(b.mixture)
    added = b.meta["added"].to_numpy()
    assert added.any() and set(b.meta.loc[added, "channel"]) == {"relative"}
    relative = np.abs(b.mixture - (b.background + b.added))[observed] / b.mixture[observed]
    assert relative.max() <= 1e-9
    assert np.array_equal(np.isfinite(b.X), observed)


def test_relative_same_seed_same_arrays(fake):  # C2
    first, second = _batch(_b_variant(), 50, 11, fake), _batch(_b_variant(), 50, 11, fake)
    assert np.array_equal(first.X, second.X, equal_nan=True)
    assert np.array_equal(first.y_share, second.y_share)
    assert np.array_equal(first.y_added, second.y_added)
    assert first.meta.equals(second.meta)
    assert not np.array_equal(first.X, _batch(_b_variant(), 50, 12, fake).X, equal_nan=True)


def test_relative_shape_and_share_range(fake):  # C2
    b = _batch(_b_variant(), 80, 3, fake)
    assert b.X.shape == (80, 15, 25) and b.X.dtype == np.float32
    assert np.all((b.y_share >= 0.0) & (b.y_share <= 1.0))
    assert b.y_added.dtype == np.int8 and np.array_equal(b.y_share > 0, b.y_added == 1)


def test_relative_handles_bands_without_observed_minutes(fake):
    top_bands = {"missing.synthetic_prob": 1.0, "missing.patterns": {"top_bands": 1.0}}
    b = _batch(_b_variant(**top_bands), 60, 4, fake, components=True)
    assert (b.meta["missing"] == "top_bands").any()
    observed = np.isfinite(b.mixture)
    assert np.array_equal(np.isfinite(b.X), observed)
    assert np.all(np.isfinite(b.y_share)) and np.all((b.y_share >= 0) & (b.y_share <= 1))


def test_batch_applies_the_relative_gains(fake, monkeypatch):
    variant = _b_variant(**_fixed(1.0))
    real = _batch(variant, 40, 11, fake, components=True)
    monkeypatch.setattr(channel, "relative_gains_db", lambda *args: np.zeros(N_BANDS))
    flat = _batch(variant, 40, 11, fake, components=True)
    segments = fake[0].references.segments
    windows = np.flatnonzero(real.meta["added"].to_numpy())
    assert windows.size >= 10
    for i in windows:
        observed = np.isfinite(real.background[i])
        cells = observed & (flat.added[i] > 0)
        bands = [k for k in range(N_BANDS) if cells[:, k].any()]
        got = np.array([np.log10(real.added[i][cells[:, k], k] / flat.added[i][cells[:, k], k])
                        .mean() * 10.0 for k in bands])  # fmt: skip
        expected = (
            _background_by_hand(real.background[i], observed, 0.05)
            - _ambient_by_hand(segments[real.meta["clip_id"].iloc[i]], 0.05)
        )[bands]
        assert np.max(np.abs((got - got.mean()) - (expected - expected.mean()))) <= 0.01


def test_mixed_set_b_variant_draws_all_four_channels(fake):
    four = {"none": 1.0, "mild": 1.0, "wide": 1.0, "relative": 1.0}
    b = _batch(_b_variant(**{"channel.modes": four}), 200, 13, fake)
    added = b.meta["added"].to_numpy()
    assert set(b.meta.loc[added, "channel"]) == {"none", "mild", "wide", "relative"}

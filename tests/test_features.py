"""Per-window transformations of stage S2 (vnoise.features)."""

import numpy as np
import pytest
from simconfig import config, fake_sources

from vnoise import baselines, features
from vnoise.sim import make_batch
from vnoise.sim.variants import parse_variant


def _windows(n=6, seed=0):
    rng = np.random.default_rng(seed)
    X = np.round(rng.uniform(60.0, 100.0, size=(n, 15, 25)), 1).astype(np.float32)
    X[1, 3, :] = np.nan  # one missing minute
    X[2, :, 24] = np.nan  # one band missing in every minute
    X[3, rng.random((15, 25)) < 0.1] = np.nan  # scattered cells
    return X


def _batch(n=40, seed=3, **changes):
    sources, _ = fake_sources()
    spec = parse_variant(config(**changes), source="test")
    return make_batch(spec, n, "train", seed, components=True, sources=sources)


def test_window_features_shape_names_and_dtype():
    F = features.window_features(_windows())
    assert F.shape == (6, len(features.feature_names()))
    assert F.dtype == np.float32
    assert len(set(features.feature_names())) == F.shape[1]


def test_missingness_counts():
    F = features.window_features(_windows())
    names = features.feature_names()
    col = {name: F[:, names.index(name)] for name in names}
    assert col["n_observed"][0] == 375
    assert col["missing_minutes"][1] == 1 and col["n_observed"][1] == 350
    assert col["missing_bands"][2] == 1 and col["n_observed"][2] == 360
    assert col["partial_minutes"][3] > 0


def test_excess_share_columns_equal_the_s1_baseline():
    X = _windows()
    F = features.window_features(X)
    names = features.feature_names()
    for q in features.EXCESS_QUANTILES:
        expected = baselines.excess_energy_share(X, q)
        got = F[:, names.index(f"excess_share_q{q:.1f}")]
        np.testing.assert_allclose(got, expected, rtol=1e-6, atol=1e-7)


def test_features_of_an_all_missing_band_are_nan_not_errors():
    F = features.window_features(_windows())
    names = features.feature_names()
    assert np.isnan(F[2, names.index("band24_median")])
    assert np.isfinite(F[0, names.index("band24_median")])


def test_rejects_wrong_shapes():
    with pytest.raises(ValueError):
        features.window_features(np.zeros((2, 14, 25)))


def test_energy_weights_sum_to_one_and_ignore_a_global_shift():
    X = _windows()
    w = features.energy_weights(X)
    np.testing.assert_allclose(w.sum(axis=(1, 2)), 1.0, rtol=1e-5)
    assert (w[~np.isfinite(X)] == 0.0).all()
    np.testing.assert_allclose(features.energy_weights(X + 7.5), w, rtol=1e-5, atol=1e-9)


def test_nn_inputs_mask_zeros_and_relative_channels():
    X = _windows()
    cells, side, mask = features.nn_inputs(X)
    assert cells.shape == (6, 15, 25, len(features.NN_CHANNELS)) and cells.dtype == np.float32
    assert side.shape == (6, len(features.NN_SIDE))
    np.testing.assert_array_equal(mask, np.isfinite(X).astype(np.float32))
    np.testing.assert_array_equal(cells[..., -1], mask)
    assert (cells[~np.isfinite(X)] == 0.0).all()
    shifted, side_shifted, _ = features.nn_inputs(X + 5.0)
    np.testing.assert_allclose(shifted, cells, atol=1e-5)  # every channel is relative
    np.testing.assert_allclose(side_shifted[:, 0] - side[:, 0], 0.5, atol=1e-5)
    np.testing.assert_allclose(side[:, 1], np.isfinite(X).mean(axis=(1, 2)), atol=1e-6)


def test_cell_fractions_rebuild_the_official_target():
    batch = _batch()
    assert batch.added is not None and batch.mixture is not None
    fraction = features.cell_fractions(batch.added, batch.mixture)
    assert fraction.min() >= 0.0 and fraction.max() <= 1.0
    assert (fraction[~np.isfinite(batch.mixture)] == 0.0).all()
    mixture = np.where(np.isfinite(batch.mixture), batch.mixture, 0.0)
    exact = (fraction * mixture).sum(axis=(1, 2)) / mixture.sum(axis=(1, 2))
    np.testing.assert_allclose(exact, batch.y_share, atol=1e-6)
    # with weights from the rounded levels the target is rebuilt to within the rounding
    approx = (fraction * features.energy_weights(batch.X)).sum(axis=(1, 2))
    assert np.max(np.abs(approx - batch.y_share)) < 0.02


def test_window_features_do_not_depend_on_other_windows():
    X = _windows()
    together = features.window_features(X)
    alone = np.concatenate([features.window_features(X[i : i + 1]) for i in range(len(X))])
    np.testing.assert_array_equal(together, alone)

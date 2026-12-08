"""Relative feature sets of stage S2 round 2 (vnoise.features, DECISIONS D-023).

The band-relative network inputs and the relative tree features exist so that a model
cannot use the absolute level of a window or the static shape of its spectrum: the
tests below check the invariances that this promise depends on.
"""

import numpy as np
import pytest

from vnoise import features


def _windows(n=6, seed=0):
    rng = np.random.default_rng(seed)
    X = np.round(rng.uniform(60.0, 100.0, size=(n, 15, 25)), 1).astype(np.float32)
    X[1, 3, :] = np.nan  # one missing minute
    X[2, :, 24] = np.nan  # one band missing in every minute
    X[3, rng.random((15, 25)) < 0.1] = np.nan  # scattered cells
    return X


def test_band_relative_inputs_ignore_any_constant_offset_per_band():
    X = _windows()
    offsets = np.random.default_rng(1).uniform(-20.0, 20.0, size=25).astype(np.float32)
    cells, side, mask = features.nn_inputs_band_relative(X)
    moved, moved_side, moved_mask = features.nn_inputs_band_relative(X + offsets[None, None, :])
    np.testing.assert_allclose(moved, cells, rtol=0, atol=2e-5)
    np.testing.assert_array_equal(moved_side, side)
    np.testing.assert_array_equal(moved_mask, mask)


def test_standard_inputs_do_see_a_per_band_offset():
    # the reason for the new design: the standard inputs carry the static spectral shape
    X = _windows()
    offsets = np.linspace(-10.0, 10.0, 25).astype(np.float32)
    cells, _, _ = features.nn_inputs(X)
    moved, _, _ = features.nn_inputs(X + offsets[None, None, :])
    assert np.max(np.abs(moved - cells)) > 0.5


def test_band_relative_inputs_shapes_mask_and_missing_cells():
    X = _windows()
    cells, side, mask = features.nn_inputs_band_relative(X)
    design = features.nn_input_design("band_relative")
    assert cells.shape == (6, 15, 25, len(design.channels)) == (6, 15, 25, 4)
    assert cells.dtype == np.float32 and side.dtype == np.float32
    assert side.shape == (6, 1)
    np.testing.assert_allclose(side[:, 0], np.isfinite(X).mean(axis=(1, 2)), atol=1e-6)
    np.testing.assert_array_equal(mask, np.isfinite(X).astype(np.float32))
    np.testing.assert_array_equal(cells[..., -1], mask)
    assert (cells[~np.isfinite(X)] == 0.0).all()


def test_band_relative_channels_on_a_hand_made_window():
    # 60 dB everywhere except minute 3, which is 70 dB in every band
    X = np.full((1, 15, 25), 60.0, dtype=np.float32)
    X[0, 3, :] = 70.0
    cells, _, _ = features.nn_inputs_band_relative(X)
    # channel 0: level above the band's quietest minute, in units of 10 dB
    assert cells[0, 3, 0, 0] == pytest.approx(1.0) and cells[0, 0, 0, 0] == pytest.approx(0.0)
    # channel 1: level above the band's median minute
    assert cells[0, 3, 7, 1] == pytest.approx(1.0) and cells[0, 9, 7, 1] == pytest.approx(0.0)
    # channel 2: the minute's mean excess over the band medians, the same in every band
    np.testing.assert_allclose(cells[0, 3, :, 2], 1.0, atol=1e-6)
    np.testing.assert_allclose(cells[0, 4, :, 2], 0.0, atol=1e-6)


def test_relative_tree_features_ignore_a_global_level_shift():
    X = _windows()
    base = features.relative_window_features(X)
    moved = features.relative_window_features(X + np.float32(7.3))
    assert base.shape == (6, len(features.relative_feature_names()))
    np.testing.assert_allclose(moved, base, rtol=1e-4, atol=1e-3, equal_nan=True)


def test_relative_tree_features_are_the_standard_columns_without_level_and_shape():
    X = _windows()
    names = features.feature_names()
    relative = features.relative_feature_names()
    standard = features.window_features(X)
    subset = features.relative_window_features(X)
    for j, name in enumerate(relative):
        np.testing.assert_array_equal(subset[:, j], standard[:, names.index(name)])
    dropped = set(names) - set(relative)
    assert len(names) - len(relative) == 55 and len(dropped) == 55
    for name in (
        "window_median",
        "minute_mean",
        "band00_median",
        "band24_relative_median",
        "spectral_slope_median",
        "spectral_slope_loudest",
        "spectral_slope_quietest",
    ):
        assert name in dropped  # fmt: skip
    for name in ("band00_max_minus_median", "excess_share_q0.0", "minute_range", "pc1_fraction"):
        assert name in relative


def test_the_standard_tree_features_are_not_level_free():
    # the dropped columns are what moves with a global shift
    X = _windows()
    standard = features.window_features(X)
    moved = features.window_features(X + np.float32(7.3))
    names = features.feature_names()
    assert moved[0, names.index("window_median")] == pytest.approx(
        standard[0, names.index("window_median")] + 7.3, abs=1e-3
    )


def test_unknown_designs_and_feature_sets_are_refused():
    with pytest.raises(ValueError, match="input design"):
        features.nn_input_design("spectrogram")
    with pytest.raises(ValueError, match="feature set"):
        features.tree_feature_set("vnoise.features.everything")
    assert features.nn_input_design("standard").function is features.nn_inputs
    assert features.tree_feature_set(features.DEFAULT_TREE_FEATURES).function is (
        features.window_features
    )

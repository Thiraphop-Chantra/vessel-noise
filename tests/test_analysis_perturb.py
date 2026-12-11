"""Input ablations and perturbed additions (stage W1 controls; FACTS F-35, D-036 item 10)."""

import warnings
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import require_path

from vnoise import eval as ev
from vnoise.analysis import perturb
from vnoise.io import paths
from vnoise.reference import BAND_CENTRES_HZ
from vnoise.sim.target import added_present, share

TWINS = paths.ROOT / "artifacts" / "writeup" / "twins"


def _windows(n=8, seed=0, *, flat_background=False, spike=False):
    """Windows with stored components, one missing minute and, in window 0, missing top bands."""
    rng = np.random.default_rng(seed)
    if flat_background:
        background = np.broadcast_to(10.0 ** rng.uniform(6.0, 9.0, (n, 1, 25)), (n, 15, 25)).copy()
    else:
        background = 10.0 ** rng.uniform(6.0, 9.0, (n, 15, 25))
    added = 10.0 ** rng.uniform(5.0, 9.0, (n, 15, 25))
    if spike:
        added[:, :7] = 0.0
        added[:, 8:] = 0.0
    added[n - 2 :] = 0.0  # the last two windows hold no addition
    observed = np.ones((n, 15, 25), dtype=bool)
    observed[:, 3, :] = False
    observed[0, :, 22:] = False
    mixture = np.where(observed, background + added, np.nan)
    added = np.where(observed, added, np.nan)
    with np.errstate(invalid="ignore"):
        background_db = np.where(observed, 10.0 * np.log10(background), np.nan)
    return SimpleNamespace(
        X=perturb.levels(mixture),
        y_share=np.asarray(share(added, mixture)),
        y_added=np.asarray(added_present(added, mixture)).astype(np.int8),
        background_db=background_db.astype(np.float32),
        added=added.astype(np.float32),
    )


def _rng(seed=1):
    return np.random.default_rng(seed)


def _std(values, axis):
    """Standard deviation ignoring missing cells (an all-missing slice gives NaN, quietly)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanstd(np.asarray(values, dtype=np.float64), axis=axis)


def _span(values, axis):
    """Largest minus smallest value ignoring missing cells."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        values = np.asarray(values, dtype=np.float64)
        return np.nanmax(values, axis=axis) - np.nanmin(values, axis=axis)


def _mean(values, axis):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmean(np.asarray(values, dtype=np.float64), axis=axis)


def test_none_returns_the_windows_as_they_are():
    windows = _windows()
    X, y, added = perturb.perturb(windows, "none", _rng())
    assert np.array_equal(X, windows.X, equal_nan=True)
    assert np.array_equal(y, windows.y_share) and np.array_equal(added, windows.y_added == 1)


def test_minute_shuffle_keeps_every_minute_and_the_target():
    windows = _windows()
    X, y, _ = perturb.perturb(windows, "minute_shuffle", _rng())
    assert not np.array_equal(X, windows.X, equal_nan=True)
    for before, after in zip(windows.X, X, strict=True):
        rows = sorted(np.nan_to_num(before, nan=-1.0).tolist())
        assert sorted(np.nan_to_num(after, nan=-1.0).tolist()) == rows
    assert np.array_equal(y, windows.y_share)
    again, _, _ = perturb.perturb(windows, "minute_shuffle", _rng())
    assert np.array_equal(X, again, equal_nan=True)


def test_minute_jitter_scales_the_background_of_a_minute_in_all_bands_alike():
    windows = _windows()
    X, y, added = perturb.perturb(windows, "bg_minute_jitter_3", _rng())
    quiet = ~added
    assert quiet.sum() == 2 and np.all(y[quiet] == 0.0)
    shift = X[quiet] - windows.X[quiet]  # no addition: the whole change is the gain
    assert np.nanmax(_std(shift, 2)) < 0.06  # one gain per minute, 0.1 dB grid
    assert np.nanstd(_mean(shift, 2)) > 1.0
    assert np.all((y[added] > 0.0) & (y[added] < 1.0)) and not np.allclose(y, windows.y_share)


def test_cell_jitter_scales_every_cell_on_its_own():
    windows = _windows()
    X, _, added = perturb.perturb(windows, "bg_cell_jitter_3", _rng())
    shift = X[~added] - windows.X[~added]
    assert np.nanmin(_std(shift, 2)) > 1.0


def test_flat_addition_spreads_the_added_energy_evenly_over_the_minutes():
    windows = _windows(flat_background=True, spike=True)
    X, y, _ = perturb.perturb(windows, "flat_addition", _rng())
    assert np.nanmax(_std(windows.X[:-2], 1)) > 1.0  # the spike stood out before
    assert np.nanmax(_span(X, 1)) < 0.11  # and is level afterwards (0.1 dB grid)
    assert np.allclose(y, windows.y_share, atol=1e-6)


def test_flat_matched_addition_has_the_shape_of_the_background():
    windows = _windows(flat_background=True, spike=True)
    X, y, _ = perturb.perturb(windows, "flat_matched_addition", _rng())
    lift = X - windows.background_db  # constant over the cells of a window
    assert np.all(_span(lift, (1, 2)) < 0.11)
    assert np.allclose(y, windows.y_share, atol=1e-6)


def test_time_average_removes_every_change_over_the_window_and_keeps_the_target():
    windows = _windows()
    X, y, _ = perturb.perturb(windows, "time_average", _rng())
    assert np.nanmax(_span(X, 1)) == 0.0
    assert np.array_equal(np.isnan(X), np.isnan(windows.X))
    assert np.array_equal(y, windows.y_share)
    total_before = np.nansum(10.0 ** (windows.X.astype(np.float64) / 10.0), axis=(1, 2))
    total_after = np.nansum(10.0 ** (X.astype(np.float64) / 10.0), axis=(1, 2))
    assert np.allclose(total_after, total_before, rtol=0.02)


def test_band_limits_blank_the_other_bands_and_recompute_the_target():
    windows = _windows()
    low = BAND_CENTRES_HZ <= 1000.0
    assert low.sum() == 16
    X, y, added = perturb.perturb(windows, "low_bands_only", _rng())
    assert np.all(np.isnan(X[:, :, ~low]))
    assert np.array_equal(X[:, :, low], windows.X[:, :, low], equal_nan=True)
    background = 10.0 ** (windows.background_db.astype(np.float64) / 10.0)
    extra = windows.added.astype(np.float64)
    expected = share(extra[:, :, low], (background + extra)[:, :, low])
    assert np.allclose(y, expected, atol=1e-9)
    X_high, y_high, _ = perturb.perturb(windows, "high_bands_only", _rng())
    assert np.all(np.isnan(X_high[:, :, low])) and not np.allclose(y_high, y)
    assert np.array_equal(added, windows.y_added == 1)


def test_an_addition_outside_the_kept_bands_leaves_a_target_of_zero():
    windows = _windows()
    low = BAND_CENTRES_HZ <= 1000.0
    windows.added[:, :, low] = np.where(np.isnan(windows.added[:, :, low]), np.nan, 0.0)
    _, y, added = perturb.perturb(windows, "low_bands_only", _rng())
    assert np.all(y == 0.0) and not added.any()


def test_mask_cells_with_everything_kept_returns_the_stored_target():
    windows = _windows()
    X, y, added = perturb.mask_cells(windows, np.ones((15, 25), dtype=bool))
    assert np.array_equal(X, windows.X, equal_nan=True)
    assert np.allclose(y, windows.y_share, atol=1e-6)
    assert np.array_equal(added, windows.y_added == 1)


def test_mask_cells_drops_minutes_from_both_sums():
    windows = _windows()
    keep = np.ones((15, 25), dtype=bool)
    keep[:5] = False
    X, y, _ = perturb.mask_cells(windows, keep)
    assert np.all(np.isnan(X[:, :5])) and np.array_equal(X[:, 5:], windows.X[:, 5:], equal_nan=True)
    background = 10.0 ** (windows.background_db.astype(np.float64) / 10.0)
    extra = windows.added.astype(np.float64)
    assert np.allclose(y, share(extra[:, 5:], (background + extra)[:, 5:]), atol=1e-9)


def test_unknown_condition_is_refused():
    with pytest.raises(ValueError, match="unknown condition"):
        perturb.perturb(_windows(), "louder", _rng())


def test_probe_generator_depends_on_the_set_and_the_condition():
    first = perturb.probe_rng(0, "flat_addition").random(3)
    assert np.array_equal(first, perturb.probe_rng(0, "flat_addition").random(3))
    assert not np.array_equal(first, perturb.probe_rng(1, "flat_addition").random(3))
    assert not np.array_equal(first, perturb.probe_rng(0, "minute_shuffle").random(3))
    assert perturb.PROBE_CONDITIONS[0] == "none" and len(perturb.PROBE_CONDITIONS) == 9


# --- regression against the supplementary probe of S2 round 4 (needs the cached twins) ---------


@pytest.mark.parametrize(
    ("condition", "one_minus_rmse", "auc"),
    [("none", 0.8935, 0.929), ("flat_matched_addition", 0.5271, 0.517)],
)
def test_tree_twin_reproduces_the_round_four_probe(condition, one_minus_rmse, auc):
    from vnoise.predict import load_predictor

    run = require_path(TWINS / "c04-gbdt-v6mix")
    require_path(ev.VAL_ROOT / "v6-mix" / "period.npz")
    predict = load_predictor(run)
    scores, aucs = [], []
    for index, split in enumerate(("period", "station")):
        valset = ev.load_val("v6-mix", split)
        X, y, added = perturb.perturb(valset, condition, perturb.probe_rng(index, condition))
        pred, score = predict(X)
        scores.append(1.0 - ev.rmse(y, pred))
        aucs.append(ev.roc_auc(added, score))
    assert float(np.mean(scores)) == pytest.approx(one_minus_rmse, abs=5e-5)
    assert float(np.mean(aucs)) == pytest.approx(auc, abs=5e-4)

"""Controlled evaluation sets and their metrics (stage W1, DECISIONS D-036 items 6 and 10)."""

import numpy as np
import pytest
from simconfig import fake_sources

from vnoise import eval as ev
from vnoise.analysis import controlled
from vnoise.sim import make_batch
from vnoise.sim.target import share

SOURCES, _ = fake_sources()


def test_set_seeds_follow_the_declared_formula():
    assert controlled.set_seed("v6-mix", "period") == 3_006_001
    assert controlled.set_seed("v8-mix-relchan", "station") == 3_008_002
    assert controlled.set_seed("v6-mix", "period") != ev.val_seed("v6-mix", "period")
    with pytest.raises(ValueError, match="tier"):
        controlled.set_seed("v6-mix", "train")
    with pytest.raises(ValueError, match="variant"):
        controlled.set_seed("mix", "period")


def test_built_set_holds_the_simulator_windows_of_its_seed_and_pools():
    built = controlled.build_set("v6-mix", "station", 60, sources=SOURCES)
    batch = make_batch("v6-mix", 60, "station", 3_006_002, components=True, sources=SOURCES)
    assert built.variant == "v6-mix" and built.tier == "station" and built.seed == 3_006_002
    assert np.array_equal(built.X, batch.X, equal_nan=True)
    assert np.array_equal(built.y_share, batch.y_share)
    assert np.array_equal(built.y_added, batch.y_added)
    assert list(built.meta["hull_id"]) == list(batch.meta["hull_id"])


def test_target_follows_from_the_stored_components():
    built = controlled.build_set("v6-mix", "period", 80, sources=SOURCES)
    background = 10.0 ** (built.background_db.astype(np.float64) / 10.0)
    added = built.added.astype(np.float64)
    again = share(added, background + added)
    assert np.allclose(again, built.y_share, atol=1e-6)


def test_set_survives_a_round_trip_to_disk(tmp_path):
    built = controlled.build_set("v6-mix", "station", 40, sources=SOURCES)
    path = controlled.save_set(built, tmp_path)
    assert path == tmp_path / "v6-mix__station.npz"
    loaded = controlled.load_set(path)
    assert (loaded.variant, loaded.tier, loaded.seed) == ("v6-mix", "station", built.seed)
    for name in ("X", "y_share", "y_added", "background_db", "added"):
        assert np.array_equal(getattr(loaded, name), getattr(built, name), equal_nan=True)
    assert list(loaded.meta.columns) == list(built.meta.columns)
    assert list(loaded.meta["bg_cluster"]) == list(built.meta["bg_cluster"])
    assert list(loaded.meta["site_id"]) == list(built.meta["site_id"])


def test_share_bins_put_zero_apart_and_close_every_interval_on_the_right():
    values = np.array([0.0, 1e-9, 0.1, 0.1000001, 0.3, 0.31, 0.6, 0.61, 1.0])
    expected = ["0", "(0, 0.1]", "(0, 0.1]", "(0.1, 0.3]", "(0.1, 0.3]", "(0.3, 0.6]",
                "(0.3, 0.6]", "(0.6, 1]", "(0.6, 1]"]  # fmt: skip
    assert controlled.share_bins(values).tolist() == expected
    assert list(controlled.SHARE_BIN_LABELS) == ["0", "(0, 0.1]", "(0.1, 0.3]", "(0.3, 0.6]",
                                                 "(0.6, 1]"]  # fmt: skip


def test_scores_report_error_ranking_and_bias():
    y = np.array([0.0, 0.0, 0.5, 1.0])
    added = np.array([0, 0, 1, 1])
    pred = np.array([0.1, 0.1, 0.5, 0.8])
    result = controlled.scores(y, added, pred, pred)
    assert result["n"] == 4
    assert result["rmse"] == pytest.approx(np.sqrt((0.01 + 0.01 + 0.0 + 0.04) / 4))
    assert result["one_minus_rmse"] == pytest.approx(1.0 - result["rmse"])
    assert result["auc"] == pytest.approx(1.0)
    assert result["bias"] == pytest.approx(pred.mean() - y.mean())
    weighted = controlled.scores(y, added, pred, pred, np.array([1.0, 1.0, 0.0, 0.0]))
    assert weighted["rmse"] == pytest.approx(0.1) and np.isnan(weighted["auc"])


def test_calibration_curve_of_perfect_predictions_lies_on_the_diagonal():
    rng = np.random.default_rng(0)
    y = rng.uniform(0.0, 1.0, 500)
    curve = controlled.calibration_curve(y, y, n_bins=10)
    assert len(curve) == 10 and int(curve["n"].sum()) == 500
    assert np.allclose(curve["mean_pred"], curve["mean_true"])
    assert np.all(np.diff(curve["mean_pred"]) > 0.0)


def test_calibration_curve_keeps_equal_predictions_in_one_bin():
    pred = np.array([0.0] * 60 + [0.5] * 40)
    truth = np.array([0.1] * 60 + [0.4] * 40)
    curve = controlled.calibration_curve(truth, pred, n_bins=10)
    assert curve["n"].tolist() == [60, 40]
    assert curve["mean_true"].tolist() == pytest.approx([0.1, 0.4])


def test_calibration_line_recovers_slope_and_intercept():
    pred = np.linspace(0.0, 1.0, 50)
    slope, intercept = controlled.calibration_line(0.1 + 0.8 * pred, pred)
    assert slope == pytest.approx(0.8) and intercept == pytest.approx(0.1)
    weights = np.r_[np.ones(25), np.zeros(25)]
    truth = np.r_[0.5 * pred[:25], np.full(25, 9.0)]
    slope, intercept = controlled.calibration_line(truth, pred, weights)
    assert slope == pytest.approx(0.5) and intercept == pytest.approx(0.0, abs=1e-9)


def test_auc_scorer_gives_the_weighted_auc_of_the_validation_metric():
    rng = np.random.default_rng(3)
    added = rng.random(300) < 0.6
    score = np.round(rng.random(300) + 0.3 * added, 2)  # ties on purpose
    scorer = controlled.auc_scorer(added, score)
    assert scorer(None) == pytest.approx(ev.roc_auc(added, score))
    for _ in range(5):
        weights = rng.integers(0, 4, 300).astype(float)
        assert scorer(weights) == pytest.approx(ev.roc_auc(added, score, weights))
    assert np.isnan(scorer(np.where(added, 0.0, 1.0)))  # no weight on windows with an addition


def test_largest_errors_come_in_order_of_size_whatever_their_sign():
    y_true = np.array([0.0, 0.5, 0.9, 0.2, 0.0])
    y_pred = np.array([0.6, 0.5, 0.1, 0.3, 0.05])
    assert controlled.largest_errors(y_true, y_pred, 3).tolist() == [2, 0, 3]
    assert controlled.largest_errors(y_true, y_pred, 99).tolist() == [2, 0, 3, 4, 1]


def test_largest_errors_break_ties_by_position():
    y_true = np.array([0.0, 0.4, 0.0, 0.8])
    y_pred = np.array([0.5, 0.9, 0.5, 0.3])
    assert controlled.largest_errors(y_true, y_pred, 4).tolist() == [0, 1, 2, 3]


def test_largest_miss_is_the_strongest_addition_the_prediction_left_out():
    y_true = np.array([0.0, 0.9, 0.7, 0.3])
    y_pred = np.array([0.95, 0.3, 0.05, 0.9])
    assert controlled.largest_miss(y_true, y_pred) == 2


def test_largest_miss_ignores_overestimates_however_large():
    y_true = np.array([0.0, 0.2, 0.5])
    y_pred = np.array([1.0, 0.1, 0.45])
    assert controlled.largest_miss(y_true, y_pred) == 1

"""Bootstrap weights that respect repeated observations (stage W1, FACTS F-38, D-036 item 10)."""

import numpy as np
import pytest

from vnoise import eval as ev
from vnoise.analysis import uncertainty


def _sample(n=400, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.uniform(0.0, 1.0, n)
    added = rng.random(n) < 0.7
    y = np.where(added, y, 0.0)
    pred = np.clip(y + rng.normal(0.0, 0.15, n), 0.0, 1.0)
    score = np.clip(pred + rng.normal(0.0, 0.1, n), 0.0, 1.0)
    background = np.array([f"1|rec|day{d}" for d in rng.integers(0, 12, n)])
    hull = np.where(added, np.array([f"h{h}" for h in rng.integers(0, 9, n)]), "")
    return y, added, pred, score, background, hull


def test_two_way_weights_reproduce_the_interval_of_the_validation_bootstrap():
    y, added, pred, score, background, hull = _sample()
    expected = ev.bootstrap(y, added, pred, score, background, hull, b=200, seed=7)
    weights = uncertainty.two_way_weights(background, hull, b=200, seed=7)
    scores = [1.0 - ev.rmse(y, pred, w) for w in weights]
    aucs = [ev.roc_auc(added, score, w) for w in weights]
    assert uncertainty.percentile_interval(scores) == pytest.approx(expected["one_minus_rmse_ci"])
    assert uncertainty.percentile_interval(aucs) == pytest.approx(expected["auc_ci"])
    assert len(weights) == expected["resamples"]


def test_a_window_without_an_addition_follows_its_background_cluster_only():
    background = np.array(["a", "a", "b", "b"])
    hull = np.array(["h1", "", "h1", ""])
    weights = uncertainty.two_way_weights(background, hull, b=50, seed=1)
    assert weights.shape[1] == 4
    for w in weights:
        # windows 1 and 3 have no hull: their weight is their background's draw count
        assert w[1] == int(w[1]) and w[3] == int(w[3])
        if w[1] > 0:
            assert w[0] % w[1] == 0  # background count x hull count
    assert (weights[:, 1] != weights[:, 3]).any()


def test_day_weights_resample_whole_days():
    day = np.array(["d1"] * 5 + ["d2"] * 3 + ["d3"] * 4)
    weights = uncertainty.day_weights(day, b=100, seed=3)
    assert weights.shape == (100, 12)
    for w in weights:
        assert len(set(w[:5])) == 1 and len(set(w[5:8])) == 1 and len(set(w[8:])) == 1
        assert w[0] + w[5] + w[8] == 3  # as many day draws as there are days
    assert weights.std(axis=0).min() > 0.0


def test_weights_depend_on_the_seed_only():
    day = np.array([f"d{i % 7}" for i in range(40)])
    first = uncertainty.day_weights(day, b=20, seed=5)
    assert np.array_equal(first, uncertainty.day_weights(day, b=20, seed=5))
    assert not np.array_equal(first, uncertainty.day_weights(day, b=20, seed=6))


def test_percentile_interval_ignores_values_that_are_not_finite():
    values = [0.1, 0.2, 0.3, 0.4, 0.5, float("nan")]
    low, high = uncertainty.percentile_interval(values)
    assert low == pytest.approx(np.percentile(values[:5], 2.5))
    assert high == pytest.approx(np.percentile(values[:5], 97.5))
    assert all(np.isnan(v) for v in uncertainty.percentile_interval([float("nan")]))


def test_weighted_mean_and_quantile_count_a_window_as_often_as_its_weight():
    values = np.array([3.0, 1.0, 2.0, 10.0])
    weights = np.array([1.0, 2.0, 0.0, 3.0])
    repeated = np.array([3.0, 1.0, 1.0, 10.0, 10.0, 10.0])
    assert uncertainty.weighted_mean(values, weights) == pytest.approx(repeated.mean())
    for q in (0.1, 0.5, 0.9):
        expected = np.quantile(repeated, q, method="inverted_cdf")
        assert uncertainty.weighted_quantile(values, q, weights) == pytest.approx(expected)
    unit = np.ones(4)
    assert uncertainty.weighted_quantile(values, 0.5, unit) == pytest.approx(
        np.quantile(values, 0.5, method="inverted_cdf")
    )


def test_interval_of_a_statistic_over_the_resamples():
    y, added, pred, score, background, hull = _sample()
    weights = uncertainty.two_way_weights(background, hull, b=100, seed=2)
    low, high = uncertainty.interval(lambda w: 1.0 - ev.rmse(y, pred, w), weights)
    point = 1.0 - ev.rmse(y, pred)
    assert low < point < high and high - low < 0.2


def test_day_interval_is_wider_when_days_differ_than_when_windows_are_independent():
    rng = np.random.default_rng(0)
    day_effect = rng.normal(0.0, 1.0, 20)
    day = np.repeat(np.arange(20), 50)
    values = day_effect[day] + rng.normal(0.0, 0.1, day.size)
    by_day = uncertainty.day_weights(day.astype(str), b=300, seed=1)
    by_window = uncertainty.day_weights(np.arange(day.size).astype(str), b=300, seed=1)
    wide = uncertainty.interval(lambda w: uncertainty.weighted_mean(values, w), by_day)
    narrow = uncertainty.interval(lambda w: uncertainty.weighted_mean(values, w), by_window)
    assert (wide[1] - wide[0]) > 3.0 * (narrow[1] - narrow[0])

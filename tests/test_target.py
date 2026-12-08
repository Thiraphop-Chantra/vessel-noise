"""Official target share (S1 criterion C1, SPEC AC3, FACTS F-02, F-03, F-28)."""

import numpy as np
import pytest

from vnoise.sim.target import added_present, share

SHAPE = (15, 25)
BACKGROUND_PER_CELL = 8.0 / 375  # 8 units of background spread over the 375 cells


def _two_in_ten():
    background = np.full(SHAPE, BACKGROUND_PER_CELL)
    added = np.zeros(SHAPE)
    added[3, 4] = 2.0
    return added, background + added


def test_two_units_in_ten_give_point_two():
    added, mixture = _two_in_ten()
    assert abs(share(added, mixture) - 0.20) <= 1e-12


def test_no_addition_gives_exactly_zero():
    background = np.full(SHAPE, 0.37)
    assert share(np.zeros(SHAPE), background) == 0.0
    assert not added_present(np.zeros(SHAPE), background)


def test_missing_cells_count_in_neither_sum():
    added, mixture = _two_in_ten()
    added[7, 7] = 1e6  # a huge addition on a missing cell must not reach the numerator
    mixture[7, 7] = np.nan
    mixture[0, 0] = np.nan  # a missing background cell leaves the denominator
    expected = 2.0 / (10.0 - 2 * BACKGROUND_PER_CELL)
    assert abs(share(added, mixture) - expected) <= 1e-12
    assert added_present(added, mixture)


def test_addition_only_on_missing_cells_is_not_present():
    background = np.full(SHAPE, 1.0)
    added = np.zeros(SHAPE)
    added[2, 2] = 5.0
    mixture = background + added
    mixture[2, 2] = np.nan
    assert share(added, mixture) == 0.0
    assert not added_present(added, mixture)


def test_batch_axis_returns_one_value_per_window():
    added, mixture = _two_in_ten()
    batch_added = np.stack([added, np.zeros(SHAPE), added * 0.5])
    batch_mixture = np.stack([mixture, mixture - added, mixture - added * 0.5])
    result = share(batch_added, batch_mixture)
    assert result.shape == (3,)
    np.testing.assert_allclose(result, [0.2, 0.0, 1.0 / 9.0], rtol=0, atol=1e-12)
    assert added_present(batch_added, batch_mixture).tolist() == [True, False, True]


def test_window_without_observed_cells_is_nan():
    mixture = np.full(SHAPE, np.nan)
    assert np.isnan(share(np.zeros(SHAPE), mixture))
    assert not added_present(np.zeros(SHAPE), mixture)


def test_rejects_addition_above_mixture():
    added, mixture = _two_in_ten()
    added[5, 5] = mixture[5, 5] * 2.0
    with pytest.raises(ValueError, match="exceeds"):
        share(added, mixture)


def test_rejects_negative_addition():
    added, mixture = _two_in_ten()
    added[1, 1] = -1e-3
    with pytest.raises(ValueError, match="negative"):
        share(added, mixture)


def test_rejects_shapes_that_differ():
    with pytest.raises(ValueError, match="shape"):
        share(np.zeros((15, 25)), np.ones((15, 24)))


def test_share_lies_in_unit_interval():
    rng = np.random.default_rng(20261208)
    background = 10.0 ** (rng.uniform(4.0, 9.0, size=(200, *SHAPE)))
    added = background * rng.exponential(1.0, size=(200, *SHAPE)) * (rng.random((200, 1, 1)) < 0.7)
    mixture = background + added
    mixture[rng.random(mixture.shape) < 0.1] = np.nan
    result = share(added, mixture)
    assert result.shape == (200,)
    assert np.all((result >= 0.0) & (result <= 1.0))

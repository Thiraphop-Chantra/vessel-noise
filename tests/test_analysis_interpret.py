"""Which bands and minutes drive a prediction (stage W1; FACTS F-37, D-036 item 10)."""

from types import SimpleNamespace

import numpy as np
import pytest
from s2fixtures import write_nn_candidate

from vnoise.analysis import interpret
from vnoise.features import feature_names
from vnoise.predict import load_predictor
from vnoise.sim.target import share


def _random_windows(n=12, seed=0):
    rng = np.random.default_rng(seed)
    X = np.round(rng.uniform(55.0, 110.0, (n, 15, 25)), 1).astype(np.float32)
    X[:, 4, :] = np.nan
    X[1, :, 21:] = np.nan
    return X


def test_band_groups_cover_every_band_once():
    groups = interpret.BAND_GROUPS
    assert len(groups) == 5
    covered = sorted(index for _, indices in groups for index in indices)
    assert covered == list(range(25))
    assert all(len(indices) == 5 for _, indices in groups)
    assert groups[0][0] == "31.6-79.4 Hz" and groups[-1][0] == "3.2-7.9 kHz"


def test_occlusions_blank_one_band_group_or_one_minute_each():
    keeps = interpret.occlusion_keeps()
    assert len(keeps) == 5 + 15
    for name, keep in keeps.items():
        assert keep.shape == (15, 25)
        blanked = ~keep
        if name.startswith("bands "):
            assert blanked.all(axis=0).sum() == 5 and blanked.sum() == 15 * 5
        else:
            assert name.startswith("minute ")
            assert blanked.all(axis=1).sum() == 1 and blanked.sum() == 25
    assert not keeps["minute 1"][0].any() and not keeps["minute 15"][14].any()


def test_network_contributions_add_up_to_its_prediction(tmp_path):
    member = write_nn_candidate(tmp_path, "tiny", seed=3)
    X = _random_windows()
    contributions, shares = interpret.nn_cell_contributions(member, X)
    predicted, _ = load_predictor(member)(X)
    assert contributions.shape == (12, 15, 25)
    assert np.allclose(contributions.sum(axis=(1, 2)), predicted, atol=1e-5)
    assert np.allclose(shares, predicted, atol=1e-5)
    assert np.all(contributions[np.isnan(X)] == 0.0) and contributions.min() >= 0.0


def test_true_contributions_add_up_to_the_target():
    rng = np.random.default_rng(1)
    background = 10.0 ** rng.uniform(6.0, 9.0, (5, 15, 25))
    added = 10.0 ** rng.uniform(5.0, 9.0, (5, 15, 25))
    added[4] = 0.0
    observed = np.ones_like(background, dtype=bool)
    observed[:, 2] = False
    mixture = np.where(observed, background + added, np.nan)
    extra = np.where(observed, added, np.nan)
    windows = SimpleNamespace(
        X=(10.0 * np.log10(mixture)).astype(np.float32),
        background_db=np.where(observed, 10.0 * np.log10(background), np.nan).astype(np.float32),
        added=extra.astype(np.float32),
    )
    contributions = interpret.true_cell_contributions(windows)
    assert np.allclose(contributions.sum(axis=(1, 2)), share(extra, mixture), atol=1e-6)
    assert np.all(contributions[:, 2] == 0.0) and np.all(contributions[4] == 0.0)


def test_profiles_sum_the_cells_over_minutes_and_over_bands():
    contributions = np.zeros((2, 15, 25))
    contributions[0, 3, 7] = 0.2
    contributions[0, 4, 7] = 0.1
    contributions[1, 0, 0] = 0.5
    band, minute = interpret.profiles(contributions)
    assert band.shape == (2, 25) and minute.shape == (2, 15)
    assert band[0, 7] == pytest.approx(0.3) and minute[0, 3] == pytest.approx(0.2)
    assert band.sum(axis=1).tolist() == pytest.approx([0.3, 0.5])
    grouped = interpret.band_group_sums(band)
    assert grouped.shape == (2, 5) and grouped[0, 1] == pytest.approx(0.3)  # band 7: 100-251 Hz


def test_feature_groups_cover_every_tree_feature_once():
    groups = interpret.feature_groups()
    names = feature_names()
    covered = sorted(index for indices in groups.values() for index in indices)
    assert covered == list(range(len(names)))
    assert [names[i] for i in groups["missing cells"]] == [
        "n_observed", "missing_minutes", "missing_bands", "partial_minutes"]  # fmt: skip
    assert len(groups["absolute level"]) == 27 and len(groups["spectral shape"]) == 28
    contrast = [key for key in groups if key.startswith("time contrast, ")]
    assert len(contrast) == 5 and all(len(groups[key]) == 25 for key in contrast)
    assert len(groups["excess-energy shares"]) == 6


def test_permutation_importance_charges_the_group_the_predictor_reads():
    rng = np.random.default_rng(0)
    features = rng.normal(size=(400, 6))
    target = np.clip(0.5 + 0.2 * features[:, 0], 0.0, 1.0)
    groups = {"first": [0], "second pair": [1, 2], "rest": [3, 4, 5]}

    def predict(values):
        return np.clip(0.5 + 0.2 * values[:, 0], 0.0, 1.0)

    table = interpret.permutation_importance(predict, features, target, groups, repeats=4, seed=1)
    by_group = table.set_index("group")
    assert by_group.loc["first", "rmse_increase"] > 0.1
    assert by_group.loc["second pair", "rmse_increase"] == pytest.approx(0.0, abs=1e-12)
    assert by_group.loc["first", "n_features"] == 1 and by_group.loc["rest", "n_features"] == 3
    again = interpret.permutation_importance(predict, features, target, groups, repeats=4, seed=1)
    assert table.equals(again)

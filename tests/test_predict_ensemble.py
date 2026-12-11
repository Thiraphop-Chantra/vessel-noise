"""Stage S2 round 4: an ensemble run averages the raw shares of its members (vnoise.predict)."""

import json

import numpy as np
import pandas as pd
import pytest
from s2fixtures import write_fake_inputs, write_gbdt_candidate, write_nn_candidate

from vnoise import predict


def _windows(n=40, seed=3):
    rng = np.random.default_rng(seed)
    X = rng.uniform(60.0, 100.0, size=(n, 15, 25)).astype(np.float32)
    X[rng.random(X.shape) < 0.02] = np.nan
    return X


def _ensemble(root, weights=(0.5, 0.5), calibration=None):
    """An ensemble folder with a small tree model and a small network as members."""
    trees = write_gbdt_candidate(root / "members", "01-trees")
    network = write_nn_candidate(root / "members", "02-network", seed=3)
    record = {
        "family": "ensemble",
        "members": [
            {"name": "01-trees", "dir": "members/01-trees", "weight": weights[0]},
            {"name": "02-network", "dir": "members/02-network", "weight": weights[1]},
        ],
    }
    if calibration is not None:
        record["calibration"] = calibration
    (root / "run.json").write_text(json.dumps(record))
    return trees, network


def test_ensemble_share_is_the_weighted_mean_of_the_member_shares(tmp_path):
    root = tmp_path / "ens"
    trees, network = _ensemble(root, weights=(0.25, 0.75))
    X = _windows()
    share_a, _ = predict.load_predictor(trees)(X)
    share_b, _ = predict.load_predictor(network)(X)
    share, score = predict.load_predictor(root)(X)
    assert np.allclose(share, 0.25 * share_a + 0.75 * share_b, atol=1e-12)
    assert np.array_equal(score, share)
    assert ((share >= 0.0) & (share <= 1.0)).all()
    again, _ = predict.load_predictor(root)(X)
    assert np.array_equal(again, share)


def test_member_calibration_is_ignored_and_the_ensemble_shrink_applies_to_the_share(tmp_path):
    root = tmp_path / "ens"
    trees, network = _ensemble(root)
    X = _windows()
    raw_a, _ = predict.load_predictor(trees)(X)
    raw_b, _ = predict.load_predictor(network)(X)
    blend = 0.5 * raw_a + 0.5 * raw_b
    record = json.loads((trees / "run.json").read_text())
    record["calibration"] = {"lambda": 0.2, "prior_mean": 0.9}
    (trees / "run.json").write_text(json.dumps(record))
    share, _ = predict.load_predictor(root)(X)
    assert np.allclose(share, blend, atol=1e-12)
    ensemble = json.loads((root / "run.json").read_text())
    ensemble["calibration"] = {"lambda": 0.6, "prior_mean": 0.3}
    (root / "run.json").write_text(json.dumps(ensemble))
    share, score = predict.load_predictor(root)(X)
    assert np.allclose(share, 0.3 + 0.6 * (blend - 0.3), atol=1e-12)
    assert np.allclose(score, blend, atol=1e-12)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r["members"][0].update({"weight": 0.7}), "sum to 1"),
        (lambda r: r["members"][0].update({"weight": -0.5}), "positive"),
        (lambda r: r["members"][0].update({"dir": "../outside"}), "inside"),
        (lambda r: r["members"][0].update({"dir": "/absolute"}), "inside"),
        (lambda r: r.update({"members": []}), "no member"),
        (lambda r: r.pop("members"), "no member"),
    ],
)
def test_malformed_ensembles_are_refused(tmp_path, change, message):
    root = tmp_path / "ens"
    _ensemble(root)
    record = json.loads((root / "run.json").read_text())
    change(record)
    (root / "run.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match=message):
        predict.load_predictor(root)


def test_an_ensemble_of_ensembles_is_refused(tmp_path):
    inner = tmp_path / "outer" / "members" / "01-inner"
    _ensemble(inner)
    outer = {"family": "ensemble", "members": [{"name": "01-inner", "dir": "members/01-inner",
                                                "weight": 1.0}]}  # fmt: skip
    (tmp_path / "outer" / "run.json").write_text(json.dumps(outer))
    with pytest.raises(ValueError, match="nested"):
        predict.load_predictor(tmp_path / "outer")


def test_submission_of_an_ensemble_candidate_regenerates_value_for_value(tmp_path):
    window_path, sample_path = write_fake_inputs(tmp_path / "inputs")
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"
    _ensemble(artifacts / "c99-ens", calibration={"lambda": 0.9, "prior_mean": 0.35})
    options = {"test_path": window_path, "sample_path": sample_path, "artifacts": artifacts,
               "candidates": candidates}  # fmt: skip
    first = predict.predict_candidate("c99-ens", out=tmp_path / "a.csv", **options)
    second = predict.predict_candidate("c99-ens", out=tmp_path / "b.csv", **options)
    assert first["sha256"] == second["sha256"] and first["rows"] == 1500
    frame = pd.read_csv(first["path"], dtype={"ID": str})
    values = frame[["share_added_vessel", "score_added_vessel"]].to_numpy()
    assert np.isfinite(values).all() and ((values >= 0.0) & (values <= 1.0)).all()
    # the share is the shrunk blend, the score the unshrunk one
    expected = 0.35 + 0.9 * (frame["score_added_vessel"].to_numpy() - 0.35)
    assert np.allclose(frame["share_added_vessel"].to_numpy(), expected, atol=1e-9)

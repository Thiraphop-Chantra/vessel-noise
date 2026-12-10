"""Stage S2 round 3: the exported share is shrunk when the model records a calibration."""

import json

import numpy as np
import pandas as pd
import pytest
from s2fixtures import write_fake_inputs, write_gbdt_candidate

from vnoise import predict


def test_shrink_moves_the_share_towards_the_prior_mean():
    share = np.array([0.0, 0.2, 0.5, 1.0])
    assert np.allclose(predict.shrink(share, 1.0, 0.37), share)
    assert np.allclose(predict.shrink(share, 0.0, 0.37), 0.37)
    assert np.allclose(predict.shrink(share, 0.5, 0.4), [0.2, 0.3, 0.45, 0.7])
    with pytest.raises(ValueError):
        predict.shrink(share, 1.2, 0.4)
    with pytest.raises(ValueError):
        predict.shrink(share, 0.5, -0.1)


def test_predictor_applies_the_recorded_shrink_to_the_share_only(tmp_path):
    folder = write_gbdt_candidate(tmp_path / "artifacts", "c99-test")
    rng = np.random.default_rng(3)
    X = rng.uniform(60.0, 100.0, size=(40, 15, 25)).astype(np.float32)
    raw_share, raw_score = predict.load_predictor(folder)(X)
    record = json.loads((folder / "run.json").read_text())
    record["calibration"] = {"lambda": 0.6, "prior_mean": 0.3}
    (folder / "run.json").write_text(json.dumps(record))
    share, score = predict.load_predictor(folder)(X)
    assert np.allclose(share, 0.3 + 0.6 * (raw_share - 0.3), atol=1e-15)
    assert np.array_equal(score, raw_score)
    record["calibration"] = {"lambda": 1.5, "prior_mean": 0.3}
    (folder / "run.json").write_text(json.dumps(record))
    with pytest.raises(ValueError):
        predict.load_predictor(folder)


def test_submission_of_a_calibrated_candidate_holds_the_shrunk_share(tmp_path):
    window_path, sample_path = write_fake_inputs(tmp_path / "inputs")
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"
    folder = write_gbdt_candidate(artifacts, "c99-test")
    plain = predict.predict_candidate("c99-test", test_path=window_path, sample_path=sample_path,
                                      artifacts=artifacts, candidates=candidates,
                                      out=tmp_path / "plain.csv")  # fmt: skip
    record = json.loads((folder / "run.json").read_text())
    record["calibration"] = {"lambda": 0.5, "prior_mean": 0.4}
    (folder / "run.json").write_text(json.dumps(record))
    shrunk = predict.predict_candidate("c99-test", test_path=window_path, sample_path=sample_path,
                                       artifacts=artifacts, candidates=candidates,
                                       out=tmp_path / "shrunk.csv")  # fmt: skip
    a = pd.read_csv(plain["path"], dtype={"ID": str})
    b = pd.read_csv(shrunk["path"], dtype={"ID": str})
    assert a["ID"].tolist() == b["ID"].tolist()
    expected = 0.4 + 0.5 * (a["share_added_vessel"].to_numpy() - 0.4)
    assert np.allclose(b["share_added_vessel"].to_numpy(), expected, atol=1e-9)
    assert np.allclose(b["score_added_vessel"].to_numpy(), a["score_added_vessel"].to_numpy())

"""Inference of stage S2 (vnoise.predict) on fake windows.

This file is on the firewall's allow-list for the reader's name: the tests check that
the inference path goes through ``vnoise.infer.load_test`` and nowhere else. The real
scored file is never opened here; every input is a fake file in a temporary folder.
"""

import numpy as np
import pytest
from s2fixtures import write_fake_inputs, write_gbdt_candidate, write_nn_candidate

from vnoise import predict
from vnoise.submit import validate


@pytest.fixture
def fake(tmp_path):
    window_path, sample_path = write_fake_inputs(tmp_path / "inputs")
    return tmp_path, window_path, sample_path


@pytest.mark.parametrize("family", ["nn", "gbdt"])
def test_predict_candidate_writes_a_valid_reproducible_submission(fake, family):
    tmp_path, window_path, sample_path = fake
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"
    cid = f"c99-{family}-test"
    (write_nn_candidate if family == "nn" else write_gbdt_candidate)(artifacts, cid)
    options = dict(test_path=window_path, sample_path=sample_path, artifacts=artifacts)
    first = predict.predict_candidate(cid, candidates=candidates, **options)
    path = candidates / cid / "submission.csv"
    assert first["path"] == str(path) and first["rows"] == 1500
    assert validate(path, sample_path=sample_path) == []
    again = predict.predict_candidate(cid, out=tmp_path / "again.csv", **options)
    assert again["sha256"] == first["sha256"]


def test_inference_reads_windows_only_through_the_single_reader(fake, monkeypatch):
    tmp_path, window_path, sample_path = fake
    write_nn_candidate(tmp_path / "artifacts", "c99-nn-test")
    calls = []
    original = predict.load_test

    def spy(*args, **kwargs):
        calls.append((args, kwargs))
        return original(*args, **kwargs)

    monkeypatch.setattr(predict, "load_test", spy)
    predict.predict_candidate(
        "c99-nn-test",
        test_path=window_path,
        sample_path=sample_path,
        artifacts=tmp_path / "artifacts",
        candidates=tmp_path / "candidates",
    )
    assert len(calls) == 1 and calls[0][0] == (window_path,)


def test_predict_windows_matches_the_candidate_path(fake):
    tmp_path, _, _ = fake
    folder = write_nn_candidate(tmp_path / "artifacts", "c99-nn-test")
    rng = np.random.default_rng(3)
    X = np.round(rng.uniform(60.0, 100.0, size=(300, 15, 25)), 1).astype(np.float32)
    X[0, 2, :] = np.nan
    share, score = predict.predict_windows(folder, X)
    assert share.shape == score.shape == (300,)
    assert np.isfinite(share).all() and (share >= 0).all() and (share <= 1).all()
    again, _ = predict.predict_windows(folder, X)
    np.testing.assert_array_equal(share, again)
    # one window alone gives the same numbers as inside a batch of 300
    alone, _ = predict.predict_windows(folder, X[5:6])
    np.testing.assert_allclose(alone, share[5:6], rtol=0, atol=1e-6)


def test_unknown_family_is_refused(tmp_path):
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "run.json").write_text('{"family": "forest", "model_file": "x"}')
    with pytest.raises(ValueError, match="unknown model family"):
        predict.load_predictor(folder)

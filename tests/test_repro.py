"""Reproduction check of stage S2 (vnoise.checks.repro) on fake candidates."""

import pandas as pd
import pytest
import yaml
from s2fixtures import write_fake_inputs, write_nn_candidate

from vnoise.checks import repro
from vnoise.predict import predict_candidate


def _submission(path, values, ids=None):
    ids = ids or [f"ID_{i}" for i in range(len(values))]
    pd.DataFrame({"ID": ids, "share_added_vessel": values, "score_added_vessel": values}).to_csv(
        path, index=False
    )
    return path


def test_compare_accepts_differences_within_the_tolerance(tmp_path):
    a = _submission(tmp_path / "a.csv", [0.1, 0.2, 0.3])
    b = _submission(tmp_path / "b.csv", [0.1, 0.2 + 5e-7, 0.3])
    c = _submission(tmp_path / "c.csv", [0.1, 0.2 + 2e-6, 0.3])
    assert repro.compare(a, a)[0]
    assert repro.compare(a, b)[0]
    ok, summary = repro.compare(a, c)
    assert not ok and "largest difference" in summary


def test_compare_refuses_reordered_ids(tmp_path):
    a = _submission(tmp_path / "a.csv", [0.1, 0.2], ids=["x", "y"])
    b = _submission(tmp_path / "b.csv", [0.2, 0.1], ids=["y", "x"])
    ok, summary = repro.compare(a, b)
    assert not ok and "order" in summary


@pytest.fixture
def candidate(tmp_path):
    window_path, sample_path = write_fake_inputs(tmp_path / "inputs")
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"
    write_nn_candidate(artifacts, "c99-nn-test")
    options = dict(test_path=window_path, sample_path=sample_path, artifacts=artifacts)
    predict_candidate("c99-nn-test", candidates=candidates, **options)
    return candidates, options


def test_reproduce_passes_for_an_untouched_submission(candidate):
    candidates, options = candidate
    ok, summary = repro.reproduce("c99-nn-test", candidates=candidates, **options)
    assert ok, summary
    assert "largest difference 0" in summary


def test_reproduce_fails_when_the_submission_was_edited(candidate):
    candidates, options = candidate
    path = candidates / "c99-nn-test" / "submission.csv"
    frame = pd.read_csv(path, dtype={"ID": str})
    frame.loc[0, "share_added_vessel"] = min(1.0, frame.loc[0, "share_added_vessel"] + 1e-3)
    frame.to_csv(path, index=False)
    ok, _ = repro.reproduce("c99-nn-test", candidates=candidates, **options)
    assert not ok


def test_reproduce_reports_missing_weights_as_a_failure(candidate, tmp_path):
    candidates, options = candidate
    options = {**options, "artifacts": tmp_path / "nowhere"}
    ok, summary = repro.reproduce("c99-nn-test", candidates=candidates, **options)
    assert not ok and "regeneration failed" in summary


def test_s2_candidates_are_the_cards_with_a_decision(tmp_path):
    for cid, card in (
        ("c00-constant", {"cid": "c00-constant", "family": "constant"}),
        ("c01-nn-v6mix", {"cid": "c01-nn-v6mix", "decision": "D-021"}),
    ):
        (tmp_path / cid).mkdir()
        (tmp_path / cid / "card.yaml").write_text(yaml.safe_dump(card))
    assert repro.s2_candidates(tmp_path) == ["c01-nn-v6mix"]

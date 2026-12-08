"""Submission validator, writer and the constant candidate (SPEC AC1, I5; S0 criterion C6)."""

import hashlib

import numpy as np
import pandas as pd
import pytest
import yaml
from conftest import require_path

from vnoise import submit
from vnoise.io import paths

IDS = [f"{i:024x}" for i in range(1500)]

I5_CARD_FIELDS = {
    "cid", "created_utc", "git_commit", "variant_ids", "family", "seeds", "train_data",
    "val_scores", "calibration_split", "infer_cmd", "submission_sha256",
}  # fmt: skip


@pytest.fixture
def sample(tmp_path):
    path = tmp_path / "sample.csv"
    pd.DataFrame({"ID": IDS, "share_added_vessel": 0.0, "score_added_vessel": 0.5}).to_csv(
        path, index=False
    )
    return path


def _frame(share="0.1", score="0.5") -> pd.DataFrame:
    return pd.DataFrame({"ID": IDS, "share_added_vessel": share, "score_added_vessel": score})


def _save(tmp_path, frame, **kwargs):
    path = tmp_path / "submission.csv"
    frame.to_csv(path, **{"index": False, **kwargs})
    return path


def test_validate_accepts_constant(tmp_path, sample):
    assert submit.validate(_save(tmp_path, _frame()), sample_path=sample) == []


def test_validate_accepts_the_interval_ends_and_any_row_order(tmp_path, sample):
    frame = _frame()
    frame.loc[0, "share_added_vessel"] = "0"
    frame.loc[1, "share_added_vessel"] = "1"
    frame.loc[2, "score_added_vessel"] = "1e-3"
    frame = frame.sample(frac=1.0, random_state=0)
    assert submit.validate(_save(tmp_path, frame), sample_path=sample) == []


def _swap_columns(frame):
    return frame[["ID", "score_added_vessel", "share_added_vessel"]]


def _drop_row(frame):
    return frame.iloc[:-1]


def _duplicate_id(frame):
    frame.loc[1499, "ID"] = frame.loc[0, "ID"]
    return frame


def _unknown_id(frame):
    frame.loc[7, "ID"] = "not-in-the-sample"
    return frame


def _cell(column, value):
    def change(frame):
        frame.loc[3, column] = value
        return frame

    return change


@pytest.mark.parametrize(
    ("damage", "fragment"),
    [
        (_swap_columns, "columns"),
        (_drop_row, "1,499 rows"),
        (_duplicate_id, "duplicate"),
        (_unknown_id, "IDs differ"),
        (_cell("share_added_vessel", "-0.0001"), "share_added_vessel: 1 value(s) outside [0, 1]"),
        (_cell("score_added_vessel", "1.0001"), "score_added_vessel: 1 value(s) outside [0, 1]"),
        (_cell("share_added_vessel", "nan"), "share_added_vessel: 1 value(s) not finite"),
        (_cell("score_added_vessel", "inf"), "score_added_vessel: 1 value(s) not finite"),
        (_cell("share_added_vessel", "abc"), "share_added_vessel: 1 cell(s) are not a number"),
        (_cell("score_added_vessel", ""), "score_added_vessel: 1 cell(s) are not a number"),
    ],
    ids=["column-order", "1499-rows", "duplicate-id", "unknown-id", "below-0", "above-1",
         "nan", "inf", "text", "empty-cell"],
)  # fmt: skip
def test_validate_rejects(tmp_path, sample, damage, fragment):
    problems = submit.validate(_save(tmp_path, damage(_frame())), sample_path=sample)
    assert any(fragment in problem for problem in problems), problems


def test_validate_rejects_an_extra_index_column(tmp_path, sample):
    problems = submit.validate(_save(tmp_path, _frame(), index=True), sample_path=sample)
    assert any("columns" in problem for problem in problems), problems


def test_validate_reports_an_unreadable_file(tmp_path, sample):
    problems = submit.validate(tmp_path / "absent.csv", sample_path=sample)
    assert len(problems) == 1 and "cannot read" in problems[0]


def test_write_submission_orders_like_sample(tmp_path, sample):
    rng = np.random.default_rng(0)
    order = rng.permutation(1500)
    ids = [IDS[i] for i in order]
    share = order / 1499.0  # the value identifies the ID it belongs to
    out = tmp_path / "out" / "submission.csv"
    digest = submit.write_submission(ids, share, np.full(1500, 0.5), out, sample_path=sample)
    written = pd.read_csv(out, dtype={"ID": str})
    assert written["ID"].tolist() == IDS
    np.testing.assert_allclose(written["share_added_vessel"], np.arange(1500) / 1499.0)
    assert digest == hashlib.sha256(out.read_bytes()).hexdigest()
    assert submit.validate(out, sample_path=sample) == []


def test_write_submission_refuses_invalid_predictions(tmp_path, sample):
    out = tmp_path / "submission.csv"
    share = np.full(1500, 0.1)
    share[10] = 1.5
    with pytest.raises(ValueError, match="outside"):
        submit.write_submission(IDS, share, np.full(1500, 0.5), out, sample_path=sample)
    with pytest.raises(ValueError, match="IDs"):
        submit.write_submission(IDS[:-1] + ["x"], np.full(1500, 0.1), np.full(1500, 0.5), out,
                                sample_path=sample)  # fmt: skip
    assert list(tmp_path.glob("submission*")) == []  # nothing is left behind


def test_constant_candidate_card_has_all_i5_fields(tmp_path, sample):
    out_dir = tmp_path / "c00-constant"
    submit.write_constant_candidate(out_dir, share=0.1, score=0.5, sample_path=sample)
    card = yaml.safe_load((out_dir / "card.yaml").read_text())
    assert I5_CARD_FIELDS <= set(card)
    assert card["cid"] == "c00-constant" and card["family"] == "constant"
    assert card["variant_ids"] == [] and card["seeds"] == []
    submission = out_dir / "submission.csv"
    assert card["submission_sha256"] == hashlib.sha256(submission.read_bytes()).hexdigest()
    assert "vnoise.submit constant --share 0.1 --score 0.5" in card["infer_cmd"]
    written = pd.read_csv(submission)
    assert (written["share_added_vessel"] == 0.1).all() and (
        written["score_added_vessel"] == 0.5
    ).all()
    assert submit.validate(submission, sample_path=sample) == []


def test_cli_validate_prints_pass_or_fail(tmp_path, sample, capsys):
    good = _save(tmp_path, _frame())
    assert submit.main(["validate", str(good), "--sample", str(sample)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("PASS") and "rows=1500" in out and "sha256=" in out

    bad = tmp_path / "bad.csv"
    _cell("share_added_vessel", "2")(_frame()).to_csv(bad, index=False)
    assert submit.main(["validate", str(bad), "--sample", str(sample)]) == 1
    out = capsys.readouterr().out
    assert out.startswith("FAIL") and "outside [0, 1]" in out


def test_competition_sample_has_1500_unique_ids():
    require_path(paths.SAMPLE_SUBMISSION)
    ids = submit.sample_ids()
    assert len(ids) == 1500 and len(set(ids)) == 1500


def test_committed_constant_candidate_is_valid():
    submission = require_path(paths.CANDIDATES / "c00-constant" / "submission.csv")
    require_path(paths.SAMPLE_SUBMISSION)
    assert submit.validate(submission) == []
    written = pd.read_csv(submission)
    assert (written["share_added_vessel"] == 0.1).all() and (
        written["score_added_vessel"] == 0.5
    ).all()
    card = yaml.safe_load((submission.parent / "card.yaml").read_text())
    assert I5_CARD_FIELDS <= set(card)
    assert card["submission_sha256"] == hashlib.sha256(submission.read_bytes()).hexdigest()

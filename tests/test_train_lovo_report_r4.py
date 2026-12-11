"""Round 4 additions to the round report: ensembles, the round's own rule and C6 (c)."""

import pandas as pd
import pytest

from vnoise import train_lovo as lovo


def _summary(family, mean, lam=1.0):
    return {"family": family, "lambda_star": lam, "criterion_b": {"mean_at_lambda": mean}}


def test_rule_lines_keep_the_rule_of_round_three_unless_the_inputs_give_one():
    summaries = [_summary("gbdt-hgb", 0.88), _summary("nn-tfmixer-rel", 0.86)]
    default = lovo.rule_lines({}, summaries)
    assert len(default) == 1 and default[0].startswith("Rule (D-030)")
    assert "**gbdt-hgb**" in default[0] and "v7-relchan and v8-mix-relchan" in default[0]
    assert lovo.rule_lines({"rule_text": "Rule (D-033): both."}, summaries) == [
        "Rule (D-033): both."
    ]


def test_run_row_of_an_ensemble_names_its_members_and_their_training_time():
    record = {
        "family": "ensemble", "config_name": "ensemble(3 x gbdt-hgb)", "variants": ["v6-mix"],
        "split": "train", "seed": [1, 2, 3], "n_windows": 900000, "seconds": 0.4,
        "peak_rss_mb": None, "member_train_seconds": 301.2, "member_peak_rss_mb": 4224.0,
        "members": [{"config_name": "gbdt-hgb", "seed": s, "weight": 1 / 3} for s in (1, 2, 3)],
    }  # fmt: skip
    row = lovo._run_row("twin", "scratch/x", record, 0.3501)
    assert "| 1, 2, 3 | 900,000 | 301 | 4224 | 0.3501 |" in row
    assert "3 members: gbdt-hgb s1 x 0.33, gbdt-hgb s2 x 0.33, gbdt-hgb s3 x 0.33" in row
    trees = {"family": "gbdt", "config_name": "gbdt-hgb", "variants": ["v6-mix"],
             "split": "train", "seed": 1, "n_windows": 300000, "seconds": 98.2,
             "peak_rss_mb": 4224.0, "n_iter": 1000}  # fmt: skip
    assert "| 1 | 300,000 | 98 | 4224 | 0.3509 | 1000 trees |" in lovo._run_row(
        "twin", "scratch/y", trees, 0.3509
    )


def _grid(folder, scores, lam=1.0, half=0.01, variant="v8-mix-relchan"):
    folder.mkdir(parents=True)
    rows = [
        {"variant": variant, "split": split, "lambda": lam, "prior_mean": 0.35,
         "one_minus_rmse": value, "ci_low": value - half, "ci_high": value + half}
        for split, value in scores.items()
    ]  # fmt: skip
    rows.append({"variant": "v6-mix", "split": "period", "lambda": lam, "prior_mean": 0.35,
                 "one_minus_rmse": 0.5, "ci_low": 0.4, "ci_high": 0.6})  # fmt: skip
    pd.DataFrame(rows).to_csv(folder / lovo.SCORES_GRID, index=False)
    return folder


def test_criterion_c_compares_with_the_reference_minus_half_its_interval(tmp_path):
    reference = _grid(tmp_path / "ref", {"period": 0.8865, "station": 0.8702}, half=0.0136)
    better = _grid(tmp_path / "a", {"period": 0.8900, "station": 0.8867}, lam=0.9)
    table = lovo.criterion_c(better, 0.9, reference, 1.0)
    assert table["split"].tolist() == ["period", "station"]
    assert table["threshold"].tolist() == pytest.approx([0.8729, 0.8566])
    assert table["not_lower"].tolist() == [True, True]
    worse = _grid(tmp_path / "b", {"period": 0.8700, "station": 0.8620})
    table = lovo.criterion_c(worse, 1.0, reference, 1.0)
    assert table["not_lower"].tolist() == [False, True]
    with pytest.raises(RuntimeError, match="not scored"):
        lovo.criterion_c(worse, 0.5, reference, 1.0)


def test_criterion_c_section_is_written_only_when_the_inputs_name_a_reference(tmp_path):
    assert lovo.criterion_c_lines({"twins": []}) == []
    reference = _grid(tmp_path / "ref", {"period": 0.8865, "station": 0.8702}, half=0.0136)
    first = _grid(tmp_path / "a", {"period": 0.8900, "station": 0.8867})
    second = _grid(tmp_path / "b", {"period": 0.8700, "station": 0.8620})
    inputs = {
        "c6c": {"name": "twin of the reference", "eval": str(reference), "lambda": 1.0},
        "twins": [
            {"name": "twin one", "eval": str(first), "lambda": 1.0, "candidate": "c07-x"},
            {"name": "twin two", "eval": str(second), "lambda": 1.0, "candidate": "c08-y"},
        ],
    }
    lines = lovo.criterion_c_lines(inputs)
    text = "\n".join(lines)
    assert "criterion C6 (c) on v8-mix-relchan" in lines[0]
    assert "| twin one | v8-mix-relchan/period | 0.8900 | 0.8865 | 0.0136 | 0.8729 | yes |" in text
    assert "| twin two | v8-mix-relchan/period | 0.8700 | 0.8865 | 0.0136 | 0.8729 | no |" in text
    assert "C6 (c) for `c07-x`: **PASS**." in text
    assert "C6 (c) for `c08-y`: **NOT MET**." in text

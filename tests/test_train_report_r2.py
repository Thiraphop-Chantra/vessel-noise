"""Round-report sections added in stage S2 round 2 (vnoise.train_report, DECISIONS D-023)."""

import json

import pandas as pd
import pytest
import yaml

from vnoise import train_report
from vnoise import train_stress as stress


def test_c6_reference_threshold_is_the_point_minus_half_the_interval():
    scores = pd.DataFrame(
        [
            {"variant": "v6-mix", "split": "period", "one_minus_rmse": 0.93, "ci_low": 0.91,
             "ci_high": 0.95},
            {"variant": "v6-mix", "split": "station", "one_minus_rmse": 0.90, "ci_low": 0.86,
             "ci_high": 0.92},
            {"variant": "v1-base", "split": "period", "one_minus_rmse": 0.99, "ci_low": 0.98,
             "ci_high": 1.0},
        ]
    )  # fmt: skip
    thresholds = train_report.c6_reference_thresholds(scores)
    assert thresholds == pytest.approx({"v6-mix/period": 0.91, "v6-mix/station": 0.87})


def _run(folder, run_id, family, stress_value, v6_scores):
    folder.mkdir(parents=True)
    record = {
        "run_id": run_id, "family": family, "config_name": f"{family}-cfg", "variant": "v6-mix",
        "split": "train", "seed": 1, "n_windows": 1000, "seconds": 10.0, "peak_rss_mb": 100.0,
        "n_iter": 5, "train_rmse": 0.1, "steps": 4, "params": 10, "windows_per_s": 100.0,
        "device": "cpu", "monitor_history": [],
    }  # fmt: skip
    (folder / "run.json").write_text(json.dumps(record))
    rows = [
        {"variant": "v6-mix", "split": split, "n": 2000, "one_minus_rmse": value,
         "ci_low": value - 0.01, "ci_high": value + 0.01, "rmse": 1 - value, "auc": 0.9,
         "auc_low": 0.85, "auc_high": 0.95}
        for split, value in zip(("period", "station"), v6_scores, strict=True)
    ]  # fmt: skip
    pd.DataFrame(rows).to_csv(folder / "scores.csv", index=False)
    pd.DataFrame(
        [{"condition": c, "variant": "v6-mix", "split": s, "n": 2000,
          "one_minus_rmse": stress_value, "rmse": 1 - stress_value, "auc": 0.7,
          "mean_target": 0.3, "mean_prediction": 0.35}
         for c in stress.CONDITIONS for s in ("period", "station")]
    ).to_csv(folder / stress.STRESS_FILE, index=False)  # fmt: skip
    return folder


def test_report_writes_the_stress_and_second_c6_sections(tmp_path):
    runs = [
        _run(tmp_path / "runs" / "nn-rel", "nn-rel", "nn", 0.8125, (0.935, 0.905)),
        _run(tmp_path / "runs" / "gbdt-rel", "gbdt-rel", "gbdt", 0.7750, (0.90, 0.88)),
    ]
    reference = _run(tmp_path / "runs" / "ref", "ref", "nn", 0.70, (0.94, 0.91))
    baselines = pd.DataFrame(
        [{"baseline": b, "variant": "v6-mix", "split": s, "n": 2000, "one_minus_rmse": 0.6,
          "ci_low": 0.59, "ci_high": 0.61, "rmse": 0.4, "auc": 0.5, "auc_low": 0.5,
          "auc_high": 0.5}
         for b in ("constant", "physics") for s in ("period", "station")]
    )  # fmt: skip
    baselines_csv = tmp_path / "baselines.csv"
    baselines.to_csv(baselines_csv, index=False)
    stress_baselines = pd.DataFrame(
        [{"model": "baseline constant", "condition": c, "variant": "v6-mix", "split": s,
          "n": 2000, "one_minus_rmse": 0.6, "rmse": 0.4, "auc": 0.5, "mean_target": 0.3,
          "mean_prediction": 0.35}
         for c in stress.CONDITIONS for s in ("period", "station")]
    )  # fmt: skip
    stress_csv = tmp_path / "stress_baselines.csv"
    stress_baselines.to_csv(stress_csv, index=False)
    _, _, ranking = stress.select_candidates(runs, baselines)
    selection_csv = tmp_path / "selection.csv"
    ranking.to_csv(selection_csv, index=False)
    candidates = tmp_path / "candidates"
    for cid, twin in (("c03-nnrel-test", "nn-rel"), ("c04-gbdtrel-test", "gbdt-rel")):
        (candidates / cid).mkdir(parents=True)
        card = {"cid": cid, "decision": "D-999", "val_scores": {"twin_run": twin}}
        (candidates / cid / "card.yaml").write_text(yaml.safe_dump(card))
    (candidates / "c01-old").mkdir(parents=True)
    old = {"cid": "c01-old", "decision": "D-021", "val_scores": {"twin_run": "ref"}}
    (candidates / "c01-old" / "card.yaml").write_text(yaml.safe_dump(old))
    out = tmp_path / "report.md"
    train_report.write_report(
        2, [*runs, reference], baselines_csv, out, candidates=candidates,
        stress_baselines=stress_csv, selection=selection_csv, c6_reference=reference,
        cids=["c03-nnrel-test", "c04-gbdtrel-test"],
    )  # fmt: skip
    text = out.read_text()
    assert "## Stress battery" in text
    stress_rows = [line for line in text.splitlines() if line.startswith("| `nn-rel` ")]
    assert stress_rows and "0.8125" in stress_rows[0]
    assert any(line.startswith("| baseline constant ") for line in text.splitlines())
    assert "## Candidate rule" in text and "first" in text
    # thresholds of the reference (0.94 - 0.01, 0.91 - 0.01): the network passes, the trees not
    assert "0.9300" in text and "0.9000" in text
    assert "c03-nnrel-test: PASS" in text
    assert "c04-gbdtrel-test: FAIL" in text
    # the first-part tables cover the candidates named, not the older card
    assert "#### c03-nnrel-test" in text and "#### c01-old" not in text

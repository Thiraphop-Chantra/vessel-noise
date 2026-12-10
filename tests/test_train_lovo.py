"""Stage S2 round 3: leave-one-variant-out table, lambda* and criteria C6 (a), (b)."""

import json

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT, require_path

from vnoise import eval as ev
from vnoise import train_lovo as lovo
from vnoise.sim.variants import load_variant


def test_plan_leaves_out_h_and_the_combined_variants_that_draw_it():
    plan = dict(lovo.lovo_plan())
    assert plan == {
        "v7-relchan": ("v1-base", "v2-trajectory", "v3-channel", "v4-prior", "v5-data", "v6-mix"),
        "v1-base": ("v2-trajectory", "v3-channel", "v4-prior", "v5-data", "v7-relchan"),
        "v2-trajectory": ("v1-base", "v3-channel", "v4-prior", "v5-data", "v7-relchan"),
        "v3-channel": ("v1-base", "v2-trajectory", "v4-prior", "v5-data", "v7-relchan"),
        "v4-prior": ("v1-base", "v2-trajectory", "v3-channel", "v5-data", "v7-relchan"),
        "v5-data": ("v1-base", "v2-trajectory", "v3-channel", "v4-prior", "v7-relchan"),
    }


def _options(spec):
    return {
        "trajectory": set(spec.trajectory.modes),
        "channel": set(spec.channel.modes),
        "prior": set(spec.energy.share_prior),
        "weighting": set(spec.background.weighting),
        "min_valid": set(spec.background.min_valid_minutes),
        "rounding": set(spec.rounding.modes),
        "synthetic_missing": {spec.missing.synthetic_prob > 0},
    }


def _draws(combined, single):
    a, b = _options(combined), _options(single)
    if True in b["synthetic_missing"] and True not in a["synthetic_missing"]:
        return False
    return all(b[axis] <= a[axis] for axis in a if axis != "synthetic_missing")


def test_combined_covers_matches_the_frozen_files():
    require_path(ROOT / "configs" / "variants-b" / "v8-mix-relchan.yaml")
    singles = [*lovo.SET_A_HELD_OUT, *lovo.SET_B_HYPOTHESIS]
    for combined, covered in lovo.COMBINED_COVERS.items():
        spec = load_variant(combined)
        assert spec.combined
        for single in singles:
            single_spec = load_variant(single)
            assert not single_spec.combined
            assert _draws(spec, single_spec) == (single in covered), (combined, single)


def _clustered(n=400, seed=0):
    rng = np.random.default_rng(seed)
    y = np.clip(rng.uniform(-0.2, 1.0, n), 0.0, 1.0)
    p = np.clip(y + rng.normal(0, 0.15, n), 0.0, 1.0)
    bg = [f"site|rec|day{d}" for d in rng.integers(0, 17, n)]
    hull = np.where(y > 0, [f"h{h}" for h in rng.integers(0, 9, n)], "")
    return y, p, bg, hull


def test_resample_interval_equals_the_eval_bootstrap():
    y, p, bg, hull = _clustered()
    added = (y > 0).astype(int)
    expected = ev.bootstrap(y, added, p, p, bg, hull, b=200)
    draws = lovo.resample_scores(y, p, bg, hull, b=200)
    assert draws.shape == (1, 200)
    low, high = lovo.percentile_interval(draws[0])
    assert low == pytest.approx(expected["one_minus_rmse_ci"][0], abs=1e-12)
    assert high == pytest.approx(expected["one_minus_rmse_ci"][1], abs=1e-12)
    rows = lovo.resample_scores(y, np.stack([p, np.full_like(p, 0.3)]), bg, hull, b=200)
    assert np.allclose(rows[0], draws[0])


def _table(scores_by_lambda):
    rows = []
    for lam in lovo.LAMBDA_GRID:
        for h in lovo.HELD_OUT:
            for split in ev.VAL_SPLITS:
                rows.append({"held_out": h, "split": split, "lambda": lam,
                             "one_minus_rmse": scores_by_lambda(lam, h, split),
                             "ci_low": 0.0, "ci_high": 1.0, "prior_mean": 0.37})  # fmt: skip
    return pd.DataFrame(rows)


def test_select_lambda_takes_the_best_mean_and_the_smaller_on_ties():
    peak = _table(lambda lam, h, s: 0.8 - (lam - 0.7) ** 2)
    assert lovo.select_lambda(peak) == 0.7
    flat = _table(lambda lam, h, s: 0.8 if lam >= 0.6 else 0.7)
    assert lovo.select_lambda(flat) == 0.6
    rising = _table(lambda lam, h, s: 0.6 + 0.2 * lam + (0.01 if h == "v7-relchan" else 0))
    assert lovo.select_lambda(rising) == 1.0
    with pytest.raises(ValueError, match="expected"):
        lovo.select_lambda(rising.iloc[1:])


def test_lambda_from_table_reads_back_what_the_table_file_holds(tmp_path):
    path = tmp_path / "lovo.csv"
    _table(lambda lam, h, s: 0.8 - (lam - 0.4) ** 2).to_csv(path, index=False)
    assert lovo.lambda_from_table(path) == 0.4


def test_lambda_means_and_criterion_b():
    table = _table(lambda lam, h, s: 0.65 + 0.2 * lam)
    draws = {}
    for h in lovo.HELD_OUT:
        for split in ev.VAL_SPLITS:
            base = np.array([0.65 + 0.2 * lam for lam in lovo.LAMBDA_GRID])[:, None]
            draws[f"{h}__{split}"] = base + np.linspace(-0.02, 0.02, 101)[None, :]
    means = lovo.lambda_means(table, draws)
    assert len(means) == 11 and means["n_sets"].eq(12).all()
    top = means.iloc[-1]
    assert top["mean_one_minus_rmse"] == pytest.approx(0.85)
    assert top["half_width"] == pytest.approx(0.019, abs=1e-9)  # 2.5-97.5% of 101 even points
    verdict = lovo.criterion_b(means, 1.0)
    assert verdict["passes"] and verdict["gain"] == pytest.approx(0.2)
    assert not lovo.criterion_b(means, 0.0)["passes"]
    narrow = lovo.criterion_b(means.assign(half_width=0.5), 1.0)
    assert not narrow["passes"]


def test_pair_and_family_rules():
    assert lovo.pair_for(1.0) == ("v7-relchan", "v8-mix-relchan")
    assert lovo.pair_for(0.9) == ("v7-relchan", "v6-mix")

    def summary(name, mean):
        return {"family": name, "criterion_b": {"mean_at_lambda": mean}}

    assert lovo.choose_family([summary("a", 0.80), summary("b", 0.82)])["family"] == "b"
    assert lovo.choose_family([summary("a", 0.80), summary("b", 0.80)])["family"] == "a"


def test_training_mean_share_prefers_the_record(tmp_path):
    (tmp_path / "run.json").write_text(json.dumps({"family": "gbdt", "train_mean_target": 0.35}))
    assert lovo.training_mean_share(tmp_path) == 0.35
    (tmp_path / "run.json").write_text(json.dumps({"family": "gbdt", "train_mean_share": 0.4,
                                                   "train_mean_target": 0.35}))  # fmt: skip
    assert lovo.training_mean_share(tmp_path) == 0.4
    (tmp_path / "run.json").write_text(json.dumps({"family": "gbdt"}))
    with pytest.raises(ValueError):
        lovo.training_mean_share(tmp_path)


def test_criterion_a_averages_the_declared_variant_sets(tmp_path):
    pairs = (("period", 0.80), ("station", 0.70))
    rows = [{"variant": "v7-relchan", "split": s, "lambda": lam, "prior_mean": 0.37,
             "one_minus_rmse": value, "ci_low": 0, "ci_high": 1}
            for s, value in pairs for lam in (0.9, 1.0)]  # fmt: skip
    pd.DataFrame(rows).to_csv(tmp_path / "scores_lambda.csv", index=False)
    baselines = pd.DataFrame(
        [{"baseline": b, "variant": "v7-relchan", "split": s, "one_minus_rmse": v}
         for b, s, v in (("constant", "period", 0.67), ("constant", "station", 0.67),
                         ("physics", "period", 0.62), ("physics", "station", 0.72))]
    )  # fmt: skip
    verdict = lovo.criterion_a(tmp_path, 1.0, ["v7-relchan"], baselines)
    assert verdict.iloc[0]["one_minus_rmse"] == pytest.approx(0.75)
    assert verdict.iloc[0]["physics"] == pytest.approx(0.67)
    assert bool(verdict.iloc[0]["beats_both"])
    weak = pd.DataFrame(rows).assign(one_minus_rmse=0.6)
    weak.to_csv(tmp_path / "scores_lambda.csv", index=False)
    assert not bool(lovo.criterion_a(tmp_path, 1.0, ["v7-relchan"], baselines)["beats_both"][0])


def test_evaluate_all_writes_the_grid_on_frozen_sets_of_both_sets(tmp_path):
    require_path(ev.VAL_ROOT / "v1-base" / "period.npz")
    require_path(ev.VAL_B_ROOT / "v7-relchan" / "period.npz")
    from s2fixtures import write_gbdt_candidate

    run = write_gbdt_candidate(tmp_path / "artifacts", "c99-test")
    record = json.loads((run / "run.json").read_text())
    (run / "run.json").write_text(json.dumps({**record, "train_mean_share": 0.37}))
    sets = [("v1-base", "period"), ("v7-relchan", "period")]
    summary = lovo.evaluate_all(run, tmp_path / "eval", sets=sets, b=30)
    assert summary["prior_mean"] == 0.37 and summary["sets"] == [
        "v1-base/period",
        "v7-relchan/period",
    ]
    raw = pd.read_csv(tmp_path / "eval" / "scores16.csv")
    grid = pd.read_csv(tmp_path / "eval" / "scores_lambda.csv")
    assert len(raw) == 2 and len(grid) == 2 * len(lovo.LAMBDA_GRID)
    for r in raw.to_dict("records"):
        same = grid[(grid["variant"] == r["variant"]) & (grid["lambda"] == 1.0)].iloc[0]
        assert same["one_minus_rmse"] == pytest.approx(r["one_minus_rmse"], abs=1e-12)
        assert same["ci_low"] == pytest.approx(r["ci_low"], abs=1e-12)
        assert same["ci_high"] == pytest.approx(r["ci_high"], abs=1e-12)
    zero = grid[grid["lambda"] == 0.0]
    valset = ev.load_val("v1-base", "period")
    expected = 1.0 - ev.rmse(valset.y_share, np.full(len(valset.y_share), 0.37))
    assert zero.iloc[0]["one_minus_rmse"] == pytest.approx(expected, abs=1e-12)
    with np.load(tmp_path / "eval" / "resamples.npz") as data:
        assert data["v7-relchan__period"].shape == (len(lovo.LAMBDA_GRID), 30)

"""Stress battery of stage S2 round 2 (vnoise.train_stress, DECISIONS D-023).

Every condition is a fixed transformation of frozen validation windows whose target is
recomputed from the stored components; the expected values below are derived by hand
from the official definition (added over total energy on the observed cells).
"""

import json

import numpy as np
import pandas as pd
import pytest
from s2fixtures import write_gbdt_candidate
from simconfig import MIXED, config, fake_sources

from vnoise import eval as ev
from vnoise import train_stress as stress
from vnoise.sim import make_batch
from vnoise.sim.variants import parse_variant

SOURCES, _ = fake_sources()
SPEC = parse_variant(config(**MIXED), source="test")


def _simulated(n=40, seed=5, split="period"):
    batch = make_batch(SPEC, n, "train", seed, components=True, sources=SOURCES)
    assert batch.background is not None and batch.added is not None
    with np.errstate(divide="ignore", invalid="ignore"):
        background_db = (10.0 * np.log10(batch.background)).astype(np.float32)
    return ev.ValSet(
        variant="v6-mix",
        split=split,
        seed=seed,
        X=batch.X,
        y_share=batch.y_share,
        y_added=batch.y_added,
        meta=batch.meta,
        background_db=background_db,
        added=batch.added.astype(np.float32),
    )


def _flat(split="period"):
    """Two windows, 60 dB of background in every cell: the first without an addition, the
    second with an addition as strong as the background in every cell (share 0.5)."""
    background_db = np.full((2, 15, 25), 60.0, dtype=np.float32)
    added = np.zeros((2, 15, 25), dtype=np.float32)
    added[1] = 1.0e6  # 60 dB
    X = np.full((2, 15, 25), 60.0, dtype=np.float32)
    X[1] = 63.0  # 10 log10(2e6) = 63.01, on the 0.1 dB grid
    meta = pd.DataFrame({"site_id": [1, 1], "bg_cluster": ["a", "b"], "hull_id": ["", "h"]})
    return ev.ValSet("v6-mix", split, 0, X, np.array([0.0, 0.5]), np.array([0, 1], np.int8),
                     meta, background_db, added)  # fmt: skip


def _share(added, mixture):
    """Official target written out by hand: added over total on the observed cells."""
    observed = np.isfinite(mixture)
    top = np.where(observed, added, 0.0).sum(axis=(1, 2))
    bottom = np.where(observed, mixture, 0.0).sum(axis=(1, 2))
    return top / bottom


def test_unknown_condition_is_refused():
    with pytest.raises(ValueError, match="condition"):
        stress.perturb(_flat(), "rain")


def test_none_keeps_the_frozen_windows():
    valset = _simulated()
    out = stress.perturb(valset, "none")
    np.testing.assert_array_equal(out.X, valset.X)
    np.testing.assert_array_equal(out.y_share, valset.y_share)
    np.testing.assert_array_equal(out.y_added, valset.y_added)


@pytest.mark.parametrize(("condition", "shift"), [("level_plus_10db", 10.0),
                                                  ("level_minus_10db", -10.0)])  # fmt: skip
def test_level_shift_moves_every_cell_and_keeps_the_target(condition, shift):
    valset = _simulated()
    out = stress.perturb(valset, condition)
    observed = np.isfinite(valset.X)
    np.testing.assert_array_equal(np.isfinite(out.X), observed)
    np.testing.assert_allclose(out.X[observed] - valset.X[observed], shift, atol=1e-4)
    np.testing.assert_array_equal(out.y_share, valset.y_share)
    np.testing.assert_array_equal(out.y_added, valset.y_added)


def test_background_tilt_up_on_hand_made_windows():
    out = stress.perturb(_flat(), "background_tilt_plus_6db")
    # window without addition: +6 dB per decade around 1 kHz, so -9 dB at 31.6 Hz,
    # 0 dB at 1 kHz and +5.4 dB at 7.94 kHz, in every minute
    np.testing.assert_allclose(out.X[0, :, 0], 51.0, atol=1e-4)
    np.testing.assert_allclose(out.X[0, :, 15], 60.0, atol=1e-4)
    np.testing.assert_allclose(out.X[0, :, 24], 65.4, atol=1e-4)
    assert out.y_share[0] == 0.0 and out.y_added[0] == 0
    # window with an addition equal to the background: only the background is tilted
    gains_db = -9.0 + 0.6 * np.arange(25)
    expected = 25.0 / np.sum(1.0 + 10.0 ** (gains_db / 10.0))
    assert out.y_share[1] == pytest.approx(expected, rel=1e-6)
    assert out.y_added[1] == 1


def test_background_tilt_down_on_hand_made_windows():
    out = stress.perturb(_flat(), "background_tilt_minus_6db")
    np.testing.assert_allclose(out.X[0, :, 0], 69.0, atol=1e-4)
    np.testing.assert_allclose(out.X[0, :, 24], 54.6, atol=1e-4)
    gains_db = 9.0 - 0.6 * np.arange(25)
    expected = 25.0 / np.sum(1.0 + 10.0 ** (gains_db / 10.0))
    assert out.y_share[1] == pytest.approx(expected, rel=1e-6)


def test_top_four_bands_missing_rescores_on_the_remaining_bands():
    valset = _simulated()
    out = stress.perturb(valset, "top_4_bands_missing")
    assert np.isnan(out.X[:, :, 21:]).all()
    np.testing.assert_array_equal(out.X[:, :, :21], valset.X[:, :, :21])
    background = 10.0 ** (valset.background_db[:, :, :21].astype(np.float64) / 10.0)
    added = valset.added[:, :, :21].astype(np.float64)
    np.testing.assert_allclose(out.y_share, _share(added, background + added), rtol=1e-9)
    np.testing.assert_array_equal(out.y_added, (out.y_share > 0).astype(np.int8))


def test_six_minutes_keeps_six_observed_minutes_and_rescores():
    valset = _simulated()
    out = stress.perturb(valset, "six_minutes_observed")
    before = np.isfinite(valset.X).any(axis=2).sum(axis=1)
    after = np.isfinite(out.X).any(axis=2).sum(axis=1)
    np.testing.assert_array_equal(after, np.minimum(before, 6))
    kept = np.isfinite(out.X)
    np.testing.assert_array_equal(out.X[kept], valset.X[kept])
    assert (np.isfinite(valset.X) | ~kept).all()  # nothing appears where a cell was missing
    background = 10.0 ** (valset.background_db.astype(np.float64) / 10.0)
    added = valset.added.astype(np.float64)
    mixture = np.where(kept, background + added, np.nan)
    np.testing.assert_allclose(out.y_share, _share(np.where(kept, added, np.nan), mixture),
                               rtol=1e-9)  # fmt: skip


def test_six_minutes_is_fixed_by_the_seed():
    valset = _simulated()
    first = stress.perturb(valset, "six_minutes_observed")
    again = stress.perturb(valset, "six_minutes_observed")
    other = stress.perturb(valset, "six_minutes_observed", seed=1)
    np.testing.assert_array_equal(np.isfinite(first.X), np.isfinite(again.X))
    assert not np.array_equal(np.isfinite(first.X), np.isfinite(other.X))


def test_block_jumps_move_the_background_in_three_five_minute_blocks():
    out = stress.perturb(_flat(), "background_block_jumps")
    moved = out.X[0].astype(np.float64) - 60.0  # window without addition
    blocks = moved.reshape(3, 5, 25)
    for block in blocks:
        assert np.ptp(block) <= 0.1 + 1e-4  # one offset per block, on the 0.1 dB grid
    assert np.ptp(blocks.mean(axis=(1, 2))) > 0.1
    assert out.y_share[0] == 0.0
    # with an addition, the target follows the moved background
    level = out.X[1].astype(np.float64)
    assert 0.0 < out.y_share[1] < 1.0 and np.isfinite(level).all()


def test_stress_table_has_every_condition_and_split():
    sets = [("v6-mix", "period"), ("v6-mix", "station")]

    def load(variant, split):
        return _simulated(split=split, seed=3 if split == "period" else 4)

    def zero(X):
        n = len(X)
        return np.zeros(n), np.zeros(n)

    table = stress.stress_table(zero, sets=sets, load=load)
    assert len(table) == len(stress.CONDITIONS) * 2
    assert set(table["condition"]) == set(stress.CONDITIONS)
    none = table[(table["condition"] == "none") & (table["split"] == "period")].iloc[0]
    y = load("v6-mix", "period").y_share
    assert none["one_minus_rmse"] == pytest.approx(1.0 - np.sqrt(np.mean(y**2)), rel=1e-9)
    assert (table["mean_prediction"] == 0.0).all()
    assert stress.stress_score(table) == pytest.approx(table["one_minus_rmse"].mean())


def test_evaluate_run_writes_the_stress_table_next_to_the_model(tmp_path):
    folder = write_gbdt_candidate(tmp_path / "runs", "r1")

    def load(variant, split):
        return _simulated(n=12, split=split)

    table = stress.evaluate_run(folder, load=load)
    written = pd.read_csv(folder / stress.STRESS_FILE)
    assert len(written) == len(table) == len(stress.CONDITIONS) * len(stress.STRESS_SETS)
    assert np.isfinite(written["one_minus_rmse"]).all()


def _run(tmp_path, name, family, stress_value, beats):
    folder = tmp_path / name
    folder.mkdir()
    record = {"run_id": name, "family": family, "config_name": f"{family}-cfg", "variant": "v6-mix",
              "split": "train"}  # fmt: skip
    (folder / "run.json").write_text(json.dumps(record))
    sets = [("v1-base", "period"), ("v1-base", "station")]
    value = 0.9 if beats else 0.5
    pd.DataFrame([{"variant": v, "split": s, "one_minus_rmse": value} for v, s in sets]).to_csv(
        folder / "scores.csv", index=False
    )
    pd.DataFrame(
        [{"condition": c, "variant": "v6-mix", "split": s, "one_minus_rmse": stress_value}
         for c in stress.CONDITIONS for s in ("period", "station")]
    ).to_csv(folder / stress.STRESS_FILE, index=False)  # fmt: skip
    return folder


def _baselines():
    rows = []
    for name in ("constant", "physics"):
        for split in ("period", "station"):
            rows.append({"baseline": name, "variant": "v1-base", "split": split,
                         "one_minus_rmse": 0.7})  # fmt: skip
    return pd.DataFrame(rows)


def test_select_takes_the_most_robust_passing_model_then_the_other_family(tmp_path):
    runs = [
        _run(tmp_path, "nn-a", "nn", 0.80, True),
        _run(tmp_path, "gbdt-b", "gbdt", 0.85, True),
        _run(tmp_path, "gbdt-c", "gbdt", 0.83, True),
        _run(tmp_path, "nn-d", "nn", 0.95, False),  # most robust, but fails C6
    ]
    first, second, ranking = stress.select_candidates(runs, _baselines())
    assert (first, second) == ("gbdt-b", "nn-a")
    assert ranking["run_id"].tolist()[0] == "nn-d" and not ranking["passes_c6"].iloc[0]


def test_select_falls_back_to_the_next_model_when_the_other_family_has_none(tmp_path):
    runs = [
        _run(tmp_path, "gbdt-b", "gbdt", 0.85, True),
        _run(tmp_path, "gbdt-c", "gbdt", 0.83, True),
        _run(tmp_path, "nn-d", "nn", 0.95, False),
    ]
    first, second, _ = stress.select_candidates(runs, _baselines())
    assert (first, second) == ("gbdt-b", "gbdt-c")


def test_baseline_rows_are_scored_like_models():
    def load(variant, split):
        return _simulated(n=12, split=split)

    def fake_make(variant, n, split, seed, components=False):
        return make_batch(SPEC, n, "train", seed, components=components, sources=SOURCES)

    table = stress.baseline_tables(load=load, make=fake_make, fit_n=50)
    assert set(table["model"]) == {"baseline constant", "baseline physics"}
    assert len(table) == 2 * len(stress.CONDITIONS) * len(stress.STRESS_SETS)


def test_select_refuses_a_run_not_trained_on_split_train(tmp_path):
    # D-023 ranks twins on split train only; a final version on split all has seen the
    # backgrounds and hulls of the frozen sets, so its scores would be inflated
    runs = [_run(tmp_path, "nn-a", "nn", 0.80, True), _run(tmp_path, "gbdt-b", "gbdt", 0.85, True)]
    record = json.loads((runs[1] / "run.json").read_text())
    record["split"] = "all"
    (runs[1] / "run.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="split train"):
        stress.select_candidates(runs, _baselines())

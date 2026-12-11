"""Training of the held-out model on given pools (stage W1, DECISIONS D-036 item 5).

Small models on in-memory pools: the real training run is checked by
``tests/test_writeup_holdout.py`` against the saved design.
"""

import json

import numpy as np
import pytest
import yaml
from simconfig import fake_sources

from vnoise.analysis import fit
from vnoise.io.checksums import file_digest
from vnoise.predict import load_predictor
from vnoise.sim import make_batch

SOURCES, _ = fake_sources()
MONITOR, _ = fake_sources(seed=1)
DESIGN = "d" * 64
VARIANT = "v6-mix"

GBDT = {
    "name": "tiny-gbdt",
    "family": "gbdt",
    "data": {"windows": 300, "chunk": 150, "seed_base": 0, "seed_stride": 1000},
    "params": {"max_iter": 5, "min_samples_leaf": 5, "early_stopping": False},
}
NN = {
    "name": "tiny-nn",
    "family": "nn",
    "model": {"dim": 8, "blocks": 1, "time_hidden": 8, "band_hidden": 8, "channel_hidden": 8},
    "data": {"chunk": 16, "seed_base": 0, "seed_stride": 1000, "producers": 0, "lookahead": 1},
    "train": {
        "steps": 4, "batch": 8, "lr": 0.002, "weight_decay": 0.0, "warmup_fraction": 0.25,
        "final_lr_fraction": 0.1, "grad_clip": 1.0, "cell_weight": 1.0,
        "presence_weight": 0.05, "threads": 1, "log_every": 2,
    },
    "monitor": {"every": 2, "windows": 10, "seed": 5},
}  # fmt: skip


def _config(tmp_path, data):
    path = tmp_path / f"{data['name']}.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def _member(tmp_path, data, name):
    return fit.train_member(
        _config(tmp_path, data),
        tmp_path / name,
        sources=SOURCES,
        design_sha256=DESIGN,
        variant=VARIANT,
        seed=1,
        monitor=MONITOR,
    )


def test_training_windows_come_from_the_given_pools_and_monitor_windows_from_the_others():
    make = fit.pool_make(SOURCES, MONITOR)
    own = make_batch(VARIANT, 40, "train", 3, sources=SOURCES)
    other = make_batch(VARIANT, 40, "period", 3, sources=MONITOR)
    assert np.array_equal(make(VARIANT, 40, "train", 3).X, own.X, equal_nan=True)
    assert np.array_equal(make(VARIANT, 40, "period", 3).X, other.X, equal_nan=True)
    assert make(VARIANT, 5, "train", 3, components=True).added is not None


def test_tree_member_is_recorded_and_read_back_by_the_predictor(tmp_path):
    out = _member(tmp_path, GBDT, "gbdt")
    record = json.loads((out / "run.json").read_text())
    assert record["family"] == "gbdt" and record["split"] == "train"
    assert record["variants"] == [VARIANT] and record["seed"] == 1
    assert record["holdout_design_sha256"] == DESIGN and record["decision"] == "D-036"
    assert record["n_windows"] == 300 and 0.0 < record["train_mean_share"] < 1.0
    assert record["model_sha256"] == file_digest(out / record["model_file"])
    assert (out / "train.log").is_file() and (out / "MANIFEST.sha256").is_file()
    share, _ = load_predictor(out)(make_batch(VARIANT, 20, "train", 9, sources=SOURCES).X)
    assert share.shape == (20,) and share.min() >= 0.0 and share.max() <= 1.0


def test_tree_member_is_trained_on_the_windows_of_its_declared_seeds(tmp_path):
    out = _member(tmp_path, GBDT, "gbdt")
    record = json.loads((out / "run.json").read_text())
    chunks = [make_batch(VARIANT, 150, "train", 1000 + c, sources=SOURCES) for c in range(2)]
    expected = float(np.concatenate([chunk.y_share for chunk in chunks]).mean())
    assert record["train_mean_share"] == pytest.approx(expected, abs=1e-12)


def test_network_member_is_recorded_and_read_back_by_the_predictor(tmp_path):
    out = _member(tmp_path, NN, "nn")
    record = json.loads((out / "run.json").read_text())
    assert record["family"] == "nn" and record["steps"] == 4 and record["n_windows"] == 32
    assert [entry["step"] for entry in record["monitor_history"]] == [2, 4]
    assert record["holdout_design_sha256"] == DESIGN
    share, score = load_predictor(out)(make_batch(VARIANT, 12, "train", 9, sources=SOURCES).X)
    assert share.shape == score.shape == (12,) and np.isfinite(share).all()


def test_a_finished_run_is_never_overwritten(tmp_path):
    _member(tmp_path, GBDT, "gbdt")
    with pytest.raises(RuntimeError, match="already"):
        _member(tmp_path, GBDT, "gbdt")


def test_ensemble_averages_its_members_and_records_the_shrink(tmp_path):
    members = [_member(tmp_path, GBDT, "gbdt"), _member(tmp_path, NN, "nn")]
    out = fit.assemble(members, tmp_path / "model", lam=1.0, lam_source="card of the candidate")
    record = json.loads((out / "run.json").read_text())
    assert record["family"] == "ensemble" and record["weights"] == [0.5, 0.5]
    means = [member["train_mean_share"] for member in record["members"]]
    assert record["train_mean_share"] == pytest.approx(float(np.mean(means)))
    calibration = record["calibration"]
    assert calibration["lambda"] == 1.0
    assert calibration["prior_mean"] == pytest.approx(record["train_mean_share"])
    assert calibration["lambda_source"] == "card of the candidate"
    X = make_batch(VARIANT, 16, "train", 5, sources=SOURCES).X
    shares = [load_predictor(member)(X)[0] for member in members]
    blended, _ = load_predictor(out)(X)
    assert np.allclose(blended, np.clip(np.mean(shares, axis=0), 0.0, 1.0), atol=1e-12)
    manifest = (out / "MANIFEST.sha256").read_text()
    assert f"{file_digest(out / 'run.json')}  run.json" in manifest


def test_ensemble_shrinks_towards_its_own_training_mean(tmp_path):
    members = [_member(tmp_path, GBDT, "gbdt"), _member(tmp_path, NN, "nn")]
    out = fit.assemble(members, tmp_path / "model", lam=0.5, lam_source="test")
    record = json.loads((out / "run.json").read_text())
    X = make_batch(VARIANT, 16, "train", 5, sources=SOURCES).X
    raw = np.mean([load_predictor(member)(X)[0] for member in members], axis=0)
    blended, score = load_predictor(out)(X)
    mean = record["train_mean_share"]
    assert np.allclose(blended, mean + 0.5 * (raw - mean), atol=1e-12)
    assert np.allclose(score, raw, atol=1e-12)  # the score is never shrunk

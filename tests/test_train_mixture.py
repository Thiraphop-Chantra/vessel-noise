"""Stage S2 round 3: training on set-B variants and on equal-part mixtures (vnoise.train)."""

import json

import numpy as np
import pandas as pd
import pytest
import yaml
from simconfig import MIXED, config, fake_sources

from vnoise import train
from vnoise.sim import make_batch
from vnoise.sim.variants import parse_variant

SOURCES, _ = fake_sources()
SPEC = parse_variant(config(**MIXED), source="test")


def fake_make(variant, n, split, seed, components=False):
    return make_batch(SPEC, n, "train", seed, components=components, sources=SOURCES)


class Recorder:
    """A make_batch stand-in that records its calls and tags windows by variant."""

    def __init__(self):
        self.calls = []

    def __call__(self, variant, n, split, seed, components=False):
        self.calls.append((variant, n, split, seed, components))
        batch = fake_make(variant, n, split, seed, components=components)
        batch.meta["variant"] = variant
        return batch


def test_mixture_counts_share_windows_evenly():
    assert train.mixture_counts(10, 3) == [4, 3, 3]
    assert train.mixture_counts(4096, 5) == [820, 819, 819, 819, 819]
    assert sum(train.mixture_counts(300000, 6)) == 300000
    assert train.mixture_counts(2, 3) == [1, 1, 0]


def test_variant_tuple_and_label():
    assert train.variant_tuple("v1-base") == ("v1-base",)
    assert train.variant_tuple(["v1-base", "v7-relchan"]) == ("v1-base", "v7-relchan")
    assert train.variant_label(["v1-base", "v7-relchan"]) == "v1-base+v7-relchan"
    with pytest.raises(ValueError, match="twice"):
        train.variant_tuple(["v1-base", "v1-base"])
    with pytest.raises(ValueError, match="at least one"):
        train.variant_tuple([])


def test_single_variant_mixture_is_the_plain_batch():
    recorder = Recorder()
    batch = train.make_mixture("v1-base", 12, "train", 7, make=recorder)
    plain = fake_make("v1-base", 12, "train", 7)
    assert recorder.calls == [("v1-base", 12, "train", 7, False)]
    assert np.array_equal(batch.X, plain.X, equal_nan=True)
    assert np.array_equal(batch.y_share, plain.y_share)


def test_mixture_draws_equal_parts_with_the_same_seed_in_order():
    recorder = Recorder()
    ids = ("v2-trajectory", "v3-channel", "v7-relchan")
    batch = train.make_mixture(ids, 10, "train", 99, components=True, make=recorder)
    assert recorder.calls == [
        ("v2-trajectory", 4, "train", 99, True),
        ("v3-channel", 3, "train", 99, True),
        ("v7-relchan", 3, "train", 99, True),
    ]
    assert batch.X.shape == (10, 15, 25) and batch.y_share.shape == (10,)
    assert batch.added is not None and batch.added.shape == (10, 15, 25)
    assert (
        batch.meta["variant"].tolist()
        == ["v2-trajectory"] * 4 + ["v3-channel"] * 3 + ["v7-relchan"] * 3
    )
    assert list(batch.meta.index) == list(range(10))


def _gbdt_config():
    return {
        "name": "tiny-gbdt",
        "family": "gbdt",
        "data": {"windows": 300, "chunk": 150, "seed_base": 0, "seed_stride": 1000},
        "params": {"max_iter": 5, "min_samples_leaf": 5, "early_stopping": False},
    }


def test_fit_gbdt_on_a_mixture_records_the_training_mean_share(tmp_path):
    recorder = Recorder()
    result = train.fit_gbdt(
        _gbdt_config(), ("v1-base", "v7-relchan"), "train", 1, tmp_path, print, make=recorder
    )
    assert [call[:2] for call in recorder.calls] == [
        ("v1-base", 75), ("v7-relchan", 75), ("v1-base", 75), ("v7-relchan", 75)
    ]  # fmt: skip
    targets = np.concatenate(
        [fake_make(v, n, s, seed).y_share for v, n, s, seed, _ in recorder.calls]
    )
    assert result["train_mean_share"] == pytest.approx(float(targets.mean()), abs=1e-15)
    assert result["train_mean_share"] == result["train_mean_target"]


def _nn_config():
    return {
        "name": "tiny-nn",
        "family": "nn",
        "model": {"dim": 8, "blocks": 1, "time_hidden": 8, "band_hidden": 8, "channel_hidden": 8},
        "data": {"chunk": 20, "seed_base": 0, "seed_stride": 1000, "producers": 0, "lookahead": 1},
        "train": {
            "steps": 5, "batch": 8, "lr": 0.002, "weight_decay": 0.0, "warmup_fraction": 0.25,
            "final_lr_fraction": 0.1, "grad_clip": 1.0, "cell_weight": 1.0,
            "presence_weight": 0.05, "threads": 1, "log_every": 2,
        },
        "monitor": {"every": 5, "windows": 10, "seed": 5},
    }  # fmt: skip


def test_fit_nn_records_the_mean_share_the_replay_rebuilds(tmp_path, monkeypatch):
    def chunk(variant, split, seed, n):
        return train.nn_chunk_from_batch(
            train.make_mixture(variant, n, split, seed, components=True, make=fake_make)
        )

    cfg = _nn_config()
    ids = ("v1-base", "v7-relchan")
    result = train.fit_nn(cfg, ids, "train", 3, tmp_path, print, make_chunk=chunk, make=fake_make)
    assert 0.0 < result["train_mean_share"] < 1.0
    record = {"config": cfg, "seed": 3, "split": "train", "variants": list(ids)}
    rebuilt = train.nn_training_mean_share(record, make=fake_make)
    assert rebuilt == result["train_mean_share"]
    # 5 steps of 8 windows from chunks of 20 (2 full batches per chunk): 3 chunks, 40 windows
    assert result["n_windows"] == 40


def test_fit_accepts_set_b_and_mixtures_and_records_them(tmp_path, monkeypatch):
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(_gbdt_config()))
    seen = {}

    def stub(config, variant, split, seed, out_dir, log, **kwargs):
        seen["variant"] = variant
        (out_dir / "model.joblib").write_bytes(b"model")
        return {"model_file": "model.joblib", "n_windows": 300, "train_mean_share": 0.4}

    monkeypatch.setattr(train, "fit_gbdt", stub)
    out = train.fit(path, ["v1-base", "v7-relchan"], "train", 1, out=tmp_path / "mix")
    record = json.loads((out / "run.json").read_text())
    assert seen["variant"] == ("v1-base", "v7-relchan")
    assert record["variant"] == "v1-base+v7-relchan"
    assert record["variants"] == ["v1-base", "v7-relchan"]
    assert set(record["variant_sha256"]) == {"v1-base", "v7-relchan"}
    single = train.fit(path, "v8-mix-relchan", "train", 1, out=tmp_path / "b")
    record = json.loads((single / "run.json").read_text())
    assert record["variant"] == "v8-mix-relchan" and record["variants"] == ["v8-mix-relchan"]
    assert isinstance(record["variant_sha256"], str) and "calibration" not in record


def test_fit_refuses_unknown_mixtures_and_a_table_without_a_candidate(tmp_path):
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(_gbdt_config()))
    with pytest.raises(ValueError, match="unknown variant"):
        train.fit(path, ["v1-base", "v9-nope"], "train", 1, out=tmp_path / "run")
    with pytest.raises(ValueError, match="lovo-table"):
        train.fit(path, "v1-base", "train", 1, out=tmp_path / "run", lovo_table=path)


def _record(folder, **changes):
    record = {
        "run_id": folder.name, "family": "gbdt", "config_name": "gbdt-hgb",
        "config_path": "configs/models/gbdt-hgb.yaml", "config_sha256": "abc",
        "variant": "v7-relchan", "variants": ["v7-relchan"],
        "seed": 1, "split": "all", "cid": "c05-gbdt-v7relchan", "decision": "D-031",
        "git_commit": "f" * 40, "started_utc": "2026-12-10T00:00:00Z", "model_file": "m.joblib",
        "model_sha256": "0" * 64, "model_bytes": 10, "n_windows": 300000, "device": "cpu",
        "hardware": "test", "seconds": 1.0, "peak_rss_mb": 1.0, "versions": {"python": "3.13"},
        "train_mean_share": 0.37,
    }  # fmt: skip
    record.update(changes)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "run.json").write_text(json.dumps(record))
    return record


def test_write_card_reports_the_twin_shrunk_at_the_candidate_lambda(tmp_path):
    cid = "c05-gbdt-v7relchan"
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"
    calibration = {"lambda": 0.8, "prior_mean": 0.37, "table_path": "scratch/t.csv",
                   "table_sha256": "a" * 64, "rule": "D-030"}  # fmt: skip
    _record(artifacts / cid, calibration=calibration)
    twin = tmp_path / "twin"
    _record(twin, split="train", cid=None, decision=None, train_mean_share=0.38)
    evaluation = tmp_path / "eval"
    evaluation.mkdir()
    (evaluation / "evaluation.json").write_text(json.dumps({"prior_mean": 0.38}))
    sets = [("v1-base", "period"), ("v7-relchan", "station")]
    pd.DataFrame(
        [{"variant": v, "split": s, "one_minus_rmse": 0.9, "ci_low": 0.88, "ci_high": 0.92,
          "auc": 0.95} for v, s in sets]
    ).to_csv(evaluation / "scores16.csv", index=False)  # fmt: skip
    pd.DataFrame(
        [{"variant": v, "split": s, "lambda": lam, "prior_mean": 0.38,
          "one_minus_rmse": 0.5 + 0.4 * lam + (0.01 if v == "v7-relchan" else 0.0),
          "ci_low": 0.1, "ci_high": 0.2} for v, s in sets for lam in (0.7, 0.8, 0.9)]
    ).to_csv(evaluation / "scores_lambda.csv", index=False)  # fmt: skip

    def fake_predict(cid, artifacts, candidates):
        return {"sha256": "1" * 64, "seconds": 0.5, "peak_rss_mb": 2.0}

    with pytest.raises(RuntimeError, match="evaluation folder"):
        train.write_card(cid, twin, artifacts=artifacts, candidates=candidates,
                         predict=fake_predict)  # fmt: skip
    card = train.write_card(cid, twin, twin_eval=evaluation, artifacts=artifacts,
                            candidates=candidates, predict=fake_predict)  # fmt: skip
    assert card["variant_ids"] == ["v7-relchan"]
    assert card["calibration"] == {k: calibration[k] for k in calibration}
    assert card["calibration_split"].startswith("data/processed/val")
    assert card["val_scores"]["lambda"] == 0.8
    assert card["val_scores"]["sets"]["v1-base/period"]["one_minus_rmse"] == pytest.approx(0.82)
    assert card["val_scores"]["mean_one_minus_rmse_set_b"] == pytest.approx(0.83)
    assert card["val_scores"]["twin_prior_mean"] == 0.38
    written = yaml.safe_load((candidates / cid / "card.yaml").read_text())
    assert written["calibration"]["lambda"] == 0.8

"""Training pipeline of stage S2 (vnoise.train) on small in-memory sources."""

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


def fake_chunk(variant, split, seed, n):
    return train.nn_chunk_from_batch(fake_make(variant, n, split, seed, components=True))


def test_lr_factor_warms_up_then_decays_to_the_floor():
    assert train.lr_factor(0, 100, 0.1, 0.05) == pytest.approx(0.1)
    assert train.lr_factor(9, 100, 0.1, 0.05) == pytest.approx(1.0)
    assert train.lr_factor(10, 100, 0.1, 0.05) == pytest.approx(1.0)
    assert train.lr_factor(100, 100, 0.1, 0.05) == pytest.approx(0.05)
    middle = train.lr_factor(55, 100, 0.1, 0.05)
    assert 0.05 < middle < 1.0


def test_chunk_seed_formula():
    cfg = {"data": {"seed_base": 1000, "seed_stride": 100}}
    assert train.chunk_seed(cfg, 2, 7) == 1207


def test_chunk_stream_is_deterministic_in_process():
    def make(variant, split, seed, n):
        return {"seed": np.array([seed]), "n": np.array([n])}

    stream = train.ChunkStream(
        "v", "train", iter([5, 6, 7]), 3, producers=0, lookahead=2, make=make
    )
    seen = [int(chunk["seed"][0]) for chunk in stream]
    stream.close()
    assert seen == [5, 6, 7]


def test_nn_chunk_holds_inputs_and_targets():
    chunk = fake_chunk("v", "train", 3, 16)
    assert chunk["cells"].shape == (16, 15, 25, 5)
    assert chunk["fraction"].shape == chunk["weights"].shape == chunk["mask"].shape == (16, 15, 25)
    rebuilt = (chunk["fraction"] * chunk["weights"]).sum(axis=(1, 2))
    assert np.max(np.abs(rebuilt - chunk["y_share"])) < 0.02
    with pytest.raises(ValueError, match="components"):
        train.nn_chunk_from_batch(fake_make("v", 4, "train", 1))


def _gbdt_config():
    return {
        "name": "tiny-gbdt",
        "family": "gbdt",
        "data": {"windows": 300, "chunk": 150, "seed_base": 0, "seed_stride": 1000},
        "params": {"max_iter": 5, "min_samples_leaf": 5, "early_stopping": False},
    }


def test_fit_gbdt_writes_a_model_the_predictor_reads(tmp_path):
    from vnoise.predict import load_predictor

    result = train.fit_gbdt(_gbdt_config(), "v", "train", 1, tmp_path, print, make=fake_make)
    assert result["n_windows"] == 300 and result["n_iter"] == 5
    (tmp_path / "run.json").write_text(json.dumps({"family": "gbdt", **result}))
    share, score = load_predictor(tmp_path)(fake_make("v", 20, "train", 99).X)
    assert share.shape == (20,) and np.array_equal(share, score)
    assert share.min() >= 0.0 and share.max() <= 1.0


def _nn_config():
    return {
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


def test_fit_nn_runs_and_saves_a_loadable_model(tmp_path):
    from vnoise.predict import load_predictor

    result = train.fit_nn(
        _nn_config(), "v", "train", 1, tmp_path, print, make_chunk=fake_chunk, make=fake_make
    )
    assert result["steps"] == 4 and result["n_windows"] == 32
    assert [entry["step"] for entry in result["monitor_history"]] == [2, 4]
    (tmp_path / "run.json").write_text(json.dumps({"family": "nn", **result}))
    share, score = load_predictor(tmp_path)(fake_make("v", 12, "train", 77).X)
    assert share.shape == score.shape == (12,)
    assert np.isfinite(share).all() and share.min() >= 0.0 and share.max() <= 1.0


def test_fit_refuses_unknown_variants_and_validation_splits(tmp_path):
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(_gbdt_config()))
    with pytest.raises(ValueError, match="unknown variant"):
        train.fit(path, "v9-nope", "train", 1, out=tmp_path / "run")
    with pytest.raises(ValueError, match="training split"):
        train.fit(path, "v1-base", "station", 1, out=tmp_path / "run")


def test_load_config_requires_the_family_sections(tmp_path):
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump({"name": "x", "family": "nn", "data": {}}))
    with pytest.raises(ValueError, match="model"):
        train.load_config(path)
    path.write_text(yaml.safe_dump({"name": "x", "family": "forest", "data": {}}))
    with pytest.raises(ValueError, match="family"):
        train.load_config(path)


def test_entries_naming_finds_the_declaring_entry():
    text = (
        "# DECISIONS\n\n### D-020 — method   (x)\n- Decision: rules\n\n"
        "### D-021 — Candidate `c01-nn-v6mix`   (x)\n- Decision: cid `c01-nn-v6mix`\n"
    )
    assert train.entries_naming(text, "c01-nn-v6mix") == ["D-021"]
    assert train.entries_naming(text, "c02-nn-v4prior") == []


def _scores(values):
    sets = [("v1-base", "period"), ("v1-base", "station")]
    return pd.DataFrame(
        [
            {"variant": v, "split": s, "one_minus_rmse": x}
            for (v, s), x in zip(sets, values, strict=True)
        ]
    )


def _baselines():
    rows = []
    for name, values in (("constant", (0.66, 0.66)), ("physics", (0.61, 0.71))):
        for (variant, split), value in zip(
            [("v1-base", "period"), ("v1-base", "station")], values, strict=True
        ):
            rows.append(
                {"baseline": name, "variant": variant, "split": split, "one_minus_rmse": value}
            )
    return pd.DataFrame(rows)


def test_c6_verdict_needs_both_baselines_beaten_on_each_set():
    verdict = train.c6_verdict(_scores([0.80, 0.70]), _baselines())
    assert verdict["beats_both"].tolist() == [True, False]


def test_select_pair_takes_the_most_different_passing_variant(tmp_path, monkeypatch):
    sets = [("v1-base", "period"), ("v1-base", "station")]
    monkeypatch.setattr(train.ev, "frozen_sets", lambda root=None: sets)
    reference = np.array([0.1, 0.2, 0.3, 0.4])
    runs = {}
    for variant, shift, scores in (
        ("v6-mix", 0.0, [0.9, 0.9]),
        ("v1-base", 0.05, [0.9, 0.9]),
        ("v2-trajectory", 0.30, [0.9, 0.9]),
        ("v3-channel", 0.50, [0.9, 0.70]),  # fails C6 on the station set
    ):
        folder = tmp_path / variant
        folder.mkdir()
        shares = reference + shift
        np.savez(
            folder / "val_predictions.npz",
            **{
                f"v1-base__{split}__share": shares[2 * i : 2 * i + 2]
                for i, (_, split) in enumerate(sets)
            },
        )
        _scores(scores).to_csv(folder / "scores.csv", index=False)
        runs[variant] = folder
    chosen, ranking = train.select_pair(runs, _baselines())
    assert chosen == "v2-trajectory"
    assert ranking["variant"].tolist()[0] == "v3-channel" and not ranking["passes_c6"].iloc[0]


def _record(folder, **changes):
    record = {
        "run_id": folder.name, "family": "nn", "config_name": "nn-tfmixer",
        "config_path": "configs/models/nn-tfmixer.yaml", "config_sha256": "abc",
        "variant": "v6-mix",
        "seed": 1, "split": "all", "cid": "c01-nn-v6mix", "decision": "D-021",
        "git_commit": "f" * 40, "started_utc": "2026-12-08T00:00:00Z", "model_file": "model.pt",
        "model_sha256": "0" * 64, "model_bytes": 10, "n_windows": 100, "device": "cpu",
        "hardware": "test", "seconds": 1.0, "peak_rss_mb": 1.0, "versions": {"python": "3.13"},
    }  # fmt: skip
    record.update(changes)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "run.json").write_text(json.dumps(record))
    return record


def test_write_card_uses_the_twin_scores_and_refuses_another_recipe(tmp_path):
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"
    _record(artifacts / "c01-nn-v6mix")
    twin = tmp_path / "twin"
    _record(twin, split="train", cid=None, decision=None)
    pd.DataFrame(
        [{"variant": "v6-mix", "split": "period", "one_minus_rmse": 0.9, "ci_low": 0.88,
          "ci_high": 0.92, "auc": 0.95}]
    ).to_csv(twin / "scores.csv", index=False)  # fmt: skip

    def fake_predict(cid, artifacts, candidates):
        return {"sha256": "1" * 64, "seconds": 0.5, "peak_rss_mb": 2.0}

    card = train.write_card(
        "c01-nn-v6mix", twin, artifacts=artifacts, candidates=candidates, predict=fake_predict
    )
    from vnoise.submit import CARD_FIELDS

    assert set(CARD_FIELDS) <= set(card)
    assert card["variant_ids"] == ["v6-mix"] and card["seeds"] == [1]
    assert card["val_scores"]["sets"]["v6-mix/period"]["one_minus_rmse"] == 0.9
    assert card["calibration_split"].startswith("data/processed/val")
    assert card["train_commit"] == "f" * 40 and card["decision"] == "D-021"
    written = yaml.safe_load((candidates / "c01-nn-v6mix" / "card.yaml").read_text())
    assert written["submission_sha256"] == "1" * 64
    _record(twin, split="train", cid=None, decision=None, seed=2)
    with pytest.raises(RuntimeError, match="twin"):
        train.write_card("c01-nn-v6mix", twin, artifacts=artifacts, candidates=candidates,
                         predict=fake_predict)  # fmt: skip

"""Input designs and feature sets carried from training to inference (stage S2 round 2).

A model trained on band-relative inputs or on the relative tree features must be read
back with the same transformation, and the models of round 1, whose records name no
design, must keep the standard one so their submissions regenerate unchanged.
"""

import json

import numpy as np
import pytest
import torch
import yaml
from s2fixtures import write_gbdt_candidate, write_nn_candidate
from simconfig import MIXED, config, fake_sources

from vnoise import features, train
from vnoise.models import nn as network
from vnoise.predict import load_predictor
from vnoise.sim import make_batch
from vnoise.sim.variants import parse_variant

SOURCES, _ = fake_sources()
SPEC = parse_variant(config(**MIXED), source="test")


def fake_make(variant, n, split, seed, components=False):
    return make_batch(SPEC, n, "train", seed, components=components, sources=SOURCES)


def _nn_config(inputs="band_relative", channels_in=4, side_in=1):
    return {
        "name": "tiny-nn-rel",
        "family": "nn",
        "inputs": inputs,
        "model": {"channels_in": channels_in, "side_in": side_in, "dim": 8, "blocks": 1,
                  "time_hidden": 8, "band_hidden": 8, "channel_hidden": 8},
        "data": {"chunk": 16, "seed_base": 0, "seed_stride": 1000, "producers": 0, "lookahead": 1},
        "train": {
            "steps": 4, "batch": 8, "lr": 0.002, "weight_decay": 0.0, "warmup_fraction": 0.25,
            "final_lr_fraction": 0.1, "grad_clip": 1.0, "cell_weight": 1.0,
            "presence_weight": 0.05, "threads": 1, "log_every": 2,
        },
        "monitor": {"every": 2, "windows": 10, "seed": 5},
    }  # fmt: skip


def _relative_chunk(variant, split, seed, n):
    batch = fake_make(variant, n, split, seed, components=True)
    return train.nn_chunk_from_batch(batch, inputs="band_relative")


def test_band_relative_network_trains_and_predicts_through_its_own_inputs(tmp_path):
    cfg = _nn_config()
    result = train.fit_nn(cfg, "v", "train", 1, tmp_path, print, make_chunk=_relative_chunk,
                          make=fake_make)  # fmt: skip
    assert result["steps"] == 4
    (tmp_path / "run.json").write_text(json.dumps({"family": "nn", "config": cfg, **result}))
    _, extra = network.load(tmp_path / "model.pt")
    assert extra["inputs"] == "band_relative"
    predict = load_predictor(tmp_path)
    X = fake_make("v", 12, "train", 77).X
    share, score = predict(X)
    assert np.isfinite(share).all() and share.min() >= 0.0 and share.max() <= 1.0
    # the presence score sees only the band-relative inputs: a constant offset per band
    # (a calibration or frequency-response difference of the whole window) changes nothing
    offsets = np.linspace(-15.0, 15.0, 25).astype(np.float32)
    _, moved = predict(X + offsets[None, None, :])
    np.testing.assert_allclose(moved, score, rtol=0, atol=1e-5)


def test_band_relative_chunks_hold_the_four_channel_inputs():
    chunk = _relative_chunk("v", "train", 3, 16)
    assert chunk["cells"].shape == (16, 15, 25, 4) and chunk["side"].shape == (16, 1)
    rebuilt = (chunk["fraction"] * chunk["weights"]).sum(axis=(1, 2))
    assert np.max(np.abs(rebuilt - chunk["y_share"])) < 0.02


def test_a_network_saved_without_a_design_keeps_the_standard_inputs(tmp_path):
    folder = write_nn_candidate(tmp_path / "artifacts", "c99-nn-test")
    rng = np.random.default_rng(4)
    X = np.round(rng.uniform(60.0, 100.0, size=(20, 15, 25)), 1).astype(np.float32)
    X[0, 2, :] = np.nan
    share, _ = load_predictor(folder)(X)
    model, _ = network.load(folder / "model.pt")
    cells, side, mask = features.nn_inputs(X)
    weights = features.energy_weights(X)
    with torch.no_grad():
        expected, _, _ = model(torch.from_numpy(cells), torch.from_numpy(side),
                               torch.from_numpy(mask), torch.from_numpy(weights))  # fmt: skip
    np.testing.assert_allclose(share, np.clip(expected.numpy(), 0.0, 1.0), rtol=0, atol=1e-6)


def test_fit_nn_refuses_a_design_that_does_not_fit_the_network(tmp_path):
    with pytest.raises(ValueError, match="channels"):
        train.fit_nn(_nn_config(channels_in=5, side_in=2), "v", "train", 1, tmp_path, print,
                     make_chunk=_relative_chunk, make=fake_make)  # fmt: skip


def _gbdt_config(feature_set):
    return {
        "name": "tiny-gbdt-rel",
        "family": "gbdt",
        "features": feature_set,
        "data": {"windows": 300, "chunk": 150, "seed_base": 0, "seed_stride": 1000},
        "params": {"max_iter": 5, "min_samples_leaf": 5, "early_stopping": False},
    }


def test_relative_tree_model_predicts_with_its_own_feature_set(tmp_path):
    from vnoise.models.gbdt import GBDTModel

    cfg = _gbdt_config("vnoise.features.relative_window_features")
    result = train.fit_gbdt(cfg, "v", "train", 1, tmp_path, print, make=fake_make)
    (tmp_path / "run.json").write_text(json.dumps({"family": "gbdt", "config": cfg, **result}))
    model = GBDTModel.load(tmp_path / "model.joblib")
    assert model.feature_names == features.relative_feature_names()
    X = fake_make("v", 20, "train", 99).X
    share, score = load_predictor(tmp_path)(X)
    np.testing.assert_array_equal(share, model.predict(features.relative_window_features(X)))
    np.testing.assert_array_equal(share, score)


def test_a_tree_model_whose_features_differ_from_its_record_is_refused(tmp_path):
    folder = write_gbdt_candidate(tmp_path / "artifacts", "c99-gbdt-test")  # standard features
    record = json.loads((folder / "run.json").read_text())
    record["config"] = _gbdt_config("vnoise.features.relative_window_features")
    (folder / "run.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="feature"):
        load_predictor(folder)


def test_load_config_refuses_unknown_designs_and_feature_sets(tmp_path):
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(_nn_config(inputs="spectrogram")))
    with pytest.raises(ValueError, match="input design"):
        train.load_config(path)
    path.write_text(yaml.safe_dump(_gbdt_config("vnoise.features.everything")))
    with pytest.raises(ValueError, match="feature set"):
        train.load_config(path)
    path.write_text(yaml.safe_dump(_nn_config()))
    assert train.load_config(path)["inputs"] == "band_relative"

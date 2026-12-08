"""Shared helpers for the stage-S2 tests: fake scored windows, sample file and candidates.

Nothing here opens the competition files: the windows are random numbers written to a
temporary folder with the column layout of the scored file (FACTS F-06).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from vnoise.reference import BAND_LABELS

N_ROWS = 1500


def column_names() -> list[str]:
    return [f"m{m + 1:02d}_TOL_{BAND_LABELS[b]}" for m in range(15) for b in range(25)]


def write_fake_inputs(folder: Path, seed: int = 0) -> tuple[Path, Path]:
    """A fake window file and a matching sample submission; returns their paths."""
    rng = np.random.default_rng(seed)
    ids = [f"ID_{i:05d}" for i in range(N_ROWS)]
    values = np.round(rng.uniform(55.0, 110.0, size=(N_ROWS, 375)), 1)
    values[rng.random((N_ROWS, 375)) < 0.03] = np.nan
    windows = pd.DataFrame(values, columns=column_names())
    windows.insert(0, "ID", ids)
    folder.mkdir(parents=True, exist_ok=True)
    window_path = folder / "windows.csv"
    windows.to_csv(window_path, index=False)
    order = rng.permutation(N_ROWS)
    sample = pd.DataFrame(
        {"ID": [ids[i] for i in order], "share_added_vessel": 0.1, "score_added_vessel": 0.5}
    )
    sample_path = folder / "sample.csv"
    sample.to_csv(sample_path, index=False)
    return window_path, sample_path


def write_nn_candidate(artifacts: Path, cid: str, seed: int = 0) -> Path:
    """A small untrained network saved as a candidate's weights with its ``run.json``."""
    import torch

    from vnoise.models import nn as network

    torch.manual_seed(seed)
    config = network.MixerConfig(dim=8, blocks=1, time_hidden=8, band_hidden=8, channel_hidden=8)
    folder = artifacts / cid
    folder.mkdir(parents=True, exist_ok=True)
    network.save(network.TFMixer(config), folder / "model.pt")
    (folder / "run.json").write_text(json.dumps({"family": "nn", "model_file": "model.pt"}))
    return folder


def write_gbdt_candidate(artifacts: Path, cid: str) -> Path:
    """A small tree model fitted on random features, saved as a candidate."""
    from vnoise.features import feature_names
    from vnoise.models.gbdt import GBDTModel

    rng = np.random.default_rng(1)
    names = feature_names()
    F = rng.normal(size=(300, len(names))).astype(np.float32)
    y = np.clip(0.4 + 0.1 * F[:, 0], 0.0, 1.0)
    model = GBDTModel({"max_iter": 5, "min_samples_leaf": 5, "early_stopping": False}, names)
    model.fit(F, y, seed=0)
    folder = artifacts / cid
    folder.mkdir(parents=True, exist_ok=True)
    model.save(folder / "model.joblib")
    (folder / "run.json").write_text(json.dumps({"family": "gbdt", "model_file": "model.joblib"}))
    return folder

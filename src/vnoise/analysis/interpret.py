"""Which bands and minutes drive a prediction (stage W1; FACTS F-37, D-036 item 10).

Three views, each computed on windows the held-out model never saw:

Cell contributions of the network member (``nn_cell_contributions``)
    The network predicts, for every observed cell, the fraction of the cell's energy that
    was added, and its window share is the sum of those fractions times the cell's part of
    the window energy (``vnoise.models.nn``). The product is therefore an exact additive
    split of the network's prediction over the 15 x 25 cells, with no approximation.
    ``true_cell_contributions`` is the same split of the true target of a simulated
    window, so the two can be compared band by band and minute by minute.
Occlusion (``occlusion_keeps``)
    One group of five neighbouring bands, or one minute, is blanked like missing cells
    and the error is measured again against the target over the remaining cells (the
    official target counts observed cells only). It applies to the whole ensemble.
Permutation importance of the tree member's feature groups (``permutation_importance``)
    The columns of one group of ``vnoise.features.window_features`` are shuffled together
    across windows and the rise of the RMSE is recorded.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise.features import energy_weights, feature_names, nn_input_design
from vnoise.predict import INFER_BATCH, INFER_THREADS, read_record

N_MINUTES = 15
N_BANDS = 25
GROUP_SIZE = 5
BAND_GROUPS: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("31.6-79.4 Hz", (0, 1, 2, 3, 4)),
    ("100-251 Hz", (5, 6, 7, 8, 9)),
    ("316-794 Hz", (10, 11, 12, 13, 14)),
    ("1.0-2.5 kHz", (15, 16, 17, 18, 19)),
    ("3.2-7.9 kHz", (20, 21, 22, 23, 24)),
)
_CONTRAST_STATS = ("max_minus_median", "median_minus_min", "std", "slope", "loud_minus_quiet")
_TIME_COURSE = (
    "minute_std", "minute_max_minus_median", "minute_median_minus_min", "minute_range",
    "minute_argmax_position", "minute_slope", "minute_lag1",
)  # fmt: skip


def occlusion_keeps() -> dict[str, np.ndarray]:
    """``{name: keep mask [15, 25]}``: each blanks one band group or one minute position."""
    keeps: dict[str, np.ndarray] = {}
    for name, indices in BAND_GROUPS:
        keep = np.ones((N_MINUTES, N_BANDS), dtype=bool)
        keep[:, list(indices)] = False
        keeps[f"bands {name}"] = keep
    for minute in range(N_MINUTES):
        keep = np.ones((N_MINUTES, N_BANDS), dtype=bool)
        keep[minute] = False
        keeps[f"minute {minute + 1}"] = keep
    return keeps


def nn_cell_contributions(member_dir: str | Path, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per-cell parts of a network member's predicted share, and their sum per window.

    ``member_dir`` holds a network run (``run.json`` and its weights). Returns
    ``(contributions float32 [n, 15, 25], share float64 [n])``; missing cells contribute 0.
    The sum equals the member's prediction (``vnoise.predict``) before clipping to [0, 1].
    """
    import torch

    from vnoise.models import nn as network

    member_dir = Path(member_dir)
    record = read_record(member_dir)
    model, extra = network.load(member_dir / str(record["model_file"]))
    configured = (record.get("config") or {}).get("inputs")
    design = nn_input_design(str(extra.get("inputs") or configured or "standard"))
    X = np.asarray(X, dtype=np.float32)
    cells, side, mask = design.function(X)
    weights = energy_weights(X)
    previous = torch.get_num_threads()
    torch.set_num_threads(INFER_THREADS)
    parts = []
    try:
        with torch.no_grad():
            for start in range(0, len(cells), INFER_BATCH):
                rows = slice(start, start + INFER_BATCH)
                _, fraction, _ = model(
                    torch.from_numpy(cells[rows]),
                    torch.from_numpy(side[rows]),
                    torch.from_numpy(mask[rows]),
                    torch.from_numpy(weights[rows]),
                )
                parts.append(fraction.numpy() * weights[rows])
    finally:
        torch.set_num_threads(previous)
    if not parts:
        return np.zeros((0, N_MINUTES, N_BANDS), dtype=np.float32), np.zeros(0)
    contributions = np.concatenate(parts).astype(np.float32)
    return contributions, contributions.astype(np.float64).sum(axis=(1, 2))


def true_cell_contributions(windows: Any) -> np.ndarray:
    """Per-cell parts of the true target of simulated windows: added energy of the cell
    over the window's total observed energy. Sums to the official share; 0 at missing cells.
    """
    observed = np.isfinite(np.asarray(windows.X))
    background = 10.0 ** (np.asarray(windows.background_db, dtype=np.float64) / 10.0)
    added = np.where(observed, np.asarray(windows.added, dtype=np.float64), 0.0)
    mixture = np.where(observed, background, 0.0) + added
    total = mixture.sum(axis=(1, 2), keepdims=True)
    return np.divide(added, total, out=np.zeros_like(added), where=total > 0.0)


def profiles(contributions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(per band [n, 25], per minute [n, 15])`` sums of cell contributions."""
    contributions = np.asarray(contributions, dtype=np.float64)
    return contributions.sum(axis=1), contributions.sum(axis=2)


def band_group_sums(band_profile: np.ndarray) -> np.ndarray:
    """Band profiles ``[n, 25]`` summed into the five band groups ``[n, 5]``."""
    band_profile = np.asarray(band_profile, dtype=np.float64)
    return np.stack([band_profile[:, list(indices)].sum(axis=1) for _, indices in BAND_GROUPS], 1)


def feature_groups() -> dict[str, list[int]]:
    """Column indices of ``vnoise.features.window_features`` by what the columns describe."""
    names = feature_names()
    groups: dict[str, list[int]] = {
        "missing cells": [],
        "absolute level": [],
        "spectral shape": [],
        "broadband time course": [],
        **{f"time contrast, {name}": [] for name, _ in BAND_GROUPS},
        "excess-energy shares": [],
        "band coherence": [],
    }
    band_group = {index: name for name, indices in BAND_GROUPS for index in indices}
    for column, name in enumerate(names):
        if name in ("n_observed", "missing_minutes", "missing_bands", "partial_minutes"):
            key = "missing cells"
        elif name in ("window_median", "minute_mean"):
            key = "absolute level"
        elif name in _TIME_COURSE:
            key = "broadband time course"
        elif name.startswith("excess_share_"):
            key = "excess-energy shares"
        elif name.startswith("spectral_slope_"):
            key = "spectral shape"
        elif name in ("band_coherence", "pc1_fraction"):
            key = "band coherence"
        elif name.startswith("band") and name[4:6].isdigit():
            band, stat = int(name[4:6]), name[7:]
            if stat == "median":
                key = "absolute level"
            elif stat == "relative_median":
                key = "spectral shape"
            elif stat in _CONTRAST_STATS:
                key = f"time contrast, {band_group[band]}"
            else:
                raise ValueError(f"unknown band feature {name!r}")
        else:
            raise ValueError(f"feature {name!r} has no group")
        groups[key].append(column)
    return groups


def permutation_importance(
    predict: Callable[[np.ndarray], np.ndarray],
    features: np.ndarray,
    target: Any,
    groups: Mapping[str, Sequence[int]],
    *,
    repeats: int = 5,
    seed: int = 20261211,
) -> pd.DataFrame:
    """Rise of the RMSE when the columns of one group are shuffled together across windows.

    Columns: ``group, n_features, base_rmse, rmse_increase`` (mean over ``repeats``
    shuffles) and ``rmse_increase_sd``.
    """
    features = np.asarray(features)
    y = np.asarray(target, dtype=np.float64)
    base = ev.rmse(y, predict(features))
    rows = []
    for number, (name, columns) in enumerate(groups.items()):
        columns = list(columns)
        rises = []
        for repeat in range(int(repeats)):
            order = np.random.default_rng([int(seed), number, repeat]).permutation(len(features))
            shuffled = features.copy()
            shuffled[:, columns] = features[order][:, columns]
            rises.append(ev.rmse(y, predict(shuffled)) - base)
        rows.append(
            {
                "group": name,
                "n_features": len(columns),
                "base_rmse": base,
                "rmse_increase": float(np.mean(rises)),
                "rmse_increase_sd": float(np.std(rises)),
            }
        )
    return pd.DataFrame(rows)

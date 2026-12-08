"""Variant configurations for tests: a complete mapping in the registry's schema."""

from __future__ import annotations

import copy
from typing import Any

BASE: dict[str, Any] = {
    "id": "v1-test",
    "decision": "D-999",
    "combined": False,
    "description": "Test configuration.",
    "references": {"sampling": {"hull": 1.0}},
    "trajectory": {
        "modes": {"stretch": 1.0},
        "stretch_factor": [0.5, 3.0],
        "reverse_prob": 0.0,
        "min_overlap_minutes": 1.0,
        "envelope": {
            "cpa_distance_km": [0.1, 5.0],
            "speed_m_s": [2.0, 10.0],
            "spreading_n": [10.0, 20.0],
            "cpa_offset_min": [-30.0, 45.0],
            "stern_excess_db": [0.0, 10.0],
        },
    },
    "channel": {
        "modes": {"mild": 1.0},
        "mild": {"tilt_db_per_decade": [-3.0, 3.0], "ripple_db": 1.0},
        "wide": {
            "tilt_db_per_decade": [-10.0, 10.0],
            "ripple_db": 3.0,
            "rolloff_depth_db": [0.0, 30.0],
            "rolloff_corner_hz": [30.0, 300.0],
            "rolloff_slope_db_per_decade": [20.0, 60.0],
            "drift_fraction": 0.5,
        },
    },
    "energy": {
        "zero_prob": 0.25,
        "share_prior": {"uniform": 1.0},
        "uniform_range": [0.001, 0.999],
        "logit_snr_db": [-25.0, 25.0],
    },
    "background": {"weighting": {"station": 1.0}, "min_valid_minutes": {12: 1.0}},
    "missing": {
        "synthetic_prob": 0.0,
        "patterns": {"minutes": 1.0, "cells": 1.0, "top_bands": 1.0},
        "minutes_dropped": [1, 4],
        "cell_fraction": [0.02, 0.10],
        "top_bands_dropped": [1, 3],
        "min_observed_fraction": 0.5,
    },
    "rounding": {"modes": {"grid_0.1": 1.0}},
}


def config(**changes: Any) -> dict[str, Any]:
    """A deep copy of ``BASE`` with dotted-path changes.

    Example: ``config(**{"energy.zero_prob": 0.5})``.
    """
    data = copy.deepcopy(BASE)
    for path, value in changes.items():
        node = data
        *parents, leaf = path.split(".")
        for key in parents:
            node = node[key]
        node[leaf] = value
    return data


# Every option of every knob, with two valid-minute thresholds (12 and 15).
MIXED: dict[str, Any] = {
    "references.sampling": {"clip": 1.0, "hull": 1.0},
    "trajectory.modes": {"native": 1.0, "stretch": 1.0, "envelope": 1.0},
    "trajectory.reverse_prob": 0.5,
    "channel.modes": {"none": 1.0, "mild": 1.0, "wide": 1.0},
    "energy.share_prior": {"uniform": 1.0, "logit_snr": 1.0},
    "background.weighting": {"station": 1.0, "anchor": 1.0},
    "background.min_valid_minutes": {12: 1.0, 15: 1.0},
    "missing.synthetic_prob": 0.5,
    "rounding.modes": {"grid_0.1": 1.0, "dither_0.1": 1.0},
}


def fake_sources(*, n_anchors: int = 60, seed: int = 0):
    """Small in-memory sources: three stations, the third with 3 absent minutes per window.

    Background levels sit on the 0.1 dB grid like the released export (FACTS F-08).
    """
    import numpy as np
    import pandas as pd

    from vnoise.sim.sources import BackgroundPool, ReferencePool, Sources

    rng = np.random.default_rng(seed)
    table, rows = {}, []
    start = np.datetime64("2024-01-01T00:00:00", "ms")
    for k in range(n_anchors):
        site = (1, 2, 3)[k % 3]
        levels = np.round(rng.uniform(50.0, 100.0, size=(15, 25)), 1).astype(np.float32)
        n_valid = 15
        if site == 3:
            levels[[0, 7, 14], :] = np.nan
            n_valid = 12
        table[k] = levels
        rows.append(
            {
                "index_row": k,
                "site_id": site,
                "recorder": f"rec-{site}",
                "t0": start + np.timedelta64(k * 3_600_000, "ms"),
                "n_valid_minutes": n_valid,
            }
        )
    anchors = pd.DataFrame(rows)

    def loader(frame):
        return np.stack([table[int(row)] for row in frame["index_row"]])

    clips = pd.DataFrame(
        {
            "clip_id": [f"c{i}" for i in range(6)],
            "hull_id": ["h0", "h0", "h1", "h2", "h3", "h3"],
            "label": ["tug", "tug", "cargo", "fishing", "tanker", "tanker"],
        }
    )
    segments = {
        clip: 10.0 ** rng.uniform(-8.0, -5.0, size=(int(rng.integers(59, 400)), 25))
        for clip in clips["clip_id"]
    }
    return Sources(
        split="train",
        backgrounds=BackgroundPool.from_anchors(anchors, loader),
        references=ReferencePool(clips, segments),
    ), table

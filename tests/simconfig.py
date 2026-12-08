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

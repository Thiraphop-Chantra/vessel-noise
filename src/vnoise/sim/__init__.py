"""Mixture-window simulator (SPEC I3).

A simulated window is a real South African background window (store I2) plus, for
most windows, one VTUAD passage reference (bank I1) whose time course, relative
channel and energy are varied as the organisers describe (FACTS F-11, F-12). The
target follows the official definition in ``vnoise.sim.target``.

    from vnoise.sim import make_batch
    X, y_share, y_added, meta = make_batch("v1-base", 2000, "train", seed=1)
"""

from vnoise.sim.core import Batch, make_batch, window_rng
from vnoise.sim.target import added_present, share
from vnoise.sim.variants import Variant, list_variants, load_variant

__all__ = [
    "Batch",
    "Variant",
    "added_present",
    "list_variants",
    "load_variant",
    "make_batch",
    "share",
    "window_rng",
]

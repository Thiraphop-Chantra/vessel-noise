"""Mixture-window simulator (SPEC I3).

A simulated window is a real South African background window (store I2) plus, for
most windows, one VTUAD passage reference (bank I1) whose time course, relative
channel and energy are varied as the organisers describe (FACTS F-11, F-12). The
target follows the official definition in ``vnoise.sim.target``.

    from vnoise.sim import make_batch
    X, y_share, y_added, meta = make_batch("v1-base", 2000, "train", seed=1)

Set A of the variants is ``list_variants()``; set B (stage S1b, ``configs/variants-b``)
is ``list_variants_b()``. ``make_batch`` accepts an id of either set.
"""

from vnoise.sim.core import Batch, make_batch, window_rng
from vnoise.sim.target import added_present, share
from vnoise.sim.variants import Variant, list_variants, list_variants_b, load_variant

__all__ = [
    "Batch",
    "Variant",
    "added_present",
    "list_variants",
    "list_variants_b",
    "load_variant",
    "make_batch",
    "share",
    "window_rng",
]

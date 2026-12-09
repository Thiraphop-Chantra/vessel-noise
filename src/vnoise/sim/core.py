"""``make_batch``: simulated mixture windows and their targets (SPEC I3).

Window ``i`` of a batch depends only on (variant, split, seed, i): it has its own
random generator, so a batch is a prefix of any larger batch with the same seed and
the result does not depend on process, hash seed or batch size.

Steps of one window (FACTS F-11, F-12, F-28):

1. Background: a weighting and a valid-minute threshold are drawn, then a real
   window anchor of the split (``vnoise.sim.sources``). Minutes without a QC-passing
   row are missing cells (NaN).
2. Missing cells: with ``missing.synthetic_prob`` a synthetic pattern (minutes,
   scattered cells or top bands) is removed on top of the natural gaps, keeping at
   least ``min_observed_fraction`` of the 375 cells.
3. Addition: with probability ``1 - energy.zero_prob`` a passage reference is drawn
   and given a time course (``vnoise.sim.passage``) and a relative channel
   (``vnoise.sim.channel``). Its absolute digital gain is discarded (F-12): a target
   share s is drawn from the variant's prior and the reference is scaled by
   g = s * B / ((1 - s) * A), where A and B are its energy and the background energy
   over the observed cells. The whole reference energy is added, its own ambient
   sound included (F-11, F-28).
4. Mixture: background + scaled reference in linear energy on observed cells
   (F-12: mixing with measured backgrounds), back to dB, then either rounded to the
   0.1 dB grid of the released export (F-08) or dithered by +-0.05 dB. Windows with
   and without an addition get the same treatment, so the value grid carries no
   information about the target (F-31).
5. Target: ``vnoise.sim.target.share`` of the scaled reference over the observed
   cells (F-02, F-28); ``y_added`` = whether any observed energy was added.
"""

from __future__ import annotations

import zlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from vnoise.sim import channel, passage
from vnoise.sim.sources import ReferencePool, Sources, load_sources
from vnoise.sim.target import added_present, share
from vnoise.sim.variants import Energy, Missing, Variant, choose, load_variant
from vnoise.splits import SPLITS

N_MINUTES = 15
N_BANDS = 25
DITHER_HALF_WIDTH_DB = 0.05
GRID_DECIMALS = 1
_MAX_PLACEMENT_TRIES = 50
_MAX_MASK_TRIES = 10

META_COLUMNS = (
    "window", "variant", "split", "seed", "index_row", "site_id", "recorder", "t0_ms",
    "bg_cluster", "min_valid", "weighting", "missing", "n_observed_cells", "added", "clip_id",
    "hull_id", "label", "trajectory", "stretch", "reversed", "start_minute", "passage_minutes",
    "cpa_offset_min", "tau_min", "channel", "prior", "share_target", "share", "rounding",
)  # fmt: skip


@dataclass
class Batch:
    """Simulated windows. Unpacks as the I3 tuple ``(X, y_share, y_added, meta)``.

    ``X``: float32 dB ``[n, 15, 25]``, NaN at missing cells. ``y_share``: float64
    official target. ``y_added``: int8, 1 when observed energy was added. With
    ``components=True`` also float64 linear ``background``, ``added`` and ``mixture``
    (NaN at missing cells; ``mixture`` is the value before rounding or dither).
    """

    X: np.ndarray
    y_share: np.ndarray
    y_added: np.ndarray
    meta: pd.DataFrame
    background: np.ndarray | None = None
    added: np.ndarray | None = None
    mixture: np.ndarray | None = None

    def __iter__(self) -> Iterator[Any]:
        return iter((self.X, self.y_share, self.y_added, self.meta))


@dataclass
class _Window:
    """Everything drawn for one window before the batch is assembled."""

    position: int
    weighting: str
    min_valid: int
    missing: str = "natural"
    drop: np.ndarray | None = None
    reference: np.ndarray | None = None  # unscaled passage minutes [15, 25]
    rounding: str = ""
    dither: np.ndarray | None = None
    info: dict[str, Any] = field(default_factory=dict)


def window_rng(seed: int, variant_id: str, split: str, window: int) -> np.random.Generator:
    """The generator of one window: ``SeedSequence([seed, crc32(variant), crc32(split)], (i,))``."""
    entropy = [int(seed), zlib.crc32(variant_id.encode()), zlib.crc32(split.encode())]
    return np.random.default_rng(np.random.SeedSequence(entropy, spawn_key=(int(window),)))


def _synthetic_drop(
    rng: np.random.Generator, params: Missing, natural: np.ndarray
) -> tuple[str, np.ndarray]:
    """A synthetic missing-cell pattern, or none; ``drop`` is True where a cell is removed."""
    none = np.zeros((N_MINUTES, N_BANDS), dtype=bool)
    if rng.random() >= params.synthetic_prob:
        return "natural", none
    for _ in range(_MAX_MASK_TRIES):
        pattern = choose(params.patterns, rng)
        drop = np.zeros_like(none)
        if pattern == "minutes":
            count = int(rng.integers(params.minutes_dropped[0], params.minutes_dropped[1] + 1))
            where = rng.random()
            if where < 1.0 / 3.0:
                drop[:count] = True  # a gap at the start, like a file boundary
            elif where < 2.0 / 3.0:
                drop[N_MINUTES - count :] = True
            else:
                drop[rng.choice(N_MINUTES, size=count, replace=False)] = True
        elif pattern == "cells":
            drop = rng.random((N_MINUTES, N_BANDS)) < rng.uniform(*params.cell_fraction)
        else:  # top_bands: a band above a recorder's Nyquist frequency is NaN (F-13)
            count = int(rng.integers(params.top_bands_dropped[0], params.top_bands_dropped[1] + 1))
            drop[:, N_BANDS - count :] = True
        if (natural & ~drop).mean() >= params.min_observed_fraction:
            if not (natural & drop).any():  # it removed only cells that were already missing
                return "natural", none
            return pattern, drop
    return "natural", none


def _share_target(rng: np.random.Generator, energy: Energy) -> tuple[float, str]:
    prior = choose(energy.share_prior, rng)
    if prior == "uniform":
        return float(rng.uniform(*energy.uniform_range)), prior
    snr_db = rng.uniform(*energy.logit_snr_db)
    return float(1.0 / (1.0 + 10.0 ** (-snr_db / 10.0))), prior


def _passage(
    rng: np.random.Generator, variant: Variant, references: ReferencePool, observed: np.ndarray
) -> tuple[np.ndarray, dict[str, Any]]:
    """Unscaled passage minutes ``[15, 25]`` with observed energy, and what was drawn."""
    row = references.draw(rng, choose(variant.references.sampling, rng))
    segments = references.segments_of(row)
    mode = choose(variant.trajectory.modes, rng)
    info: dict[str, Any] = {
        "clip_id": str(references.clips.at[row, "clip_id"]),
        "hull_id": str(references.clips.at[row, "hull_id"]),
        "label": str(references.clips.at[row, "label"]),
        "trajectory": mode,
    }
    if mode == "envelope":
        slots, drawn = passage.envelope_slots(segments, rng, variant.trajectory.envelope)
        minutes = passage.to_minutes(slots)
        info.update(cpa_offset_min=drawn["cpa_offset_min"], tau_min=drawn["tau_min"])
    else:
        trajectory = variant.trajectory
        factor = 1.0 if mode == "native" else passage.log_uniform(rng, *trajectory.stretch_factor)
        slots = passage.stretch_slots(segments, factor)
        reverse = bool(rng.random() < trajectory.reverse_prob)
        if reverse:
            slots = slots[::-1]
        overlap = max(1, round(trajectory.min_overlap_minutes * passage.SLOTS_PER_MINUTE))
        low, high = passage.start_slot_range(slots.shape[0], overlap)
        for _ in range(_MAX_PLACEMENT_TRIES):
            start = int(rng.integers(low, high + 1))
            minutes = passage.to_minutes(passage.place(slots, start))
            if minutes[observed].sum() > 0.0:
                break
        else:
            raise RuntimeError("no start slot puts the passage on an observed cell")
        info.update(
            stretch=factor,
            reversed=reverse,
            start_minute=start / passage.SLOTS_PER_MINUTE,
            passage_minutes=slots.shape[0] / passage.SLOTS_PER_MINUTE,
        )
    mode = choose(variant.channel.modes, rng)
    minutes = minutes * 10.0 ** (channel.channel_gains_db(rng, mode, variant.channel) / 10.0)
    info["channel"] = mode
    return minutes, info


def _empty_meta() -> pd.DataFrame:
    return pd.DataFrame({column: [] for column in META_COLUMNS})


def make_batch(
    variant: str | Variant,
    n: int,
    split: str,
    seed: int,
    *,
    components: bool = False,
    sources: Sources | None = None,
) -> Batch:
    """Simulate ``n`` windows of a variant (id or parsed ``Variant``) from a split's pools.

    ``split`` is one of ``vnoise.splits.SPLITS``; ``seed`` is a non-negative integer.
    ``sources`` replaces the real pools of the split (used by tests).
    """
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}; expected one of {SPLITS}")
    if int(n) < 0 or int(seed) < 0:
        raise ValueError("n and seed must be non-negative integers")
    spec: Variant = load_variant(variant) if isinstance(variant, str) else variant
    if n == 0:
        empty = np.zeros((0, N_MINUTES, N_BANDS))
        return Batch(
            X=empty.astype(np.float32),
            y_share=np.zeros(0),
            y_added=np.zeros(0, dtype=np.int8),
            meta=_empty_meta(),
            background=empty if components else None,
            added=empty.copy() if components else None,
            mixture=empty.copy() if components else None,
        )
    pools: Sources = sources if sources is not None else load_sources(split)
    rngs = [window_rng(seed, spec.id, split, i) for i in range(n)]

    windows = []
    for rng in rngs:
        weighting = choose(spec.background.weighting, rng)
        min_valid = int(choose(spec.background.min_valid_minutes, rng))
        position = pools.backgrounds.draw(rng, weighting, min_valid)
        windows.append(_Window(position, weighting, min_valid))
    positions = np.array([w.position for w in windows], dtype=np.int64)
    background_db = pools.backgrounds.load(positions).astype(np.float64)
    background = 10.0 ** (background_db / 10.0)

    observed = np.isfinite(background_db)
    added = np.zeros_like(background)
    for i, (rng, window) in enumerate(zip(rngs, windows, strict=True)):
        window.missing, drop = _synthetic_drop(rng, spec.missing, observed[i])
        observed[i] &= ~drop
        target, prior = 0.0, ""
        if rng.random() >= spec.energy.zero_prob:
            reference, window.info = _addition(rng, spec, pools, observed[i], background[i])
            target, prior = _share_target(rng, spec.energy)
            bg_energy = background[i][observed[i]].sum()
            ref_energy = reference[observed[i]].sum()
            added[i] = reference * (target * bg_energy / ((1.0 - target) * ref_energy))
        window.info.update(share_target=target, prior=prior)
        window.rounding = choose(spec.rounding.modes, rng)
        if window.rounding == "dither_0.1":
            window.dither = rng.uniform(
                -DITHER_HALF_WIDTH_DB, DITHER_HALF_WIDTH_DB, size=(N_MINUTES, N_BANDS)
            )

    background = np.where(observed, background, np.nan)
    added = np.where(observed, added, np.nan)
    mixture = background + added
    with np.errstate(divide="ignore", invalid="ignore"):
        level = 10.0 * np.log10(mixture)
    for i, window in enumerate(windows):
        if window.rounding == "grid_0.1":
            level[i] = np.round(level[i], GRID_DECIMALS)
        else:
            level[i] = level[i] + window.dither
    y_share = np.asarray(share(added, mixture), dtype=np.float64)
    y_added = np.asarray(added_present(added, mixture)).astype(np.int8)

    anchors = pools.backgrounds.anchors.iloc[positions]
    t0_ms = anchors["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    days = t0_ms.astype("datetime64[ms]").astype("datetime64[D]").astype(str)
    site_ids = anchors["site_id"].to_numpy().astype(np.int64)
    recorders = anchors["recorder"].astype(str).to_numpy()
    rows = []
    for i, window in enumerate(windows):
        info = window.info
        rows.append(
            {
                "window": i,
                "variant": spec.id,
                "split": split,
                "seed": int(seed),
                "index_row": int(anchors["index_row"].iloc[i]),
                "site_id": int(site_ids[i]),
                "recorder": recorders[i],
                "t0_ms": int(t0_ms[i]),
                "bg_cluster": f"{site_ids[i]}|{recorders[i]}|{days[i]}",
                "min_valid": window.min_valid,
                "weighting": window.weighting,
                "missing": window.missing,
                "n_observed_cells": int(observed[i].sum()),
                "added": bool(y_added[i]),
                "clip_id": info.get("clip_id", ""),
                "hull_id": info.get("hull_id", ""),
                "label": info.get("label", ""),
                "trajectory": info.get("trajectory", ""),
                "stretch": float(info.get("stretch", np.nan)),
                "reversed": bool(info.get("reversed", False)),
                "start_minute": float(info.get("start_minute", np.nan)),
                "passage_minutes": float(info.get("passage_minutes", np.nan)),
                "cpa_offset_min": float(info.get("cpa_offset_min", np.nan)),
                "tau_min": float(info.get("tau_min", np.nan)),
                "channel": info.get("channel", ""),
                "prior": info["prior"],
                "share_target": float(info["share_target"]),
                "share": float(y_share[i]),
                "rounding": window.rounding,
            }
        )
    return Batch(
        X=level.astype(np.float32),
        y_share=y_share,
        y_added=y_added,
        meta=pd.DataFrame(rows, columns=list(META_COLUMNS)),
        background=background if components else None,
        added=added if components else None,
        mixture=mixture if components else None,
    )


def _addition(
    rng: np.random.Generator,
    variant: Variant,
    pools: Sources,
    observed: np.ndarray,
    background: np.ndarray,
) -> tuple[np.ndarray, dict[str, Any]]:
    """The unscaled passage of one window: ``_passage``, plus, when its channel is the
    background-relative channel of set B (DECISIONS D-102, D-026), the gains that need the
    window's measured background. For every other channel the result of ``_passage`` is
    returned as it is, with the same draws, so set A is unchanged.

    ``background`` is the window's linear background ``[15, 25]``; only the cells in
    ``observed`` enter its spectrum. The relative gains multiply the whole reference (the
    passage and its own ambient, F-11, F-28) before ``make_batch`` scales it to the share.
    """
    reference, info = _passage(rng, variant, pools.references, observed)
    if info["channel"] != "relative":
        return reference, info
    segments = pools.references.segments[info["clip_id"]]
    gains = channel.relative_channel_gains_db(rng, variant.channel, background, observed, segments)
    return reference * 10.0 ** (gains / 10.0), info

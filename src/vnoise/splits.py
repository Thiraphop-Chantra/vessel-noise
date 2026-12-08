"""Validation splits of the background store and the reference bank (SPEC AC6, FACTS F-09).

Background windows (store I2) get one role each:

``station``
    Every window of the held-out stations 9, 10 and 13. They share no recorder with
    the other stations (recorders moved between stations 9, 10 and 13 only), so no
    recorder-specific level offset is seen in training (F-09: test backgrounds may
    come from stations never seen in training).
``period``
    Windows inside held-out weeks of the other stations. Each station's calendar
    (export clock) is cut into 7-day blocks counted from its first day; per station
    20% of the blocks that hold windows are held out (at least one when the station
    has three or more blocks), chosen by a fixed seed.
``guard``
    Windows that touch the first or last day of a held-out block, or that span two
    blocks of different roles. Guard days keep every period window at least 24 hours
    away from every train window.
``train``
    Everything else.

Reference clips (bank I1) are split by ``hull_id``: per label, hulls are taken in a
seeded random order into validation until a quarter of the label's clips is held
out, always leaving at least one hull of the label in training. Clips of the
archive's background folder are not vessel passages and are ``unused``.

The split names used by the simulator combine both: ``train`` (train backgrounds,
train hulls), ``period`` and ``station`` (held-out backgrounds, validation hulls) and
``all`` (everything usable, for a final model trained after validation, F-27).

Command line: ``./run python -m vnoise.splits`` prints the counts per station, role
and valid-minute threshold, and the clips and hulls per label and role.
"""

from __future__ import annotations

import functools
import sys
import zlib
from typing import cast

import numpy as np
import pandas as pd

from vnoise.io import sa, vtuad

HELD_OUT_SITES = (9, 10, 13)
PERIOD_BLOCK_DAYS = 7
PERIOD_VAL_FRACTION = 0.2
MIN_PERIOD_BLOCKS = 3
VAL_HULL_FRACTION = 0.25
SPLIT_SEED = 20261208
SPLITS = ("train", "period", "station", "all")
MIN_VALID_CHOICES = (8, 12, 15)

ROLES_BY_SPLIT = {
    "train": (("train",), ("train",)),
    "period": (("period",), ("val",)),
    "station": (("station",), ("val",)),
    "all": (("train", "period", "station", "guard"), ("train", "val")),
}

_DAY_MS = 86_400_000
# A window holds the rows with t - t0 < 14.5 min (sa.py), so its last row is before this.
_WINDOW_SPAN_MS = 14 * 60_000 + 30_000
_BLOCK_KEY = 10_000_000  # site_id * _BLOCK_KEY + block: a unique integer per (site, block)


def _check_split(split: str) -> None:
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}; expected one of {SPLITS}")


def _round_half_up(value: float) -> int:
    return int(np.floor(value + 0.5))


def held_out_blocks(site_id: int, blocks: np.ndarray) -> np.ndarray:
    """The held-out block numbers of one station, given the blocks that hold windows."""
    blocks = np.unique(np.asarray(blocks, dtype=np.int64))
    if blocks.size < MIN_PERIOD_BLOCKS:
        return blocks[:0]
    count = max(1, _round_half_up(PERIOD_VAL_FRACTION * blocks.size))
    order = np.random.default_rng([SPLIT_SEED, int(site_id)]).permutation(blocks.size)
    return np.sort(blocks[order[:count]])


def window_roles(index: pd.DataFrame) -> np.ndarray:
    """Role of every window anchor: ``train``, ``period``, ``station`` or ``guard``.

    Needs the columns ``site_id`` and ``t0``; the result depends on the rows'
    values only, not on their order.
    """
    site = index["site_id"].to_numpy(np.int64)
    t0 = index["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    first_day = t0 // _DAY_MS
    last_day = (t0 + _WINDOW_SPAN_MS - 1) // _DAY_MS
    site_first = pd.Series(first_day).groupby(site).transform("min").to_numpy()
    block0 = (first_day - site_first) // PERIOD_BLOCK_DAYS
    block1 = (last_day - site_first) // PERIOD_BLOCK_DAYS
    day0 = (first_day - site_first) % PERIOD_BLOCK_DAYS
    day1 = (last_day - site_first) % PERIOD_BLOCK_DAYS
    held_site = np.isin(site, HELD_OUT_SITES)

    chosen = [
        site_id * _BLOCK_KEY + held_out_blocks(site_id, block0[site == site_id])
        for site_id in np.unique(site[~held_site])
    ]
    chosen_keys = np.concatenate(chosen) if chosen else np.array([], dtype=np.int64)
    val0 = np.isin(site * _BLOCK_KEY + block0, chosen_keys)
    val1 = np.isin(site * _BLOCK_KEY + block1, chosen_keys)

    roles = np.full(len(index), "train", dtype="<U7")
    roles[val0 | val1] = "guard"
    inside = val0 & val1 & (block0 == block1) & (day0 != 0) & (day1 != PERIOD_BLOCK_DAYS - 1)
    roles[inside] = "period"
    roles[held_site] = "station"
    return roles


def clip_roles(bank: pd.DataFrame) -> pd.Series:
    """Role of every reference clip: ``train``, ``val`` or ``unused`` (index of ``bank``).

    Hull ids are compared as strings; within a label they are taken in sorted order
    before the seeded permutation, so the result does not depend on row order.
    """
    kind = bank["kind"].to_numpy()
    label = bank["label"].to_numpy()
    hull = bank["hull_id"].to_numpy(dtype=object)
    roles = np.full(len(bank), "unused", dtype=object)
    vessel = kind == "vessel"
    if pd.isna(hull[vessel]).any():
        raise ValueError("a vessel clip has no hull_id, so it cannot be split by hull")
    pairs = pd.DataFrame({"hull": hull[vessel], "label": label[vessel]}).drop_duplicates()
    if pairs["hull"].duplicated().any():
        raise ValueError(
            "a hull carries more than one label; the per-label hull split is ambiguous"
        )
    for name in sorted(set(label[vessel])):
        in_label = vessel & (label == name)
        roles[in_label] = "train"
        hulls, counts = np.unique(hull[in_label].astype(str), return_counts=True)
        if hulls.size < 2:
            continue
        order = np.random.default_rng([SPLIT_SEED, zlib.crc32(str(name).encode())]).permutation(
            hulls.size
        )
        target = VAL_HULL_FRACTION * float(counts.sum())
        held: list[str] = []
        held_clips = 0
        for position in order:
            if held_clips >= target or len(held) == hulls.size - 1:
                break
            held.append(str(hulls[position]))
            held_clips += int(counts[position])
        roles[in_label & np.isin(hull.astype(str), held)] = "val"
    return pd.Series(roles, index=bank.index, dtype=object)


@functools.cache
def _index_with_roles() -> pd.DataFrame:
    index = sa.load_windows_index()
    index.insert(0, "index_row", np.arange(len(index), dtype=np.int64))
    index["role"] = window_roles(index)
    return index


def background_anchors(split: str, *, min_valid: int = 8) -> pd.DataFrame:
    """Window anchors of a split with at least ``min_valid`` valid minutes and no error row.

    Rows of ``windows_index.parquet`` plus ``index_row`` (their row number there) and
    ``role``. Windows holding rows of the ``MinRes_ERROR`` export type are never used
    (their levels are far above the rest of station 1, ``reports/sa_profile.md`` §7).
    """
    _check_split(split)
    background_roles, _ = ROLES_BY_SPLIT[split]
    index = _index_with_roles()
    keep = (
        index["role"].isin(background_roles)
        & (index["n_valid_minutes"] >= min_valid)
        & (index["n_error_rows"] == 0)
    )
    return cast(pd.DataFrame, index.loc[keep.to_numpy()]).reset_index(drop=True)


def reference_clips(split: str) -> pd.DataFrame:
    """Bank rows whose clips a split may use as passage references, with their ``role``."""
    _check_split(split)
    _, clip_role_names = ROLES_BY_SPLIT[split]
    bank = vtuad.load_bank_index()
    roles = clip_roles(bank)
    out = cast(pd.DataFrame, bank.loc[roles.isin(clip_role_names).to_numpy()]).copy()
    out["role"] = roles.loc[out.index].to_numpy()
    return out.reset_index(drop=True)


def summary() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Anchors per station and role at each valid-minute threshold; clips and hulls per role."""
    index = _index_with_roles()
    usable = cast(pd.DataFrame, index.loc[(index["n_error_rows"] == 0).to_numpy()])
    rows = []
    for min_valid in MIN_VALID_CHOICES:
        part = cast(pd.DataFrame, usable.loc[(usable["n_valid_minutes"] >= min_valid).to_numpy()])
        counts = part.groupby(["site_id", "role"]).size().unstack(fill_value=0)
        counts.insert(0, "min_valid", min_valid)
        rows.append(counts.reset_index())
    windows = pd.concat(rows, ignore_index=True).fillna(0)
    bank = vtuad.load_bank_index()
    bank["role"] = clip_roles(bank)
    clips = bank.groupby(["label", "role"]).agg(
        clips=("clip_id", "size"), hulls=("hull_id", "nunique")
    )
    return windows, clips.reset_index()


def main() -> int:
    windows, clips = summary()
    print("Background anchors per station and role (no error rows):")
    print(windows.to_string(index=False))
    print("\nReference clips and hulls per label and role:")
    print(clips.to_string(index=False))
    totals = clips.groupby("role")[["clips", "hulls"]].sum()
    print("\nTotals:")
    print(pd.DataFrame(totals).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())

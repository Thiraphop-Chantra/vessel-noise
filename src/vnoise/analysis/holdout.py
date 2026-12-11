"""Held-out design of the write-up evidence (stage W1, DECISIONS D-036; FACTS F-33, F-09).

Stage S1 split the background store and the reference bank once (``vnoise.splits``,
DECISIONS D-010). Its ``station`` and ``period`` backgrounds and its validation hulls
built the frozen validation sets that chose between candidates in stage S2, so they are
no longer untouched. This module holds out more, taken from what that first split left in
its ``train`` role, and gives every window anchor and every clip one design role.

Window anchors (store I2)

``fit``
    First-split role train, at a station that is not held out, outside the held-out weeks
    and their guard days. The held-out model is trained on these backgrounds only.
``heldout_station``
    First-split role train at the held-out stations 2 and 6. The two stations share one
    recorder that no other station uses, so the held-out side shares no recorder with the
    fit side (the rule the first split applied to stations 9, 10 and 13).
``heldout_period``
    First-split role train, inside a held-out week of another station. Each station's
    calendar is cut into the 7-day blocks of the first split; of the blocks that still
    hold a usable training window (at least 8 valid minutes, no error-type row), 20% are
    held out, at least one when three or more remain, chosen by a fixed seed.
``heldout_guard``
    First-split role train on the first or last day of a held-out week, or a window that
    crosses into one. Guard days keep every held-out week at least 24 hours away from
    every fit window; guard windows are used for nothing.
``selection_station``, ``selection_period``, ``selection_guard``
    The first split's roles station, period and guard. The held-out model is not trained
    on them either, but results on them are reported apart, as sets that took part in
    choosing between candidates.

Reference clips (bank I1), always whole hulls

``fit``         training hulls of the first split that stay in training
``heldout``     per label, training hulls of the first split taken in a seeded order until a
                quarter of the label's training clips is held out (one hull always stays)
``selection``   validation hulls of the first split (used by the frozen validation sets)
``unused``      clips of the archive's background folder

``sources(kind)`` gives the simulator pools of one side: ``fit`` (fit backgrounds and fit
hulls), ``station`` and ``period`` (held-out backgrounds and held-out hulls), for
``vnoise.sim.make_batch(..., sources=...)``.

Command line: ``./run python -m vnoise.analysis.holdout`` prints the counts per station and
role and per label and clip role.
"""

from __future__ import annotations

import functools
import hashlib
import sys
import zlib
from typing import Any, cast

import numpy as np
import pandas as pd

from vnoise import splits
from vnoise.io import sa, vtuad
from vnoise.sim.sources import BackgroundPool, ReferencePool, Sources

DESIGN_SEED = 20261211
HELD_OUT_STATIONS = (2, 6)
PERIOD_FRACTION = 0.2
MIN_PERIOD_BLOCKS = 3
HULL_FRACTION = 0.25
MIN_VALID = min(splits.MIN_VALID_CHOICES)
WINDOW_ROLES = (
    "fit",
    "heldout_station",
    "heldout_period",
    "heldout_guard",
    "selection_station",
    "selection_period",
    "selection_guard",
)
CLIP_ROLES = ("fit", "heldout", "selection", "unused")
# Simulator pools: kind -> (window role, clip role, split name passed to make_batch).
POOLS = {
    "fit": ("fit", "fit", "train"),
    "station": ("heldout_station", "heldout", "station"),
    "period": ("heldout_period", "heldout", "period"),
}

_DAY_MS = 86_400_000
# A window holds the rows with t - t0 < 14.5 min (vnoise.io.sa), as in vnoise.splits.
_WINDOW_SPAN_MS = 14 * 60_000 + 30_000
_BLOCK_KEY = 10_000_000  # site_id * _BLOCK_KEY + block: one integer per (site, block)
_FIRST_TO_SELECTION = {"station": "selection_station", "period": "selection_period",
                       "guard": "selection_guard"}  # fmt: skip
_CLIP_FROM_FIRST = {"train": "fit", "val": "selection", "unused": "unused"}


def period_blocks(site_id: int, blocks: Any) -> np.ndarray:
    """The held-out block numbers of one station, given its remaining training blocks."""
    blocks = np.unique(np.asarray(blocks, dtype=np.int64))
    if blocks.size < MIN_PERIOD_BLOCKS:
        return blocks[:0]
    count = max(1, int(np.floor(PERIOD_FRACTION * blocks.size + 0.5)))
    order = np.random.default_rng([DESIGN_SEED, int(site_id)]).permutation(blocks.size)
    return np.sort(blocks[order[:count]])


def _usable(index: pd.DataFrame) -> np.ndarray:
    """Anchors a simulator pool can draw: enough valid minutes and no error-type row."""
    usable = np.ones(len(index), dtype=bool)
    if "n_valid_minutes" in index:
        usable &= index["n_valid_minutes"].to_numpy() >= MIN_VALID
    if "n_error_rows" in index:
        usable &= index["n_error_rows"].to_numpy() == 0
    return usable


def _calendar(index: pd.DataFrame) -> tuple[np.ndarray, ...]:
    """Station, first and last block, first and last day-in-block of every anchor.

    The same calendar as ``vnoise.splits.window_roles``: blocks of 7 export-clock days
    counted from the station's first day, so both splits cut the same weeks.
    """
    site = index["site_id"].to_numpy(np.int64)
    t0 = index["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    first_day = t0 // _DAY_MS
    last_day = (t0 + _WINDOW_SPAN_MS - 1) // _DAY_MS
    site_first = pd.Series(first_day).groupby(site).transform("min").to_numpy()
    days = splits.PERIOD_BLOCK_DAYS
    return (
        site,
        (first_day - site_first) // days,
        (last_day - site_first) // days,
        (first_day - site_first) % days,
        (last_day - site_first) % days,
    )


def chosen_period_blocks(
    index: pd.DataFrame, first_split: np.ndarray | None = None
) -> dict[int, np.ndarray]:
    """Held-out block numbers per station (stations that are not held out as a whole)."""
    first = splits.window_roles(index) if first_split is None else np.asarray(first_split)
    site, block0, *_ = _calendar(index)
    eligible = (first == "train") & ~np.isin(site, HELD_OUT_STATIONS) & _usable(index)
    return {
        int(site_id): period_blocks(int(site_id), block0[eligible & (site == site_id)])
        for site_id in np.unique(site[eligible])
    }


def window_design_roles(index: pd.DataFrame, first_split: np.ndarray | None = None) -> np.ndarray:
    """Design role of every window anchor (see the module docstring).

    Needs the columns ``site_id`` and ``t0`` of all anchors of the stations concerned
    (the block calendar starts at a station's first day); ``n_valid_minutes`` and
    ``n_error_rows`` decide which weeks still hold a usable window (all, when absent).
    The result depends on the rows' values only, not on their order.
    """
    first = splits.window_roles(index) if first_split is None else np.asarray(first_split)
    site, block0, block1, day0, day1 = _calendar(index)
    training = first == "train"
    held_station = np.isin(site, HELD_OUT_STATIONS)
    chosen = chosen_period_blocks(index, first)
    keys = [site_id * _BLOCK_KEY + blocks for site_id, blocks in chosen.items()]
    chosen_keys = np.concatenate(keys) if keys else np.array([], dtype=np.int64)
    candidate = training & ~held_station
    in0 = candidate & np.isin(site * _BLOCK_KEY + block0, chosen_keys)
    in1 = candidate & np.isin(site * _BLOCK_KEY + block1, chosen_keys)

    roles = np.full(len(index), "fit", dtype="<U17")
    for name, selection in _FIRST_TO_SELECTION.items():
        roles[first == name] = selection
    roles[in0 | in1] = "heldout_guard"
    inside = in0 & in1 & (block0 == block1) & (day0 != 0) & (day1 != splits.PERIOD_BLOCK_DAYS - 1)
    roles[inside] = "heldout_period"
    roles[training & held_station] = "heldout_station"
    return roles


def clip_design_roles(bank: pd.DataFrame) -> pd.Series:
    """Design role of every reference clip: ``fit``, ``heldout``, ``selection`` or ``unused``.

    Starts from ``vnoise.splits.clip_roles`` and moves whole training hulls into
    ``heldout``, label by label, with the first split's rule and this design's seed.
    """
    first = splits.clip_roles(bank)
    roles = first.map(_CLIP_FROM_FIRST).to_numpy(dtype=object)
    label = bank["label"].to_numpy()
    hull = bank["hull_id"].to_numpy(dtype=object).astype(str)
    training = (first == "train").to_numpy()
    for name in sorted(set(label[training])):
        in_label = training & (label == name)
        hulls, counts = np.unique(hull[in_label], return_counts=True)
        if hulls.size < 2:
            continue
        order = np.random.default_rng([DESIGN_SEED, zlib.crc32(str(name).encode())]).permutation(
            hulls.size
        )
        target = HULL_FRACTION * float(counts.sum())
        held: list[str] = []
        held_clips = 0
        for position in order:
            if held_clips >= target or len(held) == hulls.size - 1:
                break
            held.append(str(hulls[position]))
            held_clips += int(counts[position])
        roles[in_label & np.isin(hull, held)] = "heldout"
    return pd.Series(roles, index=bank.index, dtype=object)


# --- the real stores ---------------------------------------------------------------------------


@functools.cache
def index_with_roles() -> pd.DataFrame:
    """The window index with ``index_row``, the first split's ``role`` and ``design_role``.

    Cached per process; treat it as read-only.
    """
    index = sa.load_windows_index()
    index.insert(0, "index_row", np.arange(len(index), dtype=np.int64))
    index["role"] = splits.window_roles(index)
    index["design_role"] = window_design_roles(index, index["role"].to_numpy())
    return index


@functools.cache
def bank_with_roles() -> pd.DataFrame:
    """The bank index with the first split's ``role`` and ``design_role`` (read-only)."""
    bank = vtuad.load_bank_index()
    bank["role"] = splits.clip_roles(bank)
    bank["design_role"] = clip_design_roles(bank)
    return bank


def _check(names: tuple[str, ...], known: tuple[str, ...], what: str) -> None:
    unknown = [name for name in names if name not in known]
    if unknown or not names:
        raise ValueError(f"unknown {what} {unknown}; expected some of {known}")


def anchors(*roles: str, min_valid: int = MIN_VALID) -> pd.DataFrame:
    """Usable window anchors of the given design roles: at least ``min_valid`` valid minutes
    and no error-type row (as ``vnoise.splits.background_anchors``)."""
    _check(roles, WINDOW_ROLES, "window role")
    index = index_with_roles()
    keep = (
        index["design_role"].isin(roles)
        & (index["n_valid_minutes"] >= min_valid)
        & (index["n_error_rows"] == 0)
    )
    return cast(pd.DataFrame, index.loc[keep.to_numpy()]).reset_index(drop=True)


def reference_clips(*roles: str) -> pd.DataFrame:
    """Bank rows of the given clip design roles."""
    _check(roles, CLIP_ROLES, "clip role")
    bank = bank_with_roles()
    keep = bank["design_role"].isin(roles)
    return cast(pd.DataFrame, bank.loc[keep.to_numpy()]).reset_index(drop=True)


def _load(rows: pd.DataFrame) -> np.ndarray:
    return sa.load_windows(rows, valid_only=True)


@functools.cache
def sources(kind: str) -> Sources:
    """Simulator pools of one side of the design: ``fit``, ``station`` or ``period``."""
    if kind not in POOLS:
        raise ValueError(f"unknown pool {kind!r}; expected one of {tuple(POOLS)}")
    window_role, clip_role, split = POOLS[kind]
    clips = reference_clips(clip_role)
    segments = {clip: vtuad.load_clip_segments(clip) for clip in clips["clip_id"]}
    return Sources(
        split=split,
        backgrounds=BackgroundPool.from_anchors(anchors(window_role), _load),
        references=ReferencePool(clips, segments),
    )


def window_table() -> pd.DataFrame:
    """Usable anchors, export-clock days and date range per station and design role."""
    index = index_with_roles()
    usable = cast(pd.DataFrame, index.loc[_usable(index)])
    day = usable["t0"].to_numpy().astype("datetime64[D]")
    frame = pd.DataFrame(
        {
            "site_id": usable["site_id"].to_numpy(np.int64),
            "design_role": usable["design_role"].to_numpy(),
            "day": day,
        }
    )
    grouped = frame.groupby(["site_id", "design_role"])["day"]
    table = grouped.agg(anchors="size", days="nunique", first_day="min", last_day="max")
    return table.reset_index()


def clip_table() -> pd.DataFrame:
    """Clips and hulls per label and clip design role."""
    bank = bank_with_roles()
    table = bank.groupby(["label", "design_role"]).agg(
        clips=("clip_id", "size"), hulls=("hull_id", "nunique")
    )
    return table.reset_index()


def design_record() -> dict[str, Any]:
    """The design in one JSON-ready record: constants, held-out weeks and hulls, sizes and a
    SHA-256 over the role of every usable anchor and of every clip."""
    index = index_with_roles()
    bank = bank_with_roles()
    usable = cast(pd.DataFrame, index.loc[_usable(index)])
    digest = hashlib.sha256()
    digest.update(usable["index_row"].to_numpy(np.int64).tobytes())
    digest.update("\n".join(usable["design_role"].to_numpy().tolist()).encode())
    ordered = bank.sort_values("clip_id")
    digest.update("\n".join(ordered["clip_id"].astype(str).tolist()).encode())
    digest.update("\n".join(ordered["design_role"].astype(str).tolist()).encode())

    window_counts: dict[str, dict[str, int]] = {}
    for row in window_table().to_dict("records"):
        window_counts.setdefault(str(row["design_role"]), {})[str(row["site_id"])] = int(
            row["anchors"]
        )
    clip_role = bank["design_role"].to_numpy()
    clip_hull = bank["hull_id"].to_numpy(dtype=object)
    clip_counts = {
        role: {
            "clips": int((clip_role == role).sum()),
            "hulls": len({str(hull) for hull in clip_hull[clip_role == role] if pd.notna(hull)}),
        }
        for role in CLIP_ROLES
    }
    held = bank.loc[bank["design_role"] == "heldout"]
    held_hulls = {
        str(label): sorted(group["hull_id"].astype(str).unique().tolist())
        for label, group in held.groupby("label")
    }
    blocks = chosen_period_blocks(index, index["role"].to_numpy())
    return {
        "decision": "D-036",
        "seed": DESIGN_SEED,
        "held_out_stations": list(HELD_OUT_STATIONS),
        "period_fraction": PERIOD_FRACTION,
        "min_period_blocks": MIN_PERIOD_BLOCKS,
        "period_block_days": int(splits.PERIOD_BLOCK_DAYS),
        "hull_fraction": HULL_FRACTION,
        "min_valid_minutes": int(MIN_VALID),
        "period_blocks": {str(site): values.tolist() for site, values in sorted(blocks.items())},
        "window_counts": window_counts,
        "clip_counts": clip_counts,
        "held_out_hulls": held_hulls,
        "sha256": digest.hexdigest(),
    }


def main() -> int:
    windows = window_table()
    print("Usable window anchors per station and design role (>= 8 valid minutes, no error rows):")
    print(windows.pivot(index="site_id", columns="design_role", values="anchors").fillna(0)
          .astype(int).to_string())  # fmt: skip
    print("\nExport-clock days per station and design role:")
    print(windows.pivot(index="site_id", columns="design_role", values="days").fillna(0)
          .astype(int).to_string())  # fmt: skip
    print("\nReference clips and hulls per label and design role:")
    print(clip_table().to_string(index=False))
    record = design_record()
    print("\nHeld-out weeks (block numbers) per station:")
    for site, values in record["period_blocks"].items():
        print(f"  station {site}: {len(values)} blocks {values}")
    print(f"\nclip totals: {record['clip_counts']}")
    print(f"design sha256: {record['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Data the simulator draws from: real background windows (I2) and passage references (I1).

FACTS F-11: each scored window is a real South African background plus a controlled
addition derived from recorded vessel passages; references come from smaller craft
and larger ships. The background pool of a split holds the window anchors of
``vnoise.splits.background_anchors`` (no error-type rows); backgrounds are used as
they are, unlabelled, so they may hold natural vessel sound (F-03). The reference
pool holds the split's vessel-folder clips of every label, small craft and large
ships alike, as 2-second band-power segments.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from vnoise import splits
from vnoise.io import sa, vtuad


@dataclass
class BackgroundPool:
    """Window anchors of one split and a loader that turns anchor rows into dB windows.

    ``loader(rows)`` returns float32 dB windows ``[n, 15, 25]`` with NaN at every
    minute that has no QC-passing row (a missing observation, FACTS F-01).
    """

    anchors: pd.DataFrame
    loader: Callable[[pd.DataFrame], np.ndarray]
    _eligible: dict[int, tuple[list[np.ndarray], np.ndarray]] = field(default_factory=dict)

    @classmethod
    def from_anchors(
        cls, anchors: pd.DataFrame, loader: Callable[[pd.DataFrame], np.ndarray]
    ) -> BackgroundPool:
        return cls(anchors.reset_index(drop=True), loader)

    def _positions(self, min_valid: int) -> tuple[list[np.ndarray], np.ndarray]:
        if min_valid not in self._eligible:
            ok = self.anchors["n_valid_minutes"].to_numpy() >= min_valid
            sites = self.anchors["site_id"].to_numpy()
            per_station = [np.flatnonzero(ok & (sites == site)) for site in np.unique(sites[ok])]
            self._eligible[min_valid] = (per_station, np.flatnonzero(ok))
        return self._eligible[min_valid]

    def draw(self, rng: np.random.Generator, weighting: str, min_valid: int) -> int:
        """Position of one anchor with at least ``min_valid`` valid minutes.

        ``station``: a station chosen uniformly among those holding such an anchor,
        then an anchor uniformly within it; ``anchor``: uniformly over all of them.
        """
        per_station, everything = self._positions(min_valid)
        if everything.size == 0:
            raise ValueError(f"no background window with {min_valid} valid minutes in this pool")
        if weighting == "station":
            chosen = per_station[int(rng.integers(len(per_station)))]
            return int(chosen[int(rng.integers(chosen.size))])
        if weighting == "anchor":
            return int(everything[int(rng.integers(everything.size))])
        raise ValueError(f"unknown background weighting {weighting!r}")

    def load(self, positions: np.ndarray) -> np.ndarray:
        rows = self.anchors.iloc[np.asarray(positions, dtype=np.int64)]
        return np.asarray(self.loader(rows), dtype=np.float32)


@dataclass
class ReferencePool:
    """Passage references of one split: bank rows and their 2-second segment arrays."""

    clips: pd.DataFrame
    segments: Mapping[str, np.ndarray]
    _hulls: list[np.ndarray] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.clips = self.clips.reset_index(drop=True)
        hull = self.clips["hull_id"].astype(str).to_numpy()
        self._hulls = [np.flatnonzero(hull == value) for value in np.unique(hull)]

    def draw(self, rng: np.random.Generator, sampling: str) -> int:
        """Row of one clip: uniformly (``clip``) or a uniform hull, then a uniform clip of it."""
        if len(self.clips) == 0:
            raise ValueError("the reference pool is empty")
        if sampling == "clip":
            return int(rng.integers(len(self.clips)))
        if sampling == "hull":
            rows = self._hulls[int(rng.integers(len(self._hulls)))]
            return int(rows[int(rng.integers(rows.size))])
        raise ValueError(f"unknown reference sampling {sampling!r}")

    def segments_of(self, row: int) -> np.ndarray:
        return self.segments[str(self.clips.at[row, "clip_id"])]


@dataclass
class Sources:
    split: str
    backgrounds: BackgroundPool
    references: ReferencePool


def _store_loader(rows: pd.DataFrame) -> np.ndarray:
    return sa.load_windows(rows, valid_only=True)


@functools.cache
def load_sources(split: str) -> Sources:
    """The real pools of a split (cached per process; treat as read-only)."""
    anchors = splits.background_anchors(split, min_valid=min(splits.MIN_VALID_CHOICES))
    clips = splits.reference_clips(split)
    segments = {clip: vtuad.load_clip_segments(clip) for clip in clips["clip_id"]}
    return Sources(
        split=split,
        backgrounds=BackgroundPool.from_anchors(anchors, _store_loader),
        references=ReferencePool(clips, segments),
    )

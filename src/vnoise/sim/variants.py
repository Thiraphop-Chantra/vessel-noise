"""Simulator variant registry: the YAML schema of ``configs/variants/<id>.yaml`` (SPEC I3, AC5).

Every variant file states every key below; a missing or unknown key, an unknown
option, a negative or all-zero weight, a reversed range or a value outside its
bounds is a ``ValueError`` that names the key. Categorical knobs are weight maps
(normalised to sum 1, options kept in sorted order); ranges are ``[low, high]``
pairs from which a value is drawn per window.

The registry is frozen once the stage S1 gate passes (DECISIONS D-002): each file
names the DECISIONS entry that declares it, and ``./run python -m vnoise.checks s1``
verifies that entry was committed before the validation sets were built.

Set B (stage S1b, DECISIONS D-101, D-102, D-026) is a second, separate registry in
``configs/variants-b/<id>.yaml``: the same schema plus a ``channel.relative`` block, and
the channel mode ``relative`` (``CHANNEL_MODES_B``). ``list_variants()`` still lists set
A only and ``list_variants_b()`` lists set B; ``load_variant`` (and so ``make_batch``)
accepts an id of either set, reading each folder with its own rules.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from vnoise.io.paths import ROOT

VARIANTS_DIR = ROOT / "configs" / "variants"
MAX_VARIANTS = 6
VARIANTS_B_DIR = ROOT / "configs" / "variants-b"
MAX_VARIANTS_B = 2

SAMPLING_OPTIONS = ("clip", "hull")
TRAJECTORY_MODES = ("native", "stretch", "envelope")
CHANNEL_MODES = ("none", "mild", "wide")
CHANNEL_MODES_B = (*CHANNEL_MODES, "relative")  # set B only (D-102)
SHARE_PRIORS = ("uniform", "logit_snr")
WEIGHTINGS = ("station", "anchor")
MIN_VALID_OPTIONS = (8, 12, 15)
MISSING_PATTERNS = ("minutes", "cells", "top_bands")
ROUNDING_MODES = ("grid_0.1", "dither_0.1")

_ID = re.compile(r"^v[1-9]-[a-z0-9]+(?:-[a-z0-9]+)*$")
_DECISION = re.compile(r"^D-\d{3}$")


@dataclass(frozen=True)
class References:
    sampling: dict[str, float]


@dataclass(frozen=True)
class Envelope:
    cpa_distance_km: tuple[float, float]
    speed_m_s: tuple[float, float]
    spreading_n: tuple[float, float]
    cpa_offset_min: tuple[float, float]
    stern_excess_db: tuple[float, float]


@dataclass(frozen=True)
class Trajectory:
    modes: dict[str, float]
    stretch_factor: tuple[float, float]
    reverse_prob: float
    min_overlap_minutes: float
    envelope: Envelope


@dataclass(frozen=True)
class MildChannel:
    tilt_db_per_decade: tuple[float, float]
    ripple_db: float


@dataclass(frozen=True)
class WideChannel:
    tilt_db_per_decade: tuple[float, float]
    ripple_db: float
    rolloff_depth_db: tuple[float, float]
    rolloff_corner_hz: tuple[float, float]
    rolloff_slope_db_per_decade: tuple[float, float]
    drift_fraction: float


@dataclass(frozen=True)
class RelativeChannel:
    """Background-relative channel of set B (D-102, D-026): the range of the exponent
    alpha and the quantile of both band spectra (``vnoise.sim.channel``)."""

    alpha: tuple[float, float]
    quantile: float


@dataclass(frozen=True)
class Channel:
    modes: dict[str, float]
    mild: MildChannel
    wide: WideChannel
    relative: RelativeChannel | None = None  # set B only


@dataclass(frozen=True)
class Energy:
    zero_prob: float
    share_prior: dict[str, float]
    uniform_range: tuple[float, float]
    logit_snr_db: tuple[float, float]


@dataclass(frozen=True)
class Background:
    weighting: dict[str, float]
    min_valid_minutes: dict[int, float]


@dataclass(frozen=True)
class Missing:
    synthetic_prob: float
    patterns: dict[str, float]
    minutes_dropped: tuple[int, int]
    cell_fraction: tuple[float, float]
    top_bands_dropped: tuple[int, int]
    min_observed_fraction: float


@dataclass(frozen=True)
class Rounding:
    modes: dict[str, float]


@dataclass(frozen=True)
class Variant:
    id: str
    decision: str
    combined: bool
    description: str
    references: References
    trajectory: Trajectory
    channel: Channel
    energy: Energy
    background: Background
    missing: Missing
    rounding: Rounding


# --- field readers ----------------------------------------------------------------------------


class _Reader:
    """Reads one mapping, insisting on exactly the expected keys."""

    def __init__(self, data: Any, path: str, source: str, keys: tuple[str, ...]):
        self.path, self.source = path, source
        if not isinstance(data, Mapping):
            self.fail(f"{path or 'top level'} must be a mapping")
        names = [str(key) for key in data]
        unknown = sorted(set(names) - set(keys))
        missing = sorted(set(keys) - set(names))
        if unknown:
            self.fail(f"{self._at('')}unknown key(s) {unknown}")
        if missing:
            self.fail(f"{self._at('')}missing key(s) {missing}")
        self.data = {str(key): value for key, value in data.items()}

    def _at(self, key: str) -> str:
        where = ".".join(part for part in (self.path, key) if part)
        return f"{where}: " if where else ""

    def fail(self, message: str) -> None:
        raise ValueError(f"{self.source}: {message}")

    def child(self, key: str, keys: tuple[str, ...]) -> _Reader:
        return _Reader(
            self.data[key], ".".join(p for p in (self.path, key) if p), self.source, keys
        )

    def number(self, key: str, low: float, high: float, *, open_high: bool = False) -> float:
        value = self.data[key]
        if isinstance(value, bool) or not isinstance(value, int | float):
            self.fail(f"{self._at(key)}expected a number, got {value!r}")
        value = float(value)
        if not low <= value <= high or (open_high and value >= high):
            self.fail(
                f"{self._at(key)}{value} is outside [{low}, {high}{')' if open_high else ']'}"
            )
        return value

    def _pair(self, key: str, low: float, high: float, kind: type | tuple, open_ends: bool):
        value = self.data[key]
        if not isinstance(value, list | tuple) or len(value) != 2:
            self.fail(f"{self._at(key)}expected [low, high], got {value!r}")
        if any(isinstance(v, bool) or not isinstance(v, kind) for v in value):
            self.fail(f"{self._at(key)}expected two {kind}, got {value!r}")
        lo, hi = value
        if lo > hi:
            self.fail(f"{self._at(key)}low {lo} is above high {hi}")
        inside = (low < lo and hi < high) if open_ends else (low <= lo and hi <= high)
        if not inside:
            self.fail(f"{self._at(key)}{value} is outside {'(' if open_ends else '['}{low}, {high}")
        return lo, hi

    def interval(
        self, key: str, low: float, high: float, *, open_ends: bool = False
    ) -> tuple[float, float]:
        lo, hi = self._pair(key, low, high, (int, float), open_ends)
        return float(lo), float(hi)

    def int_interval(self, key: str, low: int, high: int) -> tuple[int, int]:
        lo, hi = self._pair(key, low, high, int, False)
        return int(lo), int(hi)

    def weights(self, key: str, options: tuple) -> dict:
        value = self.data[key]
        if not isinstance(value, Mapping) or not value:
            self.fail(f"{self._at(key)}expected a non-empty map of option weights")
        out = {}
        for option, weight in value.items():
            if option not in options:
                self.fail(f"{self._at(key)}unknown option {option!r}; expected one of {options}")
            if isinstance(weight, bool) or not isinstance(weight, int | float) or weight < 0:
                self.fail(f"{self._at(key)}weight of {option!r} must be a number >= 0")
            out[option] = float(weight)
        total = sum(out.values())
        if total <= 0:
            self.fail(f"{self._at(key)}every weight is zero")
        return {option: out[option] / total for option in sorted(out)}

    def text(self, key: str, pattern: re.Pattern | None = None) -> str:
        value = self.data[key]
        if not isinstance(value, str) or not value.strip():
            self.fail(f"{self._at(key)}expected a non-empty string")
        if pattern is not None and not pattern.match(value):
            self.fail(f"{self._at(key)}{value!r} does not match {pattern.pattern}")
        return value

    def flag(self, key: str) -> bool:
        value = self.data[key]
        if not isinstance(value, bool):
            self.fail(f"{self._at(key)}expected true or false")
        return value


_TOP_KEYS = (
    "id", "decision", "combined", "description", "references", "trajectory", "channel",
    "energy", "background", "missing", "rounding",
)  # fmt: skip


def parse_variant(data: Mapping, *, source: str, set_b: bool = False) -> Variant:
    """Validate a variant mapping and return it as a frozen ``Variant``.

    ``set_b`` reads a set-B file: its channel block also holds ``relative`` (``alpha``
    within [0, 1], ``quantile`` within [0, 1]) and its modes may include ``relative``.
    """
    top = _Reader(data, "", source, _TOP_KEYS)
    refs = top.child("references", ("sampling",))
    traj = top.child("trajectory", ("modes", "stretch_factor", "reverse_prob",
                                    "min_overlap_minutes", "envelope"))  # fmt: skip
    env = traj.child("envelope", ("cpa_distance_km", "speed_m_s", "spreading_n",
                                  "cpa_offset_min", "stern_excess_db"))  # fmt: skip
    chan = top.child(
        "channel", ("modes", "mild", "wide", "relative") if set_b else ("modes", "mild", "wide")
    )
    mild = chan.child("mild", ("tilt_db_per_decade", "ripple_db"))
    wide = chan.child("wide", ("tilt_db_per_decade", "ripple_db", "rolloff_depth_db",
                               "rolloff_corner_hz", "rolloff_slope_db_per_decade",
                               "drift_fraction"))  # fmt: skip
    energy = top.child("energy", ("zero_prob", "share_prior", "uniform_range", "logit_snr_db"))
    back = top.child("background", ("weighting", "min_valid_minutes"))
    miss = top.child("missing", ("synthetic_prob", "patterns", "minutes_dropped", "cell_fraction",
                                 "top_bands_dropped", "min_observed_fraction"))  # fmt: skip
    rounding = top.child("rounding", ("modes",))
    relative = None
    if set_b:
        rel = chan.child("relative", ("alpha", "quantile"))
        relative = RelativeChannel(
            alpha=rel.interval("alpha", 0.0, 1.0), quantile=rel.number("quantile", 0.0, 1.0)
        )
    return Variant(
        id=top.text("id", _ID),
        decision=top.text("decision", _DECISION),
        combined=top.flag("combined"),
        description=top.text("description"),
        references=References(sampling=refs.weights("sampling", SAMPLING_OPTIONS)),
        trajectory=Trajectory(
            modes=traj.weights("modes", TRAJECTORY_MODES),
            stretch_factor=traj.interval("stretch_factor", 0.1, 10.0),
            reverse_prob=traj.number("reverse_prob", 0.0, 1.0),
            min_overlap_minutes=traj.number("min_overlap_minutes", 1.0 / 30.0, 15.0),
            envelope=Envelope(
                cpa_distance_km=env.interval("cpa_distance_km", 0.0, 100.0, open_ends=True),
                speed_m_s=env.interval("speed_m_s", 0.1, 30.0),
                spreading_n=env.interval("spreading_n", 0.0, 40.0),
                cpa_offset_min=env.interval("cpa_offset_min", -600.0, 600.0),
                stern_excess_db=env.interval("stern_excess_db", 0.0, 30.0),
            ),
        ),
        channel=Channel(
            modes=chan.weights("modes", CHANNEL_MODES_B if set_b else CHANNEL_MODES),
            mild=MildChannel(
                tilt_db_per_decade=mild.interval("tilt_db_per_decade", -30.0, 30.0),
                ripple_db=mild.number("ripple_db", 0.0, 10.0),
            ),
            wide=WideChannel(
                tilt_db_per_decade=wide.interval("tilt_db_per_decade", -30.0, 30.0),
                ripple_db=wide.number("ripple_db", 0.0, 10.0),
                rolloff_depth_db=wide.interval("rolloff_depth_db", 0.0, 60.0),
                rolloff_corner_hz=wide.interval("rolloff_corner_hz", 10.0, 10_000.0),
                rolloff_slope_db_per_decade=wide.interval(
                    "rolloff_slope_db_per_decade", 0.0, 200.0
                ),
                drift_fraction=wide.number("drift_fraction", 0.0, 1.0),
            ),
            relative=relative,
        ),
        energy=Energy(
            zero_prob=energy.number("zero_prob", 0.0, 1.0, open_high=True),
            share_prior=energy.weights("share_prior", SHARE_PRIORS),
            uniform_range=energy.interval("uniform_range", 0.0, 1.0, open_ends=True),
            logit_snr_db=energy.interval("logit_snr_db", -60.0, 60.0),
        ),
        background=Background(
            weighting=back.weights("weighting", WEIGHTINGS),
            min_valid_minutes=back.weights("min_valid_minutes", MIN_VALID_OPTIONS),
        ),
        missing=Missing(
            synthetic_prob=miss.number("synthetic_prob", 0.0, 1.0),
            patterns=miss.weights("patterns", MISSING_PATTERNS),
            minutes_dropped=miss.int_interval("minutes_dropped", 1, 14),
            cell_fraction=miss.interval("cell_fraction", 0.0, 0.5),
            top_bands_dropped=miss.int_interval("top_bands_dropped", 1, 12),
            min_observed_fraction=miss.number("min_observed_fraction", 0.0, 1.0),
        ),
        rounding=Rounding(modes=rounding.weights("modes", ROUNDING_MODES)),
    )


# --- registry ---------------------------------------------------------------------------------


def variant_path(variant_id: str) -> Path:
    """``configs/variants/<id>.yaml``, or ``configs/variants-b/<id>.yaml`` when only set B
    has the id."""
    path = VARIANTS_DIR / f"{variant_id}.yaml"
    other = VARIANTS_B_DIR / f"{variant_id}.yaml"
    return other if other.is_file() and not path.is_file() else path


def list_variants() -> list[str]:
    """Sorted ids (file stems) of the variant files in the registry (set A)."""
    return sorted(path.stem for path in VARIANTS_DIR.glob("*.yaml"))


def list_variants_b() -> list[str]:
    """Sorted ids (file stems) of the set-B variant files (``configs/variants-b``)."""
    return sorted(path.stem for path in VARIANTS_B_DIR.glob("*.yaml"))


def load_variant(variant_id: str) -> Variant:
    """Load and validate ``configs/variants/<id>.yaml`` or, for set B,
    ``configs/variants-b/<id>.yaml``; an id in both folders is an error."""
    if (VARIANTS_DIR / f"{variant_id}.yaml").is_file() and (
        VARIANTS_B_DIR / f"{variant_id}.yaml"
    ).is_file():
        raise ValueError(f"variant {variant_id!r} is in both {VARIANTS_DIR} and {VARIANTS_B_DIR}")
    path = variant_path(variant_id)
    if not path.is_file():
        raise FileNotFoundError(f"no variant file {path}")
    variant = parse_variant(
        yaml.safe_load(path.read_text(encoding="utf-8")),
        source=path.name,
        set_b=path.parent == VARIANTS_B_DIR,
    )
    if variant.id != path.stem:
        raise ValueError(f"{path.name}: id {variant.id!r} differs from the file name")
    return variant


def config_sha256(variant_id: str) -> str:
    """SHA-256 of the variant file's bytes."""
    return hashlib.sha256(variant_path(variant_id).read_bytes()).hexdigest()


def choose[K: Hashable](weights: Mapping[K, float], rng: np.random.Generator) -> K:
    """Pick one option by weight; options are taken in sorted order and one draw is used."""
    options = sorted(weights, key=str)
    cumulative = np.cumsum([weights[option] for option in options])
    draw = rng.random() * cumulative[-1]
    position = int(np.searchsorted(cumulative, draw, side="right"))
    return options[min(position, len(options) - 1)]

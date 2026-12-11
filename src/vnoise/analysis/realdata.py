"""Unaugmented held-out windows: selection, proxies, summaries and case rules (stage W1).

FACTS F-34 asks for acoustic evidence on real observations and F-36 for a site-level map
of a clearly defined relative proxy. Nothing is added to the windows used here, so there
is no target and no label: a window with a low prediction is not a confirmed vessel-free
window (F-39), and a high prediction is energy the model takes for a vessel passage, not
an identified vessel.

Windows (``evaluated_windows``, DECISIONS D-036 item 8)
    Non-overlapping 15-minute windows with at least 8 valid minutes and no error-type row,
    taken along each recorder series of a station: the next window starts at least 15
    minutes after the previous one. Only windows the held-out model was never trained on
    are used, and each carries a tier: ``heldout_station`` (every window of stations 2
    and 6), ``heldout_period`` (held-out weeks of stations 1, 4, 5, 7), and, reported
    apart, ``selection_station`` and ``selection_period`` (the first split's held-out
    backgrounds, whose simulated mixtures took part in choosing between candidates).

Proxies (all relative; the export's level calibration is unverified, FACTS F-08)
    ``window_level_db``  total received sound: band energies summed over the 25 bands and
                         averaged over the observed minutes, in dB of the export convention
    predicted share      inferred vessel-like share of the window's received energy
    ``excess_db``        the same share as a level: by how many dB the window stands above
                         the background the model infers, -10 log10(1 - share)

Summaries resample export-clock days within a station (``vnoise.analysis.uncertainty``),
because windows of one day repeat the same conditions (F-38). The hour and the weekday
are those of the export clock, whose time zone is unverified.
"""

from __future__ import annotations

import warnings
from collections.abc import Sequence
from typing import Any, cast

import numpy as np
import pandas as pd

from vnoise.analysis import holdout, uncertainty
from vnoise.io import sa
from vnoise.reference import BAND_CENTRES_HZ

EVALUATED_TIERS = ("heldout_station", "heldout_period", "selection_station", "selection_period")
FRESH_TIERS = ("heldout_station", "heldout_period")
WINDOW_GAP_MINUTES = 15
ACTIVITY_THRESHOLDS = (0.1, 0.3)
MIN_DAYS_FOR_INTERVAL = 5
EXCESS_CAP_SHARE = 0.999
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
HIGH_BANDS = BAND_CENTRES_HZ > 2000.0
LOW_BANDS = BAND_CENTRES_HZ <= 1000.0 * (1.0 + 1e-9)
CASE_COMPLETE_STATION = 2  # continuous series: complete windows
CASE_GAPPY_STATION = 6  # duty-cycled series: every window has absent minutes
WEAK_SHARE = 0.10
FULL_WINDOW = 15

_MINUTE_MS = 60_000


# --- selection ---------------------------------------------------------------------------------


def nonoverlapping(anchors: pd.DataFrame, gap_minutes: int = WINDOW_GAP_MINUTES) -> pd.DataFrame:
    """Windows at least ``gap_minutes`` apart, taken in time order along each recorder series.

    Needs ``site_id``, ``recorder`` and ``t0``. The first anchor of a series is taken, then
    the first one that starts at least ``gap_minutes`` after the last taken. Rows come back
    ordered by station, recorder and time.
    """
    t_ms = anchors["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    site = anchors["site_id"].to_numpy(np.int64)
    recorder = anchors["recorder"].astype(str).to_numpy()
    order = np.lexsort((t_ms, recorder, site))
    _, series = np.unique(
        np.char.add(np.char.add(site[order].astype(str), "|"), recorder[order]),
        return_inverse=True,
    )
    times = t_ms[order].tolist()
    codes = series.tolist()
    gap = int(gap_minutes) * _MINUTE_MS
    keep = np.zeros(len(order), dtype=bool)
    last_code, last_time = -1, 0
    for position, (code, time) in enumerate(zip(codes, times, strict=True)):
        if code != last_code or time - last_time >= gap:
            keep[position] = True
            last_code, last_time = code, time
    return cast(pd.DataFrame, anchors.iloc[order[keep]]).reset_index(drop=True)


def tier_of(frame: pd.DataFrame) -> np.ndarray:
    """Evaluation tier of every anchor from ``site_id`` and ``design_role`` ('' = not used)."""
    site = frame["site_id"].to_numpy(np.int64)
    role = frame["design_role"].to_numpy().astype(str)
    tier = np.full(len(frame), "", dtype=object)
    for name in ("heldout_period", "selection_station", "selection_period"):
        tier[role == name] = name
    tier[np.isin(site, holdout.HELD_OUT_STATIONS)] = "heldout_station"
    return tier


def with_clock(frame: pd.DataFrame) -> pd.DataFrame:
    """A copy with ``day`` (YYYY-MM-DD), ``hour`` and ``weekday`` of the export clock."""
    out = frame.copy()
    t = out["t0"].to_numpy().astype("datetime64[ms]")
    day = t.astype("datetime64[D]")
    out["day"] = day.astype(str)
    out["hour"] = (t - day).astype("timedelta64[h]").astype(np.int64)
    weekday = (day.astype(np.int64) + 3) % 7  # 1970-01-01 was a Thursday
    out["weekday"] = np.asarray(WEEKDAYS, dtype=object)[weekday]
    return out


def evaluated_windows() -> pd.DataFrame:
    """The real windows of the evidence: usable, non-overlapping, never used in training."""
    index = holdout.index_with_roles()
    usable = (index["n_valid_minutes"] >= holdout.MIN_VALID) & (index["n_error_rows"] == 0)
    frame = cast(pd.DataFrame, index.loc[usable.to_numpy()]).copy()
    frame["tier"] = tier_of(frame)
    frame = cast(pd.DataFrame, frame.loc[(frame["tier"] != "").to_numpy()])
    return with_clock(nonoverlapping(frame))


def load_windows(frame: pd.DataFrame) -> np.ndarray:
    """The dB windows ``[n, 15, 25]`` of rows of ``evaluated_windows`` (NaN = no valid row)."""
    return sa.load_windows(frame, valid_only=True)


# --- proxies and window features ----------------------------------------------------------------


def _minute_levels(X: np.ndarray, bands: np.ndarray | None = None) -> np.ndarray:
    """dB level of each minute: the band energies summed over (some of) the bands."""
    energy = 10.0 ** (np.asarray(X, dtype=np.float64) / 10.0)
    if bands is not None:
        energy = energy[:, :, bands]
    observed = np.isfinite(energy)
    total = np.where(observed, energy, 0.0).sum(axis=2)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(observed.any(axis=2), 10.0 * np.log10(total), np.nan)


def window_level_db(X: np.ndarray) -> np.ndarray:
    """Total received level of each window, dB in the export convention (uncalibrated).

    The band energies of a minute are summed over its observed bands and the minutes are
    averaged in linear energy over the observed minutes. NaN for a window without any.
    """
    minute = 10.0 ** (_minute_levels(X) / 10.0)
    with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        return 10.0 * np.log10(np.nanmean(minute, axis=1))


def excess_db(share: Any) -> np.ndarray:
    """A share as a level above the inferred background: -10 log10(1 - share) dB.

    The share is capped at 0.999 (30 dB), since a share of 1 leaves no background.
    """
    capped = np.minimum(np.asarray(share, dtype=np.float64), EXCESS_CAP_SHARE)
    return -10.0 * np.log10(1.0 - capped) + 0.0


def window_features(X: np.ndarray) -> dict[str, np.ndarray]:
    """Plain descriptors of each window, used by the case rules and their captions.

    ``n_missing_minutes``    minutes without any observed band
    ``peak_prominence_db``   loudest minute minus the median minute (total level)
    ``hf_burst_db``          largest rise of a minute above the window's median in the
                             bands above 2 kHz, less the size of that minute's change in
                             the bands up to 1 kHz: large for a short burst confined to
                             high frequencies, near zero for a passage-like low-frequency rise
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        total = _minute_levels(X)
        high = _minute_levels(X, HIGH_BANDS)
        low = _minute_levels(X, LOW_BANDS)
        rise_high = high - np.nanmedian(high, axis=1, keepdims=True)
        rise_low = low - np.nanmedian(low, axis=1, keepdims=True)
        burst = np.nanmax(rise_high - np.abs(rise_low), axis=1)
        prominence = np.nanmax(total, axis=1) - np.nanmedian(total, axis=1)
    return {
        "n_missing_minutes": (~np.isfinite(total)).sum(axis=1),
        "peak_prominence_db": prominence,
        "hf_burst_db": burst,
    }


# --- summaries with day-block intervals ---------------------------------------------------------


def _groups(part: pd.DataFrame, by: Sequence[str]) -> tuple[np.ndarray, pd.DataFrame]:
    """Group code of every row and one row of keys per group, in sorted key order."""
    grouped = part.groupby(list(by), sort=True)
    code = grouped.ngroup().to_numpy()
    keys = cast(pd.DataFrame, cast(pd.DataFrame, grouped.size().reset_index())[list(by)])
    return code, keys


def _days_per_group(code: np.ndarray, day_code: np.ndarray, n_groups: int) -> np.ndarray:
    pairs = np.unique(np.stack([code, day_code], axis=1), axis=0)
    return np.bincount(pairs[:, 0], minlength=n_groups)


def mean_table(
    frame: pd.DataFrame,
    by: Sequence[str],
    columns: Sequence[str],
    *,
    b: int = uncertainty.BOOTSTRAP_B,
    seed: int = uncertainty.BOOTSTRAP_SEED,
) -> pd.DataFrame:
    """Group means of ``columns`` with 95% day-block bootstrap intervals.

    ``frame`` needs ``site_id`` and ``day``; ``by`` names the grouping columns and must
    include ``site_id``. Days are resampled within a station, and every group of that
    station is evaluated on the same resamples. Output per group: the keys,
    ``n_windows``, ``n_days``, each column with ``_low`` and ``_high``, and
    ``ci_reliable`` (False below ``MIN_DAYS_FOR_INTERVAL`` days).
    """
    if "site_id" not in by:
        raise ValueError("the grouping must include site_id (days are resampled per station)")
    tables = []
    for _, part in frame.groupby("site_id", sort=True):
        counts, day_code = uncertainty.day_counts(part["day"].to_numpy(), b=b, seed=seed)
        code, keys = _groups(part, by)
        n_groups = len(keys)
        table = keys.copy()
        table["n_windows"] = np.bincount(code, minlength=n_groups)
        table["n_days"] = _days_per_group(code, day_code, n_groups)
        for column in columns:
            values = part[column].to_numpy(np.float64)
            table[column] = np.bincount(code, weights=values, minlength=n_groups) / np.bincount(
                code, minlength=n_groups
            )
            draws = np.full((len(counts), n_groups), np.nan)
            for row, count in enumerate(counts):
                weight = count[day_code]
                total = np.bincount(code, weights=weight, minlength=n_groups)
                summed = np.bincount(code, weights=weight * values, minlength=n_groups)
                np.divide(summed, total, out=draws[row], where=total > 0.0)
            bounds = [uncertainty.percentile_interval(draws[:, g]) for g in range(n_groups)]
            table[f"{column}_low"] = [low for low, _ in bounds]
            table[f"{column}_high"] = [high for _, high in bounds]
        table["ci_reliable"] = table["n_days"] >= MIN_DAYS_FOR_INTERVAL
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def quantile_table(
    frame: pd.DataFrame,
    by: Sequence[str],
    column: str,
    q: float,
    *,
    b: int = uncertainty.BOOTSTRAP_B,
    seed: int = uncertainty.BOOTSTRAP_SEED,
) -> pd.DataFrame:
    """Group quantile of ``column`` with a 95% day-block bootstrap interval (see ``mean_table``).

    The value columns are ``<column>_q<percent>`` with ``_low`` and ``_high``.
    """
    if "site_id" not in by:
        raise ValueError("the grouping must include site_id (days are resampled per station)")
    name = f"{column}_q{int(round(100 * q))}"
    tables = []
    for _, part in frame.groupby("site_id", sort=True):
        counts, day_code = uncertainty.day_counts(part["day"].to_numpy(), b=b, seed=seed)
        code, keys = _groups(part, by)
        n_groups = len(keys)
        values = part[column].to_numpy(np.float64)
        table = keys.copy()
        table["n_windows"] = np.bincount(code, minlength=n_groups)
        table["n_days"] = _days_per_group(code, day_code, n_groups)
        point, low, high = [], [], []
        for group in range(n_groups):
            inside = np.flatnonzero((code == group) & np.isfinite(values))
            own, own_day = values[inside], day_code[inside]
            point.append(uncertainty.weighted_quantile(own, q, np.ones(own.size)))
            draws = [uncertainty.weighted_quantile(own, q, count[own_day]) for count in counts]
            bounds = uncertainty.percentile_interval(draws)
            low.append(bounds[0])
            high.append(bounds[1])
        table[name], table[f"{name}_low"], table[f"{name}_high"] = point, low, high
        table["ci_reliable"] = table["n_days"] >= MIN_DAYS_FOR_INTERVAL
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


# --- case studies ------------------------------------------------------------------------------

CASE_RULES = {
    "clear_event": (
        "strong activity",
        f"complete window (15 valid minutes) of held-out station {CASE_COMPLETE_STATION} with "
        "the highest predicted share",
    ),
    "weak_activity": (
        "weak activity",
        f"complete window of held-out station {CASE_COMPLETE_STATION} whose predicted share is "
        f"closest to {WEAK_SHARE:.2f}",
    ),
    "interference_like": (
        "interference",
        "complete window of the held-out stations with the largest one-minute rise confined to "
        "the bands above 2 kHz (hf_burst_db); not confirmed as a non-vessel source",
    ),
    "missing_data": (
        "missing data",
        f"window of held-out station {CASE_GAPPY_STATION} with the fewest valid minutes "
        "(ties: the highest predicted share)",
    ),
    "members_disagree": (
        "failure",
        "window of the held-out stations and weeks on which the two members of the ensemble "
        "differ most; at least one of them is wrong by half that difference",
    ),
}


def select_cases(frame: pd.DataFrame) -> pd.DataFrame:
    """One window per declared case kind, chosen by fixed rules (D-036 item 11).

    ``frame`` needs ``tier``, ``site_id``, ``n_valid_minutes``, ``share``, ``share_nn``,
    ``share_gbdt`` and ``hf_burst_db``. Only the fresh held-out tiers are searched. Returns
    ``case``, ``kind``, ``rule`` and ``row`` (position in ``frame``); a rule without any
    eligible window is left out.
    """
    tier = frame["tier"].to_numpy().astype(str)
    site = frame["site_id"].to_numpy(np.int64)
    valid = frame["n_valid_minutes"].to_numpy(np.int64)
    share = frame["share"].to_numpy(np.float64)
    gap = np.abs(frame["share_nn"].to_numpy(np.float64) - frame["share_gbdt"].to_numpy(np.float64))
    burst = frame["hf_burst_db"].to_numpy(np.float64)
    station = tier == "heldout_station"
    complete = station & (valid == FULL_WINDOW)
    steady = complete & (site == CASE_COMPLETE_STATION)
    gappy = station & (site == CASE_GAPPY_STATION)
    fresh = np.isin(tier, FRESH_TIERS)

    def best(mask: np.ndarray, score: np.ndarray) -> int | None:
        rows = np.flatnonzero(mask & np.isfinite(score))
        return int(rows[np.argmax(score[rows])]) if rows.size else None

    fewest = valid[gappy].min() if gappy.any() else -1
    picks = {
        "clear_event": best(steady, share),
        "weak_activity": best(steady, -np.abs(share - WEAK_SHARE)),
        "interference_like": best(complete, burst),
        "missing_data": best(gappy & (valid == fewest), share),
        "members_disagree": best(fresh, gap),
    }
    rows = [
        {"case": case, "kind": CASE_RULES[case][0], "rule": CASE_RULES[case][1], "row": row}
        for case, row in picks.items()
        if row is not None
    ]
    return pd.DataFrame(rows, columns=["case", "kind", "rule", "row"])

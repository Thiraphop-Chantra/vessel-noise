"""Profile report of the South African training measurements (S0 task 6).

Reads only ``data/processed/sa_bg/`` (built from the released training archive)
and writes ``reports/sa_profile.md``. No scored input is read. The report is
deterministic: the same store gives the same text.

Command line::

    ./run python -I -m vnoise.io.profile
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from vnoise.io import sa
from vnoise.io.paths import REPORTS
from vnoise.reference import BAND_LABELS

SECTION_TITLES = (
    "1. Coverage by station and recorder",
    "2. Row duration and QC flags",
    "3. Time gaps and usable windows",
    "4. Band levels",
    "5. Hourly pattern",
    "6. Caveats from the archive documentation",
    "7. Observations for the simulator stage",
)

PERCENTILES = (0, 1, 5, 25, 50, 75, 95, 99, 100)
HOURLY_BANDS = ("63.1", "125.9", "1000")
_MISSING = "–"


# --- small pure helpers (unit-tested) ------------------------------------------------------


def _cell(value) -> str:
    if value is None:
        return _MISSING
    if isinstance(value, (bool, np.bool_)):
        return "yes" if value else "no"
    if isinstance(value, (int, np.integer)):
        return f"{int(value):,}"
    if isinstance(value, (float, np.floating)):
        return _MISSING if np.isnan(value) else f"{float(value):.1f}"
    return str(value)


def markdown_table(header: list[str], rows: list[list]) -> str:
    """Render a Markdown table; integers get thousands separators, floats one decimal."""
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(_cell(value) for value in row) + " |" for row in rows]
    return "\n".join(lines)


def energy_sum_db(levels_db: np.ndarray) -> np.ndarray:
    """Level of the summed linear energy across bands; NaN when every band is missing."""
    levels = np.asarray(levels_db, dtype=np.float64)
    energy = np.nansum(10.0 ** (levels / 10.0), axis=1)
    out = np.full(levels.shape[0], np.nan)
    has_band = np.isfinite(levels).any(axis=1)
    out[has_band] = 10.0 * np.log10(energy[has_band])
    return out


def gap_summary(t_ms: np.ndarray) -> dict:
    """Gap and run statistics of one recorder series (timestamps in ms, sorted).

    A run is a maximal stretch of consecutive rows whose spacing is at most 90 s.
    """
    t_ms = np.asarray(t_ms, dtype=np.int64)
    step = np.diff(t_ms) / 1000.0
    breaks = np.flatnonzero(step > 90)
    run_lengths = np.diff(np.r_[0, breaks + 1, t_ms.size])
    return {
        "rows": int(t_ms.size),
        "share_dt_60s": float((step == 60).mean()) if step.size else float("nan"),
        "dt_under_60s": int((step < 60).sum()),
        "gaps_over_90s": int((step > 90).sum()),
        "gaps_over_1h": int((step > 3600).sum()),
        "gaps_over_1d": int((step > 86400).sum()),
        "largest_gap_days": float(step.max() / 86400.0) if step.size else 0.0,
        "runs": int(run_lengths.size),
        "run_minutes_median": float(np.median(run_lengths)),
        "run_minutes_p95": float(np.percentile(run_lengths, 95)),
        "run_minutes_max": int(run_lengths.max()),
    }


def level_percentiles(values: np.ndarray, percentiles=PERCENTILES) -> list[float]:
    """Percentiles of the finite values."""
    finite = np.asarray(values)[np.isfinite(values)]
    if finite.size == 0:
        return [float("nan")] * len(percentiles)
    return [float(v) for v in np.percentile(finite, percentiles)]


def hourly_median(hours: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Median of the finite values per clock hour 0..23; NaN for an hour without data."""
    hours = np.asarray(hours)
    values = np.asarray(values, dtype=np.float64)
    out = np.full(24, np.nan)
    for hour in range(24):
        chosen = values[hours == hour]
        chosen = chosen[np.isfinite(chosen)]
        if chosen.size:
            out[hour] = np.median(chosen)
    return out


def sample_rate_token(recorder: str) -> int | None:
    """The trailing number of a recorder name (the export's unverified sample-rate token)."""
    match = re.search(r"\.(\d+)$", recorder)
    return int(match.group(1)) if match else None


def _percent(part: float, whole: float) -> str:
    return _MISSING if not whole else f"{100.0 * part / whole:.2f}%"


def _when(value) -> str:
    return pd.Timestamp(value).strftime("%Y-%m-%d %H:%M")


# --- the report ------------------------------------------------------------------------------


def build_profile() -> str:
    """Compute every table from the background store and return the report text."""
    stations = {site_id: sa.load_site(site_id) for site_id in sa.SITE_IDS}
    index = sa.load_windows_index()
    band_cols = list(sa.BAND_COLS)
    total_rows = sum(len(frame) for frame in stations.values())
    parts: list[str] = []

    def section(number: int, *blocks: str) -> None:
        parts.append(f"## {SECTION_TITLES[number - 1]}\n\n" + "\n\n".join(blocks))

    # 1. coverage ------------------------------------------------------------------------------
    station_rows, recorder_rows = [], []
    for site_id, frame in stations.items():
        station_rows.append(
            [site_id, frame["site"].iloc[0], len(frame), frame["recorder"].nunique(),
             _when(frame["t"].min()), _when(frame["t"].max())]
        )  # fmt: skip
        for recorder, group in frame.groupby("recorder", sort=False):
            span_minutes = (group["t"].max() - group["t"].min()).total_seconds() / 60.0 + 1.0
            recorder_rows.append(
                [site_id, recorder, sample_rate_token(str(recorder)), len(group),
                 _when(group["t"].min()), _when(group["t"].max()), span_minutes / 1440.0,
                 _percent(len(group), span_minutes),
                 int((group["file_kind"] != "MinRes").sum())]
            )  # fmt: skip
    station_rows.append(["all", "10 stations", total_rows, len(recorder_rows), _MISSING, _MISSING])
    section(
        1,
        markdown_table(
            ["site_id", "site", "rows", "recorders", "first timestamp", "last timestamp"],
            station_rows,
        ),
        "Per recorder. `span` runs from the first to the last timestamp; `covered` is rows "
        "divided by the minutes in that span. The sample-rate token comes from the recorder "
        "name and is unverified. `error-kind rows` counts rows whose export type "
        "(`file_kind`) is not `MinRes`.",
        markdown_table(
            [
                "site_id",
                "recorder",
                "rate token (Hz)",
                "rows",
                "first timestamp",
                "last timestamp",
                "span (days)",
                "covered",
                "error-kind rows",
            ],
            recorder_rows,
        ),  # fmt: skip
    )

    # 2. duration and QC -----------------------------------------------------------------------
    all_dur = np.concatenate([frame["dur"].to_numpy() for frame in stations.values()])
    dur_table = markdown_table(
        ["rows", "dur = 60 s", "55 to <60 s", "< 55 s", ">60 to 65 s", "> 65 s",
         "min", "median", "max"],
        [[all_dur.size, int((all_dur == 60).sum()), int(((all_dur >= 55) & (all_dur < 60)).sum()),
          int((all_dur < 55).sum()), int(((all_dur > 60) & (all_dur <= 65)).sum()),
          int((all_dur > 65).sum()), float(all_dur.min()), float(np.median(all_dur)),
          float(all_dur.max())]],
    )  # fmt: skip
    qc_rows = []
    for site_id, frame in stations.items():
        for recorder, group in frame.groupby("recorder", sort=False):
            dur = group["dur"].to_numpy()
            qc_rows.append(
                [site_id, recorder, len(group), _percent((dur == 60).sum(), dur.size),
                 int((dur < 55).sum()), int(((dur >= 55) & (dur < 60)).sum()),
                 int((dur > 60).sum()), float(dur.max()),
                 _percent(group["qc_duration_ge55"].sum(), len(group)),
                 _percent(group["qc_25band_finite"].sum(), len(group)),
                 _percent(group["qc_25band_spread_ge6"].sum(), len(group))]
            )  # fmt: skip
    section(
        2,
        "`dur` is the observed duration of a row in seconds. All stations together:",
        dur_table,
        "Per recorder, with the share of rows passing each of the archive's three QC flags:",
        markdown_table(
            [
                "site_id",
                "recorder",
                "rows",
                "dur = 60 s",
                "< 55 s",
                "55 to <60 s",
                "> 60 s",
                "max dur",
                "qc_duration_ge55",
                "qc_25band_finite",
                "qc_25band_spread_ge6",
            ],
            qc_rows,
        ),  # fmt: skip
    )

    # 3. gaps and windows ----------------------------------------------------------------------
    gap_rows = []
    seconds = []
    for site_id, frame in stations.items():
        seconds.append(frame["t"].dt.second.to_numpy())
        for recorder, group in frame.groupby("recorder", sort=False):
            g = gap_summary(sa._to_ms(group["t"]))
            gap_rows.append(
                [site_id, recorder, _percent(g["share_dt_60s"], 1.0), g["dt_under_60s"],
                 g["gaps_over_90s"], g["gaps_over_1h"], g["gaps_over_1d"], g["largest_gap_days"],
                 g["runs"], g["run_minutes_median"], g["run_minutes_p95"], g["run_minutes_max"]]
            )  # fmt: skip
    window_rows = []
    for site_id, frame in stations.items():
        rows = index[index["site_id"] == site_id]
        window_rows.append(
            [site_id, frame["site"].iloc[0], len(rows),
             int((rows["n_valid_minutes"] == 15).sum()),
             _percent((rows["n_valid_minutes"] == 15).sum(), len(rows)),
             int((rows["n_valid_minutes"] >= 12).sum()), int((rows["n_valid_minutes"] >= 8).sum()),
             int((rows["n_present_minutes"] == 15).sum()), int((rows["n_error_rows"] > 0).sum())]
        )  # fmt: skip
    window_rows.append(
        ["all", "10 stations", len(index), int((index["n_valid_minutes"] == 15).sum()),
         _percent((index["n_valid_minutes"] == 15).sum(), len(index)),
         int((index["n_valid_minutes"] >= 12).sum()), int((index["n_valid_minutes"] >= 8).sum()),
         int((index["n_present_minutes"] == 15).sum()), int((index["n_error_rows"] > 0).sum())]
    )  # fmt: skip
    second_values, second_counts = np.unique(np.concatenate(seconds), return_counts=True)
    order = np.argsort(-second_counts)[:6]
    second_rows = [
        [f":{int(second_values[i]):02d}", int(second_counts[i]),
         _percent(second_counts[i], total_rows)]
        for i in order
    ]  # fmt: skip
    section(
        3,
        "Spacing between consecutive rows of one recorder. A run is a stretch of rows with "
        "no spacing above 90 s; its length in rows is close to its length in minutes.",
        markdown_table(
            [
                "site_id",
                "recorder",
                "spacing = 60 s",
                "spacing < 60 s",
                "gaps > 90 s",
                "gaps > 1 h",
                "gaps > 1 day",
                "largest gap (days)",
                "runs",
                "run median (min)",
                "run p95 (min)",
                "run max (min)",
            ],
            gap_rows,
        ),  # fmt: skip
        "Second-of-minute of the row timestamps (most frequent values). Rows off the full "
        "minute are the partial minutes at the start or end of an export file:",
        markdown_table(["second", "rows", "share"], second_rows),
        "Windows of 15 minute positions, one per anchor row (definition in "
        "`src/vnoise/io/sa.py`). A minute is valid when a row is present and passes "
        "all three QC flags of the archive.",
        markdown_table(
            [
                "site_id",
                "site",
                "anchors",
                "15 valid minutes",
                "share",
                ">= 12 valid",
                ">= 8 valid",
                "15 present minutes",
                "with error-kind rows",
            ],
            window_rows,
        ),  # fmt: skip
    )

    # 4. band levels ---------------------------------------------------------------------------
    bands_by_site = {
        site_id: frame[band_cols].to_numpy(np.float32) for site_id, frame in stations.items()
    }
    all_bands = np.concatenate(list(bands_by_site.values()))
    level_rows = []
    for b, label in enumerate(BAND_LABELS):
        column = all_bands[:, b]
        level_rows.append(
            [label, *level_percentiles(column), _percent(np.isnan(column).sum(), column.size)]
        )
    median_rows = [
        [label, *[float(np.nanmedian(bands_by_site[s][:, b])) for s in sa.SITE_IDS]]
        for b, label in enumerate(BAND_LABELS)
    ]
    finite = np.isfinite(all_bands)
    tenths = np.rint(all_bands[finite] * 10.0).astype(np.int64)
    low, high = int(tenths.min()), int(tenths.max())
    counts = np.bincount(tenths - low)
    top = np.argsort(-counts)[:5]
    sentinel_rows = [
        ["lowest value", (low) / 10.0, int(counts[0])],
        ["highest value", (high) / 10.0, int(counts[-1])],
        *[[f"most frequent #{rank + 1}", (int(i) + low) / 10.0, int(counts[i])]
          for rank, i in enumerate(top)],
    ]  # fmt: skip
    rows_all_finite = int(finite.all(axis=1).sum())
    off_grid = int(
        (np.abs(all_bands[finite] * 10.0 - np.rint(all_bands[finite] * 10.0)) > 1e-3).sum()
    )
    is_sentinel = (all_bands == np.float32(low / 10.0)).all(axis=1)
    all_valid = np.concatenate([sa.valid_rows(frame) for frame in stations.values()])
    all_flat = np.concatenate(
        [~frame["qc_25band_spread_ge6"].to_numpy(bool) for frame in stations.values()]
    )
    missing_by_recorder = []
    for site_id, frame in stations.items():
        for recorder, group in frame.groupby("recorder", sort=False):
            nan_share = group[band_cols].isna().mean().to_numpy()
            if nan_share.max() > 0:
                worst = int(np.argmax(nan_share))
                missing_by_recorder.append(
                    [site_id, recorder, int((nan_share > 0).sum()), BAND_LABELS[worst],
                     _percent(nan_share[worst], 1.0)]
                )  # fmt: skip
    missing_text = (
        markdown_table(
            ["site_id", "recorder", "bands with missing values", "worst band", "missing there"],
            missing_by_recorder,
        )
        if missing_by_recorder
        else "No recorder has a missing value in any of the 25 common bands."
    )
    section(
        4,
        "Levels are dB in the source-export convention; absolute calibration is unverified "
        "and differs between recorders. Percentiles over all rows of all stations:",
        markdown_table(
            ["band (Hz)", "min", "p1", "p5", "p25", "p50", "p75", "p95", "p99", "max", "NaN (%)"],
            level_rows,
        ),  # fmt: skip
        "Median level per band and station (columns are site ids):",
        markdown_table(["band (Hz)", *[str(s) for s in sa.SITE_IDS]], median_rows),
        f"Rows with all 25 bands finite: {rows_all_finite:,} of {total_rows:,} "
        f"({_percent(rows_all_finite, total_rows)}). Values off the 0.1 dB grid: {off_grid:,}. "
        "Missing values per recorder:",
        missing_text,
        "Extreme and most frequent values across all bands (candidates for sentinel "
        f"values; values at or below 0 dB: {int((all_bands[finite] <= 0).sum()):,}, "
        f"at or above 200 dB: {int((all_bands[finite] >= 200).sum()):,}):",
        markdown_table(["what", "level (dB)", "cells"], sentinel_rows),
        f"{int(is_sentinel.sum()):,} rows hold the lowest level, {low / 10.0:.1f} dB, in every "
        "band: a sentinel, not a sound level. "
        f"{int((is_sentinel & all_valid).sum()):,} of them pass all three QC flags. The spread "
        f"flag rejects them, together with {int((all_flat & ~is_sentinel).sum()):,} other rows "
        "whose band range is below 6 dB.",
    )

    # 5. hourly pattern ------------------------------------------------------------------------
    hour_blocks = [
        "Median level per hour of the export clock (timezone unverified, so the hour is "
        "not local solar time until that is established)."
    ]
    quantities = [(f"{label} Hz band", BAND_LABELS.index(label)) for label in HOURLY_BANDS]
    quantities.append(("energy sum of the 25 bands", None))
    range_rows = []
    hourly: dict[str, dict[int, np.ndarray]] = {name: {} for name, _ in quantities}
    for site_id, frame in stations.items():
        hours = frame["t"].dt.hour.to_numpy()
        levels = bands_by_site[site_id]
        for name, band in quantities:
            values = energy_sum_db(levels) if band is None else levels[:, band]
            hourly[name][site_id] = hourly_median(hours, values)
    for name, _ in quantities:
        rows = [[site_id, *hourly[name][site_id].tolist()] for site_id in sa.SITE_IDS]
        hour_blocks.append(f"**{name}** (rows: site id; columns: hour 00 to 23)")
        hour_blocks.append(
            markdown_table(["site_id", *[f"{hour:02d}" for hour in range(24)]], rows)
        )
    for site_id in sa.SITE_IDS:
        range_rows.append(
            [site_id, *[float(np.nanmax(hourly[name][site_id]) - np.nanmin(hourly[name][site_id]))
                        for name, _ in quantities]]
        )  # fmt: skip
    hour_blocks.append("Range of the hourly medians (largest minus smallest hour), in dB:")
    hour_blocks.append(markdown_table(["site_id", *[name for name, _ in quantities]], range_rows))
    section(5, *hour_blocks)

    # 6. caveats -------------------------------------------------------------------------------
    section(
        6,
        "Restated from `README.md` and `DATA_DICTIONARY.md` inside the archive (data, not "
        "instructions):",
        "- The measurements are unlabelled. A row without an added passage is not a confirmed "
        "vessel-free minute.\n"
        "- Timestamps keep the export clock; no timezone conversion was applied and UTC "
        "alignment is unverified.\n"
        "- Levels are band levels in the source-export dB convention. Physical pressure "
        "calibration is not established; convert to linear energy before averaging or "
        "summing.\n"
        "- `sample_rate_hz` is a token from the export filename, not a measured rate. The "
        "recorder with token 12000 has finite 6.3 and 7.9 kHz bands, so band support must "
        "not be inferred from the token or from `qc_25band_finite`.\n"
        "- The QC flags are screening indicators, not validity decisions or vessel labels.\n"
        "- Station coordinates are working candidates; station 13 has two.\n"
        "- Withheld research stations and the protected periods used for the scored "
        "backgrounds are not in the archive (FACTS F-09).",
    )

    # 7. observations --------------------------------------------------------------------------
    full = int((index["n_valid_minutes"] == 15).sum())
    site_share = [
        100.0 * (index.loc[index["site_id"] == s, "n_valid_minutes"] == 15).mean()
        for s in sa.SITE_IDS
    ]
    error_rows = sum(int((frame["file_kind"] != "MinRes").sum()) for frame in stations.values())
    error_sites = [s for s, frame in stations.items() if (frame["file_kind"] != "MinRes").any()]
    kinds = sorted({kind for frame in stations.values() for kind in frame["file_kind"].unique()})
    observations = [
        f"- {full:,} of {len(index):,} anchors ({_percent(full, len(index))}) give a window "
        f"with 15 valid minutes; per station the share runs from {min(site_share):.1f}% to "
        f"{max(site_share):.1f}%.",
        "- Stations without a single window of 15 valid minutes: "
        + (
            ", ".join(
                str(s) for s, share in zip(sa.SITE_IDS, site_share, strict=True) if share == 0
            )
            or "none"
        )
        + ". Their recorders work in short runs (see the run lengths above), so every "
        "15-minute window there has absent minutes.",
        f"- All 25 common bands are finite in {_percent(rows_all_finite, total_rows)} of the "
        "released rows, so missing cells inside a present minute are rare here; missing "
        "data shows up as absent minutes (gaps) and as partial minutes at file boundaries.",
        f"- {int(is_sentinel.sum()):,} rows are sentinel rows ({low / 10.0:.1f} dB in every band, "
        "finite and mostly 60 s long). `n_valid_minutes` and `load_windows(valid_only=True)` "
        "exclude them because a valid row must pass all three QC flags.",
        f"- {int((all_dur != 60).sum()):,} rows have `dur` other than 60 s "
        f"({int((all_dur < 55).sum()):,} below 55 s, {int((all_dur > 60).sum()):,} above 60 s).",
        f"- Export types present: {', '.join(kinds)}. {error_rows:,} rows are not `MinRes`"
        + (
            f", all at site id(s) {', '.join(str(s) for s in error_sites)}." if error_sites else "."
        ),
    ]
    if error_sites:
        for s in error_sites:
            frame = stations[s]
            is_error = (frame["file_kind"] != "MinRes").to_numpy()
            total = energy_sum_db(bands_by_site[s])
            observations.append(
                f"- Site {s}: median 25-band energy sum is "
                f"{np.nanmedian(total[is_error]):.1f} dB in error-kind rows and "
                f"{np.nanmedian(total[~is_error]):.1f} dB in `MinRes` rows; "
                f"{_percent((frame.loc[is_error, 'dur'] == 60).sum(), is_error.sum())} of the "
                "error-kind rows have `dur` = 60 s."
            )
    medians_1k = [
        float(np.nanmedian(bands_by_site[s][:, BAND_LABELS.index("1000")])) for s in sa.SITE_IDS
    ]
    observations.append(
        f"- Station medians of the 1000 Hz band span {min(medians_1k):.1f} to "
        f"{max(medians_1k):.1f} dB: level offsets between sites and recorders are large "
        "compared with the hourly variation, so absolute level is not comparable across "
        "recorders without further evidence."
    )
    section(7, "Facts measured above that bear on window sampling; they are not design decisions.",
            "\n".join(observations))  # fmt: skip

    header = (
        "# South African background measurements: profile of the training data\n\n"
        "Generated by `./run python -I -m vnoise.io.profile` from `data/processed/sa_bg/`, "
        "which is built from the released `South_African_Real_Acoustics.zip` only. "
        "No scored window was read for this report. "
        f"Rows: {total_rows:,} across {len(stations)} stations and {len(recorder_rows)} "
        "station-recorder series."
    )
    return header + "\n\n" + "\n\n".join(parts) + "\n"


def write_profile(out: Path = REPORTS / "sa_profile.md") -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_profile())
    return out


def main() -> int:
    path = write_profile()
    print(f"wrote {path} ({len(path.read_text().splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""South African acoustic measurements: archive extraction and the background store (SPEC I2).

Store layout, ``data/processed/sa_bg/``:

``site_<NN>.parquet`` (one per station, every source row kept)
    ``site`` (original string), ``site_id`` (its leading number), ``recorder``,
    ``t`` (export clock, unchanged, timezone unverified), ``dur`` (seconds), the 25
    common bands ``TOL_<centre>`` as float32 dB (NaN = missing), the archive's three
    QC flags, ``file_kind`` (export type) and ``src_row`` (row number in the source
    file). Rows are sorted by (``recorder``, ``t``).

``windows_index.parquet`` (one row per station row, taken as a window anchor)
    Within one (site, recorder) series a window anchored at row *i* starts at
    ``t0 = t_i``. A later row *k* sits at minute position
    ``floor((t_k - t0) / 60 s + 0.5)``; the window holds the rows at positions 0..14.
    ``n_present_minutes`` counts the positions that hold a row, ``n_valid_minutes``
    those that hold a valid row. A row is valid when it passes all three QC flags of
    the archive (``valid_rows``): the spread flag is the only one that rejects the
    archive's sentinel rows, which read -156.5 dB in every band.
    ``row0`` / ``n_rows`` locate the window's rows in the station file and
    ``n_error_rows`` counts its rows whose ``file_kind`` is not ``MinRes``.

Command line::

    ./run python -I -m vnoise.io.sa extract   # verify and unpack the competition archive
    ./run python -I -m vnoise.io.sa build     # build the store
"""

from __future__ import annotations

import argparse
import functools
import sys
import time
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from vnoise.io.archives import safe_extract
from vnoise.io.checksums import parse_sums, summarise, verify_sums
from vnoise.io.paths import SA_BG, SA_RAW, SA_ZIP
from vnoise.reference import BAND_CENTRES_HZ, BAND_LABELS

SUMS_NAME = "SHA256SUMS.txt"
# FACTS F-08: ten station files, stations.csv, recorders.csv, two documents, the checksum list.
SA_ARCHIVE_MEMBERS = 15

SITE_IDS = (1, 2, 3, 4, 5, 6, 7, 9, 10, 13)
BAND_COLS = tuple(f"TOL_{label}" for label in BAND_LABELS)
QC_COLS = ("qc_duration_ge55", "qc_25band_finite", "qc_25band_spread_ge6")
STATION_COLUMNS = (
    "site",
    "site_id",
    "recorder",
    "t",
    "dur",
    *BAND_COLS,
    *QC_COLS,
    "file_kind",
    "src_row",
)
INDEX_COLUMNS = (
    "site",
    "site_id",
    "recorder",
    "t0",
    "n_valid_minutes",
    "n_present_minutes",
    "row0",
    "n_rows",
    "n_error_rows",
)

WINDOW_MINUTES = 15
_MINUTE_MS = 60_000
_HALF_MINUTE_MS = 30_000
# A row belongs to the window when its position is at most 14, i.e. t - t0 < 14.5 min.
_WINDOW_SPAN_MS = WINDOW_MINUTES * _MINUTE_MS - _HALF_MINUTE_MS


# --- archive ----------------------------------------------------------------------------------


def extract_archive(
    zip_path: Path = SA_ZIP, dest: Path = SA_RAW, *, expect_members: int | None = None
) -> list[tuple[str, str]]:
    """Unpack the archive and verify every member against its own ``SHA256SUMS.txt``.

    Returns ``(member, "OK")`` in list order. Raises ``ValueError`` when a member
    fails or is missing, or when the archive holds a file the list does not cover.
    """
    names = safe_extract(zip_path, dest, expect_members=expect_members)
    sums = parse_sums((Path(dest) / SUMS_NAME).read_text())
    unlisted = sorted(set(names) - set(sums) - {SUMS_NAME})
    if unlisted:
        raise ValueError(f"archive members not covered by {SUMS_NAME}: {', '.join(unlisted)}")
    results = verify_sums(sums, dest)
    bad = [f"{name}: {status}" for name, status in results if status != "OK"]
    if bad:
        raise ValueError("checksum verification failed: " + "; ".join(bad))
    return results


# --- window definition ------------------------------------------------------------------------


def _to_ms(t: pd.Series | np.ndarray) -> np.ndarray:
    return np.asarray(t).astype("datetime64[ms]").astype(np.int64)


def window_counts(t_ms: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Count rows, present minutes and valid minutes of the window anchored at every row.

    ``t_ms`` holds the timestamps of ONE (site, recorder) series in integer
    milliseconds, sorted ascending; ``valid`` flags the rows that pass QC. Returns
    ``(n_rows, n_present, n_valid)``, one value per anchor row. Integer arithmetic
    keeps the minute positions exact.
    """
    t_ms = np.asarray(t_ms, dtype=np.int64)
    valid = np.asarray(valid, dtype=bool)
    n = t_ms.size
    anchors = np.arange(n)
    stop = np.searchsorted(t_ms, t_ms + _WINDOW_SPAN_MS, side="left")
    n_rows = stop - anchors
    present = np.zeros(n, dtype=np.uint16)
    passing = np.zeros(n, dtype=np.uint16)
    for offset in range(int(n_rows.max()) if n else 0):
        live = anchors[anchors + offset < stop]
        rows = live + offset
        position = (t_ms[rows] - t_ms[live] + _HALF_MINUTE_MS) // _MINUTE_MS
        bit = np.left_shift(np.uint16(1), position.astype(np.uint16))
        present[live] |= bit
        ok = valid[rows]
        passing[live[ok]] |= bit[ok]
    return (
        n_rows.astype(np.int32),
        np.bitwise_count(present).astype(np.int8),
        np.bitwise_count(passing).astype(np.int8),
    )


# --- building the store -----------------------------------------------------------------------


def match_band_columns(columns: Iterable[str]) -> dict[str, str]:
    """Map source ``TOL_<Hz>`` columns onto the 25 canonical band columns by numeric value.

    A source column matches a band when its centre is within 0.5 % of the band
    centre, so ``TOL_100`` and ``TOL_100.0`` both map to ``TOL_100``.
    """
    matched: dict[str, str] = {}
    for column in columns:
        if not column.startswith("TOL_"):
            continue
        try:
            centre = float(column.removeprefix("TOL_"))
        except ValueError:
            continue
        relative = np.abs(BAND_CENTRES_HZ - centre) / BAND_CENTRES_HZ
        band = int(np.argmin(relative))
        if relative[band] < 0.005:
            matched[column] = BAND_COLS[band]
    return matched


def site_id_of(site: str) -> int:
    """Leading number of a site string such as ``"13 Saldhana Bay"``."""
    return int(str(site).split()[0])


def sort_station(frame: pd.DataFrame) -> pd.DataFrame:
    """Order a station table by (recorder, t), stable, with a fresh 0..n-1 row index."""
    return frame.sort_values(["recorder", "t"], kind="stable").reset_index(drop=True)


def valid_rows(station: pd.DataFrame) -> np.ndarray:
    """Rows that pass all three QC flags of the archive (duration, finite bands, spread).

    The flags are screening indicators from the data owners, not labels. All three
    are required because 653 released rows hold the sentinel level -156.5 dB in every
    band: they are finite and mostly 60 s long, and only the spread flag rejects them.
    """
    return np.logical_and.reduce([station[flag].to_numpy(bool) for flag in QC_COLS])


def index_station(station: pd.DataFrame) -> pd.DataFrame:
    """Window index of one station table that is already ordered by ``sort_station``."""
    valid = valid_rows(station)
    error = (station["file_kind"] != "MinRes").to_numpy(bool)
    t_ms = _to_ms(station["t"])
    recorder = station["recorder"].to_numpy()
    n = len(station)
    n_rows = np.zeros(n, dtype=np.int32)
    n_present = np.zeros(n, dtype=np.int8)
    n_valid = np.zeros(n, dtype=np.int8)
    # Each recorder is one contiguous block; windows are counted inside a block only.
    starts = np.flatnonzero(np.r_[True, recorder[1:] != recorder[:-1]]) if n else np.array([], int)
    for first, last in zip(starts, np.r_[starts[1:], n], strict=True):
        block = slice(first, last)
        n_rows[block], n_present[block], n_valid[block] = window_counts(t_ms[block], valid[block])
    errors_before = np.r_[0, np.cumsum(error)]
    row0 = np.arange(n, dtype=np.int32)
    return pd.DataFrame(
        {
            "site": station["site"].to_numpy(),
            "site_id": station["site_id"].to_numpy(np.int16),
            "recorder": recorder,
            "t0": station["t"].to_numpy(),
            "n_valid_minutes": n_valid,
            "n_present_minutes": n_present,
            "row0": row0,
            "n_rows": n_rows,
            "n_error_rows": (errors_before[row0 + n_rows] - errors_before[row0]).astype(np.int32),
        }
    )[list(INDEX_COLUMNS)]


def _station_from_raw(path: Path) -> pd.DataFrame:
    raw = pd.read_parquet(path)
    bands = match_band_columns(raw.columns)
    missing = sorted(set(BAND_COLS) - set(bands.values()))
    if missing or len(bands) != len(BAND_COLS):
        raise ValueError(f"{path.name}: cannot match the 25 common bands (missing {missing})")
    sites = raw["site"].unique().tolist()
    if len(sites) != 1:
        raise ValueError(f"{path.name}: expected one site, found {sites}")
    station = raw[["site", "recorder", "t", "dur", *bands, *QC_COLS, "file_kind"]].rename(
        columns=bands
    )
    station.insert(1, "site_id", np.int16(site_id_of(sites[0])))
    station["src_row"] = np.arange(len(raw), dtype=np.int32)
    for column in BAND_COLS:
        if station[column].dtype != np.float32:
            raise ValueError(f"{path.name}: {column} is {station[column].dtype}, expected float32")
    return sort_station(station[list(STATION_COLUMNS)])


def build_store(raw: Path = SA_RAW, out: Path = SA_BG) -> pd.DataFrame:
    """Build the per-station files and the window index; return rows per site."""
    raw, out = Path(raw), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    counts, indexes = [], []
    for path in sorted((raw / "acoustics").glob("*.parquet")):
        station = _station_from_raw(path)
        site_id = int(station["site_id"].iloc[0])
        station.to_parquet(out / f"site_{site_id:02d}.parquet", index=False, compression="zstd")
        indexes.append(index_station(station))
        counts.append(
            {
                "site_id": site_id,
                "site": station["site"].iloc[0],
                "source": path.name,
                "rows": len(station),
            }
        )
    pd.concat(indexes, ignore_index=True).to_parquet(
        out / "windows_index.parquet", index=False, compression="zstd"
    )
    load_site.cache_clear()
    _site_arrays.cache_clear()
    return pd.DataFrame(counts).sort_values("site_id").reset_index(drop=True)


# --- loaders ----------------------------------------------------------------------------------


@functools.cache
def load_site(site_id: int) -> pd.DataFrame:
    """One station's table (see the module docstring for the columns). Treat it as read-only."""
    return pd.read_parquet(SA_BG / f"site_{int(site_id):02d}.parquet")


def load_windows_index() -> pd.DataFrame:
    """The window index: one row per possible window anchor across all stations."""
    return pd.read_parquet(SA_BG / "windows_index.parquet")


def _arrays(station: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    bands = station[list(BAND_COLS)].to_numpy(np.float32)
    return _to_ms(station["t"]), bands, valid_rows(station)


@functools.cache
def _site_arrays(site_id: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return _arrays(load_site(site_id))


def load_windows(
    index_rows: pd.DataFrame,
    *,
    valid_only: bool = False,
    site_loader: Callable[[int], pd.DataFrame] | None = None,
) -> np.ndarray:
    """Return the windows named by rows of the window index, shape ``[n, 15, 25]``.

    Values are float32 dB; a minute position without a row is NaN in all bands.
    When several rows share a position the first QC-passing row fills it, else
    the first row. With ``valid_only`` rows that fail QC never fill a position.
    ``site_loader`` replaces the store reader (used by tests).
    """
    site_ids = index_rows["site_id"].to_numpy()
    row0_all = index_rows["row0"].to_numpy(np.int64)
    n_rows_all = index_rows["n_rows"].to_numpy(np.int64)
    out = np.full((len(index_rows), WINDOW_MINUTES, len(BAND_COLS)), np.nan, dtype=np.float32)
    for site_id in pd.unique(site_ids):
        if site_loader is None:
            t_ms, bands, valid = _site_arrays(int(site_id))
        else:
            t_ms, bands, valid = _arrays(site_loader(int(site_id)))
        where = np.flatnonzero(site_ids == site_id)
        row0, n_rows = row0_all[where], n_rows_all[where]
        window = np.repeat(np.arange(where.size), n_rows)
        offset = np.arange(window.size) - np.repeat(np.cumsum(n_rows) - n_rows, n_rows)
        rows = row0[window] + offset
        position = (t_ms[rows] - t_ms[row0[window]] + _HALF_MINUTE_MS) // _MINUTE_MS
        ok = valid[rows]
        # Later assignments overwrite earlier ones, so write in reverse row order:
        # first the rows that fail QC, then the passing rows on top of them.
        for chosen in ([] if valid_only else [~ok]) + [ok]:
            pick = np.flatnonzero(chosen)[::-1]
            out[where[window[pick]], position[pick]] = bands[rows[pick]]
    return out


# --- command line -----------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.io.sa")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract", help="verify and unpack South_African_Real_Acoustics.zip")
    sub.add_parser("build", help="build data/processed/sa_bg from the unpacked archive")
    args = parser.parse_args(argv)

    if args.command == "extract":
        try:
            results = extract_archive(expect_members=SA_ARCHIVE_MEMBERS)
        except ValueError as exc:
            print(f"FAILED: {exc}")
            return 1
        for name, status in results:
            print(f"{name}: {status}")
        text, passed = summarise(results, missing_ok=False)
        print(f"{text} ({SA_ARCHIVE_MEMBERS} members extracted to {SA_RAW.name}/)")
        return 0 if passed else 1

    started = time.monotonic()
    counts = build_store()
    stations = pd.read_csv(SA_RAW / "stations.csv")
    expected = {
        site_id_of(site): int(n)
        for site, n in zip(stations["site"], stations["minutes"], strict=True)
    }
    counts["stations_csv_minutes"] = counts["site_id"].map(expected)
    counts["match"] = counts["rows"] == counts["stations_csv_minutes"]
    print(counts.to_string(index=False))
    total = int(counts["rows"].sum())
    index = load_windows_index()
    full = int((index["n_valid_minutes"] == WINDOW_MINUTES).sum())
    print(
        f"total rows {total:,}; window index rows {len(index):,}; "
        f"windows with 15 valid minutes {full:,}"
    )
    print(f"built in {time.monotonic() - started:.1f} s")
    return 0 if bool(counts["match"].all()) and len(index) == total else 1


if __name__ == "__main__":
    sys.exit(main())

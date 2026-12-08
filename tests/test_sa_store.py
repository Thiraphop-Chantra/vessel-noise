"""Background store and window index (S0 criterion C4, SPEC I2)."""

import numpy as np
import pandas as pd
import pytest
from conftest import require_path

from vnoise import reference
from vnoise.io import paths, sa

MS = 1000


def _series(times_s, valid=None):
    t_ms = np.asarray(times_s, dtype=np.int64) * MS
    flags = np.ones(len(t_ms), dtype=bool) if valid is None else np.asarray(valid, dtype=bool)
    return t_ms, flags


def _station(rows):
    """Tiny station table: rows of (recorder, seconds, valid, level)."""
    frame = pd.DataFrame(
        {
            "site": "99 Test Site",
            "site_id": np.int16(99),
            "recorder": [r[0] for r in rows],
            "t": pd.to_datetime([r[1] * MS for r in rows], unit="ms").astype("datetime64[ms]"),
            "dur": np.float32(60.0),
            "qc_duration_ge55": [bool(r[2]) for r in rows],
            "qc_25band_finite": True,
            "qc_25band_spread_ge6": True,
            "file_kind": "MinRes",
            "src_row": np.arange(len(rows), dtype=np.int32),
        }
    )
    for i, column in enumerate(sa.BAND_COLS):
        frame[column] = np.float32([r[3] + i for r in rows])
    return frame


# --- window definition on synthetic series (no data needed) -----------------------------------


def test_window_counts_synthetic_gaps_and_duplicates():
    t_ms, valid = _series([0, 60, 121, 300, 360, 360, 900])
    n_rows, n_present, n_valid = sa.window_counts(t_ms, valid)
    # anchor 0 holds rows 0..5 at positions 0, 1, 2, 5, 6, 6; anchor 3 holds 3..6 at 0, 1, 1, 10
    assert n_rows.tolist() == [6, 6, 5, 4, 3, 2, 1]
    assert n_present.tolist() == [5, 5, 4, 3, 2, 2, 1]
    assert n_valid.tolist() == [5, 5, 4, 3, 2, 2, 1]

    valid[1] = False
    _, n_present, n_valid = sa.window_counts(t_ms, valid)
    assert n_present[0] == 5 and n_valid[0] == 4
    assert n_valid[1] == 4  # the anchor itself is the invalid row


def test_window_counts_full_and_partial_windows():
    t_ms, valid = _series(np.arange(20) * 60)
    n_rows, n_present, n_valid = sa.window_counts(t_ms, valid)
    assert n_rows[:6].tolist() == [15] * 6
    assert n_present[:6].tolist() == [15] * 6
    assert n_rows[-3:].tolist() == [3, 2, 1]  # windows running past the end of the series


def test_window_counts_rounds_offsets_to_the_nearest_minute():
    # A file that starts 2 s late (00:00:02, then 00:01:00 ...) still fills positions 0..14.
    t_ms, valid = _series([2] + [60 * k for k in range(1, 16)])
    n_rows, n_present, _ = sa.window_counts(t_ms, valid)
    assert n_rows[0] == 15 and n_present[0] == 15


def test_window_counts_empty_series():
    n_rows, n_present, n_valid = sa.window_counts(np.array([], dtype=np.int64), np.array([], bool))
    assert n_rows.size == n_present.size == n_valid.size == 0


def test_windows_never_cross_recorders():
    rows = [("A", 60 * k, True, 50.0) for k in range(5)]
    rows += [("B", 60 * k, True, 90.0) for k in range(5, 25)]  # continues right after A
    station = sa.sort_station(_station(rows))
    index = sa.index_station(station)
    a = index[index["recorder"] == "A"].reset_index(drop=True)
    assert a["n_rows"].tolist() == [5, 4, 3, 2, 1]
    assert a["n_present_minutes"].tolist() == [5, 4, 3, 2, 1]
    b = index[index["recorder"] == "B"].reset_index(drop=True)
    assert b["n_rows"].iloc[0] == 15
    assert set(index.columns) >= {
        "site", "site_id", "recorder", "t0", "n_valid_minutes",
        "n_present_minutes", "row0", "n_rows", "n_error_rows",
    }  # fmt: skip


def test_load_windows_places_rows_and_nans():
    rows = [("A", s, v, level) for s, v, level in [
        (0, True, 10.0), (60, False, 20.0), (121, True, 30.0), (300, True, 40.0),
        (358, False, 50.0), (360, True, 60.0), (900, True, 70.0),
    ]]  # fmt: skip
    station = sa.sort_station(_station(rows))
    index = sa.index_station(station)
    first = index.iloc[[0]]
    assert first["n_rows"].item() == 6
    assert first["n_present_minutes"].item() == 5
    assert first["n_valid_minutes"].item() == 4

    x = sa.load_windows(first, site_loader=lambda site_id: station)
    assert x.shape == (1, 15, 25) and x.dtype == np.float32
    filled = [0, 1, 2, 5, 6]
    assert sorted(np.flatnonzero(np.isfinite(x[0, :, 0])).tolist()) == filled
    assert x[0, filled, 0].tolist() == [10.0, 20.0, 30.0, 40.0, 60.0]  # valid row wins position 6
    assert x[0, 0, 24] == 34.0  # band order is kept

    only_valid = sa.load_windows(first, valid_only=True, site_loader=lambda site_id: station)
    assert sorted(np.flatnonzero(np.isfinite(only_valid[0, :, 0])).tolist()) == [0, 2, 5, 6]


def test_load_windows_keeps_the_first_row_when_no_valid_row_shares_the_position():
    rows = [("A", 0, True, 1.0), ("A", 58, False, 2.0), ("A", 61, False, 3.0)]
    station = sa.sort_station(_station(rows))
    index = sa.index_station(station)
    x = sa.load_windows(index.iloc[[0]], site_loader=lambda site_id: station)
    assert x[0, 1, 0] == 2.0


def test_a_row_failing_any_qc_flag_is_not_a_valid_minute():
    # The archive's sentinel rows (-156.5 dB in every band) are finite and 60 s long; only
    # the spread flag marks them, so a valid minute must pass all three QC flags.
    rows = [("A", 60 * k, True, 50.0) for k in range(15)]
    for flag in sa.QC_COLS:
        station = sa.sort_station(_station(rows))
        station.loc[3, flag] = False
        assert sa.valid_rows(station).tolist() == [k != 3 for k in range(15)], flag
        index = sa.index_station(station)
        assert index["n_present_minutes"].iloc[0] == 15
        assert index["n_valid_minutes"].iloc[0] == 14, flag
        x = sa.load_windows(
            index.iloc[[0]], valid_only=True, site_loader=lambda site_id, s=station: s
        )
        assert np.isnan(x[0, 3]).all() and np.isfinite(x[0, 2]).all(), flag


def test_sort_station_orders_by_recorder_then_time_and_keeps_source_rows():
    rows = [("B", 120, True, 1.0), ("A", 60, True, 2.0), ("B", 60, True, 3.0), ("A", 0, True, 4.0)]
    station = sa.sort_station(_station(rows))
    assert station["recorder"].tolist() == ["A", "A", "B", "B"]
    assert station["src_row"].tolist() == [3, 1, 2, 0]


def test_band_columns_are_matched_by_value_not_by_spelling():
    names = ["TOL_25.1", "TOL_31.6", "TOL_100.0", "TOL_1000", "TOL_7943.3", "TOL_10000", "dur"]
    matched = sa.match_band_columns(names)
    assert matched["TOL_31.6"] == "TOL_31.6"
    assert matched["TOL_100.0"] == "TOL_100"
    assert "TOL_25.1" not in matched and "TOL_10000" not in matched and "dur" not in matched


# --- the real store ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def index():
    require_path(paths.SA_BG / "windows_index.parquet")
    return sa.load_windows_index()


def _raw_file(site_id: int):
    (path,) = sorted((paths.SA_RAW / "acoustics").glob(f"{site_id:02d}_*.parquet"))
    return path


def test_rows_per_site_equal_stations_csv(index):
    stations = pd.read_csv(paths.SA_RAW / "stations.csv")
    expected = {
        int(site.split()[0]): int(n)
        for site, n in zip(stations["site"], stations["minutes"], strict=True)
    }
    assert sorted(expected) == list(sa.SITE_IDS)
    counted = {site_id: len(sa.load_site(site_id)) for site_id in sa.SITE_IDS}
    assert counted == expected
    assert sum(counted.values()) == 1_715_779


def test_rows_per_recorder_equal_recorders_csv(index):
    recorders = pd.read_csv(paths.SA_RAW / "recorders.csv")
    expected = {
        (int(site.split()[0]), recorder): int(rows)
        for site, recorder, rows in zip(
            recorders["site"], recorders["recorder"], recorders["rows"], strict=True
        )
    }
    counted = {}
    for site_id in sa.SITE_IDS:
        for recorder, n in sa.load_site(site_id)["recorder"].value_counts().items():
            counted[(site_id, recorder)] = int(n)
    assert counted == expected


def test_schema(index):
    assert sa.BAND_COLS == tuple(f"TOL_{label}" for label in reference.BAND_LABELS)
    for site_id in (10, 13):
        site = sa.load_site(site_id)
        assert list(site.columns) == [
            "site", "site_id", "recorder", "t", "dur", *sa.BAND_COLS, *sa.QC_COLS,
            "file_kind", "src_row",
        ]  # fmt: skip
        assert (site["site_id"] == site_id).all()
        assert all(site[column].dtype == np.float32 for column in sa.BAND_COLS)
        assert all(site[column].dtype == bool for column in sa.QC_COLS)
        assert str(site["t"].dtype) == "datetime64[ms]"
        for _, group in site.groupby("recorder", sort=False):
            assert group["t"].is_monotonic_increasing
        assert site["recorder"].is_monotonic_increasing


@pytest.mark.parametrize("site_id", sa.SITE_IDS)
def test_values_identical_to_raw_on_sampled_rows(index, site_id):
    site = sa.load_site(site_id)
    columns = ["site", "recorder", "t", "dur", *sa.BAND_COLS, *sa.QC_COLS, "file_kind"]
    raw = pd.read_parquet(_raw_file(site_id), columns=columns)
    rng = np.random.default_rng(1000 + site_id)
    picks = np.sort(rng.choice(len(site), size=min(1000, len(site)), replace=False))
    stored = site.iloc[picks].reset_index(drop=True)
    source = raw.iloc[stored["src_row"].to_numpy()].reset_index(drop=True)
    for column in columns:
        left, right = stored[column].to_numpy(), source[column].to_numpy()
        if left.dtype.kind == "f":
            assert np.array_equal(left, right, equal_nan=True), column
        else:
            assert (left == right).all(), column
    assert sorted(site["src_row"].tolist()) == list(range(len(raw)))  # every source row, once


def test_windows_index_invariants(index):
    assert len(index) == 1_715_779
    assert list(index.columns) == [
        "site", "site_id", "recorder", "t0", "n_valid_minutes", "n_present_minutes",
        "row0", "n_rows", "n_error_rows",
    ]  # fmt: skip
    assert (index["n_present_minutes"] >= 1).all()
    assert (index["n_valid_minutes"] >= 0).all()
    assert (index["n_valid_minutes"] <= index["n_present_minutes"]).all()
    assert (index["n_present_minutes"] <= 15).all()
    assert (index["n_rows"] >= index["n_present_minutes"]).all()
    assert (index["n_error_rows"] <= index["n_rows"]).all()
    for site_id in (4, 10):  # one index row per store row, in store order
        rows = index[index["site_id"] == site_id]
        assert rows["row0"].tolist() == list(range(len(sa.load_site(site_id))))


def _naive_window(site: pd.DataFrame, row0: int, valid_only: bool):
    """Straightforward per-row reference implementation of the window definition."""
    t_ms = site["t"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    recorder = site["recorder"].to_numpy()
    valid = (
        site["qc_duration_ge55"] & site["qc_25band_finite"] & site["qc_25band_spread_ge6"]
    ).to_numpy()
    bands = site[list(sa.BAND_COLS)].to_numpy(np.float32)
    x = np.full((15, 25), np.nan, dtype=np.float32)
    owner_valid = np.zeros(15, dtype=bool)
    taken = np.zeros(15, dtype=bool)
    n_rows = 0
    k = row0
    while k < len(site) and recorder[k] == recorder[row0]:
        position = (t_ms[k] - t_ms[row0] + 30_000) // 60_000
        if position > 14:
            break
        n_rows += 1
        usable = valid[k] or not valid_only
        if usable and (not taken[position] or (valid[k] and not owner_valid[position])):
            x[position] = bands[k]
            taken[position] = True
            owner_valid[position] = valid[k]
        k += 1
    present = len({(t_ms[j] - t_ms[row0] + 30_000) // 60_000 for j in range(row0, row0 + n_rows)})
    n_valid = len(
        {(t_ms[j] - t_ms[row0] + 30_000) // 60_000 for j in range(row0, row0 + n_rows) if valid[j]}
    )
    return x, n_rows, present, n_valid


def test_windows_index_and_loader_match_naive_recount(index):
    rng = np.random.default_rng(20261208)
    sample = index.iloc[np.sort(rng.choice(len(index), size=300, replace=False))]
    loaded = sa.load_windows(sample)
    loaded_valid = sa.load_windows(sample, valid_only=True)
    assert loaded.shape == (300, 15, 25) and loaded.dtype == np.float32
    for i, row in enumerate(sample.itertuples()):
        site = sa.load_site(row.site_id)
        x, n_rows, present, n_valid = _naive_window(site, row.row0, valid_only=False)
        assert (row.n_rows, row.n_present_minutes, row.n_valid_minutes) == (
            n_rows,
            present,
            n_valid,
        )
        assert np.array_equal(loaded[i], x, equal_nan=True)
        x_valid, *_ = _naive_window(site, row.row0, valid_only=True)
        assert np.array_equal(loaded_valid[i], x_valid, equal_nan=True)
        assert (
            row.t0 == site["t"].iloc[row.row0] and row.recorder == site["recorder"].iloc[row.row0]
        )


def test_load_windows_keeps_the_requested_order_across_sites(index):
    picks = pd.concat(
        [index[index["site_id"] == 13].iloc[[5]], index[index["site_id"] == 2].iloc[[7]],
         index[index["site_id"] == 13].iloc[[9]]]
    )  # fmt: skip
    together = sa.load_windows(picks)
    for i in range(3):
        alone = sa.load_windows(picks.iloc[[i]])
        assert np.array_equal(together[i], alone[0], equal_nan=True)


def test_sentinel_rows_are_never_valid(index):
    site = sa.load_site(1)
    bands = site[list(sa.BAND_COLS)].to_numpy()
    sentinel = (bands == np.float32(-156.5)).all(axis=1)
    assert sentinel.sum() == 653  # measured on the checksummed archive
    assert not sa.valid_rows(site)[sentinel].any()
    full = index[(index["site_id"] == 1) & (index["n_valid_minutes"] == 15)]
    windows = sa.load_windows(full.sample(3000, random_state=1), valid_only=True)
    assert np.isfinite(windows).all()
    assert windows.min() > -156.5

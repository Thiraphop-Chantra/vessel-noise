"""Unaugmented held-out windows: selection, proxies and summaries (stage W1; F-34, F-36, F-38)."""

import numpy as np
import pandas as pd
import pytest

from vnoise.analysis import realdata

MINUTE = np.timedelta64(60_000, "ms")
START = np.datetime64("2025-11-03T00:00:00", "ms")  # a Monday


def _anchors(site, recorder, minutes, role="heldout_period"):
    t0 = START + np.asarray(minutes) * MINUTE
    return pd.DataFrame(
        {
            "site_id": site,
            "recorder": recorder,
            "t0": t0,
            "n_valid_minutes": 15,
            "design_role": role,
        }
    )


# --- selection ---------------------------------------------------------------------------------


def test_nonoverlapping_takes_the_next_window_a_quarter_of_an_hour_later():
    picked = realdata.nonoverlapping(_anchors(1, "a", range(60)))
    minutes = ((picked["t0"].to_numpy() - START) / MINUTE).astype(int).tolist()
    assert minutes == [0, 15, 30, 45]


def test_nonoverlapping_follows_gaps_and_treats_each_recorder_on_its_own():
    first = _anchors(1, "a", [0, 5, 10, 16, 20, 31, 100, 101])
    second = _anchors(1, "b", [3, 4, 30])
    frame = pd.concat([second, first]).sample(frac=1.0, random_state=0)
    picked = realdata.nonoverlapping(frame)
    by_recorder = {
        name: ((group["t0"].to_numpy() - START) / MINUTE).astype(int).tolist()
        for name, group in picked.groupby("recorder")
    }
    assert by_recorder == {"a": [0, 16, 31, 100], "b": [3, 30]}
    assert picked["t0"].is_monotonic_increasing or len(set(picked["recorder"])) > 1


def test_tiers_name_the_held_out_and_the_selection_sides():
    frame = pd.DataFrame(
        {
            "site_id": [2, 2, 6, 1, 1, 1, 1, 9, 4],
            "design_role": ["heldout_station", "selection_period", "selection_guard",
                            "heldout_period", "fit", "heldout_guard", "selection_period",
                            "selection_station", "selection_guard"],
        }
    )  # fmt: skip
    expected = ["heldout_station", "heldout_station", "heldout_station", "heldout_period", "",
                "", "selection_period", "selection_station", ""]  # fmt: skip
    assert realdata.tier_of(frame).tolist() == expected


def test_clock_columns_use_the_export_clock():
    frame = realdata.with_clock(_anchors(2, "a", [0, 24 * 60 + 125]))
    assert frame["day"].tolist() == ["2025-11-03", "2025-11-04"]
    assert frame["hour"].tolist() == [0, 2]
    assert frame["weekday"].tolist() == ["Mon", "Tue"]


# --- proxies -----------------------------------------------------------------------------------


def test_window_level_is_the_band_sum_averaged_over_the_observed_minutes():
    X = np.full((3, 15, 25), 80.0, dtype=np.float32)
    X[1, :4] = np.nan  # absent minutes do not change the level
    X[2] = np.nan
    level = realdata.window_level_db(X)
    assert level[0] == pytest.approx(80.0 + 10.0 * np.log10(25.0), abs=1e-4)
    assert level[1] == pytest.approx(level[0], abs=1e-4)
    assert np.isnan(level[2])
    louder = X.copy()
    louder[0, 7] = 90.0  # one minute ten times the energy
    expected = 10.0 * np.log10((14 * 25 * 1e8 + 25 * 1e9) / 15)
    assert realdata.window_level_db(louder)[0] == pytest.approx(expected, abs=1e-4)


def test_excess_level_is_the_rise_above_the_inferred_background():
    values = realdata.excess_db(np.array([0.0, 0.5, 0.9, 1.0]))
    assert values[0] == 0.0
    assert values[1] == pytest.approx(10.0 * np.log10(2.0))
    assert values[2] == pytest.approx(10.0)
    assert values[3] == pytest.approx(30.0)  # capped: a share of 1 has no background left


def test_minute_features_find_a_short_high_frequency_burst():
    X = np.full((2, 15, 25), 70.0, dtype=np.float32)
    X[0, 6, 20:] = 95.0  # one minute, top five bands
    X[1, 4:9, :10] = 85.0  # five minutes, low bands: passage-like
    features = realdata.window_features(X)
    assert features["hf_burst_db"][0] > 15.0 and features["hf_burst_db"][1] < 1.0
    assert features["peak_prominence_db"][1] > 5.0
    assert features["n_missing_minutes"].tolist() == [0, 0]


# --- summaries ---------------------------------------------------------------------------------


def _frame():
    rows = []
    for site, days in ((2, 6), (6, 1)):
        for day in range(days):
            for hour in (3, 15):
                for k in range(4):
                    share = 0.05 + 0.1 * day + (0.3 if hour == 15 else 0.0) + 0.01 * k
                    rows.append((site, f"2025-11-{3 + day:02d}", hour, share, 90.0 + day + k))
    return pd.DataFrame(rows, columns=["site_id", "day", "hour", "share", "level_db"])


def test_mean_table_gives_group_means_with_day_block_intervals():
    frame = _frame()
    table = realdata.mean_table(frame, ["site_id"], ["share"], b=300, seed=1)
    row = table[table["site_id"] == 2].iloc[0]
    assert row["n_windows"] == 48 and row["n_days"] == 6
    assert row["share"] == pytest.approx(frame.loc[frame["site_id"] == 2, "share"].mean())
    assert row["share_low"] < row["share"] < row["share_high"]
    assert bool(row["ci_reliable"])
    single = table[table["site_id"] == 6].iloc[0]
    assert single["n_days"] == 1 and not bool(single["ci_reliable"])
    assert single["share_low"] == pytest.approx(single["share"])  # one day: nothing to resample
    again = realdata.mean_table(frame, ["site_id"], ["share"], b=300, seed=1)
    assert table.equals(again)


def test_mean_table_resamples_days_within_the_station_for_finer_groups():
    frame = _frame()
    table = realdata.mean_table(frame, ["site_id", "hour"], ["share"], b=300, seed=1)
    assert len(table) == 4
    afternoon = table[(table["site_id"] == 2) & (table["hour"] == 15)].iloc[0]
    night = table[(table["site_id"] == 2) & (table["hour"] == 3)].iloc[0]
    assert afternoon["share"] == pytest.approx(night["share"] + 0.3)
    assert afternoon["n_windows"] == 24 and afternoon["n_days"] == 6
    # the same day resamples serve both hours, so the two intervals have the same width
    width = afternoon["share_high"] - afternoon["share_low"]
    assert width == pytest.approx(night["share_high"] - night["share_low"])


def test_quantile_table_gives_the_median_with_a_day_block_interval():
    frame = _frame()
    table = realdata.quantile_table(frame, ["site_id"], "level_db", 0.5, b=300, seed=1)
    row = table[table["site_id"] == 2].iloc[0]
    values = frame.loc[frame["site_id"] == 2, "level_db"].to_numpy()
    assert row["level_db_q50"] == pytest.approx(np.quantile(values, 0.5, method="inverted_cdf"))
    assert row["level_db_q50_low"] <= row["level_db_q50"] <= row["level_db_q50_high"]


# --- case studies ------------------------------------------------------------------------------


def _case_frame():
    frame = pd.DataFrame(
        {
            "tier": ["heldout_station"] * 6 + ["heldout_period", "selection_station"],
            "site_id": [2, 2, 2, 2, 6, 6, 1, 9],
            "n_valid_minutes": [15, 15, 15, 12, 8, 9, 15, 15],
            "share": [0.90, 0.11, 0.02, 0.99, 0.40, 0.70, 0.30, 0.95],
            "share_nn": [0.90, 0.10, 0.02, 0.99, 0.45, 0.70, 0.05, 0.95],
            "share_gbdt": [0.90, 0.12, 0.02, 0.99, 0.35, 0.70, 0.55, 0.10],
            "hf_burst_db": [1.0, 0.5, 22.0, 30.0, 2.0, 1.0, 3.0, 40.0],
        }
    )
    return frame


def test_case_rules_pick_one_window_per_declared_kind():
    cases = realdata.select_cases(_case_frame())
    picked = dict(zip(cases["case"], cases["row"], strict=True))
    assert picked == {
        "clear_event": 0,  # highest share among complete windows of station 2
        "weak_activity": 1,  # complete window of station 2 closest to a share of 0.10
        "interference_like": 2,  # largest high-frequency burst among complete held-out windows
        "missing_data": 4,  # fewest valid minutes at station 6
        "members_disagree": 6,  # largest gap between the members on fresh held-out windows
    }
    assert set(cases.columns) >= {"case", "kind", "rule", "row"}
    assert cases["rule"].str.len().min() > 20


def test_case_rules_use_fresh_held_out_windows_only():
    frame = _case_frame()
    cases = realdata.select_cases(frame)
    assert set(frame.loc[cases["row"], "tier"]) <= {"heldout_station", "heldout_period"}


# --- the real store ----------------------------------------------------------------------------


def test_evaluated_windows_of_the_real_store_never_touch_the_fit_side():
    from conftest import require_path

    from vnoise.io import paths

    require_path(paths.SA_BG / "windows_index.parquet")
    frame = realdata.evaluated_windows()
    assert set(frame["tier"]) == set(realdata.EVALUATED_TIERS)
    assert not set(frame["design_role"]) & {"fit", "heldout_guard"}
    guard = (frame["design_role"] == "selection_guard").to_numpy()
    assert set(frame["site_id"].to_numpy()[guard]) <= {2, 6}  # whole held-out stations only
    assert int(frame["n_valid_minutes"].min()) >= 8
    assert {"day", "hour", "weekday", "index_row", "row0", "n_rows"} <= set(frame.columns)
    t_ms = frame["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    key = frame["site_id"].astype(str) + "|" + frame["recorder"].astype(str)
    for _, rows in pd.Series(np.arange(len(frame))).groupby(key.to_numpy()):
        gaps = np.diff(np.sort(t_ms[rows.to_numpy()]))
        assert gaps.size == 0 or gaps.min() >= 15 * 60_000

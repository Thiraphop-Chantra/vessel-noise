"""Profile report of the South African training data (S0 task 6; train data only)."""

import numpy as np
from conftest import require_path

from vnoise.io import paths, profile

MIN = 60_000  # one minute in milliseconds


def test_markdown_table_renders_header_separator_and_rows():
    text = profile.markdown_table(
        ["site", "rows"], [["1 Richards Bay", 1001174], ["2 Durban", 44640]]
    )
    assert text.splitlines() == [
        "| site | rows |",
        "|---|---|",
        "| 1 Richards Bay | 1,001,174 |",
        "| 2 Durban | 44,640 |",
    ]


def test_markdown_table_formats_floats_and_missing_values():
    text = profile.markdown_table(["a", "b", "c"], [[1.26, float("nan"), None]])
    assert text.splitlines()[-1] == "| 1.3 | – | – |"


def test_energy_sum_db_adds_linear_energy():
    levels = np.array([[60.0, 60.0], [70.0, np.nan], [np.nan, np.nan]], dtype=np.float32)
    total = profile.energy_sum_db(levels)
    assert abs(total[0] - (60.0 + 10 * np.log10(2))) < 1e-4
    assert abs(total[1] - 70.0) < 1e-4  # a missing band adds nothing
    assert np.isnan(total[2])  # no band at all is missing, not zero energy


def test_gap_summary_counts_gaps_and_runs():
    # 5 rows a minute apart, a 10 min gap, 3 rows, a 2 day gap, 1 row
    t_ms = np.array([0, 1, 2, 3, 4, 14, 15, 16, 16 + 2 * 24 * 60], dtype=np.int64) * MIN
    summary = profile.gap_summary(t_ms)
    assert summary["rows"] == 9
    assert summary["share_dt_60s"] == 6 / 8
    assert summary["gaps_over_90s"] == 2
    assert summary["gaps_over_1h"] == 1
    assert summary["gaps_over_1d"] == 1
    assert summary["largest_gap_days"] == 2.0
    assert summary["runs"] == 3
    assert summary["run_minutes_max"] == 5
    assert summary["run_minutes_median"] == 3


def test_gap_summary_of_a_single_row():
    summary = profile.gap_summary(np.array([0], dtype=np.int64))
    assert summary["rows"] == 1 and summary["runs"] == 1 and summary["gaps_over_90s"] == 0
    assert np.isnan(summary["share_dt_60s"])


def test_level_percentiles_ignore_missing_values():
    values = np.array([np.nan, 10.0, 20.0, 30.0, np.nan], dtype=np.float32)
    result = profile.level_percentiles(values, (0, 50, 100))
    assert result == [10.0, 20.0, 30.0]


def test_hourly_median_uses_the_clock_hour():
    hours = np.array([0, 0, 0, 5, 5, 23])
    values = np.array([1.0, 2.0, 9.0, 4.0, np.nan, 7.0])
    result = profile.hourly_median(hours, values)
    assert result.shape == (24,)
    assert result[0] == 2.0 and result[5] == 4.0 and result[23] == 7.0
    assert np.isnan(result[1])  # an hour with no data is missing, not zero


def test_sample_rate_token_is_read_from_the_recorder_name():
    assert profile.sample_rate_token("201383949_Richards_Bay_201383949.1.24000") == 24000
    assert profile.sample_rate_token("URN_8321_8321.1.12000") == 12000
    assert profile.sample_rate_token("no-token-here") is None


def test_profile_report_has_all_sections_and_station_totals(tmp_path):
    require_path(paths.SA_BG / "windows_index.parquet")
    out = profile.write_profile(tmp_path / "sa_profile.md")
    text = out.read_text()
    for title in profile.SECTION_TITLES:
        assert f"## {title}" in text
    assert "1,715,779" in text
    for site in ("1 Richards Bay", "13 Saldhana Bay", "7 St_Francis"):
        assert site in text
    for label in ("31.6", "1000", "7943.3"):
        assert f"| {label} |" in text
    assert "nan" not in text.lower().replace("nan (%)", "")  # missing values print as a dash
    assert "653 rows hold the lowest level, -156.5 dB, in every band" in text  # the sentinel
    assert profile.build_profile() == text  # deterministic: same store, same report

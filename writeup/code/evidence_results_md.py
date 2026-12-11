"""Writes ``writeup/RESULTS.md`` from the result tables (stage W1).

Every number in the document is formatted from a file in ``writeup/results``; nothing is
typed by hand. Each section ends with a ``Sources:`` line that names those files, which is
what ``check_numbers.py`` verifies.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
from evidence_paths import RESULTS, RESULTS_MD

REPORT_VARIANTS = ("v6-mix", "v8-mix-relchan")
TIER_NAMES = {
    "station": "held-out stations",
    "period": "held-out weeks",
    "mean": "mean of both",
    "both": "both tiers",
}
CONDITIONS = {
    "none": "unchanged",
    "minute_shuffle": "minutes shuffled",
    "time_average": "every band averaged over time",
    "low_bands_only": "bands up to 1 kHz only",
    "high_bands_only": "bands above 1 kHz only",
    "bg_minute_jitter_1": "background jitter 1 dB per minute",
    "bg_minute_jitter_3": "background jitter 3 dB per minute",
    "bg_minute_jitter_6": "background jitter 6 dB per minute",
    "bg_cell_jitter_1": "background jitter 1 dB per cell",
    "bg_cell_jitter_3": "background jitter 3 dB per cell",
    "flat_addition": "addition constant over time (clip spectrum)",
    "flat_matched_addition": "addition constant over time, background-shaped",
}


def csv(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / name)


def js(name: str) -> Any:
    return json.loads((RESULTS / name).read_text())


def f(value: Any, digits: int = 4) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "n/a"
    return f"{float(value):.{digits}f}"


def ci(low: Any, high: Any, digits: int = 4) -> str:
    return f"[{f(low, digits)}, {f(high, digits)}]"


def n(value: Any) -> str:
    return f"{int(value):,}"


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def src(*names: str) -> str:
    return "Sources: " + ", ".join(f"`writeup/results/{name}`" for name in names)


def fig(stem: str) -> str:
    return f"Figure: `writeup/figures/{stem}.png` (vector copy `writeup/figures/{stem}.pdf`)"


def _rows(frame: pd.DataFrame, **equals: Any) -> pd.DataFrame:
    keep = np.ones(len(frame), dtype=bool)
    for column, value in equals.items():
        keep &= frame[column].to_numpy() == value
    return frame.loc[keep]


def _one(frame: pd.DataFrame, **equals: Any) -> dict[str, Any]:
    return _rows(frame, **equals).iloc[0].to_dict()


# --- sections -----------------------------------------------------------------------------------


def section_model() -> str:
    summary = js("holdout_summary.json")
    model = summary["model"]
    rows = [
        [
            m["configuration"],
            m["family"],
            f(m["weight"], 1),
            n(m["training_windows"]),
            f(m["train_mean_share"], 4),
            f(m["train_seconds"], 1),
            f"`{m['git_commit']}`",
            "no" if not m["git_dirty"] else "yes",
        ]
        for m in model["members"]
    ]
    return "\n\n".join(
        [
            "## 0. Model of the write-up",
            f"The write-up evaluates the recipe of candidate `{model['candidate']}` "
            f"(`{model['decision']}`): an equal-weight ensemble of a small time-frequency "
            "network on band-relative inputs and gradient-boosted trees on window features, "
            "both trained on simulated mixtures of the combined variant `v6-mix`. The candidate "
            "was chosen by one rule fixed in advance: the highest mean 1 − RMSE of its twin over "
            "the period and station validation sets of `v8-mix-relchan` "
            f"({f(model['selection_value'], 4)}). Public scores played no part in this choice.",
            "The held-out model is the same recipe trained again without the held-out stations, "
            "weeks and hulls of section 1. Its exported share is prior mean + lambda × "
            f"(prediction − prior mean) with lambda {f(model['lambda'], 1)} (the candidate's own "
            f"value) and prior mean {f(model['prior_mean'], 4)} (mean share of its own training "
            "windows), so the shrink leaves the prediction unchanged.",
            table(
                [
                    "member",
                    "family",
                    "weight",
                    "training windows",
                    "mean share of training windows",
                    "training time (s)",
                    "commit",
                    "uncommitted changes",
                ],
                rows,
            ),
            f"Total training time of the held-out model: {f(model['total_train_seconds'], 1)} s "
            "on CPU.",
            src("holdout_summary.json"),
        ]
    )


def section_design() -> str:
    design = csv("holdout_design.csv")
    summary = js("holdout_summary.json")
    sets = csv("controlled_sets.csv")
    sample = csv("real_sample_summary.csv")
    rows = []
    for row in design.to_dict("records"):
        held = row["heldout_station_windows"] or row["heldout_period_windows"]
        held_days = row["heldout_station_days"] or row["heldout_period_days"]
        selection = row["selection_station_windows"] or row["selection_period_windows"]
        selection_days = row["selection_station_days"] or row["selection_period_days"]
        dates = (
            f"{row['held_out_first_day']} to {row['held_out_last_day']}"
            if isinstance(row["held_out_first_day"], str)
            else "none"
        )
        rows.append(
            [
                f"{row['site_id']} {row['station']}",
                row["status"],
                f"{n(row['fit_windows'])} ({n(row['fit_days'])})",
                f"{n(held)} ({n(held_days)})",
                n(row["held_out_weeks"]),
                dates,
                f"{n(row['heldout_guard_windows'])}",
                f"{n(selection)} ({n(selection_days)})",
            ]
        )
    clips = summary["clip_counts"]
    hull_rows = [
        [
            "fit (training of the held-out model)",
            n(clips["fit"]["clips"]),
            n(clips["fit"]["hulls"]),
        ],
        ["held out in this study", n(clips["heldout"]["clips"]), n(clips["heldout"]["hulls"])],
        [
            "selection (validation hulls of the first split)",
            n(clips["selection"]["clips"]),
            n(clips["selection"]["hulls"]),
        ],
    ]
    set_rows = [
        [
            row["variant"],
            TIER_NAMES[row["tier"]],
            row["seed"],
            n(row["n"]),
            f(row["zero_fraction"], 3),
            f(row["mean_share"], 3),
            row["stations"].strip("[]"),
            n(row["background_days"]),
            n(row["hulls"]),
        ]
        for row in sets.to_dict("records")
    ]
    total_real = _one(sample, tier="all")["n_windows"]
    controlled_windows = js("constants.json")["controlled_windows"]["value"]
    return "\n\n".join(
        [
            "## 1. Held-out design",
            "Declared in `chain/DECISIONS.md` entry `D-036` and committed before the held-out "
            "model was trained. Windows are 15-minute windows of the released South African "
            "measurements with at least 8 valid minutes and no error-type row; a window is "
            "identified by its station, recorder and start time on the export clock. The "
            "backgrounds that stage S2 used to choose between candidates (the first split's "
            "held-out stations 9, 10 and 13 and its held-out weeks) are listed as the "
            "selection side: the held-out model is not trained on them either, but results on "
            "them are reported apart.",
            table(
                [
                    "station",
                    "role in this design",
                    "training windows (days)",
                    "held-out windows (days)",
                    "held-out weeks",
                    "held-out dates",
                    "guard windows, unused",
                    "selection windows (days)",
                ],
                rows,
            ),
            "Vessel references (VTUAD v1.3.2 clips, always whole hulls):",
            table(["role", "clips", "hulls"], hull_rows),
            "Held-out weeks are 7-day blocks of a station's calendar: 20% of the blocks that "
            "still held a usable training window, chosen by a fixed seed; the first and last "
            "day of a held-out block are guard days, so every held-out window is at least 24 "
            "hours away from every training window. Held-out hulls were drawn label by label "
            "until at least 25% of the label's training clips were held out; the share is higher "
            "overall because two labels are dominated by one hull with many clips.",
            "Controlled evaluation sets: known additions on held-out backgrounds with held-out "
            f"hulls, 16 sets of 2,000 windows ({n(controlled_windows)} windows), one per frozen "
            "simulator variant and tier.",
            table(
                [
                    "variant",
                    "tier",
                    "seed",
                    "windows",
                    "fraction without addition",
                    "mean share",
                    "stations",
                    "background days",
                    "hulls",
                ],
                set_rows,
            ),
            f"Real windows without any addition: {n(total_real)} non-overlapping windows that "
            "the held-out model was never trained on (section 3).",
            _held_out_station_note(design),
            f"Tuning: {summary['tuning']}.",
            "Window identifiers of every evaluated window are in "
            "`writeup/results/heldout_windows_controlled.csv` and "
            "`writeup/results/heldout_windows_real.csv`.",
            fig("fig_holdout_design"),
            src(
                "holdout_design.csv",
                "holdout_hulls.csv",
                "holdout_summary.json",
                "controlled_sets.csv",
                "real_sample_summary.csv",
                "holdout_days.csv",
            ),
        ]
    )


def _held_out_station_note(design: pd.DataFrame) -> str:
    """What the selection-side days of the whole held-out stations are used for."""
    whole = design[design["status"] == "held out as a whole station"]
    counts = " and ".join(n(value) for value in whole["selection_period_windows"])
    names = " and ".join(str(int(site)) for site in whole["site_id"])
    return (
        f"At the held-out stations {names}, the days that the first split had put on its "
        f"selection side ({counts} windows) were backgrounds of the frozen selection sets. "
        "The held-out model was trained on no window of these stations, so all their windows "
        "count as held out in the real-data evidence of section 3, while only their former "
        "training-role windows (the held-out windows of the table) are backgrounds of the "
        "controlled sets."
    )


def _largest_error_parts() -> list[str]:
    """Largest errors of the two controlled sets of the model's variant, and the windows
    without an addition."""
    errors = csv("controlled_largest_errors.csv")
    quiet = csv("controlled_no_addition.csv")
    rows = []
    for row in errors.to_dict("records"):
        label, path = row["vessel_label"], row["trajectory"]
        addition = f"{label} hull, {path} trajectory" if bool(row["added"]) else "none"
        rows.append(
            [
                row["tier"],
                row["rank"],
                f"{row['site_id']} {row['station']}",
                row["start_export_clock"],
                addition,
                f(row["true_share"], 3),
                f(row["share"], 3),
                f(row["share_nn"], 3),
                f(row["share_gbdt"], 3),
                f(row["error"], 3),
            ]
        )
    counts = "; ".join(
        f"{row['tier']}: {row['largest_errors_without_addition']} of {row['largest_errors_listed']}"
        for row in quiet.to_dict("records")
        if row["tier"] != "both"
    )
    quiet_rows = [
        [
            "both sets" if row["tier"] == "both" else row["tier"],
            n(row["n_windows"]),
            n(row["n_without_addition"]),
            f(row["mean_predicted_share"], 3),
            f(row["rmse"], 4),
            f(row["predicted_at_least_10"], 3),
            f(row["predicted_at_least_30"], 3),
            f(row["predicted_at_least_50"], 3),
            f(row["largest_predicted_share"], 3),
        ]
        for row in quiet.to_dict("records")
    ]
    return [
        "Largest errors: the windows with the largest absolute error in each of the two "
        "`v6-mix` sets (error = predicted share minus true share). The background start "
        "identifies the real recording under the window. Windows without an addition among "
        f"them: {counts}. In such a window the simulator added nothing and the target is 0, "
        "so a high prediction means that the model takes the real background itself for a "
        "vessel passage.",
        table(
            [
                "set",
                "rank",
                "station",
                "background start (export clock)",
                "addition",
                "true share",
                "predicted share",
                "network member",
                "tree member",
                "error",
            ],
            rows,
        ),
        "Windows without an addition are scored against a share of 0, although their "
        "background is a real recording that may hold vessel sound (section 11). Predictions "
        "of the held-out model on these windows of the two `v6-mix` sets:",
        table(
            [
                "set",
                "windows",
                "without addition",
                "mean predicted share",
                "RMSE",
                "fraction ≥ 0.1",
                "fraction ≥ 0.3",
                "fraction ≥ 0.5",
                "largest predicted share",
            ],
            quiet_rows,
        ),
    ]


def _metric_cells(row: dict[str, Any]) -> list[str]:
    return [
        f(row["one_minus_rmse"]),
        ci(row["ci_low"], row["ci_high"]),
        f(row["rmse"]),
        f(row["auc"], 3),
        ci(row["auc_low"], row["auc_high"], 3),
        f(row["bias"], 4),
    ]


def section_controlled() -> str:
    metrics = csv("controlled_metrics.csv")
    bins = csv("controlled_by_bin.csv")
    stations = csv("controlled_by_station.csv")
    labels = csv("controlled_by_label.csv")
    lines = csv("calibration_line.csv")
    selection = csv("selection_sets_comparison.csv")
    model = _rows(metrics, model="held-out model")
    main_rows = [
        [row["variant"], TIER_NAMES[row["tier"]], n(row["n"]), *_metric_cells(row)]
        for row in model.to_dict("records")
    ]
    member_rows = []
    for variant in REPORT_VARIANTS:
        for name in ("held-out model", "network member", "tree member"):
            row = _one(metrics, variant=variant, tier="mean", model=name)
            member_rows.append([variant, name, *_metric_cells(row)])
    bin_rows = []
    for variant in REPORT_VARIANTS:
        part = _rows(bins, variant=variant)
        for label in list(dict.fromkeys(part["true_share_bin"])):
            own = _one(part, true_share_bin=label, model="held-out model")
            physics = _one(part, true_share_bin=label, model="excess energy")
            constant = _one(part, true_share_bin=label, model="constant")
            bin_rows.append(
                [
                    variant,
                    label,
                    n(own["n"]),
                    f(own["rmse"]),
                    ci(own["rmse_low"], own["rmse_high"]),
                    f(own["bias"]),
                    f(own["mean_true"]),
                    f(own["mean_pred"]),
                    f(physics["rmse"]),
                    f(constant["rmse"]),
                ]
            )
    station_rows = [
        [
            row["variant"],
            TIER_NAMES[row["tier"]],
            f"{row['site_id']} {row['station']}",
            n(row["n"]),
            *_metric_cells(row),
        ]
        for row in _rows(stations, model="held-out model").to_dict("records")
    ]
    label_rows = [
        [
            row["vessel_label"],
            n(row["hulls"]),
            n(row["n"]),
            f(row["rmse"]),
            ci(row["rmse_low"], row["rmse_high"]),
            f(row["bias"]),
            f(row["mean_true"]),
        ]
        for row in _rows(labels, variant="v6-mix").to_dict("records")
    ]
    line_rows = [
        [
            row["variant"],
            TIER_NAMES[row["tier"]],
            n(row["n"]),
            f(row["slope"], 3),
            ci(row["slope_low"], row["slope_high"], 3),
            f(row["intercept"], 3),
            ci(row["intercept_low"], row["intercept_high"], 3),
        ]
        for row in lines.to_dict("records")
    ]
    selection_rows = [
        [
            row["variant"],
            f(row["ens_one_minus_rmse"]),
            ci(row["ens_ci_low"], row["ens_ci_high"]),
            f(row["ens_auc"], 3),
            f(row["twin_one_minus_rmse"]),
            f(row["twin_auc"], 3),
        ]
        for row in _rows(selection, tier="mean").to_dict("records")
    ]
    return "\n\n".join(
        [
            "## 2. Controlled evidence on held-out data",
            "Known additions on held-out backgrounds with held-out hulls (section 1). The true "
            "share follows the official definition, so the error of the held-out model is "
            "measured directly. 1 − RMSE of the share weights every window equally; AUC is the "
            "ROC AUC of the score against whether energy was added; bias is the mean predicted "
            "share minus the mean true share. Intervals are 95% CI from 1,000 resamples of "
            "background days and vessel hulls. The model was trained on `v6-mix` only: the other "
            "variants are additions it was not trained on.",
            table(
                [
                    "variant",
                    "tier",
                    "windows",
                    "1 − RMSE",
                    "95% CI",
                    "RMSE",
                    "AUC",
                    "95% CI (AUC)",
                    "bias",
                ],
                main_rows,
            ),
            "The ensemble and its two members (mean of the two tiers):",
            table(
                ["variant", "model", "1 − RMSE", "95% CI", "RMSE", "AUC", "95% CI (AUC)", "bias"],
                member_rows,
            ),
            "By true share (both tiers together). The last two columns give the RMSE of the "
            "excess-energy baseline and of the constant on the same windows:",
            table(
                [
                    "variant",
                    "true share",
                    "windows",
                    "RMSE",
                    "95% CI",
                    "bias",
                    "mean true share",
                    "mean predicted share",
                    "RMSE, excess energy",
                    "RMSE, constant",
                ],
                bin_rows,
            ),
            "By station:",
            table(
                [
                    "variant",
                    "tier",
                    "station",
                    "windows",
                    "1 − RMSE",
                    "95% CI",
                    "RMSE",
                    "AUC",
                    "95% CI (AUC)",
                    "bias",
                ],
                station_rows,
            ),
            "By label of the added vessel clip (`v6-mix`, both tiers together; a label with one "
            "hull says little about other vessels of that kind):",
            table(
                ["vessel label", "hulls", "windows", "RMSE", "95% CI", "bias", "mean true share"],
                label_rows,
            ),
            "Calibration: least-squares line of the true share on the predicted share (slope 1 "
            "and intercept 0 for a calibrated prediction). The binned curve is in "
            "`writeup/results/calibration_curve.csv`.",
            table(
                [
                    "variant",
                    "tier",
                    "windows",
                    "slope",
                    "95% CI",
                    "intercept",
                    "95% CI (intercept)",
                ],
                line_rows,
            ),
            *_largest_error_parts(),
            "For comparison, the same held-out model on the 16 frozen validation sets of stages "
            "S1 and S1b, next to the candidate's twin. These sets took part in choosing between "
            "candidates, so they are not held-out data of this study (mean of the period and "
            "station sets):",
            table(
                [
                    "variant",
                    "held-out model 1 − RMSE",
                    "95% CI",
                    "held-out model AUC",
                    "twin 1 − RMSE",
                    "twin AUC",
                ],
                selection_rows,
            ),
            fig("fig_controlled"),
            src(
                "controlled_metrics.csv",
                "controlled_by_bin.csv",
                "controlled_by_station.csv",
                "controlled_by_label.csv",
                "calibration_line.csv",
                "calibration_curve.csv",
                "controlled_largest_errors.csv",
                "controlled_no_addition.csv",
                "selection_sets_comparison.csv",
                "selection_sets_metrics.csv",
            ),
        ]
    )


def _apart(row: dict[str, Any], key: str) -> str:
    word = "yes" if bool(row[f"{key}_extremes_apart"]) else "no"
    few = js("constants.json")["min_days_for_interval"]["value"]
    if bool(row[f"{key}_extremes_reliable"]):
        return word
    return f"{word} (fewer than {few} days: unreliable)"


def _time_summary() -> str:
    """How many stations show hourly or weekday differences beyond their intervals."""
    summary = js("real_time_summary.json")
    total = summary["stations_with_a_time_profile"]
    return (
        f"The interval of the hour with the highest mean share lies wholly above that of the "
        f"hour with the lowest at {summary['stations_with_hour_extremes_apart']} of the "
        f"{total} stations. For weekdays this holds at "
        f"{summary['of_these_with_weekday_extremes_apart']} of the "
        f"{summary['stations_with_reliable_weekday_extremes']} stations whose two weekdays "
        "both have enough days for a reliable interval. The two cells are picked after the "
        f"means are known, the hours among {summary['hours_compared']}, so 'apart' overstates "
        "the evidence for a daily cycle: it shows that the hourly differences at these "
        "stations are not all within the intervals, and nothing about their cause, since "
        "the time zone of the clock is unverified."
    )


def _weekday_gaps(stations: pd.DataFrame, weekdays: pd.DataFrame) -> str:
    """Which weekdays of the profiled stations hold no evaluated window, and why."""
    names = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    overall = stations[stations["tier"] == "all"]
    profiled = overall[
        overall["n_days"] >= js("constants.json")["min_days_for_time_profiles"]["value"]
    ]
    gaps = []
    for row in profiled.sort_values("site_id").to_dict("records"):
        present = set(_rows(weekdays, site_id=row["site_id"])["weekday"])
        absent = [name for name in names if name not in present]
        if absent:
            gaps.append(f"{row['site_id']} {row['station']}: {', '.join(absent)}")
    if not gaps:
        return "Every weekday of these stations has evaluated windows."
    return (
        f"Weekdays without any evaluated window: {'; '.join(gaps)}. At a training station "
        "the evaluated windows are its held-out and selection weeks. The 7-day blocks of a "
        "station all begin on the same weekday, and the first and the last day of each block "
        "are guard days that are not evaluated (with the few windows of the day before that "
        "reach into a guard day), so the same two weekdays are missing from every block. At "
        "the other stations no day with a usable window falls on the missing weekday. A "
        "weekday pattern at these stations is therefore incomplete."
    )


def _extreme(frame: pd.DataFrame, key: str, column: str = "share") -> tuple[str, str]:
    low = frame.loc[frame[column].idxmin()]
    high = frame.loc[frame[column].idxmax()]
    return (f"{low[key]} ({f(low[column], 3)})", f"{high[key]} ({f(high[column], 3)})")


def section_real() -> str:
    sample = csv("real_sample_summary.csv")
    stations = csv("real_by_station.csv")
    hours = csv("real_by_hour.csv")
    weekdays = csv("real_by_weekday.csv")
    tier_names = {
        "all": "all evaluated windows",
        "heldout_station": "held-out stations",
        "heldout_period": "held-out weeks",
        "selection_station": "selection stations",
        "selection_period": "selection weeks",
    }
    sample_rows = [
        [
            tier_names[row["tier"]],
            n(row["n_windows"]),
            n(row["n_stations"]),
            n(row["n_station_days"]),
            f(row["share_mean"], 3),
            f(row["share_q50"], 3),
            f(row["share_q95"], 3),
            f(row["active_10"], 3),
            f(row["active_30"], 3),
            f(row["windows_with_missing_minutes"], 3),
            f(row["rank_correlation_with_excess_energy"], 3),
            f(row["mean_member_gap"], 3),
        ]
        for row in sample.to_dict("records")
    ]
    overall = _rows(stations, tier="all")
    station_rows = [
        [
            f"{row['site_id']} {row['station']}",
            n(row["n_windows"]),
            n(row["n_days"]),
            f"{row['first_day']} to {row['last_day']}",
            f(row["share"], 3),
            ci(row["share_low"], row["share_high"], 3),
            f(row["active_10"], 3),
            ci(row["active_10_low"], row["active_10_high"], 3),
            f(row["active_30"], 3),
            f(row["share_q50"], 3),
            f(row["share_q90"], 3),
            "yes" if row["ci_reliable"] else "no (fewer than 5 days)",
        ]
        for row in overall.to_dict("records")
    ]
    tiers = stations[stations["tier"] != "all"]
    tier_rows = [
        [
            f"{row['site_id']} {row['station']}",
            tier_names[row["tier"]],
            n(row["n_windows"]),
            n(row["n_days"]),
            f(row["share"], 3),
            ci(row["share_low"], row["share_high"], 3),
            f(row["physics"], 3),
            f(row["share_nn"], 3),
            f(row["share_gbdt"], 3),
        ]
        for row in tiers.to_dict("records")
    ]
    extremes = csv("real_time_extremes.csv")
    time_rows = []
    for row in extremes.to_dict("records"):
        own_hours = _rows(hours, site_id=row["site_id"])
        own_days = _rows(weekdays, site_id=row["site_id"])
        low_hour, high_hour = _extreme(own_hours, "hour")
        low_day, high_day = _extreme(own_days, "weekday")
        time_rows.append(
            [
                f"{row['site_id']} {row['station']}",
                n(row["n_days"]),
                low_hour,
                high_hour,
                _apart(row, "hour"),
                low_day,
                high_day,
                _apart(row, "weekday"),
            ]
        )
    return "\n\n".join(
        [
            "## 3. Real unaugmented data",
            "Predictions of the held-out model on real windows to which nothing was added. "
            "There is no target and no label here: a low prediction is not a confirmed "
            "vessel-free window and a high prediction is energy that the model takes for a "
            "vessel passage, not an identified vessel. Windows do not overlap; all of them are "
            "windows the held-out model was never trained on. Summary of the whole evaluated "
            "sample (share = predicted share; the last two columns are the rank correlation "
            "with the excess-energy baseline and the mean absolute difference between the two "
            "ensemble members):",
            table(
                [
                    "windows from",
                    "windows",
                    "stations",
                    "station-days",
                    "mean share",
                    "median share",
                    "95th percentile",
                    "fraction ≥ 0.1",
                    "fraction ≥ 0.3",
                    "fraction with missing minutes",
                    "rank correlation with excess energy",
                    "mean member difference",
                ],
                sample_rows,
            ),
            "By station (all evaluated windows of the station). Intervals are 95% intervals "
            "from 1,000 resamples of export-clock days within the station:",
            table(
                [
                    "station",
                    "windows",
                    "days",
                    "dates (export clock)",
                    "mean share",
                    "95% CI",
                    "fraction ≥ 0.1",
                    "95% CI (fraction)",
                    "fraction ≥ 0.3",
                    "median share",
                    "90th percentile",
                    "interval reliable",
                ],
                station_rows,
            ),
            "By station and side of the design, with the excess-energy baseline and the two "
            "members on the same windows:",
            table(
                [
                    "station",
                    "windows from",
                    "windows",
                    "days",
                    "mean share",
                    "95% CI",
                    "mean excess-energy share",
                    "mean share, network",
                    "mean share, trees",
                ],
                tier_rows,
            ),
            "Hour of day and day of week on the export clock (its time zone is unverified, so "
            "an hour is not a local solar hour), for stations with at least 14 evaluated days: "
            "the hour and the weekday with the lowest and the highest mean predicted share, "
            "and whether the 95% interval of the highest lies wholly above the interval of the "
            "lowest ('apart'). All hours and weekdays with their intervals are in the source "
            "files.",
            table(
                [
                    "station",
                    "days",
                    "hour with the lowest mean share",
                    "hour with the highest",
                    "intervals of the two hours apart",
                    "weekday with the lowest",
                    "weekday with the highest",
                    "intervals of the two weekdays apart",
                ],
                time_rows,
            ),
            _time_summary(),
            _weekday_gaps(stations, weekdays),
            fig("fig_real_station"),
            fig("fig_real_time"),
            src(
                "real_sample_summary.csv",
                "real_by_station.csv",
                "real_by_hour.csv",
                "real_by_weekday.csv",
                "real_time_extremes.csv",
                "real_time_summary.json",
            ),
        ]
    )


def section_cases() -> str:
    cases = csv("case_studies.csv")
    rows = [
        [
            row["number"],
            row["kind"],
            f"`{row['case']}`",
            f"{row['site_id']} {row['station']}",
            row["start_export_clock"],
            row["valid_minutes"],
            f(row["share"], 3),
            f(row["share_nn"], 3),
            f(row["share_gbdt"], 3),
            f(row["excess_energy"], 3),
            f(row["true_share"], 3),
            row["source"],
        ]
        for row in cases.to_dict("records")
    ]
    notes = []
    for row in cases.to_dict("records"):
        where = ""
        if np.isfinite(row["share_percentile_in_station"]):
            where = (
                f" Its predicted share is at percentile {f(row['share_percentile_in_station'], 1)} "
                f"and its total level at percentile {f(row['level_percentile_in_station'], 1)} of "
                "the station's evaluated windows."
            )
        notes.append(
            f"- Case {row['number']} (`{row['case']}`): {row['rule']}. Loudest minute "
            f"{f(row['peak_prominence_db'], 1)} dB above the median minute; high-frequency burst "
            f"measure {f(row['hf_burst_db'], 1)} dB.{where}{_addition_note(row)}"
        )
    return "\n\n".join(
        [
            "## 4. Case studies",
            "Each case sets the band signals of one window next to the prediction "
            "(`writeup/figures/fig_case_studies.png`). The cases were chosen by fixed rules in "
            "code, not by hand: the five real windows by "
            "`vnoise.analysis.realdata.select_cases`, whose rules `D-036` declared before any "
            "prediction existed, and the controlled failure by the rule of its row. The summary "
            "of the whole evaluated sample is in section 3. Cases without a true share are real "
            "windows with nothing added.",
            table(
                [
                    "case",
                    "kind",
                    "rule id",
                    "station",
                    "start (export clock)",
                    "valid minutes",
                    "predicted share",
                    "network member",
                    "tree member",
                    "excess-energy baseline",
                    "true share",
                    "window",
                ],
                rows,
            ),
            "\n".join(notes),
            "One rule was changed after the first figures were drawn (`D-036` item 11 asks for "
            "such a change to be recorded). The declared rule for the controlled failure was the "
            "largest absolute error on the controlled set of the held-out stations. The window "
            "it picks has no addition and its background is the recording of case 1, so the "
            "picture would have shown case 1 a second time; that window heads the table of "
            "largest errors in section 2. The rule now takes the largest under-estimate of a "
            "known addition over the two controlled sets of the model's own variant, a failure "
            "of a different kind. The rules of the five real windows are unchanged.",
            "What the cases show, read from the figure and the table: in case 1 the level rises "
            "towards the end of the window and the network member places its share in the last "
            "minutes; in case 3 short broadband bursts recur and the model still predicts a high "
            "share, so the rule that flags the window does not make the model treat it as "
            "non-vessel sound; in case 4 a loud first minute gives the excess-energy baseline a "
            "share near 1 while the model stays low; in case 5 the two members disagree on a "
            "quiet window and the ensemble's value is their mean; in case 6 the addition fades "
            "slowly without a peak inside the window and both members miss it.",
            "The band levels and the network member's cell contributions of every case are in "
            "`writeup/results/case_windows.csv`.",
            fig("fig_case_studies"),
            src("case_studies.csv", "case_windows.csv"),
        ]
    )


def _addition_note(row: dict[str, Any]) -> str:
    """What was added in a controlled case ('' for a real window)."""
    label = row.get("vessel_label")
    if not isinstance(label, str) or not label:
        return ""
    text = f" The added clip is of a {label} hull with the `{row['trajectory']}` trajectory."
    outside, offset = row["cpa_outside_window_min"], row["cpa_offset_min"]
    if np.isfinite(outside) and outside > 0.0:
        side = "before the window starts" if offset < 0.0 else "after the window ends"
        text += (
            f" Its simulated closest point of approach lies {f(outside, 1)} minutes {side}, so "
            "inside the window the addition changes slowly and has no peak."
        )
    return text


def _condition_rows(frame: pd.DataFrame, conditions: list[str]) -> list[list[str]]:
    rows = []
    for condition in conditions:
        own = _one(frame, condition=condition, model="held-out model")
        network = _one(frame, condition=condition, model="network member")
        trees = _one(frame, condition=condition, model="tree member")
        physics = _one(frame, condition=condition, model="excess energy")
        rows.append(
            [
                CONDITIONS[condition],
                f(own["one_minus_rmse"]),
                ci(own["ci_low"], own["ci_high"]),
                f(own["auc"], 3),
                ci(own["auc_low"], own["auc_high"], 3),
                f(own["mean_prediction_added"], 3),
                f(own["mean_prediction_not_added"], 3),
                f(own["best_constant"]),
                f(network["one_minus_rmse"]),
                f(trees["one_minus_rmse"]),
                f(physics["one_minus_rmse"]),
            ]
        )
    return rows


def section_controls() -> str:
    wide = csv("baseline_comparison.csv")
    ablations = csv("ablations_mean.csv")
    probe = csv("contrast_probe_heldout_mean.csv")
    twins = csv("contrast_probe_mean.csv")
    constants = js("constants.json")
    baseline_rows = []
    for row in wide.to_dict("records"):
        if row["tier"] != "mean" and row["variant"] not in REPORT_VARIANTS:
            continue
        baseline_rows.append(
            [
                row["variant"],
                TIER_NAMES[row["tier"]],
                f(row["ens_one_minus_rmse"]),
                f(row["physics_one_minus_rmse"]),
                f(row["level_one_minus_rmse"]),
                f(row["constant_one_minus_rmse"]),
                f(row["gain_over_physics"]),
                ci(row["gain_over_physics_low"], row["gain_over_physics_high"]),
                f(row["gain_over_level"]),
                ci(row["gain_over_level_low"], row["gain_over_level_high"]),
                f(row["gain_over_constant"]),
                ci(row["gain_over_constant_low"], row["gain_over_constant_high"]),
            ]
        )
    auc_rows = [
        [
            row["variant"],
            TIER_NAMES[row["tier"]],
            f(row["ens_auc"], 3),
            f(row["physics_auc"], 3),
            f(row["level_auc"], 3),
        ]
        for row in wide.to_dict("records")
        if row["variant"] in REPORT_VARIANTS
    ]
    headers = [
        "condition",
        "1 − RMSE",
        "95% CI",
        "AUC",
        "95% CI (AUC)",
        "mean prediction, addition",
        "mean prediction, no addition",
        "best constant",
        "1 − RMSE, network",
        "1 − RMSE, trees",
        "1 − RMSE, excess energy",
    ]
    ablation_rows = _condition_rows(ablations, list(dict.fromkeys(ablations["condition"])))
    probe_rows = _condition_rows(probe, list(dict.fromkeys(probe["condition"])))
    models = list(dict.fromkeys(twins["model"]))
    shown = [
        "none",
        "minute_shuffle",
        "bg_minute_jitter_3",
        "bg_minute_jitter_6",
        "bg_cell_jitter_3",
        "flat_addition",
        "flat_matched_addition",
    ]
    twin_rows = []
    for model in models:
        cells = []
        for condition in shown:
            own = _one(twins, condition=condition, model=model)
            cells.append(f"{f(own['one_minus_rmse'])} ({f(own['auc'], 3)})")
        twin_rows.append([model, *cells])
    best = [f(_rows(twins, condition=condition)["best_constant"].iloc[0]) for condition in shown]
    twin_rows.append(["best constant of the perturbed sets", *best])
    q_grid = ", ".join(f(q, 1) for q in constants["physics_q_grid"]["value"])
    return "\n\n".join(
        [
            "## 5. Controls: baselines and ablations",
            "Baselines, all fitted on the training pools of the held-out model only: the "
            "constant (mean share of 20,000 training windows of the same variant); excess "
            "energy, the physics baseline of stage S1 (energy above a per-band quantile of the "
            f"window, quantile {f(constants['physics_q']['value'], 1)} chosen from the grid "
            f"{q_grid}); and received level (a monotone map from the window's total received "
            "level to the share). Gain is the held-out model's 1 − RMSE minus the baseline's on "
            "the same windows, with a paired 95% interval.",
            table(
                [
                    "variant",
                    "tier",
                    "held-out model",
                    "excess energy",
                    "received level",
                    "constant",
                    "gain over excess energy",
                    "95% CI",
                    "gain over received level",
                    "95% CI (level)",
                    "gain over constant",
                    "95% CI (constant)",
                ],
                baseline_rows,
            ),
            "ROC AUC of the scores (the constant has an AUC of one half by construction):",
            table(
                ["variant", "tier", "held-out model", "excess energy", "received level"], auc_rows
            ),
            "Ablations of the inputs at inference, on the held-out `v6-mix` sets (mean of the "
            "two tiers). Nothing is retrained. A band-limited window keeps the cells of the "
            "named bands and its target is the share over those cells:",
            table(headers, ablation_rows),
            "Perturbed backgrounds and additions on the same held-out sets (the conditions of "
            "the supplementary probe of stage `S2.4`). The shuffle of the minutes is in both "
            "tables; each table draws its own random order, so the two rows differ slightly:",
            table(headers, probe_rows),
            "The same probe on the twins of the candidates, on the frozen validation "
            "sets `v6-mix/period` and `v6-mix/station`: 1 − RMSE (AUC), mean of the two sets. "
            "The rows that the report of stage `S2.4` showed are reproduced by this table.",
            table(["model", *[CONDITIONS[condition] for condition in shown]], twin_rows),
            fig("fig_controls"),
            src(
                "baseline_comparison.csv",
                "controlled_metrics.csv",
                "ablations_mean.csv",
                "ablations.csv",
                "contrast_probe_heldout_mean.csv",
                "contrast_probe_heldout.csv",
                "contrast_probe_mean.csv",
                "contrast_probe.csv",
            ),
        ]
    )


def section_map() -> str:
    sites = csv("site_map.csv")
    coverage = csv("site_coverage.csv")
    rows = []
    for row in sites.to_dict("records"):
        other = ""
        if np.isfinite(row["latitude_alternative"]):
            other = (
                f"; second candidate {f(row['latitude_alternative'], 4)}, "
                f"{f(row['longitude_alternative'], 4)}"
            )
        rows.append(
            [
                f"{row['site_id']} {row['station']}",
                f"{f(row['latitude_candidate'], 4)}, {f(row['longitude_candidate'], 4)}{other}",
                n(row["n_windows"]),
                n(row["n_days"]),
                f"{row['first_day']} to {row['last_day']}",
                f(row["level_db_q50"], 1),
                ci(row["level_db_q50_low"], row["level_db_q50_high"], 1),
                f(row["share"], 3),
                ci(row["share_low"], row["share_high"], 3),
                f(row["active_10"], 3),
                f(row["excess_db"], 2),
                ci(row["excess_db_low"], row["excess_db_high"], 2),
                "yes" if row["ci_reliable"] else "no",
                row["status"],
            ]
        )
    coverage_rows = [
        [
            f"{row['site_id']} {row['station']}",
            f"`{row['recorder']}`",
            row["tier"],
            n(row["n_windows"]),
            n(row["complete_windows"]),
            n(row["n_days"]),
            f"{row['first_day']} to {row['last_day']}",
        ]
        for row in coverage.to_dict("records")
    ]
    status = "; ".join(sorted(set(sites["coordinate_status"])))
    return "\n\n".join(
        [
            "## 6. Site-level map of relative acoustic activity",
            "A site-level map: one value per station, no interpolation between stations. Two "
            "quantities are kept apart. Total sound is the median over the windows of the total "
            "received level (band energies summed over the 25 bands, averaged over the observed "
            "minutes), in dB of the export convention; the calibration of the export is "
            "unverified, so this level is comparable within a recorder only and is not an "
            "absolute pressure. The inferred vessel-like part is the mean predicted share of "
            "the held-out model (a number between 0 and 1), also given as the fraction of "
            "windows with a share of 0.1 or more and as a level above the inferred background, "
            "`-10 log10(1 - share)` in dB (capped at 30 dB). All three are relative acoustic "
            "activity, not a count or size of vessels and not a probability.",
            table(
                [
                    "station",
                    "latitude, longitude (°)",
                    "windows",
                    "days",
                    "dates (export clock)",
                    "total level, median (dB)",
                    "95% CI",
                    "mean share",
                    "95% CI (share)",
                    "fraction ≥ 0.1",
                    "mean level above background (dB)",
                    "95% CI (dB)",
                    "interval reliable",
                    "role in the design",
                ],
                rows,
            ),
            f"Coordinates are those of `stations.csv` in the released archive ({status}). "
            "Station 13 has two candidate positions and both are drawn (in an inset, because "
            "they lie closer together than a marker is wide). The figure maps the mean predicted "
            "share only: the total level is given per station next to the map and not as a "
            "colour on it, because it is not comparable between recorders. Times are on the export "
            "clock, whose time zone is unverified, and the stations were recorded in different "
            "years, so the map is not a simultaneous picture. The coastline in the figure is a "
            "schematic line through hand-typed landmark positions, for orientation only.",
            "Coverage by recorder and side of the design (complete = all 15 minutes valid):",
            table(
                [
                    "station",
                    "recorder",
                    "windows from",
                    "windows",
                    "complete windows",
                    "days",
                    "dates (export clock)",
                ],
                coverage_rows,
            ),
            fig("fig_site_map"),
            src("site_map.csv", "site_coverage.csv", "real_by_station.csv"),
        ]
    )


def section_uncertainty() -> str:
    stations = csv("real_by_station.csv")
    overall = _rows(stations, tier="all")
    weak = [
        f"{row['site_id']} {row['station']} ({n(row['n_days'])} days)"
        for row in overall.to_dict("records")
        if not row["ci_reliable"]
    ]
    metrics = csv("controlled_metrics.csv")
    rows = []
    for variant in REPORT_VARIANTS:
        for tier in ("station", "period"):
            row = _one(metrics, variant=variant, tier=tier, model="held-out model")
            rows.append(
                [
                    variant,
                    TIER_NAMES[tier],
                    f(row["one_minus_rmse"]),
                    ci(row["ci_low"], row["ci_high"]),
                    f(row["ci_width"]),
                ]
            )
    return "\n\n".join(
        [
            "## 7. Uncertainty",
            "Windows are repeated observations, not independent draws. Simulated windows that "
            "share a background day or a vessel hull repeat part of the same observation, and "
            "real windows of one day at a station share the same conditions. Every interval in "
            "this document therefore resamples whole clusters: 1,000 resamples with seed "
            "20261211, 95% percentile intervals. Controlled sets resample background clusters "
            "(station, recorder, export-clock day) and vessel hulls together, the scheme of the "
            "validation sets; real windows resample export-clock days within a station (a block "
            "bootstrap with day-long blocks), and hours or weekdays of a station are evaluated "
            "on the same day resamples.",
            "Width of the interval of the main controlled scores:",
            table(["variant", "tier", "1 − RMSE", "95% CI", "width"], rows),
            "What the intervals do not cover: the choice of stations (two held-out stations and "
            "four with held-out weeks), the single training run of each member (one seed), and "
            "the gap between simulated additions and the additions of the scored data "
            "(section 9). An interval from fewer than 5 days is marked unreliable: "
            + (", ".join(weak) if weak else "none")
            + ".",
            src("controlled_metrics.csv", "real_by_station.csv"),
        ]
    )


def section_interpret() -> str:
    profile = csv("interpret_band_minute.csv")
    occlusion = csv("interpret_occlusion.csv")
    groups = csv("interpret_gbdt_groups.csv")
    real = csv("interpret_real_band_groups.csv")
    summary = js("interpret_summary.json")
    group_rows = [
        [
            row["label"],
            f(row["mean_true_contribution"], 4),
            f(row["mean_predicted_contribution"], 4),
            f(row["correlation_across_windows"], 3),
        ]
        for row in _rows(profile, kind="band group").to_dict("records")
    ]
    minute = _rows(profile, kind="minute")
    minute_rows = [
        [
            row["index"],
            f(row["mean_true_contribution"], 4),
            f(row["mean_predicted_contribution"], 4),
            f(row["correlation_across_windows"], 3),
        ]
        for row in minute.to_dict("records")
    ]
    occlusion_rows = [
        [
            row["occlusion"],
            f(row["held_out_model_rmse_unoccluded"]),
            f(row["held_out_model_rmse"]),
            f(row["held_out_model_rmse_increase"]),
            ci(row["held_out_model_rmse_increase_low"], row["held_out_model_rmse_increase_high"]),
            f(row["network_member_rmse_increase"]),
            f(row["tree_member_rmse_increase"]),
        ]
        for row in occlusion.to_dict("records")
    ]
    feature_rows = [
        [
            row["group"],
            n(row["n_features"]),
            f(row["rmse_increase"]),
            f(row["rmse_increase_period"]),
            f(row["rmse_increase_station"]),
        ]
        for row in groups.sort_values("rmse_increase", ascending=False).to_dict("records")
    ]
    names = list(dict.fromkeys(real["band_group"]))
    real_rows = []
    for site in list(dict.fromkeys(real["site_id"])):
        part = _rows(real, site_id=site)
        first = part.iloc[0]
        cells = [f(_one(part, band_group=name)["mean_part_of_network_share"], 3) for name in names]
        real_rows.append([f"{site} {first['station']}", n(first["n_windows"]), *cells])
    return "\n\n".join(
        [
            "## 8. Interpretability",
            "Which bands and minutes drive a prediction, on the held-out `v6-mix` sets. The "
            "network member predicts, for every cell, the fraction of the cell's energy that "
            "was added, and its share is the sum over cells of that fraction times the cell's "
            "part of the window energy; the product is an exact split of its prediction over "
            "the 15 × 25 cells. The same split of the true target (added energy of a cell over "
            "the window's energy) is its reference. Over the "
            f"{n(summary['windows_with_an_addition'])} windows with an addition, the median "
            "correlation between the predicted and the true cell map of a window is "
            f"{f(summary['median_cell_map_correlation'], 3)}, and "
            f"{f(summary['share_of_windows_with_correlation_above_half'], 3)} of the windows have "
            "a correlation above 0.5.",
            "By band group (mean part of the window share; correlation across windows between "
            "the predicted and the true part):",
            table(["bands", "true added energy", "network member", "correlation"], group_rows),
            "By minute of the window:",
            table(["minute", "true added energy", "network member", "correlation"], minute_rows),
            "Occlusion: one group of five neighbouring bands, or one minute, is blanked like "
            "missing cells and the error is measured against the target over the remaining "
            "cells. RMSE of the ensemble without and with the blanking, its rise with a 95% "
            "interval, and the rise for each member. The RMSE here is taken over the windows of "
            "both sets together, so it differs slightly from the mean of the two sets in "
            "section 2:",
            table(
                [
                    "blanked",
                    "RMSE, nothing blanked",
                    "RMSE, blanked",
                    "rise",
                    "95% CI",
                    "rise, network",
                    "rise, trees",
                ],
                occlusion_rows,
            ),
            "Tree member: rise of the RMSE when the columns of one feature group are shuffled "
            "together across windows (mean of the two tiers, then each tier):",
            table(
                [
                    "feature group",
                    "features",
                    "rise of the RMSE",
                    "held-out weeks",
                    "held-out stations",
                ],
                feature_rows,
            ),
            "Real windows: where the network member places its share, for windows whose network "
            "share is 0.1 or more (mean part of the share in each band group):",
            table(["station", "windows", *names], real_rows),
            fig("fig_interpretability"),
            src(
                "interpret_band_minute.csv",
                "interpret_occlusion.csv",
                "interpret_gbdt_groups.csv",
                "interpret_real_band_groups.csv",
                "interpret_summary.json",
            ),
        ]
    )


def _constant_note(summary: dict[str, Any]) -> str:
    """What the constant candidate scored, next to the models and the benchmark row."""
    if "constant_candidate" not in summary:
        return "No constant candidate had an upload line at the snapshot."
    side = "above" if summary["constant_minus_benchmark"] > 0.0 else "below"
    total = summary["uploaded_models"]
    under = total - summary["models_above_constant"]
    beaten = f"all {n(total)}" if under == total else f"{n(under)} of the {n(total)}"
    return (
        f"The constant candidate `{summary['constant_candidate']}` submits a share of "
        f"{f(summary['constant_share'], 1)} for every window (its validation columns are the "
        "score of that constant on our sets; a constant has an AUC of one half). On the public "
        f"board it scores {f(summary['constant_public'], 4)}: {side} the benchmark row, so the "
        f"benchmark row is not this constant, and above {beaten} uploaded models. On our "
        "validation the order is the "
        f"other way round: the constant scores {f(summary['constant_validation'], 4)} on "
        "`v8-mix-relchan`, far below every twin. This is reported as observed: no quantity of "
        "the scored data was estimated from it and nothing was tuned to it."
    )


def _order_note() -> str:
    """When the latest upload lines were recorded, relative to the design of this study."""
    timeline = csv("pc1_timeline.csv")
    later = timeline[timeline["event"].str.startswith("later_uploads_")]
    design = timeline[timeline["event"] == "evidence_design_declared"]
    if later.empty or design.empty:
        return "No upload line was added after the first set-B uploads."
    events = [(str(design.iloc[0]["utc"]), "the held-out design of this study was committed")]
    for row in later.to_dict("records"):
        events.append((f"{row['utc']} UTC", "uploads (time given in the log)"))
        events.append((str(row["commit_utc"]), "the ledger lines of the uploads were committed"))
    events.sort(key=lambda event: event[0].replace("T", " ")[:16])
    listed = "; ".join(f"{when}: {what}" for when, what in events)
    return (
        f"Order of the latest events (section 10): {listed}. Upload lines recorded after the "
        "first build of this document were added by reading the ledger again. That changed "
        "sections 9 and 10, the sentence on the public board in section 11 and the "
        "description and the figure of the public scores in section 13; the tables of "
        "sections 0 to 8 are unchanged."
    )


def section_public() -> str:
    scores = csv("public_vs_validation.csv")
    agreement = csv("rank_agreement.csv")
    explanations = csv("gap_explanations.csv")
    summary = js("public_summary.json")
    rows = []
    for row in scores.to_dict("records"):
        cells = []
        for variant in ("v6-mix", "v7-relchan", "v8-mix-relchan"):
            cells.append(
                f"{f(row[f'validation_{variant}_one_minus_rmse'])} "
                f"({f(row[f'validation_{variant}_auc'], 3)})"
            )
        rows.append(
            [
                row["cid"],
                row["family"],
                row["variant_ids"],
                *cells,
                f(row["public_one_minus_rmse"], 9),
                f(row["public_auc"], 4),
                f(row["public_minus_benchmark"], 4),
                f(row["validation_minus_public"], 4),
            ]
        )
    agreement_rows = [
        [
            row["validation_column"],
            n(row["candidates"]),
            n(row["pairs"]),
            n(row["concordant"]),
            n(row["discordant"]),
            n(row["ties"]),
        ]
        for row in agreement.to_dict("records")
    ]
    explanation_rows = []
    for row in explanations.to_dict("records"):
        values = ""
        if np.isfinite(row["value_low"]):
            values = f"{row['value_name']}: {f(row['value_low'], 3)} to {f(row['value_high'], 3)}"
        explanation_rows.append(
            [row["explanation"], row["status"], row["evidence"], values, row["source"]]
        )
    missing = summary["candidates_without_upload_line"]
    listed = ", ".join(f"`{cid}`" for cid in missing) if missing else "none"
    return "\n\n".join(
        [
            "## 9. Public score and our validation",
            "Every candidate with an upload line in the project ledger at the time of the "
            "snapshot. Validation is the twin of the candidate (the same recipe trained on the "
            "training split) on our frozen validation sets, mean of the period and station "
            "sets: 1 − RMSE (AUC). Public is the public leaderboard: 1 − RMSE of the share and "
            "the ROC AUC of the score as shown on the submissions page. Public scores are "
            "reported here and were not used to choose or tune anything in this study. "
            f"Benchmark row of the public leaderboard (FACTS F-42): {f(summary['benchmark'], 9)}; "
            "the 'public minus benchmark' column is the public score minus this value.",
            table(
                [
                    "candidate",
                    "family",
                    "trained on",
                    "validation v6-mix",
                    "validation v7-relchan",
                    "validation v8-mix-relchan",
                    "public 1 − RMSE",
                    "public AUC",
                    "public minus benchmark",
                    "validation (v8-mix-relchan) minus public",
                ],
                rows,
            ),
            f"Uploaded model candidates: {n(summary['uploaded_models'])}; of these above the "
            f"benchmark row: {n(summary['models_above_benchmark'])}. Their public 1 − RMSE runs "
            "from "
            f"{f(summary['public_min'], 4)} to {f(summary['public_max'], 4)} and their public "
            f"AUC from {f(summary['public_auc_min'], 3)} to {f(summary['public_auc_max'], 3)}, "
            f"while their twins score {f(summary['validation_min'], 4)} to "
            f"{f(summary['validation_max'], 4)} with an AUC of "
            f"{f(summary['validation_auc_min'], 3)} to {f(summary['validation_auc_max'], 3)} on "
            "`v8-mix-relchan`. Our validation score is therefore not an estimate of the score on "
            "the scored data.",
            _constant_note(summary),
            _order_note(),
            f"Candidates without an upload line at the snapshot (not in the table): {listed}.",
            "Agreement of the order of the candidates: pairs of uploaded model candidates whose "
            "order by validation equals their order by public score:",
            table(
                [
                    "validation column",
                    "candidates",
                    "pairs",
                    "same order",
                    "opposite order",
                    "ties",
                ],
                agreement_rows,
            ),
            "Explanations of the gap that were checked:",
            table(["explanation", "status", "evidence", "values", "source"], explanation_rows),
            fig("fig_public_vs_validation"),
            src(
                "public_vs_validation.csv",
                "public_scores.csv",
                "twin_validation.csv",
                "rank_agreement.csv",
                "gap_explanations.csv",
                "public_summary.json",
                "contrast_probe_mean.csv",
                "pc1_timeline.csv",
                "sources.json",
            ),
        ]
    )


def section_timeline() -> str:
    timeline = csv("pc1_timeline.csv").fillna("")
    frozen = js("variants_frozen_check.json")
    outcome = csv("d102_outcome.csv")
    rows = [
        [
            f"`{row['event']}`",
            row["what"],
            row["utc"],
            row["time_source"],
            f"`{row['commit']}`" if row["commit"] else "",
            row["commit_utc"],
            row["detail"],
        ]
        for row in timeline.to_dict("records")
    ]
    outcome_rows = [
        [
            row["cid"],
            row["trained_on"],
            "yes" if row["uses_set_b"] else "no",
            f"{f(row['twin_v6-mix_one_minus_rmse'])} ({f(row['twin_v6-mix_auc'], 3)})",
            f"{f(row['twin_v7-relchan_one_minus_rmse'])} ({f(row['twin_v7-relchan_auc'], 3)})",
            f"{f(row['twin_v8-mix-relchan_one_minus_rmse'])} "
            f"({f(row['twin_v8-mix-relchan_auc'], 3)})",
            f(row["public_one_minus_rmse"], 9),
            f(row["public_auc"], 4),
        ]
        for row in outcome.to_dict("records")
    ]
    changed = ", ".join(frozen["files_changed_after_freeze"]) or "none"
    return "\n\n".join(
        [
            "## 10. Timeline of plan change PC1",
            "After the first public scores, the project opened the simulator variants once "
            "more (plan change PC1, decisions `D-101` and `D-102`): one second set of variants "
            "(set B: `v7-relchan`, `v8-mix-relchan`) for one hypothesis declared in advance, a "
            "channel that shapes the added spectrum towards the background of the window. The "
            "hypothesis and its values come from the organisers' published statements and from "
            "physics, not from the scored data or from public scores; the variants were "
            "declared, committed and frozen before any model was trained on them. Times are "
            "UTC; commit times are those recorded by git on the development machine. For an "
            "event whose time comes from the ledger or from a candidate card, the commit column "
            "names the related commit: the one that recorded the line, or the code state the "
            "model was trained from. The last rows lie outside the plan change: uploads made "
            "after the first set-B uploads, and the declaration of the held-out design of this "
            "study, so that the order of what was known when is on record.",
            table(
                [
                    "event",
                    "what happened",
                    "time (UTC)",
                    "source of the time",
                    "commit",
                    "commit time (UTC)",
                    "detail",
                ],
                rows,
            ),
            f"Check of the freeze at commit `{frozen['checked_at_commit'][:7]}`: commits that "
            "changed a file under `configs/variants` or `configs/variants-b` after the freeze "
            f"of set B (`{frozen['freeze_commit'][:7]}`, {frozen['freeze_utc']}): "
            f"{n(frozen['commits_after_freeze'])}; after the reviewer's PASS "
            f"(`{frozen['review_pass_commit'][:7]}`): {n(frozen['commits_after_review_pass'])}; "
            f"files changed after the freeze: {changed}. Commits that changed a file of the "
            f"first set after its own freeze (`{frozen['set_a_freeze_commit'][:7]}`, "
            f"{frozen['set_a_freeze_utc']}): {n(frozen['set_a_commits_after_its_freeze'])}.",
            "Outcome of the hypothesis: twin scores on our validation, 1 − RMSE (AUC), and the "
            "public scores of the candidates. Candidates trained on set B scored no higher on "
            "the public board than the best candidate before them, and their public AUC stayed "
            "near one half:",
            table(
                [
                    "candidate",
                    "trained on",
                    "uses set B",
                    "twin on v6-mix",
                    "twin on v7-relchan",
                    "twin on v8-mix-relchan",
                    "public 1 − RMSE",
                    "public AUC",
                ],
                outcome_rows,
            ),
            src(
                "pc1_timeline.csv",
                "variants_frozen_check.json",
                "d102_outcome.csv",
                "public_scores.csv",
            ),
        ]
    )


def _validation_limit() -> str:
    """Our validation against the public board, with the constant candidate when it has a score."""
    summary = js("public_summary.json")
    constant = ""
    if "constant_candidate" in summary and summary["models_above_constant"] == 0:
        constant = " and below a constant share that was uploaded as a candidate"
    return (
        "Our validation score is not an estimate of the score on the scored data: candidates "
        "whose twins score high on every frozen validation set score below the benchmark row "
        f"of the leaderboard{constant} on the public board, with a public AUC near one half "
        "(section 9)."
    )


def _baseline_limit() -> str:
    """Where the excess-energy baseline saturates on real windows."""
    stations = csv("real_by_station.csv")
    overall = stations[stations["tier"] == "all"]
    high = overall[overall["physics"] >= 0.9].sort_values("site_id")
    if high.empty:
        return (
            "The excess-energy baseline reads any loud minute of a window as added energy, so "
            "on real windows it is a reference for contrast only."
        )
    names = " and ".join(str(int(site)) for site in high["site_id"])
    values = " and ".join(f(value, 2) for value in high["physics"])
    return (
        "The excess-energy baseline reads any loud minute of a window as added energy. Its "
        f"mean share on the real windows of stations {names} is {values}. Every window of "
        "these duty-cycled recordings has missing minutes; case 4 is one of them, and there a "
        "loud first minute is read as added energy. On real windows the baseline is therefore "
        "not a usable reference at these stations."
    )


def _hull_limit() -> str:
    clips = js("holdout_summary.json")["clip_counts"]
    return (
        f"The held-out model was trained on {n(clips['fit']['clips'])} clips of "
        f"{n(clips['fit']['hulls'])} hulls, because {n(clips['heldout']['clips'])} clips of "
        f"{n(clips['heldout']['hulls'])} hulls are held out. That is more than the 25% the "
        "design aimed at, because two labels are dominated by one hull with many clips."
    )


def section_limitations() -> str:
    items = [
        "No labels: no released window has a ground-truth vessel label, so on real windows "
        "(sections 3, 4 and 6) nothing can be scored; only agreement, consistency and the "
        "controlled additions can be shown.",
        "Unlabelled observations are not confirmed negatives: backgrounds used as 'nothing "
        "added' can hold natural vessel sound, and the model is trained to predict a share of "
        "zero for them. In the controlled set of the held-out stations most of the largest "
        "errors are such windows, on which the model predicts a high share (section 2); they "
        "count as errors although the recording may hold a real passage, so the rate of false "
        "alarms on vessel-free sound cannot be measured with these data.",
        "AIS is not used anywhere, so no prediction is tied to a known vessel, distance or "
        "vessel type.",
        "Levels are not calibrated: the export's dB convention is unverified and differs "
        "between recorders, so total levels compare within a recorder only and nothing here is "
        "an absolute pressure. The predicted share is not calibrated against real vessel "
        "energy either; its calibration is shown for simulated additions only.",
        _validation_limit(),
        "The cause of the gap is unknown. One perturbation of our own validation reproduces the "
        "symptom (additions that are constant over the window and shaped like the background), "
        "but whether the scored additions are of that kind was not and cannot be checked by us; "
        "the scored windows are used for inference only.",
        "The controlled evidence measures recovery of simulated additions (VTUAD passages mixed "
        "by our simulator). It shows that the method works on unseen stations, weeks and hulls "
        "under the simulator's assumptions, not that it measures real vessel energy.",
        "Predictions on real windows respond to passage-like contrast inside the window. A "
        "vessel that is steady over the whole 15 minutes, or any source that rises and falls "
        "like a passage, is not told apart; the 'interference' case is a candidate by a spectral "
        "rule, not a confirmed non-vessel source.",
        "Coverage is uneven: stations were recorded in different years and some for a few days "
        "only; station 10 has fewer than 5 evaluated days. Hours and weekdays are those of the "
        "export clock, whose time zone is unverified. Weekday patterns are incomplete at the "
        "training stations, where the guard days at the two ends of every evaluated block "
        "leave two weekdays without any window (section 3).",
        _baseline_limit(),
        _hull_limit(),
        "The held-out model is a retrained copy of the recipe with fewer training clips and "
        "backgrounds than the uploaded candidate; it stands for the recipe, not for the exact "
        "uploaded weights. Each member was trained once (one seed).",
        "The choice of held-out stations was made on design grounds (a recorder shared with no "
        "training station, continuous coverage), not at random; two stations and four stations "
        "with held-out weeks are a small sample of sites.",
        "Station coordinates are working candidates from the archive and station 13 has two; "
        "the coastline of the map is schematic.",
        "Vessel number, size or identity are not estimated. What would establish vessel-only "
        "energy: time-aligned AIS or visual logs at the stations, calibrated recorders, and "
        "labelled passages recorded at the South African sites.",
    ]
    return "\n\n".join(
        [
            "## 11. Limitations",
            "\n".join(f"- {item}" for item in items),
            src(
                "public_vs_validation.csv",
                "public_summary.json",
                "real_by_station.csv",
                "holdout_summary.json",
            ),
        ]
    )


def section_reproduction() -> str:
    return "\n\n".join(
        [
            "## 12. Reproduction",
            "All commands run from the repository root with the locked environment "
            "(`./run` = `uv run --locked`; versions in `uv.lock`, exported to "
            "`writeup/code/requirements.txt`).",
            "```sh\n"
            "./run python writeup/code/build_cache.py train     # held-out model, CPU\n"
            "./run python writeup/code/build_cache.py all       # sets, windows, predictions\n"
            "./run python writeup/code/run_all.py               # tables, figures, this file\n"
            "./run python writeup/code/check_results.py         # required sections\n"
            "./run python writeup/code/check_numbers.py         # numbers against the tables\n"
            "```",
            "`run_all.py` rebuilds every table and figure from the cache under "
            "`artifacts/writeup/` and compares the files with `writeup/MANIFEST.csv`; the cache "
            "itself is listed with SHA-256 in `writeup/results/cache_manifest.csv`. Upload "
            "scores and the timeline come from the snapshot files of "
            "`writeup/code/evidence_sources.py`; `run_all.py --refresh-sources "
            "--write-manifest` reads the ledger again after a new upload line. The scored "
            "windows are never read by any of these scripts.",
        ]
    )


def _range(values: Any, digits: int = 2) -> str:
    values = np.asarray(values, dtype=np.float64)
    return f"{f(np.nanmin(values), digits)} to {f(np.nanmax(values), digits)}"


def section_index() -> str:
    """What every figure shows, in words: the text alternative of the figures."""
    constants = js("constants.json")
    days = constants["min_days_for_time_profiles"]["value"]
    few = constants["min_days_for_interval"]["value"]
    wide = _rows(csv("baseline_comparison.csv"), tier="mean")
    bins = _rows(csv("controlled_by_bin.csv"), variant="v6-mix", model="held-out model")
    worst_baseline = wide[
        ["physics_one_minus_rmse", "level_one_minus_rmse", "constant_one_minus_rmse"]
    ].to_numpy()
    sites = csv("site_map.csv")
    scores = csv("public_vs_validation.csv")
    cases = csv("case_studies.csv")
    occlusion = csv("interpret_occlusion.csv")
    bands = occlusion[occlusion["occlusion"].str.startswith("bands ")]
    top_band = bands.loc[bands["held_out_model_rmse_increase"].idxmax()]
    groups = csv("interpret_gbdt_groups.csv")
    top_group = groups.loc[groups["rmse_increase"].idxmax()]
    time_summary = js("real_time_summary.json")
    uploaded = scores[scores["family"] != "constant"]
    public = js("public_summary.json")
    constant_line, below, reach = "", "it", ""
    if "constant_candidate" in public:
        constant_line = (
            f" and the public score of the constant candidate ({f(public['constant_public'], 2)}) "
            "as a dashed one"
        )
        below = "both lines"
        crossing = public["models_with_a_validation_below_constant"]
        if crossing:
            reach = (
                f"; the validation range of {n(crossing)} of the {n(len(uploaded))} models "
                "reaches below the dashed line on another variant"
            )
    entries = [
        (
            "fig_holdout_design",
            "Timeline with one lane per station and the date on the export clock along the "
            "horizontal axis. Every recording day with a usable window is a vertical mark: grey "
            "over the full lane for a training day of the held-out model, blue in the upper "
            "half of the lane for a day held out in this study, orange in the lower half for a "
            "day used to select the model. The two held-out stations have no grey mark, the "
            "three selection stations only orange marks, and at the training stations blue and "
            "orange weeks are scattered through the grey record.",
        ),
        (
            "fig_controlled",
            "Three panels. (a) Calibration on `v6-mix`: mean true share against mean predicted "
            "share for tenths of the windows, one curve for the held-out stations and one for "
            "the held-out weeks; both lie close to the diagonal. (b) RMSE of the share by class "
            "of the true share for the held-out model, the excess-energy baseline, the "
            "received-level baseline and the constant, with 95% intervals; the model's RMSE is "
            f"{_range(bins['rmse'], 3)} in every class while each baseline is far higher in "
            "at least one class. (c) 1 − RMSE on every frozen simulator variant, mean of the "
            f"two held-out sets: the model lies at {_range(wide['ens_one_minus_rmse'])}, "
            f"the baselines at {_range(worst_baseline)}.",
        ),
        (
            "fig_real_station",
            "Three panels with one row per station: mean predicted share, fraction of windows "
            "with a share of 0.1 or more, and median total level in dB of the export convention, "
            "each with a 95% interval. Blue circles are windows held out in this study, orange "
            "squares windows used to select the model; a hollow mark has fewer than "
            f"{few} days. Mean shares lie at {_range(sites['share'], 3)} across stations.",
        ),
        (
            "fig_real_time",
            f"Small panels for the stations with at least {days} evaluated days. (a) Mean "
            "predicted share by hour of the export clock, a line with a 95% band. (b) Mean "
            "predicted share by day of the week, points with 95% intervals; a weekday without "
            "a point has no evaluated window and a hollow point has fewer than "
            f"{few} days. The interval of the highest hour lies wholly above that of the "
            f"lowest hour at {time_summary['stations_with_hour_extremes_apart']} of the "
            f"{time_summary['stations_with_a_time_profile']} stations; weekday differences "
            "are mostly within their intervals (section 3).",
        ),
        (
            "fig_case_studies",
            f"A grid of {len(cases)} cases. Each case has two maps of the window with the "
            "minute on the horizontal and the band on the vertical axis: the level minus the "
            "band's median over the window in dB (blue below, red above the median) and the "
            "part of the predicted share that the network member assigns to each cell (darker "
            "blue for more). The text above gives the station, the start time, the predicted "
            "share, the two members and the excess-energy baseline or the true share. Hatched "
            "columns are minutes without data.",
        ),
        (
            "fig_controls",
            "Two panels with one row per condition: the unchanged sets, four changes of the "
            "input at inference and five changes of the simulated mix. (a) 1 − RMSE of the "
            "share, (b) ROC AUC of the score. Blue circles with 95% intervals are the held-out "
            "model on held-out backgrounds and hulls, hollow diamonds the retrained copies of "
            "the candidate models on the selection sets, the tick the best constant and the "
            "vertical line an AUC of one half. The model falls close to the best constant "
            "when bands are averaged over time or the addition is constant over time, and "
            "when the constant addition is shaped like the background the AUC of every model "
            "is near or below one half.",
        ),
        (
            "fig_site_map",
            "(a) Three map panels (west coast and Cape Peninsula, St Francis Bay and Algoa Bay, "
            "KwaZulu-Natal coast) with longitude and latitude axes, a scale bar in km and a "
            "dashed schematic coastline. Each station is one marker filled by its mean "
            "predicted share; the shape tells a station held out whole in this study (circle) "
            "from a station used to select the model (diamond) and a training station "
            "(square). An inset keeps the two candidate positions of station "
            f"{int(sites.loc[sites['longitude_alternative'].notna(), 'site_id'].iloc[0])} "
            "apart. (b, c) One row per station from west to east: the mean predicted share and "
            "the median total level in dB of the export convention, each with a 95% interval, "
            "and the number of windows, days and the years covered.",
        ),
        (
            "fig_interpretability",
            "Four panels on the held-out `v6-mix` sets. (a, b) Mean part of the window share "
            "by band and by minute: the network member's attribution (blue circles) follows "
            "the true added energy (grey squares) closely. (c) Rise of the RMSE of the whole "
            "model when one group of five bands or one minute is blanked, with 95% intervals; "
            f"the largest rise is for the bands {top_band['occlusion'].replace('bands ', '')} "
            f"({f(top_band['held_out_model_rmse_increase'], 3)}). (d) Rise of the RMSE of the "
            "tree member when one group of features is shuffled, as bars with a tick for each "
            f"of the two held-out sets; the largest is {top_group['group']} "
            f"({f(top_group['rmse_increase'], 3)}).",
        ),
        (
            "fig_public_vs_validation",
            "Two panels with one row per uploaded model. In each row a blue circle is the "
            "public score, a hollow diamond our validation of the retrained copy on "
            "`v8-mix-relchan` and a grey bar the range of our validation over three variants. "
            "(a) 1 − RMSE of the share, with the benchmark row of the leaderboard as a solid "
            f"vertical line{constant_line}: every public score of a model "
            f"({_range(uploaded['public_one_minus_rmse'])}) lies below {below} and every "
            "validation score on `v8-mix-relchan` "
            f"({_range(uploaded['validation_v8-mix-relchan_one_minus_rmse'])}) above{reach}. "
            "(b) ROC AUC with a line at one half: public "
            f"{_range(uploaded['public_auc'])}, validation "
            f"{_range(uploaded['validation_v8-mix-relchan_auc'])}.",
        ),
    ]
    lines = [f"- `writeup/figures/{stem}.png`: {text}" for stem, text in entries]
    return "\n\n".join(
        [
            "## 13. Figures: what each one shows",
            "The description of a figure is its text alternative; the numbers in it come from "
            "the figure's tables.",
            "\n".join(lines),
            "Every table of this document is a file in `writeup/results/`, named on the "
            "`Sources:` line of its section.",
            src(
                "baseline_comparison.csv",
                "controlled_by_bin.csv",
                "site_map.csv",
                "case_studies.csv",
                "interpret_occlusion.csv",
                "interpret_gbdt_groups.csv",
                "public_vs_validation.csv",
                "public_summary.json",
                "real_time_summary.json",
            ),
        ]
    )


def build() -> str:
    parts = [
        "# Results of stage W1: evidence for the research write-up",
        "Generated by `./run python writeup/code/run_all.py` from the files in "
        "`writeup/results/`. Numbers are not typed by hand. Unless stated otherwise, a share is "
        "the share of added vessel energy in a 15-minute window as the challenge defines it, "
        "and an interval is a 95% bootstrap interval that resamples whole clusters of repeated "
        "observations (section 7).",
        section_model(),
        section_design(),
        section_controlled(),
        section_real(),
        section_cases(),
        section_controls(),
        section_map(),
        section_uncertainty(),
        section_interpret(),
        section_public(),
        section_timeline(),
        section_limitations(),
        section_reproduction(),
        section_index(),
    ]
    return "\n\n".join(parts) + "\n"


def write() -> None:
    RESULTS_MD.write_text(build(), encoding="utf-8")

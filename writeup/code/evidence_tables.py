"""Tables of the write-up evidence, computed from the cache (stage W1).

Every function reads ``artifacts/writeup/`` (built by ``build_cache.py``), the snapshot
files of ``evidence_sources.py`` and files that are in git (candidate cards, the model
record), and writes CSV or JSON files into ``writeup/results/``. Nothing here trains,
simulates or predicts, and nothing reads ``data/`` or ``scratch/``.

Intervals are 95% percentile intervals of 1,000 bootstrap resamples (seed 20261211):
simulated windows resample background clusters and vessel hulls, real windows resample
export-clock days within a station (``vnoise.analysis.uncertainty``).
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, cast

import numpy as np
import pandas as pd
import yaml
from evidence_paths import (
    CACHE,
    CONTROLLED,
    HOLDOUT,
    HOLDOUT_MODEL,
    MODEL_RECORD,
    PREDICTIONS,
    REAL,
    RESULTS,
    ROOT,
    TWINS,
    TWINS_EVAL,
)

from vnoise import eval as ev
from vnoise.analysis import controlled, interpret, perturb, realdata, uncertainty
from vnoise.reference import BAND_CENTRES_HZ

B = uncertainty.BOOTSTRAP_B
SEED = uncertainty.BOOTSTRAP_SEED
TIERS = controlled.TIERS
BENCHMARK = 0.753867825  # benchmark row of the public leaderboard (FACTS F-42)
MODEL_VARIANT = "v6-mix"  # the variant the write-up's model is trained on
SELECTION_VARIANT = "v8-mix-relchan"  # combined variant of the latest frozen set
REPORT_VARIANTS = (MODEL_VARIANT, SELECTION_VARIANT)
VALIDATION_VARIANTS = ("v6-mix", "v7-relchan", "v8-mix-relchan")
MODELS = {
    "ens": "held-out model",
    "nn": "network member",
    "gbdt": "tree member",
    "constant": "constant",
    "physics": "excess energy",
    "level": "received level",
}
BASELINES = ("constant", "physics", "level")
TIER_LABELS = {
    "heldout_station": "held-out stations",
    "heldout_period": "held-out weeks",
    "selection_station": "selection stations",
    "selection_period": "selection weeks",
}
SET_A = ("v1-base", "v2-trajectory", "v3-channel", "v4-prior", "v5-data", "v6-mix")
SET_B = ("v7-relchan", "v8-mix-relchan")


# --- output -------------------------------------------------------------------------------------


def write_csv(name: str, frame: pd.DataFrame) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    frame.to_csv(RESULTS / name, index=False, float_format="%.9g", lineterminator="\n")


def write_json(name: str, data: Any) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(json.dumps(data, indent=2) + "\n")


# --- cache --------------------------------------------------------------------------------------


@functools.cache
def variants() -> tuple[str, ...]:
    return (*SET_A, *SET_B)


@functools.cache
def arrays(name: str) -> dict[str, np.ndarray]:
    """All arrays of one prediction file of the cache."""
    with np.load(PREDICTIONS / f"{name}.npz", allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


@functools.cache
def fresh_set(variant: str, tier: str) -> controlled.ControlledSet:
    return controlled.load_set(controlled.set_path(CONTROLLED, variant, tier))


@functools.cache
def baseline_fit() -> dict[str, Any]:
    return json.loads((CONTROLLED / "baseline_fit.json").read_text())


@functools.cache
def model_record() -> dict[str, Any]:
    return yaml.safe_load(MODEL_RECORD.read_text(encoding="utf-8"))


@functools.cache
def heldout_record() -> dict[str, Any]:
    return json.loads((HOLDOUT_MODEL / "run.json").read_text())


@functools.cache
def stations() -> pd.DataFrame:
    table = pd.read_csv(CACHE / "stations.csv")
    table.insert(0, "site_id", [int(str(site).split()[0]) for site in table["site"]])
    return table.sort_values("site_id").reset_index(drop=True)


def station_name(site_id: int) -> str:
    table = stations()
    return str(table.loc[table["site_id"] == int(site_id), "site_name"].iloc[0])


def predictions_of(source: Mapping[str, np.ndarray], key: str, variant: str) -> dict[str, Any]:
    """``{model: (share, score)}`` of one set from a prediction file, with the constant."""
    n = len(source[f"{key}__ens"])
    constant = np.full(n, float(baseline_fit()["constants"][variant]))
    out = {
        "ens": (source[f"{key}__ens"], source[f"{key}__ens_score"]),
        "nn": (source[f"{key}__nn"], source[f"{key}__nn_score"]),
        "gbdt": (source[f"{key}__gbdt"], source[f"{key}__gbdt_score"]),
        "constant": (constant, constant),
    }
    for name in ("physics", "level"):
        if f"{key}__{name}" in source:
            out[name] = (source[f"{key}__{name}"], source[f"{key}__{name}"])
    return out


# --- metrics with intervals ---------------------------------------------------------------------


def _draws(
    y: np.ndarray, added: np.ndarray, share: np.ndarray, score: np.ndarray, weights: np.ndarray
) -> dict[str, np.ndarray]:
    """Per-resample 1 - RMSE, AUC and bias of one prediction."""
    total = weights.sum(axis=1)
    error = np.sqrt(weights @ ((y - share) ** 2) / total)
    scorer = controlled.auc_scorer(added, score)
    return {
        "one_minus_rmse": 1.0 - error,
        "auc": np.array([scorer(w) for w in weights]),
        "bias": weights @ (share - y) / total,
    }


def metric_rows(
    y: np.ndarray,
    added: np.ndarray,
    predictions: Mapping[str, Any],
    weights: np.ndarray,
    rows: np.ndarray | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, np.ndarray]]]:
    """One row of scores with intervals per model, and the resample values behind them.

    ``rows`` restricts the windows (a station, a bin); the resample weights of the whole
    set are kept, so a subset is evaluated on the same resamples.
    """
    y, added = np.asarray(y, dtype=np.float64), np.asarray(added).astype(bool)
    if rows is not None:
        y, added, weights = y[rows], added[rows], weights[:, rows]
    weights = weights[weights.sum(axis=1) > 0.0]
    out, kept = [], {}
    for name, (share, score) in predictions.items():
        share = np.asarray(share, dtype=np.float64)
        score = np.asarray(score, dtype=np.float64)
        if rows is not None:
            share, score = share[rows], score[rows]
        point = controlled.scores(y, added, share, score)
        draws = _draws(y, added, share, score, weights)
        kept[name] = draws
        low, high = uncertainty.percentile_interval(draws["one_minus_rmse"])
        auc_low, auc_high = uncertainty.percentile_interval(draws["auc"])
        bias_low, bias_high = uncertainty.percentile_interval(draws["bias"])
        out.append(
            {
                "model": MODELS.get(name, name),
                "n": point["n"],
                "one_minus_rmse": point["one_minus_rmse"],
                "ci_low": low,
                "ci_high": high,
                "ci_width": high - low,
                "rmse": point["rmse"],
                "rmse_low": 1.0 - high,
                "rmse_high": 1.0 - low,
                "auc": point["auc"],
                "auc_low": auc_low,
                "auc_high": auc_high,
                "bias": point["bias"],
                "bias_low": bias_low,
                "bias_high": bias_high,
                "mean_true": point["mean_true"],
                "mean_pred": point["mean_pred"],
            }
        )
    return out, kept


def _gain_columns(draws: Mapping[str, Mapping[str, np.ndarray]], rows: list[dict[str, Any]]):
    """Paired difference of 1 - RMSE between the held-out model and each baseline."""
    by_model = {row["model"]: row for row in rows}
    out: dict[str, float] = {}
    for name in BASELINES:
        if name not in draws:
            continue
        gain = by_model[MODELS["ens"]]["one_minus_rmse"] - by_model[MODELS[name]]["one_minus_rmse"]
        low, high = uncertainty.percentile_interval(
            draws["ens"]["one_minus_rmse"] - draws[name]["one_minus_rmse"]
        )
        out[f"gain_over_{name}"] = gain
        out[f"gain_over_{name}_low"] = low
        out[f"gain_over_{name}_high"] = high
    return out


def _mean_of_tiers(per_tier: list[tuple[list[dict[str, Any]], dict[str, Any]]]):
    """Rows for the mean of the period and station sets: point = mean of the two points,
    interval from the resample-wise mean of the two sets."""
    rows = []
    names = list(per_tier[0][1])
    length = min(len(draws[names[0]]["one_minus_rmse"]) for _, draws in per_tier)
    merged: dict[str, dict[str, np.ndarray]] = {}
    for name in names:
        merged[name] = {
            key: np.mean([draws[name][key][:length] for _, draws in per_tier], axis=0)
            for key in ("one_minus_rmse", "auc", "bias")
        }
        tier_rows = [
            next(r for r in rs if r["model"] == MODELS.get(name, name)) for rs, _ in per_tier
        ]
        low, high = uncertainty.percentile_interval(merged[name]["one_minus_rmse"])
        auc_low, auc_high = uncertainty.percentile_interval(merged[name]["auc"])
        bias_low, bias_high = uncertainty.percentile_interval(merged[name]["bias"])
        rows.append(
            {
                "model": MODELS.get(name, name),
                "n": int(sum(r["n"] for r in tier_rows)),
                "one_minus_rmse": float(np.mean([r["one_minus_rmse"] for r in tier_rows])),
                "ci_low": low,
                "ci_high": high,
                "ci_width": high - low,
                "rmse": float(np.mean([r["rmse"] for r in tier_rows])),
                "rmse_low": 1.0 - high,
                "rmse_high": 1.0 - low,
                "auc": float(np.mean([r["auc"] for r in tier_rows])),
                "auc_low": auc_low,
                "auc_high": auc_high,
                "bias": float(np.mean([r["bias"] for r in tier_rows])),
                "bias_low": bias_low,
                "bias_high": bias_high,
                "mean_true": float(np.mean([r["mean_true"] for r in tier_rows])),
                "mean_pred": float(np.mean([r["mean_pred"] for r in tier_rows])),
            }
        )
    return rows, merged


def _set_weights(meta: pd.DataFrame | Mapping[str, np.ndarray]) -> np.ndarray:
    return uncertainty.two_way_weights(
        np.asarray(meta["bg_cluster"]), np.asarray(meta["hull_id"]), b=B, seed=SEED
    )


def _evaluate_sets(kind: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Long table of scores and the wide baseline comparison for the fresh controlled sets
    (``kind`` = 'controlled') or the frozen selection sets (``kind`` = 'selection')."""
    source = arrays(kind)
    long_rows, wide_rows = [], []
    for variant in variants():
        per_tier = []
        for tier in TIERS:
            key = f"{variant}__{tier}"
            if kind == "controlled":
                data = fresh_set(variant, tier)
                y, added, meta = data.y_share, data.y_added, data.meta
            else:
                y, added = source[f"{key}__y_share"], source[f"{key}__y_added"]
                meta = {name: source[f"{key}__{name}"] for name in ("bg_cluster", "hull_id")}
            rows, draws = metric_rows(
                y, added, predictions_of(source, key, variant), _set_weights(meta)
            )
            per_tier.append((rows, draws))
            long_rows += [{"variant": variant, "tier": tier, **row} for row in rows]
            wide_rows.append({"variant": variant, "tier": tier, **_wide(rows, draws)})
        rows, draws = _mean_of_tiers(per_tier)
        long_rows += [{"variant": variant, "tier": "mean", **row} for row in rows]
        wide_rows.append({"variant": variant, "tier": "mean", **_wide(rows, draws)})
    return pd.DataFrame(long_rows), pd.DataFrame(wide_rows)


def _wide(rows: list[dict[str, Any]], draws: Mapping[str, Any]) -> dict[str, Any]:
    by_model = {row["model"]: row for row in rows}
    out: dict[str, Any] = {"n": by_model[MODELS["ens"]]["n"]}
    for name in ("ens", *BASELINES):
        row = by_model[MODELS[name]]
        out[f"{name}_one_minus_rmse"] = row["one_minus_rmse"]
        out[f"{name}_ci_low"] = row["ci_low"]
        out[f"{name}_ci_high"] = row["ci_high"]
        out[f"{name}_auc"] = row["auc"]
    out.update(_gain_columns(draws, rows))
    return out


# --- 1. held-out design -------------------------------------------------------------------------


def design_tables() -> None:
    design = json.loads((HOLDOUT / "design.json").read_text())
    windows = pd.read_csv(HOLDOUT / "window_table.csv")
    roles = [
        "fit",
        "heldout_station",
        "heldout_period",
        "heldout_guard",
        "selection_station",
        "selection_period",
        "selection_guard",
    ]
    rows = []
    for site_id in sorted(set(windows["site_id"])):
        part = windows[windows["site_id"] == site_id]
        by_role = {str(r["design_role"]): r for r in part.to_dict("records")}
        row: dict[str, Any] = {"site_id": int(site_id), "station": station_name(site_id)}
        if site_id in design["held_out_stations"]:
            row["status"] = "held out as a whole station"
        elif "selection_station" in by_role:
            row["status"] = "selection station (first split)"
        elif design["period_blocks"].get(str(site_id)):
            row["status"] = "training station with held-out weeks"
        else:
            row["status"] = "training station, no week held out"
        row["held_out_weeks"] = len(design["period_blocks"].get(str(site_id), []))
        for role in roles:
            row[f"{role}_windows"] = int(by_role[role]["anchors"]) if role in by_role else 0
            row[f"{role}_days"] = int(by_role[role]["days"]) if role in by_role else 0
        held = [r for r in ("heldout_station", "heldout_period") if r in by_role]
        row["held_out_first_day"] = min((str(by_role[r]["first_day"]) for r in held), default="")
        row["held_out_last_day"] = max((str(by_role[r]["last_day"]) for r in held), default="")
        rows.append(row)
    write_csv("holdout_design.csv", pd.DataFrame(rows))
    write_csv("holdout_days.csv", pd.read_csv(HOLDOUT / "day_table.csv"))
    write_csv("holdout_hulls.csv", pd.read_csv(HOLDOUT / "clip_table.csv"))

    record = heldout_record()
    members = []
    for member in record["members"]:
        own = json.loads((HOLDOUT_MODEL / member["dir"] / "run.json").read_text())
        members.append(
            {
                "configuration": own["config_name"],
                "family": own["family"],
                "weight": member["weight"],
                "seed": own["seed"],
                "variant": own["variant"],
                "training_windows": own["n_windows"],
                "train_mean_share": own["train_mean_share"],
                "train_seconds": own["seconds"],
                "git_commit": own["git_commit"][:7],
                "git_dirty": own["git_dirty"],
                "model_sha256": own["model_sha256"],
                "pool_anchors": own["pool_anchors"],
                "pool_clips": own["pool_clips"],
                "pool_hulls": own["pool_hulls"],
                **(
                    {"final_monitor": own["monitor_history"][-1]}
                    if "monitor_history" in own
                    else {}
                ),
            }
        )
    sets = [
        {
            "variant": variant,
            "tier": tier,
            "seed": fresh_set(variant, tier).seed,
            "n": int(len(fresh_set(variant, tier).y_share)),
            "zero_fraction": float(1.0 - fresh_set(variant, tier).y_added.mean()),
            "mean_share": float(fresh_set(variant, tier).y_share.mean()),
            "stations": sorted(int(s) for s in set(fresh_set(variant, tier).meta["site_id"])),
            "background_days": int(len(set(fresh_set(variant, tier).meta["bg_cluster"]))),
            "hulls": int(len(set(fresh_set(variant, tier).meta["hull_id"]) - {""})),
        }
        for variant in variants()
        for tier in TIERS
    ]
    write_csv("controlled_sets.csv", pd.DataFrame(sets))
    write_json(
        "holdout_summary.json",
        {
            "decision": design["decision"],
            "design_sha256": design["sha256"],
            "seed": design["seed"],
            "held_out_stations": design["held_out_stations"],
            "held_out_weeks": {k: len(v) for k, v in design["period_blocks"].items() if v},
            "window_counts": design["window_counts"],
            "clip_counts": design["clip_counts"],
            "held_out_hulls_per_label": {k: len(v) for k, v in design["held_out_hulls"].items()},
            "model": {
                "candidate": model_record()["candidate"],
                "decision": model_record()["decision"],
                "selection_value": model_record()["selection_value"],
                "lambda": record["calibration"]["lambda"],
                "prior_mean": record["calibration"]["prior_mean"],
                "members": members,
                "total_train_seconds": float(sum(m["train_seconds"] for m in members)),
            },
            "tuning": "none: recipe, hyperparameters and lambda are those of the candidate; "
            "baseline values are fitted on the fit pools only",
        },
    )
    identifiers = []
    for variant in variants():
        for tier in TIERS:
            meta = fresh_set(variant, tier).meta
            start = pd.to_datetime(np.asarray(meta["t0_ms"], dtype=np.int64), unit="ms")
            identifiers.append(
                pd.DataFrame(
                    {
                        "variant": variant,
                        "tier": tier,
                        "window": np.asarray(meta["window"]),
                        "site_id": np.asarray(meta["site_id"]),
                        "recorder": np.asarray(meta["recorder"]),
                        "start_export_clock": start.strftime("%Y-%m-%dT%H:%M:%S"),
                        "index_row": np.asarray(meta["index_row"]),
                        "clip_id": np.asarray(meta["clip_id"]),
                        "hull_id": np.asarray(meta["hull_id"]),
                        "true_share": fresh_set(variant, tier).y_share,
                    }
                )
            )
    write_csv("heldout_windows_controlled.csv", pd.concat(identifiers, ignore_index=True))


# --- 2. controlled evidence ---------------------------------------------------------------------


def _pooled(variant: str) -> dict[str, Any]:
    """The period and station sets of a variant as one sample, with its resample weights."""
    source = arrays("controlled")
    parts = [fresh_set(variant, tier) for tier in TIERS]
    meta = pd.concat([part.meta.assign(tier=part.tier) for part in parts], ignore_index=True)
    per_set = [predictions_of(source, f"{variant}__{tier}", variant) for tier in TIERS]
    predictions = {
        name: tuple(np.concatenate([own[name][k] for own in per_set]) for k in (0, 1))
        for name in per_set[0]
    }
    return {
        "y": np.concatenate([part.y_share for part in parts]),
        "added": np.concatenate([part.y_added for part in parts]).astype(bool),
        "meta": meta,
        "predictions": predictions,
        "weights": _set_weights(meta),
    }


def controlled_tables() -> None:
    long, wide = _evaluate_sets("controlled")
    write_csv("controlled_metrics.csv", long)
    write_csv("baseline_comparison.csv", wide)

    bins, stations_rows, labels, curves, lines = [], [], [], [], []
    for variant in REPORT_VARIANTS:
        pooled = _pooled(variant)
        y, added, meta = pooled["y"], pooled["added"], pooled["meta"]
        chosen = {k: pooled["predictions"][k] for k in ("ens", "constant", "physics", "level")}
        which = controlled.share_bins(y)
        for label in controlled.SHARE_BIN_LABELS:
            rows, _ = metric_rows(
                y, added, chosen, pooled["weights"], np.flatnonzero(which == label)
            )
            bins += [{"variant": variant, "true_share_bin": label, **_no_auc(row)} for row in rows]
        tiers = np.asarray(meta["tier"])
        sites = np.asarray(meta["site_id"]).astype(int)
        for tier in TIERS:
            for site in sorted(set(sites[tiers == tier].tolist())):
                inside = np.flatnonzero((tiers == tier) & (sites == site))
                rows, _ = metric_rows(y, added, chosen, pooled["weights"], inside)
                stations_rows += [
                    {
                        "variant": variant,
                        "tier": tier,
                        "site_id": site,
                        "station": station_name(site),
                        **row,
                    }
                    for row in rows
                ]
        vessel = np.where(np.asarray(meta["label"]) == "", "no addition", np.asarray(meta["label"]))
        for label in sorted(set(vessel.tolist())):
            rows, _ = metric_rows(
                y, added, {"ens": chosen["ens"]}, pooled["weights"], np.flatnonzero(vessel == label)
            )
            hulls = set(np.asarray(meta["hull_id"])[vessel == label]) - {""}
            labels += [
                {"variant": variant, "vessel_label": label, "hulls": len(hulls), **_no_auc(row)}
                for row in rows
            ]
        share = np.asarray(chosen["ens"][0], dtype=np.float64)
        for tier in (*TIERS, "both"):
            rows = np.arange(len(y)) if tier == "both" else np.flatnonzero(tiers == tier)
            curve = controlled.calibration_curve(y[rows], share[rows])
            curve.insert(0, "tier", tier)
            curve.insert(0, "variant", variant)
            curves.append(curve)
            slope, intercept = controlled.calibration_line(y[rows], share[rows])
            fits = [
                controlled.calibration_line(y[rows], share[rows], w[rows])
                for w in pooled["weights"]
            ]
            slope_low, slope_high = uncertainty.percentile_interval([f[0] for f in fits])
            low, high = uncertainty.percentile_interval([f[1] for f in fits])
            lines.append(
                {
                    "variant": variant,
                    "tier": tier,
                    "n": int(rows.size),
                    "slope": slope,
                    "slope_low": slope_low,
                    "slope_high": slope_high,
                    "intercept": intercept,
                    "intercept_low": low,
                    "intercept_high": high,
                }
            )
    write_csv("controlled_by_bin.csv", pd.DataFrame(bins))
    write_csv("controlled_by_station.csv", pd.DataFrame(stations_rows))
    write_csv("controlled_by_label.csv", pd.DataFrame(labels))
    write_csv("calibration_curve.csv", pd.concat(curves, ignore_index=True))
    write_csv("calibration_line.csv", pd.DataFrame(lines))

    long, wide = _evaluate_sets("selection")
    twin = pd.read_csv(TWINS_EVAL / model_record()["candidate"] / "scores16.csv")
    twin = twin.rename(
        columns={"split": "tier", "one_minus_rmse": "twin_one_minus_rmse", "auc": "twin_auc"}
    )
    twin = cast(pd.DataFrame, twin[["variant", "tier", "twin_one_minus_rmse", "twin_auc"]])
    means = twin.groupby("variant", sort=False)[["twin_one_minus_rmse", "twin_auc"]].mean()
    mean_rows = cast(pd.DataFrame, means).reset_index().assign(tier="mean")
    twin = pd.concat([twin, mean_rows], ignore_index=True)
    write_csv("selection_sets_metrics.csv", long.merge(twin, on=["variant", "tier"], how="left"))
    write_csv("selection_sets_comparison.csv", wide.merge(twin, on=["variant", "tier"], how="left"))


def _no_auc(row: dict[str, Any]) -> dict[str, Any]:
    """A score row without the AUC columns (a share bin or a label holds one class)."""
    return {key: value for key, value in row.items() if not key.startswith("auc")}


# --- 3. real unaugmented windows ----------------------------------------------------------------

REAL_MEANS = ("share", "active_10", "active_30", "excess_db", "physics", "share_nn", "share_gbdt")


@functools.cache
def real_windows() -> np.ndarray:
    with np.load(REAL / "X.npz") as data:
        return data["X"]


@functools.cache
def real_frame() -> pd.DataFrame:
    """The evaluated real windows with predictions, proxies and descriptors."""
    frame = pd.read_parquet(REAL / "windows.parquet")
    source = arrays("real")
    frame["share"] = source["ens"]
    frame["share_nn"] = source["nn"]
    frame["share_gbdt"] = source["gbdt"]
    frame["score_nn"] = source["nn_score"]
    frame["physics"] = source["physics"]
    frame["level_baseline"] = source["level"]
    X = real_windows()
    frame["level_db"] = realdata.window_level_db(X)
    for name, values in realdata.window_features(X).items():
        frame[name] = values
    frame["excess_db"] = realdata.excess_db(frame["share"].to_numpy())
    for threshold in realdata.ACTIVITY_THRESHOLDS:
        column = f"active_{int(round(100 * threshold))}"
        frame[column] = (frame["share"].to_numpy() >= threshold).astype(np.float64)
    median = frame.groupby("site_id")["level_db"].transform("median")
    frame["level_rel_db"] = frame["level_db"] - median
    frame["weekday_index"] = [realdata.WEEKDAYS.index(day) for day in frame["weekday"]]
    return frame


def _station_rows(frame: pd.DataFrame, by: Sequence[str]) -> pd.DataFrame:
    table = realdata.mean_table(frame, by, REAL_MEANS, b=B, seed=SEED)
    level = realdata.quantile_table(frame, by, "level_db", 0.5, b=B, seed=SEED)
    keep = [*by, "level_db_q50", "level_db_q50_low", "level_db_q50_high"]
    table = table.merge(cast(pd.DataFrame, level[keep]), on=list(by))
    extra = frame.groupby(list(by), sort=True).agg(
        share_q50=("share", "median"),
        share_q90=("share", lambda v: float(np.quantile(v, 0.9))),
        first_day=("day", "min"),
        last_day=("day", "max"),
        recorders=("recorder", "nunique"),
        windows_with_missing_minutes=("n_missing_minutes", lambda v: int((v > 0).sum())),
    )
    return table.merge(extra.reset_index(), on=list(by))


MIN_DAYS_FOR_TIME_PROFILES = 14  # stations with fewer evaluated days get no time profile
HOURS_OF_A_DAY = 24


def _extreme_pair(cells: pd.DataFrame, key: str) -> dict[str, Any]:
    """The cells with the lowest and the highest mean share, and whether the interval of the
    highest lies wholly above the interval of the lowest."""
    low = cells.loc[cells["share"].idxmin()]
    high = cells.loc[cells["share"].idxmax()]
    return {
        f"{key}_lowest": low[key],
        f"{key}_lowest_share": float(low["share"]),
        f"{key}_lowest_share_low": float(low["share_low"]),
        f"{key}_lowest_share_high": float(low["share_high"]),
        f"{key}_highest": high[key],
        f"{key}_highest_share": float(high["share"]),
        f"{key}_highest_share_low": float(high["share_low"]),
        f"{key}_highest_share_high": float(high["share_high"]),
        f"{key}_extremes_apart": bool(high["share_low"] > low["share_high"]),
        f"{key}_extremes_reliable": bool(low["ci_reliable"]) and bool(high["ci_reliable"]),
    }


def _time_extremes(stations_table: pd.DataFrame, hours: pd.DataFrame, days: pd.DataFrame) -> None:
    """Lowest and highest hour and weekday of every station with a time profile.

    The two cells are picked after the means are known, so 'apart' overstates the evidence
    for a cycle; it tells whether all differences lie within the intervals or not.
    """
    overall = stations_table[stations_table["tier"] == "all"]
    profiled = overall[overall["n_days"] >= MIN_DAYS_FOR_TIME_PROFILES].sort_values("site_id")
    rows = []
    for station in profiled.to_dict("records"):
        site = station["site_id"]
        rows.append(
            {
                "site_id": int(site),
                "station": station["station"],
                "n_days": int(station["n_days"]),
                **_extreme_pair(cast(pd.DataFrame, hours[hours["site_id"] == site]), "hour"),
                **_extreme_pair(cast(pd.DataFrame, days[days["site_id"] == site]), "weekday"),
            }
        )
    extremes = pd.DataFrame(rows)
    write_csv("real_time_extremes.csv", extremes)
    sure = extremes[extremes["weekday_extremes_reliable"]]
    write_json(
        "real_time_summary.json",
        {
            "stations_with_a_time_profile": int(len(extremes)),
            "hours_compared": HOURS_OF_A_DAY,
            "stations_with_hour_extremes_apart": int(extremes["hour_extremes_apart"].sum()),
            "stations_with_reliable_hour_extremes": int(extremes["hour_extremes_reliable"].sum()),
            "stations_with_weekday_extremes_apart": int(extremes["weekday_extremes_apart"].sum()),
            "stations_with_reliable_weekday_extremes": int(len(sure)),
            "of_these_with_weekday_extremes_apart": int(sure["weekday_extremes_apart"].sum()),
        },
    )


def real_tables() -> None:
    frame = real_frame()
    by_tier = _station_rows(frame, ["site_id", "tier"])
    overall = _station_rows(frame, ["site_id"])
    overall.insert(1, "tier", "all")
    table = pd.concat([by_tier, overall], ignore_index=True)
    table.insert(1, "station", [station_name(site) for site in table["site_id"]])
    write_csv("real_by_station.csv", table.sort_values(["site_id", "tier"], kind="stable"))

    hours = realdata.mean_table(
        frame, ["site_id", "hour"], ["share", "active_10", "level_rel_db"], b=B, seed=SEED
    )
    write_csv("real_by_hour.csv", hours)
    days = realdata.mean_table(
        frame,
        ["site_id", "weekday_index", "weekday"],
        ["share", "active_10", "level_rel_db"],
        b=B,
        seed=SEED,
    )
    write_csv("real_by_weekday.csv", days)
    _time_extremes(table, hours, days)

    rows = []
    for tier in ("all", *realdata.EVALUATED_TIERS):
        part = frame if tier == "all" else frame[frame["tier"] == tier]
        share = part["share"].to_numpy()
        ranks = part[["share", "physics"]].rank()
        rows.append(
            {
                "tier": tier,
                "n_windows": int(len(part)),
                "n_stations": int(part["site_id"].nunique()),
                "n_station_days": int(part.groupby("site_id")["day"].nunique().sum()),
                "share_mean": float(share.mean()),
                **{
                    f"share_q{q:02d}": float(np.quantile(share, q / 100))
                    for q in (5, 25, 50, 75, 95)
                },
                "active_10": float((share >= 0.1).mean()),
                "active_30": float((share >= 0.3).mean()),
                "windows_with_missing_minutes": float((part["n_missing_minutes"] > 0).mean()),
                "rank_correlation_with_excess_energy": float(ranks["share"].corr(ranks["physics"])),
                "mean_member_gap": float(np.abs(part["share_nn"] - part["share_gbdt"]).mean()),
            }
        )
    write_csv("real_sample_summary.csv", pd.DataFrame(rows))

    identifiers = frame[
        [
            "tier",
            "site_id",
            "recorder",
            "t0",
            "n_valid_minutes",
            "index_row",
            "day",
            "hour",
            "weekday",
            "share",
            "share_nn",
            "share_gbdt",
            "physics",
            "level_db",
        ]
    ].copy()
    identifiers["t0"] = pd.to_datetime(identifiers["t0"]).dt.strftime("%Y-%m-%dT%H:%M:%S")
    write_csv("heldout_windows_real.csv", identifiers.rename(columns={"t0": "start_export_clock"}))


# --- 4. case studies ----------------------------------------------------------------------------


def _percentile(values: np.ndarray, value: float) -> float:
    return float(100.0 * np.mean(np.asarray(values) <= value))


def case_tables() -> None:
    frame = real_frame()
    cases = realdata.select_cases(frame)
    contributions = arrays("real")["nn_contrib"]
    X = real_windows()
    rows, cells = [], []
    for case in cases.to_dict("records"):
        row = frame.iloc[int(case["row"])]
        same = frame[frame["site_id"] == row["site_id"]]
        rows.append(
            {
                "case": case["case"],
                "kind": case["kind"],
                "source": "real window, nothing added",
                "rule": case["rule"],
                "tier": TIER_LABELS[str(row["tier"])],
                "site_id": int(row["site_id"]),
                "station": station_name(int(row["site_id"])),
                "recorder": str(row["recorder"]),
                "start_export_clock": pd.Timestamp(row["t0"]).strftime("%Y-%m-%dT%H:%M:%S"),
                "valid_minutes": int(row["n_valid_minutes"]),
                "share": float(row["share"]),
                "share_nn": float(row["share_nn"]),
                "share_gbdt": float(row["share_gbdt"]),
                "excess_energy": float(row["physics"]),
                "true_share": float("nan"),
                "level_db": float(row["level_db"]),
                "peak_prominence_db": float(row["peak_prominence_db"]),
                "hf_burst_db": float(row["hf_burst_db"]),
                "share_percentile_in_station": _percentile(same["share"].to_numpy(), row["share"]),
                "level_percentile_in_station": _percentile(
                    same["level_db"].to_numpy(), row["level_db"]
                ),
                "vessel_label": "",
                "trajectory": "",
                "cpa_offset_min": float("nan"),
                "cpa_outside_window_min": float("nan"),
            }
        )
        cells.append(
            _case_cells(case["case"], X[int(case["row"])], contributions[int(case["row"])])
        )

    windows = controlled_frame(MODEL_VARIANT)
    position = controlled.largest_miss(windows["true_share"], windows["share"])
    miss = windows.iloc[position]
    tier, worst = str(miss["tier"]), int(miss["row"])
    data = fresh_set(MODEL_VARIANT, tier)
    features = realdata.window_features(data.X[worst : worst + 1])
    rows.append(
        {
            "case": "controlled_miss",
            "kind": "failure",
            "source": f"controlled set {MODEL_VARIANT}/{tier} (known addition)",
            "rule": CONTROLLED_CASE_RULE,
            "tier": TIER_LABELS[f"heldout_{tier}"],
            "site_id": int(miss["site_id"]),
            "station": station_name(int(miss["site_id"])),
            "recorder": str(miss["recorder"]),
            "start_export_clock": str(miss["start_export_clock"]),
            "valid_minutes": int(np.isfinite(data.X[worst]).any(axis=1).sum()),
            "share": float(miss["share"]),
            "share_nn": float(miss["share_nn"]),
            "share_gbdt": float(miss["share_gbdt"]),
            "excess_energy": float(miss["excess_energy"]),
            "true_share": float(miss["true_share"]),
            "level_db": float(realdata.window_level_db(data.X[worst : worst + 1])[0]),
            "peak_prominence_db": float(features["peak_prominence_db"][0]),
            "hf_burst_db": float(features["hf_burst_db"][0]),
            "share_percentile_in_station": float("nan"),
            "level_percentile_in_station": float("nan"),
            "vessel_label": str(miss["vessel_label"]),
            "trajectory": str(miss["trajectory"]),
            "cpa_offset_min": float(miss["cpa_offset_min"]),
            "cpa_outside_window_min": _outside_window(float(miss["cpa_offset_min"])),
        }
    )
    predicted = arrays("interpret")[f"nn_contrib__{tier}"][worst]
    cells.append(
        _case_cells(
            "controlled_miss",
            data.X[worst],
            predicted,
            interpret.true_cell_contributions(_one(data, worst))[0],
        )
    )
    table = pd.DataFrame(rows)
    table.insert(0, "number", np.arange(1, len(table) + 1))
    write_csv("case_studies.csv", table)
    write_csv("case_windows.csv", pd.concat(cells, ignore_index=True))

    largest = []
    for name in TIERS:
        part = cast(pd.DataFrame, windows[windows["tier"] == name]).reset_index(drop=True)
        chosen = controlled.largest_errors(part["true_share"], part["share"], LARGEST_ERRORS)
        top = part.iloc[chosen].copy()
        top.insert(1, "rank", np.arange(1, len(top) + 1))
        largest.append(top)
    errors = pd.concat(largest, ignore_index=True).drop(columns=["row"])
    errors["tier"] = errors["tier"].map(lambda name: TIER_LABELS[f"heldout_{name}"])
    errors.insert(3, "station", [station_name(int(site)) for site in errors["site_id"]])
    write_csv("controlled_largest_errors.csv", errors)

    summary = []
    for name in (*TIERS, "both"):
        part = windows if name == "both" else windows[windows["tier"] == name]
        quiet = part[~part["added"]]
        share = quiet["share"].to_numpy(np.float64)
        top = part.iloc[
            controlled.largest_errors(part["true_share"], part["share"], LARGEST_ERRORS)
        ]
        summary.append(
            {
                "tier": "both" if name == "both" else TIER_LABELS[f"heldout_{name}"],
                "n_windows": int(len(part)),
                "n_without_addition": int(len(quiet)),
                "mean_predicted_share": float(share.mean()),
                "rmse": float(np.sqrt(np.mean(share**2))),
                **{
                    f"predicted_at_least_{int(round(100 * level))}": float((share >= level).mean())
                    for level in NO_ADDITION_LEVELS
                },
                "largest_predicted_share": float(share.max()),
                "largest_errors_listed": int(len(top)),
                "largest_errors_without_addition": int((~top["added"]).sum()),
            }
        )
    write_csv("controlled_no_addition.csv", pd.DataFrame(summary))


def _outside_window(cpa_offset_min: float) -> float:
    """Minutes between a closest point of approach and the window (0 inside it, NaN unknown)."""
    if not np.isfinite(cpa_offset_min):
        return float("nan")
    return float(max(-cpa_offset_min, cpa_offset_min - realdata.FULL_WINDOW, 0.0))


CONTROLLED_CASE_RULE = (
    "window of the two controlled sets of the model's own variant whose true share exceeds "
    "the predicted share most (a missed addition)"
)
LARGEST_ERRORS = 10  # windows listed per controlled set
NO_ADDITION_LEVELS = (0.1, 0.3, 0.5)


def controlled_frame(variant: str) -> pd.DataFrame:
    """The windows of the two fresh controlled sets of a variant with truth and predictions."""
    source = arrays("controlled")
    parts = []
    for tier in TIERS:
        data = fresh_set(variant, tier)
        key = f"{variant}__{tier}"
        meta = data.meta
        start = pd.to_datetime(meta["t0_ms"].to_numpy(np.int64), unit="ms")
        parts.append(
            pd.DataFrame(
                {
                    "tier": tier,
                    "row": np.arange(len(meta)),
                    "site_id": meta["site_id"].to_numpy(np.int64),
                    "recorder": meta["recorder"].astype(str).to_numpy(),
                    "start_export_clock": start.strftime("%Y-%m-%dT%H:%M:%S"),
                    "added": np.asarray(data.y_added).astype(bool),
                    "vessel_label": meta["label"].fillna("").astype(str).to_numpy(),
                    "hull_id": meta["hull_id"].fillna("").astype(str).to_numpy(),
                    "trajectory": meta["trajectory"].fillna("").astype(str).to_numpy(),
                    "cpa_offset_min": meta["cpa_offset_min"].to_numpy(np.float64),
                    "true_share": np.asarray(data.y_share, dtype=np.float64),
                    "share": np.asarray(source[f"{key}__ens"], dtype=np.float64),
                    "share_nn": np.asarray(source[f"{key}__nn"], dtype=np.float64),
                    "share_gbdt": np.asarray(source[f"{key}__gbdt"], dtype=np.float64),
                    "excess_energy": np.asarray(source[f"{key}__physics"], dtype=np.float64),
                }
            )
        )
    frame = pd.concat(parts, ignore_index=True)
    frame["error"] = frame["share"] - frame["true_share"]
    return frame


def _one(data: controlled.ControlledSet, row: int) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        X=data.X[row : row + 1],
        background_db=data.background_db[row : row + 1],
        added=data.added[row : row + 1],
    )


def _case_cells(
    case: str, X: np.ndarray, predicted: np.ndarray, true: np.ndarray | None = None
) -> pd.DataFrame:
    """The 15 x 25 cells of a case: level, the network member's contribution and, for a
    controlled window, the true contribution."""
    minute, band = np.meshgrid(np.arange(1, 16), np.arange(25), indexing="ij")
    frame = pd.DataFrame(
        {
            "case": case,
            "minute": minute.ravel(),
            "band_hz": np.round(BAND_CENTRES_HZ[band.ravel()], 1),
            "level_db": np.asarray(X, dtype=np.float64).ravel(),
            "nn_contribution": np.asarray(predicted, dtype=np.float64).ravel(),
        }
    )
    frame["true_contribution"] = np.nan if true is None else np.asarray(true).ravel()
    return frame


# --- 5. controls: ablations and the probe -------------------------------------------------------


def _probe_rows(
    source: Mapping[str, np.ndarray],
    conditions: Sequence[str],
    models: Mapping[str, str],
    splits: Sequence[str],
) -> pd.DataFrame:
    rows = []
    for condition in conditions:
        for split in splits:
            key = f"{condition}__{split}"
            y = np.asarray(source[f"{key}__y_share"], dtype=np.float64)
            added = np.asarray(source[f"{key}__y_added"]).astype(bool)
            valid = np.isfinite(y)
            for name, label in models.items():
                share = np.asarray(source[f"{key}__{name}"], dtype=np.float64)
                score = source.get(f"{key}__{name}_score", share)
                rows.append(
                    {
                        "condition": condition,
                        "model": label,
                        "split": split,
                        "n": int(valid.sum()),
                        "one_minus_rmse": 1.0 - ev.rmse(y[valid], share[valid]),
                        "auc": ev.roc_auc(added[valid], np.asarray(score)[valid]),
                        "mean_prediction_added": float(share[valid & added].mean()),
                        "mean_prediction_not_added": float(share[valid & ~added].mean()),
                        "mean_target": float(y[valid].mean()),
                        "best_constant": 1.0 - float(np.std(y[valid])),
                    }
                )
    return pd.DataFrame(rows)


def _probe_mean(table: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "one_minus_rmse",
        "auc",
        "mean_prediction_added",
        "mean_prediction_not_added",
        "mean_target",
        "best_constant",
    ]
    grouped = table.groupby(["condition", "model"], sort=False)[columns].mean().reset_index()
    grouped.insert(2, "n", table.groupby(["condition", "model"], sort=False)["n"].sum().to_numpy())
    return grouped


def twin_labels() -> dict[str, str]:
    described = json.loads((TWINS / "SOURCES.json").read_text())
    labels = {}
    for name, record in described.items():
        if "family" not in record:
            continue
        variant = "+".join(record["variants"])
        who = f"twin of {name.split('-')[0]}" if name.startswith("c") else "not a candidate"
        labels[name] = f"{who} ({record['family']}, {variant})"
    return labels


HELDOUT_MODELS = {
    "ens": MODELS["ens"],
    "nn": MODELS["nn"],
    "gbdt": MODELS["gbdt"],
    "physics": MODELS["physics"],
    "level": MODELS["level"],
}


def _heldout_mean(source: Mapping[str, np.ndarray], table: pd.DataFrame) -> pd.DataFrame:
    """Mean of the two fresh sets per condition and model, with intervals of the mean."""
    mean = _probe_mean(table)
    # the resamples of controlled_metrics.csv: one set of cluster weights per controlled set
    weights = {tier: _set_weights(fresh_set(MODEL_VARIANT, tier).meta) for tier in TIERS}
    length = min(len(own) for own in weights.values())
    bounds: dict[str, list[float]] = {"ci_low": [], "ci_high": [], "auc_low": [], "auc_high": []}
    for row in mean.to_dict("records"):
        name = next(key for key, label in HELDOUT_MODELS.items() if label == row["model"])
        draws = []
        for tier in TIERS:
            key = f"{row['condition']}__{tier}"
            y = np.asarray(source[f"{key}__y_share"], dtype=np.float64)
            added = np.asarray(source[f"{key}__y_added"]).astype(bool)
            share = np.asarray(source[f"{key}__{name}"], dtype=np.float64)
            score = np.asarray(source.get(f"{key}__{name}_score", share), dtype=np.float64)
            own = _draws(y, added, share, score, weights[tier])
            draws.append({metric: values[:length] for metric, values in own.items()})
        low, high = uncertainty.percentile_interval(
            np.mean([d["one_minus_rmse"] for d in draws], axis=0)
        )
        auc_low, auc_high = uncertainty.percentile_interval(
            np.mean([d["auc"] for d in draws], axis=0)
        )
        for key, value in zip(bounds, (low, high, auc_low, auc_high), strict=True):
            bounds[key].append(value)
    position = list(mean.columns).index("one_minus_rmse") + 1
    mean.insert(position, "ci_low", bounds["ci_low"])
    mean.insert(position + 1, "ci_high", bounds["ci_high"])
    position = list(mean.columns).index("auc") + 1
    mean.insert(position, "auc_low", bounds["auc_low"])
    mean.insert(position + 1, "auc_high", bounds["auc_high"])
    return mean


def control_tables() -> None:
    source = arrays("ablations")
    table = _probe_rows(source, perturb.ABLATIONS, HELDOUT_MODELS, TIERS)
    write_csv("ablations.csv", table)
    write_csv("ablations_mean.csv", _heldout_mean(source, table))

    source = arrays("probe_heldout")
    table = _probe_rows(source, perturb.PROBE_CONDITIONS, HELDOUT_MODELS, TIERS)
    write_csv("contrast_probe_heldout.csv", table)
    write_csv("contrast_probe_heldout_mean.csv", _heldout_mean(source, table))
    table = _probe_rows(arrays("probe_twins"), perturb.PROBE_CONDITIONS, twin_labels(), TIERS)
    table.insert(2, "variant", MODEL_VARIANT)
    write_csv("contrast_probe.csv", table)
    write_csv("contrast_probe_mean.csv", _probe_mean(table))


# --- 6. site-level relative activity ------------------------------------------------------------


def site_tables() -> None:
    frame = real_frame()
    by_station = pd.read_csv(RESULTS / "real_by_station.csv")
    overall = by_station[by_station["tier"] == "all"].drop(columns=["tier"])
    design = pd.read_csv(RESULTS / "holdout_design.csv")[["site_id", "status"]]
    places = stations()[
        [
            "site_id",
            "latitude_candidate",
            "longitude_candidate",
            "latitude_alternative",
            "longitude_alternative",
            "coordinate_status",
            "acoustic_timezone_status",
        ]
    ]
    tiers = frame.groupby("site_id")["tier"].agg(
        lambda v: "; ".join(
            f"{TIER_LABELS[name]} {int((v == name).sum())}"
            for name in realdata.EVALUATED_TIERS
            if (v == name).any()
        )
    )
    table = overall.merge(design, on="site_id").merge(places, on="site_id")
    table["windows_by_tier"] = table["site_id"].map(tiers)
    write_csv("site_map.csv", table)

    coverage = frame.groupby(["site_id", "recorder", "tier"], sort=True).agg(
        n_windows=("share", "size"),
        n_days=("day", "nunique"),
        first_day=("day", "min"),
        last_day=("day", "max"),
        complete_windows=("n_missing_minutes", lambda v: int((v == 0).sum())),
    )
    coverage = coverage.reset_index()
    coverage.insert(1, "station", [station_name(site) for site in coverage["site_id"]])
    coverage["tier"] = coverage["tier"].map(TIER_LABELS)
    write_csv("site_coverage.csv", coverage)


# --- 7. interpretability ------------------------------------------------------------------------


def interpret_tables() -> None:
    source = arrays("interpret")
    predicted, true, added = [], [], []
    for tier in TIERS:
        data = fresh_set(MODEL_VARIANT, tier)
        predicted.append(source[f"nn_contrib__{tier}"].astype(np.float64))
        true.append(interpret.true_cell_contributions(data))
        added.append(data.y_added.astype(bool))
    predicted, true = np.concatenate(predicted), np.concatenate(true)
    keep = np.concatenate(added)
    band_pred, minute_pred = interpret.profiles(predicted[keep])
    band_true, minute_true = interpret.profiles(true[keep])
    rows = []
    for kind, labels, own, truth in (
        ("band", [f"{hz:.1f}" for hz in BAND_CENTRES_HZ], band_pred, band_true),
        ("minute", [str(m) for m in range(1, 16)], minute_pred, minute_true),
        (
            "band group",
            [name for name, _ in interpret.BAND_GROUPS],
            interpret.band_group_sums(band_pred),
            interpret.band_group_sums(band_true),
        ),
    ):
        for index, label in enumerate(labels):
            rows.append(
                {
                    "kind": kind,
                    "index": index + 1,
                    "label": label,
                    "mean_predicted_contribution": float(own[:, index].mean()),
                    "mean_true_contribution": float(truth[:, index].mean()),
                    "correlation_across_windows": float(
                        np.corrcoef(own[:, index], truth[:, index])[0, 1]
                    ),
                }
            )
    write_csv("interpret_band_minute.csv", pd.DataFrame(rows))
    flat_pred = predicted[keep].reshape(int(keep.sum()), -1)
    flat_true = true[keep].reshape(int(keep.sum()), -1)
    centred_pred = flat_pred - flat_pred.mean(axis=1, keepdims=True)
    centred_true = flat_true - flat_true.mean(axis=1, keepdims=True)
    denominator = np.sqrt((centred_pred**2).sum(axis=1) * (centred_true**2).sum(axis=1))
    cell_corr = np.divide(
        (centred_pred * centred_true).sum(axis=1),
        denominator,
        out=np.full(denominator.size, np.nan),
        where=denominator > 0,
    )
    write_json(
        "interpret_summary.json",
        {
            "variant": MODEL_VARIANT,
            "windows_with_an_addition": int(keep.sum()),
            "median_cell_map_correlation": float(np.nanmedian(cell_corr)),
            "mean_cell_map_correlation": float(np.nanmean(cell_corr)),
            "share_of_windows_with_correlation_above_half": float(np.nanmean(cell_corr > 0.5)),
        },
    )

    frame = real_frame()
    contributions = arrays("real")["nn_contrib"].astype(np.float64)
    band, _ = interpret.profiles(contributions)
    groups = interpret.band_group_sums(band)
    active = frame["share_nn"].to_numpy() >= realdata.ACTIVITY_THRESHOLDS[0]
    rows = []
    for site in sorted(set(frame["site_id"])):
        inside = (frame["site_id"].to_numpy() == site) & active
        total = groups[inside].sum(axis=1, keepdims=True)
        parts = np.divide(groups[inside], total, out=np.zeros_like(groups[inside]), where=total > 0)
        for index, (name, _) in enumerate(interpret.BAND_GROUPS):
            rows.append(
                {
                    "site_id": int(site),
                    "station": station_name(int(site)),
                    "band_group": name,
                    "n_windows": int(inside.sum()),
                    "mean_part_of_network_share": float(parts[:, index].mean())
                    if inside.any()
                    else float("nan"),
                }
            )
    write_csv("interpret_real_band_groups.csv", pd.DataFrame(rows))

    occlusion = arrays("occlusion")
    reference = arrays("controlled")
    pooled = _pooled(MODEL_VARIANT)
    tiers = np.asarray(pooled["meta"]["tier"])
    rows = []
    for name in interpret.occlusion_keeps():
        row: dict[str, Any] = {"occlusion": name}
        for model in ("ens", "nn", "gbdt"):
            squared, base, weights = [], [], []
            for tier in TIERS:
                key = f"{name}__{tier}"
                y = np.asarray(occlusion[f"{key}__y_share"], dtype=np.float64)
                share = np.asarray(occlusion[f"{key}__{model}"], dtype=np.float64)
                data = fresh_set(MODEL_VARIANT, tier)
                plain = np.asarray(reference[f"{MODEL_VARIANT}__{tier}__{model}"], dtype=np.float64)
                squared.append((y - share) ** 2)
                base.append((data.y_share - plain) ** 2)
                weights.append(pooled["weights"][:, tiers == tier])
            squared, base = np.concatenate(squared), np.concatenate(base)
            weight = np.concatenate(weights, axis=1)
            valid = np.isfinite(squared)
            total = weight[:, valid].sum(axis=1)
            draws = np.sqrt(weight[:, valid] @ squared[valid] / total) - np.sqrt(
                weight[:, valid] @ base[valid] / total
            )
            low, high = uncertainty.percentile_interval(draws)
            label = MODELS[model].replace(" ", "_").replace("-", "_")
            row["n"] = int(valid.sum())
            row[f"{label}_rmse"] = float(np.sqrt(squared[valid].mean()))
            row[f"{label}_rmse_unoccluded"] = float(np.sqrt(base[valid].mean()))
            row[f"{label}_rmse_increase"] = row[f"{label}_rmse"] - row[f"{label}_rmse_unoccluded"]
            row[f"{label}_rmse_increase_low"] = low
            row[f"{label}_rmse_increase_high"] = high
        rows.append(row)
    write_csv("interpret_occlusion.csv", pd.DataFrame(rows))

    groups = pd.read_csv(PREDICTIONS / "interpret_gbdt_groups.csv")
    mean = groups.groupby("group", sort=False).agg(
        n_features=("n_features", "first"),
        base_rmse=("base_rmse", "mean"),
        rmse_increase=("rmse_increase", "mean"),
        rmse_increase_period=("rmse_increase", "first"),
        rmse_increase_station=("rmse_increase", "last"),
    )
    write_csv("interpret_gbdt_groups.csv", mean.reset_index())


# --- 8. public scores against our validation ----------------------------------------------------


def _card(cid: str) -> dict[str, Any]:
    return yaml.safe_load((ROOT / "candidates" / cid / "card.yaml").read_text(encoding="utf-8"))


def twin_validation() -> pd.DataFrame:
    """Twin scores of every candidate with a stored evaluation: per variant, the mean of the
    period and station sets."""
    rows = []
    for folder in sorted(TWINS_EVAL.iterdir()):
        scores = pd.read_csv(folder / "scores16.csv")
        row: dict[str, Any] = {"cid": folder.name}
        for variant, part in scores.groupby("variant", sort=False):
            row[f"{variant}_one_minus_rmse"] = float(part["one_minus_rmse"].mean())
            row[f"{variant}_auc"] = float(part["auc"].mean())
        in_a = scores[scores["variant"].isin(SET_A)]
        in_b = scores[scores["variant"].isin(SET_B)]
        row["set_a_mean_one_minus_rmse"] = float(in_a["one_minus_rmse"].mean())
        row["set_b_mean_one_minus_rmse"] = float(in_b["one_minus_rmse"].mean())
        row["all_sets_mean_one_minus_rmse"] = float(scores["one_minus_rmse"].mean())
        row["min_auc_over_sets"] = float(scores["auc"].min())
        rows.append(row)
    return pd.DataFrame(rows)


_SHARE_ARGUMENT = re.compile(r"--share\s+([0-9]*\.?[0-9]+)")


def constant_share(card: Mapping[str, Any]) -> float:
    """Share that a constant candidate submits, read from the command recorded on its card."""
    found = _SHARE_ARGUMENT.search(str(card.get("infer_cmd", "")))
    if found is None:
        raise ValueError(f"the card of {card.get('cid')} records no --share value")
    return float(found.group(1))


def _constant_validation(cid: str) -> dict[str, Any]:
    """Scores of a constant candidate on the frozen sets (its share comes from its card)."""
    value = constant_share(_card(cid))
    source = arrays("selection")
    row: dict[str, Any] = {"cid": cid}
    scores = {}
    for variant in variants():
        own = [1.0 - ev.rmse(source[f"{variant}__{tier}__y_share"], value) for tier in TIERS]
        scores[variant] = float(np.mean(own))
        row[f"{variant}_one_minus_rmse"] = scores[variant]
        row[f"{variant}_auc"] = 0.5
    row["set_a_mean_one_minus_rmse"] = float(np.mean([scores[v] for v in SET_A]))
    row["set_b_mean_one_minus_rmse"] = float(np.mean([scores[v] for v in SET_B]))
    row["all_sets_mean_one_minus_rmse"] = float(np.mean(list(scores.values())))
    row["min_auc_over_sets"] = 0.5
    return row


def _pairs(validation: np.ndarray, public: np.ndarray) -> dict[str, int]:
    concordant = discordant = ties = 0
    for i in range(len(public)):
        for j in range(i + 1, len(public)):
            product = (validation[i] - validation[j]) * (public[i] - public[j])
            concordant += product > 0
            discordant += product < 0
            ties += product == 0
    return {
        "pairs": int(concordant + discordant + ties),
        "concordant": int(concordant),
        "discordant": int(discordant),
        "ties": int(ties),
    }


def public_tables() -> None:
    uploads = pd.read_csv(RESULTS / "public_scores.csv")
    twins = twin_validation()
    write_csv("twin_validation.csv", twins)
    rows = []
    for upload in uploads.to_dict("records"):
        cid = upload["cid"]
        card = _card(cid)
        if card.get("family") == "constant":
            validation = _constant_validation(cid)
        else:
            found = twins[twins["cid"] == cid]
            validation = found.iloc[0].to_dict() if len(found) else {"cid": cid}
        row = {
            "cid": cid,
            "family": card.get("family"),
            "variant_ids": "+".join(card.get("variant_ids") or []) or "none",
            "decision": card.get("decision", ""),
            "upload_date_utc": upload["date_utc"],
        }
        for variant in VALIDATION_VARIANTS:
            row[f"validation_{variant}_one_minus_rmse"] = validation.get(
                f"{variant}_one_minus_rmse"
            )
            row[f"validation_{variant}_auc"] = validation.get(f"{variant}_auc")
        row["validation_set_a_mean_one_minus_rmse"] = validation.get("set_a_mean_one_minus_rmse")
        row["public_one_minus_rmse"] = upload["public_one_minus_rmse"]
        row["public_auc"] = upload["public_auc"]
        row["benchmark"] = BENCHMARK
        row["public_minus_benchmark"] = upload["public_one_minus_rmse"] - BENCHMARK
        gap = validation.get(f"{SELECTION_VARIANT}_one_minus_rmse")
        row["validation_minus_public"] = (
            float(gap) - upload["public_one_minus_rmse"] if gap is not None else float("nan")
        )
        rows.append(row)
    table = pd.DataFrame(rows)
    write_csv("public_vs_validation.csv", table)

    models = table[table["family"] != "constant"]
    public = models["public_one_minus_rmse"].to_numpy(np.float64)
    agreement = []
    columns = {f"validation_{v}_one_minus_rmse": v for v in VALIDATION_VARIANTS}
    columns["validation_set_a_mean_one_minus_rmse"] = "mean of set A (12 sets)"
    for column, label in columns.items():
        values = models[column].to_numpy(np.float64)
        keep = np.isfinite(values)
        agreement.append(
            {
                "validation_column": label,
                "candidates": int(keep.sum()),
                **_pairs(values[keep], public[keep]),
            }
        )
    write_csv("rank_agreement.csv", pd.DataFrame(agreement))
    write_csv("gap_explanations.csv", _gap_explanations(table))
    sources = json.loads((RESULTS / "sources.json").read_text())
    selection = f"validation_{SELECTION_VARIANT}_one_minus_rmse"
    best = models.sort_values("public_one_minus_rmse").iloc[-1] if len(models) else None
    constants = table[table["family"] == "constant"]
    constant: dict[str, Any] = {}
    if len(constants):
        row = constants.iloc[0]
        own = float(row["public_one_minus_rmse"])
        constant = {
            "constant_candidate": str(row["cid"]),
            "constant_share": constant_share(_card(str(row["cid"]))),
            "constant_public": own,
            "constant_public_auc": float(row["public_auc"]),
            "constant_validation": float(row[selection]),
            "constant_minus_benchmark": own - BENCHMARK,
            "models_above_constant": int((models["public_one_minus_rmse"] > own).sum()),
            "models_with_a_validation_below_constant": int(
                (
                    models[[f"validation_{v}_one_minus_rmse" for v in VALIDATION_VARIANTS]].min(
                        axis=1
                    )
                    < own
                ).sum()
            ),
            "best_model_minus_constant": float(models["public_one_minus_rmse"].max()) - own,
        }
    write_json(
        "public_summary.json",
        {
            "benchmark": BENCHMARK,
            **constant,
            "uploaded": int(len(table)),
            "uploaded_models": int(len(models)),
            "uploaded_constants": int(len(table) - len(models)),
            "models_above_benchmark": int((models["public_one_minus_rmse"] > BENCHMARK).sum()),
            "public_min": float(models["public_one_minus_rmse"].min()),
            "public_max": float(models["public_one_minus_rmse"].max()),
            "public_best_candidate": str(best["cid"]) if best is not None else "",
            "public_auc_min": float(models["public_auc"].min()),
            "public_auc_max": float(models["public_auc"].max()),
            "validation_min": float(models[selection].min()),
            "validation_max": float(models[selection].max()),
            "validation_auc_min": float(models[f"validation_{SELECTION_VARIANT}_auc"].min()),
            "validation_auc_max": float(models[f"validation_{SELECTION_VARIANT}_auc"].max()),
            "smallest_gap": float(models["validation_minus_public"].min()),
            "largest_gap": float(models["validation_minus_public"].max()),
            "candidates_without_upload_line": sources["candidates_without_upload_line"],
            "write_up_model_uploaded": model_record()["candidate"] in set(table["cid"]),
        },
    )


RULED_OUT_AUC = 0.75  # an explanation is ruled out when every twin keeps at least this AUC


def _gap_explanations(table: pd.DataFrame) -> pd.DataFrame:
    """What was checked as a cause of the gap between our validation and the public score."""
    probe = pd.read_csv(RESULTS / "contrast_probe_mean.csv")
    twins = probe[probe["model"].str.startswith("twin of")]

    def span(condition: str, column: str, family: str = "") -> tuple[float, float]:
        """Lowest and highest value over the twins (of single models of one family)."""
        own = twins[twins["condition"] == condition]
        if family:  # " (nn-" leaves out an ensemble, whose label reads "(ensemble(nn-..."
            own = own[own["model"].str.contains(f" ({family}", regex=False)]
        return float(own[column].min()), float(own[column].max())

    def status(low: float) -> str:
        return "ruled out" if low >= RULED_OUT_AUC else "not sufficient on its own"

    on_b = table[table["variant_ids"].isin(SET_B)]
    before = table[(table["family"] != "constant") & ~table["variant_ids"].isin(SET_B)]
    shuffle = span("minute_shuffle", "auc")
    jitter = span("bg_minute_jitter_6", "auc")
    jitter_trees = span("bg_minute_jitter_6", "auc", "gbdt-")
    jitter_networks = span("bg_minute_jitter_6", "auc", "nn-")
    networks = table[table["family"].str.startswith("nn-")]
    flat = span("flat_matched_addition", "auc")
    flat_score = span("flat_matched_addition", "one_minus_rmse")
    constant = float(
        twins.loc[twins["condition"] == "flat_matched_addition", "best_constant"].max()
    )
    rows = [
        {
            "explanation": "Reading or writing of the scored file, matching of the IDs",
            "status": "ruled out",
            "evidence": "validation windows written in the layout of the scored file went "
            "through the inference path and gave the same predictions and the same score",
            "source": "ledger log of 2026-12-08; stage S2.1",
            "value_low": float("nan"),
            "value_high": float("nan"),
            "value_name": "",
        },
        {
            "explanation": "Level offsets, frequency-dependent sensitivity, missing cells and "
            "spliced windows",
            "status": "ruled out",
            "evidence": "the stress battery of stage S2 round 2 lowered the twins' scores but "
            "left their AUC high",
            "source": "reports/s2_r2.md; DECISIONS D-023",
            "value_low": float("nan"),
            "value_high": float("nan"),
            "value_name": "",
        },
        {
            "explanation": "A channel that shapes the added spectrum towards the background "
            "(hypothesis of set B, DECISIONS D-102)",
            "status": "ruled out as the main cause",
            "evidence": "candidates trained on set B scored no higher on the public board than "
            "the best candidate before them, with a public AUC still near one half",
            "source": "public_vs_validation.csv; d102_outcome.csv",
            "value_low": float(on_b["public_one_minus_rmse"].min()) if len(on_b) else float("nan"),
            "value_high": float(on_b["public_one_minus_rmse"].max()) if len(on_b) else float("nan"),
            "value_name": "public 1 - RMSE of the candidates trained on set B "
            f"(best earlier candidate {before['public_one_minus_rmse'].max():.9f})"
            if len(before)
            else "",
        },
        {
            "explanation": "Order of the minutes inside the window",
            "status": status(shuffle[0]),
            "evidence": "with the minutes shuffled every twin still separates windows with an "
            "addition",
            "source": "contrast_probe_mean.csv (minute_shuffle)",
            "value_low": shuffle[0],
            "value_high": shuffle[1],
            "value_name": "AUC of the twins",
        },
        {
            "explanation": "Background that fluctuates from minute to minute",
            "status": status(jitter[0]),
            "evidence": "a 6 dB minute-to-minute jitter of the background brings the twins of "
            f"the tree models to an AUC of {jitter_trees[0]:.3f} to {jitter_trees[1]:.3f}, but "
            f"the twins of the network models keep an AUC of {jitter_networks[0]:.3f} to "
            f"{jitter_networks[1]:.3f}, while the uploaded network candidates have a public AUC "
            f"of {networks['public_auc'].min():.3f} to {networks['public_auc'].max():.3f}; a "
            "fluctuating background alone does not explain the network candidates",
            "source": "contrast_probe_mean.csv (bg_minute_jitter_6)",
            "value_low": jitter[0],
            "value_high": jitter[1],
            "value_name": "AUC of the twins",
        },
        {
            "explanation": "Additions that leave no contrast inside the window: constant over "
            "the 15 minutes and shaped like the background spectrum",
            "status": "reproduces the symptom on our validation; untested hypothesis",
            "evidence": "under this perturbation every twin has an AUC near or below one half "
            "and a "
            f"1 - RMSE between {flat_score[0]:.4f} and {flat_score[1]:.4f}, below the best "
            f"constant of the perturbed sets ({constant:.4f}); whether the scored additions are "
            "of this kind is unknown, since the scored windows are not inspected and no frozen "
            "variant covers the case (DECISIONS D-105)",
            "source": "contrast_probe_mean.csv (flat_matched_addition)",
            "value_low": flat[0],
            "value_high": flat[1],
            "value_name": "AUC of the twins",
        },
    ]
    return pd.DataFrame(rows)


# --- 9. plan change PC1 -------------------------------------------------------------------------


def pc1_tables() -> None:
    uploads = pd.read_csv(RESULTS / "public_scores.csv")
    twins = pd.read_csv(RESULTS / "twin_validation.csv")
    rows = []
    for cid in twins["cid"]:
        card = _card(cid)
        upload = uploads[uploads["cid"] == cid]
        twin = twins[twins["cid"] == cid].iloc[0]
        trained_on = "+".join(card.get("variant_ids") or [])
        rows.append(
            {
                "cid": cid,
                "family": card.get("family"),
                "trained_on": trained_on,
                "uses_set_b": bool(set(card.get("variant_ids") or []) & set(SET_B)),
                "declared_after_pc1": int(cid[1:3]) >= 5,
                **{
                    f"twin_{v}_one_minus_rmse": float(twin[f"{v}_one_minus_rmse"])
                    for v in VALIDATION_VARIANTS
                },
                **{f"twin_{v}_auc": float(twin[f"{v}_auc"]) for v in VALIDATION_VARIANTS},
                "public_one_minus_rmse": float(upload["public_one_minus_rmse"].iloc[0])
                if len(upload)
                else float("nan"),
                "public_auc": float(upload["public_auc"].iloc[0]) if len(upload) else float("nan"),
            }
        )
    write_csv("d102_outcome.csv", pd.DataFrame(rows))


# --- constants ----------------------------------------------------------------------------------


def constants() -> None:
    fitted = baseline_fit()
    record = heldout_record()
    write_json(
        "constants.json",
        {
            "window_minutes": {"value": 15, "source": "FACTS F-01"},
            "bands": {"value": 25, "source": "FACTS F-01"},
            "cells_per_window": {"value": 375, "source": "15 minutes x 25 bands"},
            "benchmark_public_score": {"value": BENCHMARK, "source": "FACTS F-42"},
            "controlled_set_size": {"value": controlled.SET_N, "source": "DECISIONS D-036 item 6"},
            "controlled_windows": {
                "value": controlled.SET_N * len(variants()) * len(TIERS),
                "source": "16 sets of 2,000 windows",
            },
            "controlled_sets": {"value": len(variants()) * len(TIERS), "source": "D-036 item 6"},
            "frozen_variants": {"value": len(variants()), "source": "configs/variants*, D-101"},
            "controlled_seed_base": {"value": controlled.SEED_BASE, "source": "D-036 item 6"},
            "bootstrap_resamples": {"value": B, "source": "D-036 item 10"},
            "bootstrap_seed": {"value": SEED, "source": "D-036 item 10"},
            "confidence_percent": {"value": 95, "source": "D-036 item 10"},
            "activity_thresholds": {
                "value": list(realdata.ACTIVITY_THRESHOLDS),
                "source": "D-036 item 10",
            },
            "share_bin_edges": {
                "value": [0.0, *controlled.SHARE_BIN_EDGES],
                "source": "D-036 item 10",
            },
            "min_valid_minutes": {"value": 8, "source": "D-036 item 8"},
            "window_gap_minutes": {"value": realdata.WINDOW_GAP_MINUTES, "source": "D-036 item 8"},
            "min_days_for_time_profiles": {
                "value": MIN_DAYS_FOR_TIME_PROFILES,
                "source": "section 3 and its figure",
            },
            "min_days_for_interval": {
                "value": realdata.MIN_DAYS_FOR_INTERVAL,
                "source": "vnoise.analysis.realdata",
            },
            "excess_cap_db": {"value": 30, "source": "vnoise.analysis.realdata.excess_db"},
            "low_band_limit_hz": {"value": 1000, "source": "D-036 item 10"},
            "high_band_burst_limit_hz": {"value": 2000, "source": "vnoise.analysis.realdata"},
            "low_bands": {"value": int(perturb.LOW_BANDS.sum()), "source": "bands up to 1 kHz"},
            "high_bands": {"value": int((~perturb.LOW_BANDS).sum()), "source": "bands above 1 kHz"},
            "band_groups": {"value": len(interpret.BAND_GROUPS), "source": "D-036 item 10"},
            "bands_per_group": {"value": interpret.GROUP_SIZE, "source": "D-036 item 10"},
            "baseline_fit_windows": {"value": fitted["fit_n"], "source": "D-036 item 9"},
            "baseline_fit_seed": {"value": fitted["fit_seed"], "source": "D-036 item 9"},
            "physics_q": {"value": fitted["physics_q"], "source": "baseline_fit.json"},
            "physics_q_grid": {
                "value": [float(q) for q in fitted["physics_q_rmse"]],
                "source": "DECISIONS D-017",
            },
            "constants_by_variant": {"value": fitted["constants"], "source": "baseline_fit.json"},
            "level_fit_rmse": {"value": fitted["level_fit_rmse"], "source": "baseline_fit.json"},
            "constant_fit_rmse": {
                "value": fitted["constant_fit_rmse"],
                "source": "baseline_fit.json",
            },
            "ensemble_weights": {"value": record["weights"], "source": "writeup/MODEL.txt"},
            "lambda": {"value": record["calibration"]["lambda"], "source": "card of the candidate"},
            "prior_mean": {
                "value": record["calibration"]["prior_mean"],
                "source": "training windows of the held-out model",
            },
            "weak_share": {"value": realdata.WEAK_SHARE, "source": "case rule"},
            "design_seed": {"value": 20261211, "source": "D-036"},
            "period_block_days": {"value": 7, "source": "DECISIONS D-010"},
            "period_fraction_percent": {"value": 20, "source": "D-036 item 3"},
            "hull_fraction_percent": {"value": 25, "source": "D-036 item 4"},
            "guard_hours": {"value": 24, "source": "D-036 item 3"},
            "network_steps": {"value": 5000, "source": "configs/models/nn-tfmixer-rel.yaml"},
            "tree_windows": {"value": 300000, "source": "configs/models/gbdt-hgb.yaml"},
            "probe_seed": {"value": perturb.PROBE_SEED, "source": "DECISIONS D-033 item 10"},
            "jitter_levels_db": {"value": [1, 3, 6], "source": "DECISIONS D-033 item 10"},
        },
    )


def build_all() -> None:
    """Every table, in an order that respects their dependencies."""
    constants()
    design_tables()
    controlled_tables()
    real_tables()
    case_tables()
    control_tables()
    site_tables()
    interpret_tables()
    public_tables()
    pc1_tables()

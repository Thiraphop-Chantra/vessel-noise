"""Two reference baselines scored on every frozen validation set (S1 task 5).

``constant``
    The best constant under a variant's prior: the mean target of a training-split
    batch of that variant (RMSE is minimised by the mean). Its score is the same
    constant, so its ROC AUC is 0.5.
``physics`` (excess energy)
    Per window and band, the background is estimated robustly from the same window
    as the ``q``-quantile of the linear band energy over the observed minutes; the
    prediction is the share of energy above that estimate:
    sum over observed cells of max(E - B, 0) / sum of E. The score is the same
    value. ``q`` is chosen from a small grid on the training split of the combined
    variant, never on validation data.

Run: ``./run python -m vnoise.eval baselines [--report reports/s1_baselines.md]``. When the
set-B sets of stage S1b exist (``data/processed/val-b``), the same command then scores them
with the same two baselines (DECISIONS D-029); ``--report-b reports/s1b_baselines.md`` writes
their report.
"""

from __future__ import annotations

import json
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise.sim import make_batch

BASELINE_SEED = 20261208
FIT_N = 20000
PHYSICS_Q_GRID = (0.0, 0.1, 0.2, 0.3, 0.5)
PHYSICS_VARIANT = "v6-mix"
REPORT_COMMAND = "./run python -m vnoise.eval baselines --report reports/s1_baselines.md"
REPORT_TITLE = "S1 baselines on the frozen validation sets"
REPORT_SOURCE = "data/processed/val/"
REPORT_B_COMMAND = "./run python -m vnoise.eval baselines --report-b reports/s1b_baselines.md"
REPORT_B_TITLE = "S1b baselines on the set-B validation sets"
REPORT_B_SOURCE = "data/processed/val-b/"


def constant_share(
    variant_id: str,
    *,
    n: int = FIT_N,
    seed: int = BASELINE_SEED,
    make: Callable[..., Any] = make_batch,
) -> float:
    """Mean target of a training-split batch of the variant."""
    return float(np.mean(make(variant_id, n, "train", seed).y_share))


def excess_energy_share(X_db: np.ndarray, q: float) -> np.ndarray:
    """Share of energy above a per-band in-window background quantile (see module docstring)."""
    energy = 10.0 ** (np.asarray(X_db, dtype=np.float64) / 10.0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN bands give a NaN background
        if q == 0.0:
            floor = np.nanmin(energy, axis=1, keepdims=True)
        else:
            floor = np.nanquantile(energy, q, axis=1, keepdims=True)
    excess = np.where(
        np.isfinite(energy) & np.isfinite(floor), np.maximum(energy - floor, 0.0), 0.0
    )
    total = np.where(np.isfinite(energy), energy, 0.0).sum(axis=(1, 2))
    above = excess.sum(axis=(1, 2))
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(total > 0.0, above / total, 0.0)
    return np.clip(share, 0.0, 1.0)


def fit_physics_q(
    variant_id: str = PHYSICS_VARIANT,
    *,
    n: int = FIT_N,
    seed: int = BASELINE_SEED,
    make: Callable[..., Any] = make_batch,
) -> tuple[float, dict[float, float]]:
    """The grid quantile with the lowest RMSE on a training-split batch, and every RMSE."""
    batch = make(variant_id, n, "train", seed)
    errors = {q: ev.rmse(batch.y_share, excess_energy_share(batch.X, q)) for q in PHYSICS_Q_GRID}
    best = min(errors, key=lambda q: (errors[q], q))
    return best, errors


def _constant_predictor(value: float) -> ev.Predictor:
    def predict(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        constant = np.full(len(X), value)
        return constant, constant

    return predict


def run_baselines(
    *,
    root: Path = ev.VAL_ROOT,
    make: Callable[..., Any] = make_batch,
    b: int = ev.BOOTSTRAP_B,
    fit_n: int = FIT_N,
    physics_variant: str = PHYSICS_VARIANT,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Score both baselines on every frozen set; return the table and the fitted values."""
    sets = ev.frozen_sets(root)
    variants = sorted({variant for variant, _ in sets})
    constants = {v: constant_share(v, n=fit_n, make=make) for v in variants}
    q, q_errors = fit_physics_q(physics_variant, n=fit_n, make=make)

    def physics(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        share = excess_energy_share(X, q)
        return share, share

    predictors = {v: _constant_predictor(c) for v, c in constants.items()}
    constant_table = ev.evaluate(predictors, sets=sets, root=root, b=b)
    physics_table = ev.evaluate(physics, sets=sets, root=root, b=b)
    constant_table.insert(0, "baseline", "constant")
    physics_table.insert(0, "baseline", "physics")
    keys = ["variant", "split", "site_id", "n"]
    by_station = (
        ev.evaluate_by_station(predictors, sets=sets, root=root)
        .rename(columns={"one_minus_rmse": "constant"})[[*keys, "constant"]]
        .merge(
            ev.evaluate_by_station(physics, sets=sets, root=root).rename(
                columns={"one_minus_rmse": "physics", "auc": "physics_auc"}
            )[[*keys, "physics", "physics_auc"]],
            on=keys,
        )
    )
    details = {
        "constants": constants,
        "physics_q": q,
        "physics_q_rmse": q_errors,
        "fit_n": fit_n,
        "fit_seed": BASELINE_SEED,
        "physics_variant": physics_variant,
        "bootstrap_b": b,
        "by_station": by_station,
    }
    return pd.concat([constant_table, physics_table], ignore_index=True), details


def _fmt(value: float, digits: int = 4) -> str:
    return "nan" if not np.isfinite(value) else f"{value:.{digits}f}"


def write_report(
    path: Path,
    table: pd.DataFrame,
    details: dict[str, Any],
    *,
    root: Path,
    title: str = REPORT_TITLE,
    command: str = REPORT_COMMAND,
    source: str = REPORT_SOURCE,
) -> None:
    """Markdown report of the baseline scores, the fitted values and the sets."""
    build = json.loads((Path(root) / ev.BUILD).read_text())
    lines = [
        f"# {title}",
        "",
        f"Generated by `{command}` from `{source}` "
        f"(sets built at commit `{build['git_commit'][:12]}`, {build['created_utc']}). "
        "Only simulated windows from the released training data and the declared VTUAD "
        "clips are used; no scored window is read.",
        "",
        "## Baselines",
        "",
        "- **constant**: the mean target of a training-split batch of the same variant "
        f"(n = {details['fit_n']:,}, seed {details['fit_seed']}); score = the same constant, "
        "so ROC AUC is 0.5.",
        "- **physics** (excess energy): per window and band, the background is the "
        f"q-quantile of the linear band energy over the observed minutes (q = "
        f"{details['physics_q']}); prediction and score = sum of max(E - B, 0) / sum of E "
        "over observed cells. q was chosen on the training split of "
        f"`{details['physics_variant']}`.",
        "",
        "## Scores",
        "",
        "1 - RMSE of `share_added_vessel` (every window weighted equally, FACTS F-04) with a "
        f"95% two-way cluster-bootstrap interval ({details['bootstrap_b']} resamples over "
        "background days and vessel hulls); ROC AUC of the score against whether energy was added.",
        "",
        "| baseline | variant | split | n | 1 - RMSE | 95% CI | RMSE | AUC | AUC 95% CI |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in table.to_dict("records"):
        lines.append(
            f"| {row['baseline']} | {row['variant']} | {row['split']} | {int(row['n'])} | "
            f"{_fmt(row['one_minus_rmse'])} | [{_fmt(row['ci_low'])}, {_fmt(row['ci_high'])}] | "
            f"{_fmt(row['rmse'])} | {_fmt(row['auc'], 3)} | "
            f"[{_fmt(row['auc_low'], 3)}, {_fmt(row['auc_high'], 3)}] |"
        )
    lines += [
        "",
        "## Constants fitted on the training split",
        "",
        "| variant | constant share |",
        "|---|---|",
        *[f"| {v} | {c:.4f} |" for v, c in sorted(details["constants"].items())],
        "",
        f"## Quantile grid of the excess-energy baseline (training split of "
        f"`{details['physics_variant']}`)",
        "",
        "| q | RMSE |",
        "|---|---|",
        *[f"| {q} | {e:.4f} |" for q, e in sorted(details["physics_q_rmse"].items())],
        "",
        "## Validation sets",
        "",
        "| variant | split | seed | n | zero fraction | mean share | median share (added) "
        "| observed cells | windows per station |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for entry in build["sets"]:
        summary = ev.describe(ev.load_val(entry["variant"], entry["split"], root=root))
        quantiles = summary["share_q10_q50_q90_added"]
        stations = ", ".join(f"{k}: {v}" for k, v in summary["stations"].items())
        lines.append(
            f"| {entry['variant']} | {entry['split']} | {entry['seed']} | {summary['n']} | "
            f"{summary['zero_fraction']:.3f} | {summary['mean_share']:.3f} | "
            f"{quantiles[1] if quantiles else float('nan'):.3f} | "
            f"{summary['observed_fraction']:.3f} | {stations} |"
        )
    lines += [
        "",
        "## Per station",
        "",
        "1 - RMSE inside each set, by background station (no interval: a station's windows "
        "often come from a few days only, see DECISIONS D-019).",
        "",
        "| variant | split | station | n | constant 1 - RMSE | physics 1 - RMSE | physics AUC |",
        "|---|---|---|---|---|---|---|",
        *[
            f"| {row['variant']} | {row['split']} | {row['site_id']} | {row['n']} | "
            f"{_fmt(row['constant'])} | {_fmt(row['physics'])} | {_fmt(row['physics_auc'], 3)} |"
            for row in details["by_station"].to_dict("records")
        ],
    ]
    lines += [
        "",
        "## Notes",
        "",
        "- Windows from the same background day or the same vessel hull are not independent; "
        "the bootstrap resamples those clusters, so the intervals are wider than an iid "
        "bootstrap would give.",
        "- The `period` sets use held-out weeks of the training stations; the `station` sets use "
        "the held-out stations 9, 10 and 13. Both use only validation hulls.",
        "",
    ]
    Path(path).write_text("\n".join(lines))


def _print_tables(table: pd.DataFrame, details: dict[str, Any]) -> None:
    print(ev.format_table(table))
    constants = ", ".join(f"{v}: {c:.4f}" for v, c in sorted(details["constants"].items()))
    print(f"constants (train split, n={details['fit_n']}): {constants}")
    print(f"excess-energy quantile q = {details['physics_q']} (train RMSE per q: "
          + ", ".join(f"{q}: {e:.4f}" for q, e in sorted(details["physics_q_rmse"].items()))
          + ")")  # fmt: skip


def main_report(report: Path | None, report_b: Path | None = None) -> int:
    """Console tables for ``python -m vnoise.eval baselines``: set A, then set B when its sets
    are frozen; optionally the markdown report of each."""
    table, details = run_baselines()
    _print_tables(table, details)
    if report is not None:
        write_report(report, table, details, root=ev.VAL_ROOT)
        print(f"report written to {report}")
    if not (ev.VAL_B_ROOT / ev.BUILD).is_file():
        if report_b is not None:
            print(f"no set-B sets under {ev.VAL_B_ROOT}; {report_b} not written")
            return 1
        return 0
    table_b, details_b = run_baselines(root=ev.VAL_B_ROOT)
    print("set B (configs/variants-b, data/processed/val-b):")
    _print_tables(table_b, details_b)
    if report_b is not None:
        write_report(
            report_b,
            table_b,
            details_b,
            root=ev.VAL_B_ROOT,
            title=REPORT_B_TITLE,
            command=REPORT_B_COMMAND,
            source=REPORT_B_SOURCE,
        )
        print(f"report written to {report_b}")
    return 0

"""Leave-one-variant-out table and the shrink of DECISIONS D-103 (stage S2 round 3, D-030).

A candidate built after the plan change exports the share
``prior_mean + lambda * (prediction - prior_mean)`` (``vnoise.predict.shrink``): ``prior_mean``
is the mean share of the candidate's own training windows and ``lambda`` comes from the
grid 0, 0.1, ..., 1.0 by the table built here, on our frozen validation sets only.

For each held-out variant h (``HELD_OUT``: the set-B hypothesis variant v7-relchan, and the
set-A variants that are not combined, v1 to v5), one model of the family is trained on every
other frozen variant in equal parts, leaving out h and every combined variant that draws
h's options (``COMBINED_COVERS``), on split ``train`` with seed 1 (``lovo_plan``). It is
scored on h's two frozen sets with its share shrunk towards its own training mean for every
lambda of the grid. ``lambda*`` maximises the mean 1 - RMSE over the twelve held-out sets
(ties: the smaller lambda). The 95% interval of that mean comes from the two-way cluster
bootstrap of DECISIONS D-017 (B = 1000, seed 20261208) applied to each set, averaged
resample by resample (``resample_scores``; its per-set intervals equal ``vnoise.eval``'s).
Criterion C6 (b): lambda* > 0 and the mean at lambda* exceeds the mean at lambda = 0 (the
constant prior mean) by more than half the width of that interval.

Command line (``./run python -m vnoise.train_lovo <command>``)::

    plan                                                    # h -> training variants
    run --config CFG --out-root DIR [--steps N] [--only H ...]
    evaluate RUN [RUN ...] --out-root DIR [--no-grid]       # 16 frozen sets (+ lambda grid)
    baselines-b --out CSV                                   # both baselines on the set-B sets
    table --family NAME --runs-root DIR --evals-root DIR --out CSV
    c6 --eval DIR --lambda L --variants V [V ...] --baselines CSV [CSV ...]
    report --inputs JSON --out reports/s2_r3.md

Nothing here reads the scored windows; every number comes from simulated windows of the
released training data and the declared VTUAD clips.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise import train
from vnoise.io.paths import ROOT
from vnoise.predict import ENSEMBLE, load_predictor, read_record, shrink
from vnoise.sim import make_batch

METHOD_DECISION = "D-030"
LAMBDA_GRID = tuple(round(0.1 * i, 1) for i in range(11))
SEED = 1
SET_B_HYPOTHESIS = ("v7-relchan",)
SET_A_HELD_OUT = ("v1-base", "v2-trajectory", "v3-channel", "v4-prior", "v5-data")
HELD_OUT = (*SET_B_HYPOTHESIS, *SET_A_HELD_OUT)
# Combined variants and the held-out variants whose options each one draws per window:
# v6-mix every option of v1-v5 (DECISIONS D-018); v8-mix-relchan those and the relative
# channel of v7 (D-028).
COMBINED_COVERS: dict[str, tuple[str, ...]] = {
    "v6-mix": SET_A_HELD_OUT,
    "v8-mix-relchan": (*SET_A_HELD_OUT, "v7-relchan"),
}
COMBINED_A, COMBINED_B = "v6-mix", "v8-mix-relchan"
SCORES_RAW = "scores16.csv"
SCORES_GRID = "scores_lambda.csv"
RESAMPLES = "resamples.npz"
PREDICTIONS = "val_predictions16.npz"
EVALUATION = "evaluation.json"


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rel(path: str | Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _fmt(value: Any, digits: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not np.isfinite(number):
        return "n/a"
    return f"{number:.{digits}f}"


# --- the plan ------------------------------------------------------------------------------


def lovo_plan(frozen: Sequence[str] | None = None) -> list[tuple[str, tuple[str, ...]]]:
    """``[(h, training variants)]``: every frozen variant except h and the combined variants
    that draw h's options, in the registry's order (set A, then set B)."""
    frozen = list(train.known_variants() if frozen is None else frozen)
    plan = []
    for held_out in HELD_OUT:
        if held_out not in frozen:
            raise ValueError(f"held-out variant {held_out} is not frozen")
        kept = tuple(
            v for v in frozen if v != held_out and held_out not in COMBINED_COVERS.get(v, ())
        )
        plan.append((held_out, kept))
    return plan


def run_name(held_out: str) -> str:
    return f"heldout-{held_out}"


def run_lovo(
    config_path: str | Path,
    out_root: str | Path,
    *,
    steps: int | None = None,
    only: Iterable[str] | None = None,
    fit: Callable[..., Path] = train.fit,
) -> list[Path]:
    """Train the table's models one after another; a finished run (``run.json``) is kept."""
    wanted = set(only) if only else None
    done = []
    for held_out, kept in lovo_plan():
        if wanted is not None and held_out not in wanted:
            continue
        out_dir = Path(out_root) / run_name(held_out)
        if (out_dir / "run.json").exists():
            print(f"kept {_rel(out_dir)} (already trained)", flush=True)
        else:
            fit(config_path, kept, "train", SEED, out=out_dir, steps=steps)
        done.append(out_dir)
    return done


# --- scoring ------------------------------------------------------------------------------


def all_frozen_sets() -> list[tuple[str, str]]:
    """The 12 frozen sets of set A, then the 4 of set B (``build.json`` order)."""
    return [*ev.frozen_sets(ev.VAL_ROOT), *ev.frozen_sets(ev.VAL_B_ROOT)]


def training_mean_share(
    run_dir: str | Path,
    record: dict[str, Any] | None = None,
    *,
    make: Callable[..., Any] = make_batch,
) -> float:
    """Mean share of the windows a run trained on (its prior mean for the shrink).

    Read from ``run.json``; a network run written before that value was recorded gets it
    rebuilt from its seeds (``vnoise.train.nn_training_mean_share``).
    """
    record = read_record(run_dir) if record is None else record
    for key in ("train_mean_share", "train_mean_target"):
        value = record.get(key)
        if value is not None:
            return float(value)
    if record.get("family") == "nn":
        return train.nn_training_mean_share(record, make=make)
    raise ValueError(f"{run_dir}: no training mean share and no way to rebuild it")


def resample_scores(
    y_share: Any,
    predictions: Any,
    bg_cluster: Any,
    hull_cluster: Any,
    *,
    b: int = ev.BOOTSTRAP_B,
    seed: int = ev.BOOTSTRAP_SEED,
) -> np.ndarray:
    """1 - RMSE of each row of ``predictions`` under each two-way cluster resample.

    ``[rows, b]``; the resampling (background days and hulls drawn with replacement, window
    weight = product of the counts) and the random stream are those of
    ``vnoise.eval.bootstrap``, so the percentile interval of a row equals its interval.
    A resample with zero total weight is NaN.
    """
    y = np.asarray(y_share, dtype=np.float64)
    rows = np.atleast_2d(np.asarray(predictions, dtype=np.float64))
    squared = (rows - y[None, :]) ** 2
    bg, n_bg = ev._codes(bg_cluster)
    hull, n_hull = ev._codes(hull_cluster, empty_is_none=True)
    rng = np.random.default_rng(seed)
    out = np.full((rows.shape[0], int(b)), np.nan)
    for r in range(int(b)):
        bg_count = np.bincount(rng.integers(0, n_bg, n_bg), minlength=n_bg).astype(np.float64)
        hull_count = (
            np.bincount(rng.integers(0, n_hull, n_hull), minlength=n_hull).astype(np.float64)
            if n_hull
            else np.zeros(0)
        )
        weight = bg_count[bg] * np.where(hull >= 0, hull_count[np.maximum(hull, 0)], 1.0)
        total = weight.sum()
        if total <= 0.0:
            continue
        out[:, r] = 1.0 - np.sqrt(squared @ weight / total)
    return out


def percentile_interval(values: Any) -> tuple[float, float]:
    """The 95% percentile interval of the finite values (``vnoise.eval``'s convention)."""
    array = np.asarray(values, dtype=np.float64)
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        return (float("nan"), float("nan"))
    tail = 100.0 * (1.0 - ev.CONFIDENCE) / 2.0
    low, high = np.percentile(finite, [tail, 100.0 - tail])
    return (float(low), float(high))


def evaluate_all(
    run_dir: str | Path,
    out_dir: str | Path,
    *,
    sets: Sequence[tuple[str, str]] | None = None,
    lambdas: Sequence[float] = LAMBDA_GRID,
    grid: bool = True,
    b: int = ev.BOOTSTRAP_B,
) -> dict[str, Any]:
    """Score a run on the 16 frozen sets (``scores16.csv``, as ``vnoise.eval.evaluate``) and,
    unless the run already exports a shrunk share or ``grid`` is off, its share shrunk towards
    its own training mean for every lambda (``scores_lambda.csv``, ``resamples.npz``)."""
    run_dir, out_dir = Path(run_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    record = read_record(run_dir)
    sets = list(all_frozen_sets() if sets is None else sets)
    predict = train._memo(load_predictor(run_dir))
    raw = ev.evaluate(predict, sets=sets, b=b)
    raw.to_csv(out_dir / SCORES_RAW, index=False)
    in_model = bool(record.get("calibration"))
    prior = None if in_model or not grid else training_mean_share(run_dir, record)
    rows, draws, predictions = [], {}, {}
    for variant, split in sets:
        valset = ev.load_val(variant, split)
        share, score = predict(valset.X)
        predictions[f"{variant}__{split}__share"] = share
        predictions[f"{variant}__{split}__score"] = score
        if prior is None:
            continue
        shrunk = np.stack([shrink(share, lam, prior) for lam in lambdas])
        resampled = resample_scores(
            valset.y_share, shrunk, valset.meta["bg_cluster"], valset.meta["hull_id"], b=b
        )
        draws[f"{variant}__{split}"] = resampled
        for j, lam in enumerate(lambdas):
            low, high = percentile_interval(resampled[j])
            rows.append(
                {
                    "variant": variant,
                    "split": split,
                    "lambda": float(lam),
                    "prior_mean": prior,
                    "one_minus_rmse": 1.0 - ev.rmse(valset.y_share, shrunk[j]),
                    "ci_low": low,
                    "ci_high": high,
                }
            )
    if rows:
        pd.DataFrame(rows).to_csv(out_dir / SCORES_GRID, index=False)
        np.savez_compressed(out_dir / RESAMPLES, **draws)
    np.savez_compressed(out_dir / PREDICTIONS, **predictions)
    summary = {
        "run": _rel(run_dir),
        "run_id": record.get("run_id"),
        "family": record.get("family"),
        "config_name": record.get("config_name"),
        "variants": list(record.get("variants") or [record.get("variant")]),
        "split": record.get("split"),
        "seed": record.get("seed"),
        "prior_mean": prior,
        "shrink_in_model": in_model,
        "lambdas": [float(lam) for lam in lambdas] if rows else [],
        "bootstrap_b": int(b),
        "sets": [f"{v}/{s}" for v, s in sets],
        "created_utc": _now(),
    }
    (out_dir / EVALUATION).write_text(json.dumps(summary, indent=2) + "\n")
    return summary


# --- the table, lambda* and criterion (b) ------------------------------------------------------


def lovo_table(
    runs_root: str | Path, evals_root: str | Path
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Rows (held-out variant, split, lambda) of every table model on its held-out sets, and
    the resampled scores behind them (``{h__split: [lambda, b]}``)."""
    rows, draws = [], {}
    for held_out, kept in lovo_plan():
        run_dir = Path(runs_root) / run_name(held_out)
        eval_dir = Path(evals_root) / run_name(held_out)
        record = read_record(run_dir)
        trained_on = list(record.get("variants") or [record["variant"]])
        if trained_on != list(kept) or record.get("split") != "train":
            raise RuntimeError(f"{run_dir} was not trained on split train with {list(kept)}")
        evaluation = json.loads((eval_dir / EVALUATION).read_text())
        if [round(float(x), 1) for x in evaluation["lambdas"]] != list(LAMBDA_GRID):
            raise RuntimeError(f"{eval_dir} was not scored on the lambda grid {LAMBDA_GRID}")
        grid = pd.read_csv(eval_dir / SCORES_GRID)
        with np.load(eval_dir / RESAMPLES) as data:
            for split in ev.VAL_SPLITS:
                key = f"{held_out}__{split}"
                draws[key] = np.asarray(data[key])
                for r in grid.to_dict("records"):
                    if r["variant"] != held_out or r["split"] != split:
                        continue
                    rows.append(
                        {
                            "held_out": held_out,
                            "split": split,
                            "lambda": round(float(r["lambda"]), 1),
                            "one_minus_rmse": float(r["one_minus_rmse"]),
                            "ci_low": float(r["ci_low"]),
                            "ci_high": float(r["ci_high"]),
                            "prior_mean": float(r["prior_mean"]),
                            "train_variants": "+".join(kept),
                            "run": _rel(run_dir),
                        }
                    )
    return pd.DataFrame(rows), draws


def _grouped(table: pd.DataFrame) -> dict[float, list[float]]:
    groups: dict[float, list[float]] = {}
    for r in table.to_dict("records"):
        groups.setdefault(round(float(r["lambda"]), 1), []).append(float(r["one_minus_rmse"]))
    expected = len(HELD_OUT) * len(ev.VAL_SPLITS)
    for lam in LAMBDA_GRID:
        if len(groups.get(lam, [])) != expected:
            raise ValueError(f"lambda {lam}: {len(groups.get(lam, []))} sets, expected {expected}")
    pairs = {(str(r["held_out"]), str(r["split"])) for r in table.to_dict("records")}
    if pairs != {(h, s) for h in HELD_OUT for s in ev.VAL_SPLITS}:
        raise ValueError("the table does not hold exactly the held-out sets of the plan")
    return groups


def select_lambda(table: pd.DataFrame) -> float:
    """lambda* of the table: the largest mean 1 - RMSE over the held-out sets; ties go to the
    smaller lambda."""
    means = {lam: float(np.mean(values)) for lam, values in _grouped(table).items()}
    best = max(means.values())
    return min(lam for lam, value in means.items() if value == best)


def lambda_from_table(path: str | Path) -> float:
    """lambda* recomputed from a table file written by ``table``."""
    return select_lambda(pd.read_csv(path))


def lambda_means(table: pd.DataFrame, draws: dict[str, np.ndarray]) -> pd.DataFrame:
    """Per lambda: the mean 1 - RMSE over the held-out sets and its 95% interval (the mean of
    the per-set resampled scores, resample by resample)."""
    groups = _grouped(table)
    keys = [f"{h}__{s}" for h in HELD_OUT for s in ev.VAL_SPLITS]
    stacked = np.stack([draws[key] for key in keys])  # [sets, lambdas, b]
    rows = []
    for j, lam in enumerate(LAMBDA_GRID):
        low, high = percentile_interval(stacked[:, j, :].mean(axis=0))
        rows.append(
            {
                "lambda": lam,
                "mean_one_minus_rmse": float(np.mean(groups[lam])),
                "ci_low": low,
                "ci_high": high,
                "half_width": (high - low) / 2.0,
                "n_sets": len(keys),
            }
        )
    return pd.DataFrame(rows)


def criterion_b(means: pd.DataFrame, lam: float) -> dict[str, Any]:
    """C6 (b): lambda > 0 and mean(lambda) - mean(0) > half the interval width at lambda."""
    by_lambda = {round(float(r["lambda"]), 1): r for r in means.to_dict("records")}
    at, zero = by_lambda[round(float(lam), 1)], by_lambda[0.0]
    gain = float(at["mean_one_minus_rmse"]) - float(zero["mean_one_minus_rmse"])
    half = float(at["half_width"])
    return {
        "lambda": float(lam),
        "mean_at_lambda": float(at["mean_one_minus_rmse"]),
        "mean_at_zero": float(zero["mean_one_minus_rmse"]),
        "gain": gain,
        "half_width": half,
        "passes": bool(lam > 0.0 and gain > half),
    }


def write_table(
    family: str, runs_root: str | Path, evals_root: str | Path, out: str | Path
) -> dict:
    """Write the table (``out``), its per-lambda means (``<out>-mean.csv``) and a summary
    (``<out>.json``); return the summary."""
    table, draws = lovo_table(runs_root, evals_root)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False)
    means = lambda_means(table, draws)
    means.to_csv(out.with_name(out.stem + "-mean.csv"), index=False)
    lam = select_lambda(table)
    summary = {
        "family": family,
        "table": _rel(out),
        "rule": METHOD_DECISION,
        "held_out": list(HELD_OUT),
        "lambda_star": lam,
        "criterion_b": criterion_b(means, lam),
        "created_utc": _now(),
    }
    out.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def choose_family(summaries: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The family whose mean over the held-out sets at its own lambda* is highest (the first
    one named wins a tie)."""
    best = summaries[0]
    for summary in summaries[1:]:
        if summary["criterion_b"]["mean_at_lambda"] > best["criterion_b"]["mean_at_lambda"]:
            best = summary
    return best


def pair_for(lam: float) -> tuple[str, str]:
    """Training variants of the round's two candidates (D-030): v7-relchan and v6-mix, or
    v8-mix-relchan when lambda* = 1 (a v6-mix candidate would then repeat an existing
    candidate of the family value for value)."""
    second = COMBINED_B if round(float(lam), 1) >= 1.0 else COMBINED_A
    return SET_B_HYPOTHESIS[0], second


# --- criterion (a) and tables of a scored run ----------------------------------------------


def criterion_a(
    eval_dir: str | Path, lam: float, declared: Sequence[str], baselines: pd.DataFrame
) -> pd.DataFrame:
    """C6 (a) per declared variant: the twin's shrunk 1 - RMSE at ``lam``, averaged over the
    variant's period and station sets, against each baseline's average over the same sets."""
    grid = pd.read_csv(Path(eval_dir) / SCORES_GRID)
    rows = []
    for variant in declared:
        model = [
            float(r["one_minus_rmse"])
            for r in grid.to_dict("records")
            if r["variant"] == variant and abs(float(r["lambda"]) - lam) < 1e-9
        ]
        means = {}
        for name in ("constant", "physics"):
            values = [
                float(r["one_minus_rmse"])
                for r in baselines.to_dict("records")
                if r["baseline"] == name and r["variant"] == variant
            ]
            means[name] = float(np.mean(values)) if values else float("nan")
        if len(model) != len(ev.VAL_SPLITS):
            raise RuntimeError(f"{eval_dir}: {variant} at lambda {lam} has {len(model)} sets")
        value = float(np.mean(model))
        rows.append(
            {
                "variant": variant,
                "lambda": lam,
                "one_minus_rmse": value,
                "constant": means["constant"],
                "physics": means["physics"],
                "beats_both": bool(value > means["constant"] and value > means["physics"]),
            }
        )
    return pd.DataFrame(rows)


def criterion_c(
    eval_dir: str | Path,
    lam: float,
    reference_eval: str | Path,
    reference_lam: float,
    variant: str = COMBINED_B,
) -> pd.DataFrame:
    """C6 (c) per split of the latest combined variant: a twin's shrunk 1 - RMSE at ``lam``
    against the reference twin's value at ``reference_lam`` minus half the width of the
    reference's 95% interval (``not_lower``: the twin is at or above that threshold)."""

    def at(folder: str | Path, value: float) -> dict[str, dict[str, Any]]:
        grid = pd.read_csv(Path(folder) / SCORES_GRID)
        return {
            str(r["split"]): r
            for r in grid.to_dict("records")
            if r["variant"] == variant and abs(float(r["lambda"]) - value) < 1e-9
        }

    own, reference = at(eval_dir, lam), at(reference_eval, reference_lam)
    rows = []
    for split in ev.VAL_SPLITS:
        if split not in own or split not in reference:
            raise RuntimeError(f"{variant}/{split} is not scored at the lambdas asked for")
        half = (float(reference[split]["ci_high"]) - float(reference[split]["ci_low"])) / 2.0
        threshold = float(reference[split]["one_minus_rmse"]) - half
        value = float(own[split]["one_minus_rmse"])
        rows.append(
            {
                "variant": variant,
                "split": split,
                "one_minus_rmse": value,
                "reference": float(reference[split]["one_minus_rmse"]),
                "half_width": half,
                "threshold": threshold,
                "not_lower": bool(value >= threshold),
            }
        )
    return pd.DataFrame(rows)


def baseline_rows(baselines: pd.DataFrame, name: str) -> pd.DataFrame:
    """The rows of one baseline (``constant`` or ``physics``) of a baseline table."""
    return pd.DataFrame([r for r in baselines.to_dict("records") if r["baseline"] == name])


def per_variant_means(scores: pd.DataFrame) -> dict[str, float]:
    """Mean 1 - RMSE of the period and station sets, per variant (frozen order)."""
    out: dict[str, list[float]] = {}
    for r in scores.to_dict("records"):
        out.setdefault(str(r["variant"]), []).append(float(r["one_minus_rmse"]))
    return {variant: float(np.mean(values)) for variant, values in out.items()}


# --- report ----------------------------------------------------------------------------------


def _set_names() -> list[str]:
    return [f"{v}/{s}" for v, s in all_frozen_sets()]


def _scores_column(scores: pd.DataFrame, column: str = "one_minus_rmse") -> dict[str, float]:
    return {f"{r['variant']}/{r['split']}": float(r[column]) for r in scores.to_dict("records")}


def _run_row(name: str, run: str, record: dict[str, Any], prior: Any) -> str:
    seconds, peak, seed = record.get("seconds"), record.get("peak_rss_mb"), record.get("seed")
    if record.get("family") == "gbdt":
        detail = f"{record.get('n_iter')} trees"
    elif record.get("family") == ENSEMBLE:
        members = record.get("members", [])
        detail = f"{len(members)} members: " + ", ".join(
            f"{m.get('config_name')} s{m.get('seed')} x {float(m.get('weight', 0.0)):.2f}"
            for m in members
        )
        seconds, peak = record.get("member_train_seconds"), record.get("member_peak_rss_mb")
        seed = ", ".join(
            str(s) for s in _unique_in_order(seed if isinstance(seed, list) else [seed])
        )
    else:
        detail = f"{record.get('steps')} steps, {_fmt(record.get('windows_per_s'), 0)} windows/s"
    variants = " + ".join(record.get("variants") or [record.get("variant", "")])
    windows = record.get("n_windows")
    return (
        f"| {name} | `{run}` | {record.get('config_name')} | {variants} | {record.get('split')} | "
        f"{seed} | {windows:,} | {_fmt(seconds, 0)} | "
        f"{_fmt(peak, 0)} | {_fmt(prior, 4)} | {detail} |"
    )


def _unique_in_order(values: Sequence[Any]) -> list[Any]:
    seen: list[Any] = []
    for value in values:
        if value not in seen:
            seen.append(value)
    return seen


def _wide(columns: dict[str, dict[str, float]], sets: list[str]) -> list[str]:
    names = list(columns)
    lines = ["| set | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for name in sets:
        lines.append(f"| {name} | " + " | ".join(_fmt(columns[c].get(name)) for c in names) + " |")
    set_b = set(train.registry.list_variants_b())
    for label, keep in (("set A (12 sets)", False), ("set B (4 sets)", True)):
        chosen = [s for s in sets if (s.split("/")[0] in set_b) == keep]
        cells = []
        for c in names:
            values = [columns[c][s] for s in chosen if s in columns[c]]
            cells.append(f"**{_fmt(np.mean(values))}**" if len(values) == len(chosen) else "")
        lines.append(f"| **mean of {label}** | " + " | ".join(cells) + " |")
    return lines


def _detail(title: str, scores: pd.DataFrame) -> list[str]:
    lines = [
        f"#### {title}",
        "",
        "| set | 1 - RMSE | 95% CI | AUC | AUC 95% CI |",
        "|---|---|---|---|---|",
    ]
    for r in scores.to_dict("records"):
        lines.append(
            f"| {r['variant']}/{r['split']} | {_fmt(r['one_minus_rmse'])} | "
            f"[{_fmt(r['ci_low'])}, {_fmt(r['ci_high'])}] | {_fmt(r['auc'], 3)} | "
            f"[{_fmt(r['auc_low'], 3)}, {_fmt(r['auc_high'], 3)}] |"
        )
    return [*lines, ""]


def _lovo_section(family: dict[str, Any]) -> list[str]:
    table = pd.read_csv(family["table"])
    means = pd.read_csv(Path(family["table"]).with_name(Path(family["table"]).stem + "-mean.csv"))
    summary = json.loads(Path(family["table"]).with_suffix(".json").read_text())
    sets = [(h, s) for h in HELD_OUT for s in ev.VAL_SPLITS]
    head = " | ".join(f"{h}/{s}" for h, s in sets)
    lines = [
        f"### {family['name']} ({family['budget']})",
        "",
        f"Table file: `{family['table']}`. Each cell: 1 - RMSE of the shrunk share on the "
        "held-out set; last column: mean of the 12 held-out sets with its 95% interval.",
        "",
        f"| lambda | {head} | mean [95% CI] |",
        "|---|" + "---|" * (len(sets) + 1),
    ]
    by_key = {
        (round(float(r["lambda"]), 1), r["held_out"], r["split"]): float(r["one_minus_rmse"])
        for r in table.to_dict("records")
    }
    mean_by = {round(float(r["lambda"]), 1): r for r in means.to_dict("records")}
    for lam in LAMBDA_GRID:
        cells = " | ".join(_fmt(by_key[(lam, h, s)]) for h, s in sets)
        m = mean_by[lam]
        mark = " ←" if lam == summary["lambda_star"] else ""
        lines.append(
            f"| {lam:.1f}{mark} | {cells} | {_fmt(m['mean_one_minus_rmse'])} "
            f"[{_fmt(m['ci_low'])}, {_fmt(m['ci_high'])}] |"
        )
    priors = {r["held_out"]: float(r["prior_mean"]) for r in table.to_dict("records")}
    b = summary["criterion_b"]
    lines += [
        "",
        "Prior mean of each table model (mean share of its training windows): "
        + ", ".join(f"{h} {_fmt(priors[h])}" for h in HELD_OUT)
        + ".",
        "",
        f"**lambda\\* = {summary['lambda_star']:.1f}.** Criterion C6 (b): mean at lambda\\* "
        f"{_fmt(b['mean_at_lambda'])} − mean at lambda = 0 {_fmt(b['mean_at_zero'])} = "
        f"{_fmt(b['gain'])} against half the interval width {_fmt(b['half_width'])}: "
        f"**{'PASS' if b['passes'] else 'FAIL'}**.",
        "",
    ]
    return lines


def rule_lines(inputs: dict[str, Any], summaries: Sequence[dict[str, Any]]) -> list[str]:
    """The sentence under the family table: the round's own rule (``rule_text`` of the
    inputs) or, without one, the family and pair rule of round 3 (D-030)."""
    text = inputs.get("rule_text")
    if text:
        return [str(text)]
    chosen = choose_family(summaries)
    first, second = pair_for(chosen["lambda_star"])
    return [
        f"Rule (D-030): the family with the higher mean at its own lambda\\* trains both "
        f"candidates → **{chosen['family']}** (lambda\\* = {chosen['lambda_star']:.1f}). Pair "
        f"rule: {first} and {second}."
    ]


def criterion_c_lines(inputs: dict[str, Any]) -> list[str]:
    """The section on criterion C6 (c), written when the inputs name the reference twin
    (``c6c``: name, eval, lambda and optionally variant); empty otherwise."""
    spec = inputs.get("c6c")
    if not spec:
        return []
    variant = str(spec.get("variant", COMBINED_B))
    reference_lam = float(spec["lambda"])
    lines = [
        f"## Twins of this round at lambda\\*: criterion C6 (c) on {variant}",
        "",
        f"Reference: {spec['name']} (`{_rel(spec['eval'])}`, lambda {reference_lam:.1f}), the "
        "best candidate built after the plan change before this round. A twin meets the "
        "criterion on a set when its shrunk 1 - RMSE is not below the reference's value minus "
        "half the width of the reference's 95% interval.",
        "",
        "| twin | set | twin shrunk 1 - RMSE | reference | half width | threshold | not lower |",
        "|---|---|---|---|---|---|---|",
    ]
    verdicts = []
    for item in inputs.get("twins", []):
        table = criterion_c(item["eval"], float(item["lambda"]), spec["eval"], reference_lam,
                            variant)  # fmt: skip
        for r in table.to_dict("records"):
            lines.append(
                f"| {item['name']} | {r['variant']}/{r['split']} | {_fmt(r['one_minus_rmse'])} | "
                f"{_fmt(r['reference'])} | {_fmt(r['half_width'])} | {_fmt(r['threshold'])} | "
                f"{'yes' if r['not_lower'] else 'no'} |"
            )
        ok = bool(table["not_lower"].all())
        verdicts.append(
            f"C6 (c) for `{item.get('candidate', '')}`: **{'PASS' if ok else 'NOT MET'}**."
        )
    return [*lines, "", *verdicts, ""]


def write_report(inputs: dict[str, Any], out: str | Path) -> None:
    """Write the round report from the inputs file (see ``report --help``)."""
    sets = _set_names()
    baselines = pd.concat(
        [pd.read_csv(inputs["baselines_a"]), pd.read_csv(inputs["baselines_b"])],
        ignore_index=True,
    )
    build_a = json.loads((ev.VAL_ROOT / ev.BUILD).read_text())
    build_b = json.loads((ev.VAL_B_ROOT / ev.BUILD).read_text())
    families = inputs["families"]
    summaries = [json.loads(Path(f["table"]).with_suffix(".json").read_text()) for f in families]
    lines = [
        f"# S2 round {inputs['round']}: leave-one-variant-out table, shrink and validation",
        "",
        f"Generated by `./run python -m vnoise.train_lovo report --inputs {inputs['path']}` "
        "from the run and evaluation folders listed below and the frozen validation sets of "
        f"`vnoise.eval` (set A built at commit `{build_a['git_commit'][:12]}`, 12 sets; set B "
        f"built at commit `{build_b['git_commit'][:12]}`, 4 sets; 2,000 windows each). Every "
        "model scored here was trained on windows simulated from split `train` only, except the "
        "final versions in the last section; no scored window is read. 1 - RMSE of "
        "`share_added_vessel` with every window weighted equally (FACTS F-04); 95% two-way "
        "cluster-bootstrap intervals over background days and vessel hulls (D-017); AUC of the "
        "score against whether energy was added (diagnostic). Method: DECISIONS "
        f"{inputs.get('method', METHOD_DECISION)}.",
        "",
        "## Leave-one-variant-out plan",
        "",
        "| held-out variant h | trained on (equal parts, split train, seed 1) |",
        "|---|---|",
    ]
    for held_out, kept in lovo_plan():
        lines.append(f"| {held_out} | {', '.join(kept)} |")
    lines += [
        "",
        "Excluded with h: h itself and every combined variant that draws h's options "
        "(v6-mix draws those of v1-v5, D-018; v8-mix-relchan also the relative channel of "
        "v7-relchan, D-028).",
        "",
        "## Leave-one-variant-out tables (share shrunk towards each model's own training mean)",
        "",
    ]
    for family in families:
        lines += _lovo_section(family)
    lines += [
        "### Family of the round's candidates",
        "",
        "| family | budget of the table models | lambda* | mean at lambda* [95% CI] | "
        "mean at lambda = 0 | C6 (b) |",
        "|---|---|---|---|---|---|",
    ]
    for family, summary in zip(families, summaries, strict=True):
        means = pd.read_csv(
            Path(family["table"]).with_name(Path(family["table"]).stem + "-mean.csv")
        )
        at = {round(float(r["lambda"]), 1): r for r in means.to_dict("records")}[
            round(float(summary["lambda_star"]), 1)
        ]
        b = summary["criterion_b"]
        lines.append(
            f"| {family['name']} | {family['budget']} | {summary['lambda_star']:.1f} | "
            f"{_fmt(b['mean_at_lambda'])} [{_fmt(at['ci_low'])}, {_fmt(at['ci_high'])}] | "
            f"{_fmt(b['mean_at_zero'])} | {'PASS' if b['passes'] else 'FAIL'} |"
        )
    lines += [
        "",
        *rule_lines(inputs, summaries),
        "",
        "## Models",
        "",
        "| name | run | family | trained on | split | seed | windows | seconds | peak MB | "
        "prior mean | details |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    scored: list[tuple[str, dict[str, Any], pd.DataFrame]] = []
    for family in families:
        for held_out, _ in lovo_plan():
            run = Path(family["runs_root"]) / run_name(held_out)
            evaluation = Path(family["evals_root"]) / run_name(held_out)
            record = read_record(run)
            name = f"{family['name']} without {held_out}"
            lines.append(_run_row(name, _rel(run), record, record.get("train_mean_share")))
            scored.append((name, record, pd.read_csv(evaluation / SCORES_RAW)))
    for group in ("twins", "references"):
        for item in inputs.get(group, []):
            record = read_record(item["run"])
            evaluation = json.loads((Path(item["eval"]) / EVALUATION).read_text())
            lines.append(_run_row(item["name"], _rel(item["run"]), record,
                                  evaluation.get("prior_mean")))  # fmt: skip
            scored.append((item["name"], record, pd.read_csv(Path(item["eval"]) / SCORES_RAW)))
    columns: dict[str, dict[str, float]] = {}
    for name in ("constant", "physics"):
        columns[f"baseline {name}"] = _scores_column(baseline_rows(baselines, name))
    lovo_columns = {n: _scores_column(s) for n, _, s in scored if " without " in n}
    other_columns = {n: _scores_column(s) for n, _, s in scored if " without " not in n}
    lines += [
        "",
        "## 1 - RMSE on every frozen set, unshrunk share (point estimates)",
        "",
        "### Table models",
        "",
        *_wide({**columns, **lovo_columns}, sets),
        "",
        "### Twins of this round and earlier twins (reference)",
        "",
        *_wide({**columns, **other_columns}, sets),
        "",
        "## Per variant (mean of the period and station sets), unshrunk share",
        "",
        "| model | " + " | ".join(train.known_variants()) + " |",
        "|---|" + "---|" * len(train.known_variants()),
    ]
    for name, _, scores in scored:
        if " without " in name:
            continue
        means = per_variant_means(scores)
        lines.append(
            f"| {name} | " + " | ".join(_fmt(means.get(v)) for v in train.known_variants()) + " |"
        )
    for name in ("constant", "physics"):
        means = per_variant_means(baseline_rows(baselines, name))
        lines.append(
            f"| baseline {name} | "
            + " | ".join(_fmt(means.get(v)) for v in train.known_variants())
            + " |"
        )
    lines += ["", "## Twins of this round at lambda\\*: criterion C6 (a)", ""]
    for item in inputs.get("twins", []):
        declared = item["declared"]
        lam = float(item["lambda"])
        verdict = criterion_a(item["eval"], lam, declared, baselines)
        grid = pd.read_csv(Path(item["eval"]) / SCORES_GRID)
        at = [r for r in grid.to_dict("records") if abs(float(r["lambda"]) - lam) < 1e-9]
        lines += [
            f"#### {item['name']} (candidate `{item.get('candidate', '')}`, lambda {lam:.1f})",
            "",
            "| declared variant | twin shrunk, mean of period and station | constant | physics "
            "| beats both |",
            "|---|---|---|---|---|",
        ]
        for r in verdict.to_dict("records"):
            lines.append(
                f"| {r['variant']} | {_fmt(r['one_minus_rmse'])} | {_fmt(r['constant'])} | "
                f"{_fmt(r['physics'])} | {'yes' if r['beats_both'] else 'no'} |"
            )
        ok = bool(verdict["beats_both"].all())
        lines += [
            "",
            f"C6 (a) for `{item.get('candidate', '')}`: **{'PASS' if ok else 'FAIL'}**.",
            "",
            "| set | twin shrunk 1 - RMSE | 95% CI | half width |",
            "|---|---|---|---|",
        ]
        for r in at:
            half = (float(r["ci_high"]) - float(r["ci_low"])) / 2.0
            lines.append(
                f"| {r['variant']}/{r['split']} | {_fmt(r['one_minus_rmse'])} | "
                f"[{_fmt(r['ci_low'])}, {_fmt(r['ci_high'])}] | {_fmt(half)} |"
            )
        lines.append("")
    lines += criterion_c_lines(inputs)
    smoke = inputs.get("smoke", [])
    if smoke:
        lines += [
            "## Final versions (split all): smoke on the frozen sets",
            "",
            "These models saw every background and hull, the validation ones included, so the "
            "numbers only show that training worked; they are not validation scores. The share "
            "is the exported (shrunk) one.",
            "",
        ]
        smoke_columns = {
            item["cid"]: _scores_column(pd.read_csv(Path(item["eval"]) / SCORES_RAW))
            for item in smoke
        }
        lines += [*_wide(smoke_columns, sets), ""]
    for section in inputs.get("extra_sections", []):
        lines += [*Path(section).read_text(encoding="utf-8").rstrip("\n").split("\n"), ""]
    lines += ["## Detail with intervals (unshrunk share)", ""]
    for name, _, scores in scored:
        lines += _detail(name, scores)
    lines += [
        "## Notes",
        "",
        "- The table models of the network family were trained with a reduced budget (stated "
        "above); the candidates use the full recipe.",
        "- Windows from the same background day or the same hull are not independent; the "
        "bootstrap resamples those clusters.",
        "- Scores on the other frozen sets are reported and are not criteria (C6).",
    ]
    lines += [f"- {note}" for note in inputs.get("notes", [])]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")


# --- command line ------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.train_lovo")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="print the held-out variants and their training variants")
    run_cmd = sub.add_parser("run", help="train the table models of one family")
    run_cmd.add_argument("--config", type=Path, required=True)
    run_cmd.add_argument("--out-root", type=Path, required=True)
    run_cmd.add_argument("--steps", type=int, default=None, help="network steps (reduced budget)")
    run_cmd.add_argument("--only", nargs="*", default=None, help="held-out variants to train")
    evaluate_cmd = sub.add_parser("evaluate", help="score runs on the 16 frozen sets")
    evaluate_cmd.add_argument("runs", nargs="+", type=Path)
    evaluate_cmd.add_argument("--out-root", type=Path, default=None)
    evaluate_cmd.add_argument("--out", type=Path, default=None, help="output folder (one run)")
    evaluate_cmd.add_argument("--no-grid", action="store_true", help="skip the lambda grid")
    baselines_cmd = sub.add_parser("baselines-b", help="both baselines on the set-B sets")
    baselines_cmd.add_argument("--out", type=Path, required=True)
    table_cmd = sub.add_parser("table", help="build the table and lambda*")
    table_cmd.add_argument("--family", required=True)
    table_cmd.add_argument("--runs-root", type=Path, required=True)
    table_cmd.add_argument("--evals-root", type=Path, required=True)
    table_cmd.add_argument("--out", type=Path, required=True)
    c6_cmd = sub.add_parser("c6", help="criterion C6 (a) of a scored twin")
    c6_cmd.add_argument("--eval", type=Path, required=True)
    c6_cmd.add_argument("--lambda", dest="lam", type=float, required=True)
    c6_cmd.add_argument("--variants", nargs="+", required=True)
    c6_cmd.add_argument("--baselines", nargs="+", type=Path, required=True)
    report_cmd = sub.add_parser("report", help="write the round report")
    report_cmd.add_argument(
        "--inputs",
        type=Path,
        required=True,
        help="JSON: round, baselines_a, baselines_b, families [name, budget, runs_root, "
        "evals_root, table], twins and references [name, run, eval (, candidate, declared, "
        "lambda)], smoke [cid, eval]; optional: method (decision id), rule_text, c6c {name, "
        "eval, lambda (, variant)}, extra_sections [Markdown files], notes [lines]",
    )
    report_cmd.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "plan":
        for held_out, kept in lovo_plan():
            print(f"{held_out}: {', '.join(kept)}")
        return 0
    if args.command == "run":
        for out_dir in run_lovo(args.config, args.out_root, steps=args.steps, only=args.only):
            print(f"run: {_rel(out_dir)}")
        return 0
    if args.command == "evaluate":
        if (args.out is None) == (args.out_root is None):
            parser.error("give exactly one of --out (one run) and --out-root")
        if args.out is not None and len(args.runs) != 1:
            parser.error("--out needs exactly one run")
        for run_dir in args.runs:
            target = args.out if args.out is not None else args.out_root / Path(run_dir).name
            summary = evaluate_all(run_dir, target, grid=not args.no_grid)
            scores = pd.read_csv(Path(target) / SCORES_RAW)
            print(f"== {_rel(run_dir)} -> {_rel(target)} (prior mean {summary['prior_mean']})")
            print(ev.format_table(scores))
        return 0
    if args.command == "baselines-b":
        from vnoise import baselines

        table, details = baselines.run_baselines(root=ev.VAL_B_ROOT)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
        print(ev.format_table(table))
        print(f"constants: {details['constants']}; physics q {details['physics_q']}")
        return 0
    if args.command == "table":
        summary = write_table(args.family, args.runs_root, args.evals_root, args.out)
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "c6":
        baseline_frames = [pd.read_csv(path) for path in args.baselines]
        verdict = criterion_a(args.eval, args.lam, args.variants, pd.concat(baseline_frames))
        print(verdict.to_string(index=False))
        return 0 if bool(verdict["beats_both"].all()) else 1
    inputs = json.loads(args.inputs.read_text())
    inputs["path"] = _rel(args.inputs)
    write_report(inputs, args.out)
    print(f"report written to {_rel(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

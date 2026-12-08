"""Stress battery of stage S2 round 2: frozen validation windows under fixed perturbations.

DECISIONS D-023. The frozen sets of ``vnoise.eval`` are read as they are (nothing is
written back) and transformed by eight fixed perturbations, each a difference between
our simulated windows and the scored ones that the official statements leave open.
Each set stores its background and added energies, so the target of a perturbed
window is computed again with the official definition (``vnoise.sim.target``: added
over total energy on the observed cells; FACTS F-02, F-28).

Conditions (sizes from the FACTS and ``reports/sa_profile.md``, nothing else):

``none``
    The frozen windows as they are.
``level_plus_10db``, ``level_minus_10db``
    The whole window 10 dB louder or quieter; the target does not change. Absolute
    calibration is unverified (F-01) and the scored backgrounds may come from unseen
    stations (F-09); station medians at 1 kHz span 50 to 79 dB in the released data.
``background_tilt_plus_6db``, ``background_tilt_minus_6db``
    The background's spectrum tilted by +-6 dB per decade around 1 kHz; the added
    energy is digital and keeps its spectrum. Recorders differ in frequency-dependent
    sensitivity (starter notebook) and the stations' spectra differ widely.
``top_4_bands_missing``
    The four highest bands blank: a band above half the sample rate is NaN (F-13),
    which removes these four bands at 8 kHz.
``six_minutes_observed``
    Six observed minutes kept per window, chosen at random: blank cells are missing
    observations (F-01) and some recorders export short runs (F-08).
``background_block_jumps``
    The background in three blocks of five minutes, each shifted by its own Normal
    offset (sd 3 dB): minute positions are relative (F-06), so a window may join runs.

The stress score of a model is the mean 1 - RMSE over every condition of both v6-mix
sets; ``select_candidates`` applies the candidate rule of D-023 with it.

Command line::

    ./run python -m vnoise.train_stress evaluate RUN [RUN ...] [--out DIR]
    ./run python -m vnoise.train_stress baselines --out CSV
    ./run python -m vnoise.train_stress select --runs RUN ... --baselines CSV [--save CSV]
"""

from __future__ import annotations

import argparse
import sys
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise.reference import BAND_CENTRES_HZ, N_BANDS
from vnoise.sim import make_batch
from vnoise.sim.target import added_present, share

CONDITIONS = (
    "none",
    "level_plus_10db",
    "level_minus_10db",
    "background_tilt_plus_6db",
    "background_tilt_minus_6db",
    "top_4_bands_missing",
    "six_minutes_observed",
    "background_block_jumps",
)
STRESS_SETS = (("v6-mix", "period"), ("v6-mix", "station"))
STRESS_SEED = 20261209
STRESS_FILE = "stress.csv"
LEVEL_SHIFT_DB = 10.0
TILT_DB_PER_DECADE = 6.0
TILT_PIVOT_HZ = 1000.0
TOP_BANDS_MISSING = 4
MINUTES_KEPT = 6
BLOCK_MINUTES = 5
BLOCK_SD_DB = 3.0
N_MINUTES = 15

Loader = Callable[[str, str], Any]


@dataclass
class Stressed:
    """Perturbed windows and their recomputed targets."""

    X: np.ndarray
    y_share: np.ndarray
    y_added: np.ndarray


def _rng(seed: int, condition: str, valset: Any) -> np.random.Generator:
    entropy = [int(seed)] + [zlib.crc32(s.encode()) for s in (condition, valset.variant,
                                                               valset.split)]  # fmt: skip
    return np.random.default_rng(np.random.SeedSequence(entropy))


def _rescored(added: np.ndarray, mixture: np.ndarray, X: np.ndarray) -> Stressed:
    y_share = np.asarray(share(added, mixture), dtype=np.float64)
    if not np.isfinite(y_share).all():
        raise RuntimeError("a perturbed window has no observed cell left")
    y_added = np.asarray(added_present(added, mixture)).astype(np.int8)
    return Stressed(np.asarray(X, dtype=np.float32), y_share, y_added)


def _levels(mixture: np.ndarray) -> np.ndarray:
    """dB levels of linear energies on the 0.1 dB grid of the released export (F-08)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.round(10.0 * np.log10(mixture), 1)


def _masked(X: np.ndarray, background: np.ndarray, added: np.ndarray, keep: np.ndarray) -> Stressed:
    keep = keep & np.isfinite(X)
    return _rescored(
        np.where(keep, added, np.nan),
        np.where(keep, background + added, np.nan),
        np.where(keep, X, np.nan),
    )


def perturb(valset: Any, condition: str, *, seed: int = STRESS_SEED) -> Stressed:
    """Windows of a frozen set (``vnoise.eval.ValSet``) under one stress condition."""
    if condition not in CONDITIONS:
        raise ValueError(f"unknown stress condition {condition!r}; known: {CONDITIONS}")
    X = np.asarray(valset.X, dtype=np.float32)
    y_share = np.asarray(valset.y_share, dtype=np.float64).copy()
    y_added = np.asarray(valset.y_added).astype(np.int8)
    if condition == "none":
        return Stressed(X.copy(), y_share, y_added)
    if condition in ("level_plus_10db", "level_minus_10db"):
        shift = LEVEL_SHIFT_DB if condition == "level_plus_10db" else -LEVEL_SHIFT_DB
        return Stressed(X + np.float32(shift), y_share, y_added)
    background = 10.0 ** (np.asarray(valset.background_db, dtype=np.float64) / 10.0)
    added = np.asarray(valset.added, dtype=np.float64)
    if condition in ("background_tilt_plus_6db", "background_tilt_minus_6db"):
        slope = TILT_DB_PER_DECADE if condition.endswith("plus_6db") else -TILT_DB_PER_DECADE
        gains_db = slope * np.log10(np.asarray(BAND_CENTRES_HZ) / TILT_PIVOT_HZ)
        mixture = background * 10.0 ** (gains_db[None, None, :] / 10.0) + added
        return _rescored(added, mixture, _levels(mixture))
    if condition == "top_4_bands_missing":
        keep = np.ones(X.shape, dtype=bool)
        keep[:, :, N_BANDS - TOP_BANDS_MISSING :] = False
        return _masked(X, background, added, keep)
    rng = _rng(seed, condition, valset)
    if condition == "six_minutes_observed":
        observed_minutes = np.isfinite(X).any(axis=2)
        keys = np.where(observed_minutes, rng.random(observed_minutes.shape), np.inf)
        first = np.argsort(keys, axis=1, kind="stable")[:, :MINUTES_KEPT]
        chosen = np.zeros_like(observed_minutes)
        chosen[np.arange(len(X))[:, None], first] = True
        keep = np.broadcast_to((chosen & observed_minutes)[:, :, None], X.shape)
        return _masked(X, background, added, keep)
    blocks = N_MINUTES // BLOCK_MINUTES  # background_block_jumps
    offsets_db = np.repeat(rng.normal(0.0, BLOCK_SD_DB, size=(len(X), blocks)), BLOCK_MINUTES,
                           axis=1)  # fmt: skip
    mixture = background * 10.0 ** (offsets_db[:, :, None] / 10.0) + added
    return _rescored(added, mixture, _levels(mixture))


def stress_table(
    predict: ev.Predictor,
    *,
    sets: Sequence[tuple[str, str]] = STRESS_SETS,
    root: Path = ev.VAL_ROOT,
    seed: int = STRESS_SEED,
    load: Loader | None = None,
) -> pd.DataFrame:
    """One row per (condition, set): 1 - RMSE, AUC and the mean target and prediction.

    ``predict(X) -> (share, score)`` sees only the perturbed windows.
    """
    if load is None:

        def load(variant: str, split: str) -> Any:
            return ev.load_val(variant, split, root=root)

    rows = []
    for variant, split in sets:
        valset = load(variant, split)
        for condition in CONDITIONS:
            stressed = perturb(valset, condition, seed=seed)
            share_pred, score_pred = predict(stressed.X)
            n = len(stressed.y_share)
            share_pred = ev._checked(share_pred, n, "share prediction")
            score_pred = ev._checked(score_pred, n, "score prediction")
            error = ev.rmse(stressed.y_share, share_pred)
            rows.append(
                {
                    "condition": condition,
                    "variant": variant,
                    "split": split,
                    "n": n,
                    "one_minus_rmse": 1.0 - error,
                    "rmse": error,
                    "auc": ev.roc_auc(stressed.y_added.astype(bool), score_pred),
                    "mean_target": float(np.mean(stressed.y_share)),
                    "mean_prediction": float(np.mean(share_pred)),
                }
            )
    return pd.DataFrame(rows)


def stress_score(table: pd.DataFrame) -> float:
    """Mean 1 - RMSE over every condition and set of a stress table."""
    return float(np.mean(table["one_minus_rmse"].to_numpy(dtype=np.float64)))


def condition_means(table: pd.DataFrame, column: str = "one_minus_rmse") -> pd.Series:
    """Mean of ``column`` over the sets, per condition, in the order of ``CONDITIONS``."""
    means = pd.Series(table.groupby("condition")[column].mean())
    return means.reindex([c for c in CONDITIONS if c in means.index])


def evaluate_run(
    run_dir: str | Path, *, out_dir: str | Path | None = None, load: Loader | None = None
) -> pd.DataFrame:
    """Stress table of a saved model, written to ``STRESS_FILE`` (default: in the run)."""
    from vnoise.predict import load_predictor

    table = stress_table(load_predictor(run_dir), load=load)
    target = Path(out_dir) if out_dir is not None else Path(run_dir)
    target.mkdir(parents=True, exist_ok=True)
    table.to_csv(target / STRESS_FILE, index=False)
    return table


def baseline_tables(
    *,
    load: Loader | None = None,
    make: Callable[..., Any] = make_batch,
    fit_n: int | None = None,
) -> pd.DataFrame:
    """Stress tables of the two S1 baselines, fitted as S1 fits them (``vnoise.baselines``)."""
    from vnoise import baselines

    n = baselines.FIT_N if fit_n is None else int(fit_n)
    variant = STRESS_SETS[0][0]
    constant = baselines.constant_share(variant, n=n, make=make)
    q, _ = baselines.fit_physics_q(baselines.PHYSICS_VARIANT, n=n, make=make)

    def constant_predict(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        value = np.full(len(X), constant)
        return value, value

    def physics_predict(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        value = baselines.excess_energy_share(X, q)
        return value, value

    tables = []
    for name, predict in (("constant", constant_predict), ("physics", physics_predict)):
        table = stress_table(predict, load=load)
        table.insert(0, "model", f"baseline {name}")
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def select_candidates(
    runs: Sequence[str | Path], baselines: pd.DataFrame
) -> tuple[str, str | None, pd.DataFrame]:
    """The candidate rule of DECISIONS D-023 over trained runs.

    Only twins trained on split ``train`` are ranked: a final version (split ``all``) has
    seen the backgrounds and hulls of the frozen sets. Eligible: the run beats both S1
    baselines on every frozen set (first part of C6). First candidate: the eligible run
    with the highest stress score. Second: the best eligible run of the other model
    family, or else the next eligible run. Returns the two run ids and the ranking of
    every run (highest stress score first).
    """
    from vnoise.predict import read_record
    from vnoise.train import c6_verdict, load_scores

    rows = []
    for run_dir in runs:
        record = read_record(run_dir)
        if record.get("split") != "train":
            raise ValueError(
                f"{run_dir}: only runs trained on split train are ranked, "
                f"this one is on split {record.get('split')!r}"
            )
        scores = load_scores(run_dir)
        verdict = c6_verdict(scores, baselines)
        table = pd.read_csv(Path(run_dir) / STRESS_FILE)
        per_condition = condition_means(table)
        rows.append(
            {
                "run_id": record["run_id"],
                "family": record["family"],
                "config_name": record.get("config_name", ""),
                "variant": record.get("variant", ""),
                "passes_c6": bool(verdict["beats_both"].all()),
                "sets_beaten": f"{int(verdict['beats_both'].sum())}/{len(verdict)}",
                "mean_frozen_sets": float(np.mean(scores["one_minus_rmse"].to_numpy())),
                "stress_score": stress_score(table),
                "worst_condition": str(per_condition.idxmin()),
                "worst_score": float(per_condition.min()),
            }
        )
    ranking = pd.DataFrame(rows).sort_values(
        ["stress_score", "run_id"], ascending=[False, True], ignore_index=True
    )
    eligible = ranking[ranking["passes_c6"]]
    if eligible.empty:
        raise RuntimeError("no run beats both baselines on every frozen set")
    first = eligible.iloc[0]
    rest = eligible.iloc[1:]
    other_family = rest[rest["family"] != first["family"]]
    pick = other_family if len(other_family) else rest
    second = str(pick.iloc[0]["run_id"]) if len(pick) else None
    ranking["role"] = [
        "first" if r == first["run_id"] else "second" if r == second else ""
        for r in ranking["run_id"]
    ]
    return str(first["run_id"]), second, ranking


def _print_table(table: pd.DataFrame) -> None:
    wide = table.pivot_table(index="condition", columns="split", values="one_minus_rmse")
    wide = wide.reindex([c for c in CONDITIONS if c in wide.index])
    auc = table.pivot_table(index="condition", columns="split", values="auc")
    auc = auc.reindex(wide.index)
    for condition in wide.index:
        cells = "  ".join(
            f"{split} {wide.loc[condition, split]:.4f} (AUC {auc.loc[condition, split]:.3f})"
            for split in wide.columns
        )
        print(f"{condition:28s} {cells}")
    print(f"stress score: {stress_score(table):.4f}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.train_stress")
    sub = parser.add_subparsers(dest="command", required=True)
    evaluate_cmd = sub.add_parser("evaluate", help="stress table of saved models")
    evaluate_cmd.add_argument("runs", nargs="+", type=Path)
    evaluate_cmd.add_argument("--out", type=Path, default=None, help="output folder (one run)")
    baselines_cmd = sub.add_parser("baselines", help="stress tables of the two S1 baselines")
    baselines_cmd.add_argument("--out", type=Path, required=True)
    select_cmd = sub.add_parser("select", help="candidate rule of DECISIONS D-023")
    select_cmd.add_argument("--runs", nargs="+", type=Path, required=True)
    select_cmd.add_argument("--baselines", type=Path, required=True,
                            help="S1 baselines on the frozen sets (CSV)")  # fmt: skip
    select_cmd.add_argument("--save", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.command == "evaluate":
        if args.out is not None and len(args.runs) != 1:
            parser.error("--out needs exactly one run")
        for run_dir in args.runs:
            print(f"== {run_dir}")
            _print_table(evaluate_run(run_dir, out_dir=args.out))
        return 0
    if args.command == "baselines":
        table = baseline_tables()
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, index=False)
        for name, part in table.groupby("model", sort=True):
            print(f"== {name}")
            _print_table(part)
        return 0
    first, second, ranking = select_candidates(args.runs, pd.read_csv(args.baselines))
    print(ranking.to_string(index=False))
    print(f"first candidate: {first}")
    print(f"second candidate: {second}")
    if args.save is not None:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        ranking.to_csv(args.save, index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())

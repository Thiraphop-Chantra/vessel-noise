"""Build the cache that the write-up evidence is computed from (stage W1).

Everything slow happens here, once, and is stored under ``artifacts/writeup/`` (outside
git); ``run_all.py`` then rebuilds every table and figure from that cache in a few minutes
without touching ``data/`` or ``scratch/``.

    ./run python writeup/code/build_cache.py train      # held-out model (about 35 min, CPU)
    ./run python writeup/code/build_cache.py design     # tables of the held-out design
    ./run python writeup/code/build_cache.py simulate   # 16 controlled sets, baseline fits
    ./run python writeup/code/build_cache.py real       # unaugmented held-out windows
    ./run python writeup/code/build_cache.py twins      # copies of the stage-S2 twins
    ./run python writeup/code/build_cache.py predict    # every model prediction (about 10 min)
    ./run python writeup/code/build_cache.py manifest   # writeup/results/cache_manifest.csv
    ./run python writeup/code/build_cache.py all        # everything above except train

``train`` reads the recipe from ``writeup/MODEL.txt`` and the held-out design from
``vnoise.analysis.holdout`` (DECISIONS D-036). It refuses to run while the code, the
configurations, the decision file or the write-up folder hold uncommitted changes, so the
commit recorded in each ``run.json`` contains the declaration of the design.

``twins`` copies the twin runs of the uploaded candidates and their validation scores from
the stage-S2 scratch folders, which are deleted when the project closes. If a source
folder is gone, the twin can be trained again with the command printed for it.

All predictions come from ``vnoise.predict.load_predictor``: CPU, one thread, fixed batch
size, the same fixed prediction procedure as the candidates. No scored window is read.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from evidence_paths import (
    CACHE,
    CACHE_MANIFEST,
    CONTROLLED,
    HOLDOUT,
    HOLDOUT_MODEL,
    MODEL_RECORD,
    PREDICTIONS,
    REAL,
    ROOT,
    TWINS,
    TWINS_EVAL,
)

DIRTY_PATHS = ("src", "configs", "chain/DECISIONS.md", "writeup")
BASELINE_FIT = CONTROLLED / "baseline_fit.json"
FIT_N = 20_000
FIT_SEED = 20261208  # as the baselines of stage S1 (DECISIONS D-017)
TIERS = ("period", "station")  # set index 0 and 1 of the perturbation generators
PROBE_VARIANT = "v6-mix"
ABLATION_SEED_OFFSET = 100

# Twin of every candidate with an evaluation in stage S2: the same recipe trained on split
# train. ``x-`` marks the one model of the round-4 probe that is not a candidate.
TWIN_RUNS = {
    "c01-nn-v6mix": "scratch/s2r1/runs/nn-v6-mix-train-s1",
    "c02-nn-v4prior": "scratch/s2r1/runs/nn-v4-prior-train-s1",
    "c03-nnrel-v6mix": "scratch/s2r2/runs/nn-rel-v6-mix-train-s1",
    "c04-gbdt-v6mix": "scratch/s2r1/runs/gbdt-v6-mix-train-s1",
    "c05-gbdt-v7relchan": "scratch/s2r3/runs/gbdt-v7-relchan-train-s1",
    "c06-gbdt-v8mixrel": "scratch/s2r3/runs/gbdt-v8-mix-relchan-train-s1",
    "c07-ens-nnrel-gbdt-v6mix": "scratch/s2r4/runs/ens-nnrel-gbdt-v6-mix-train",
    "c08-ens-gbdt-v6mix-s5": "scratch/s2r4/runs/ens-gbdt-v6-mix-train-s5",
    "x-gbdt-rel-v6mix": "scratch/s2r2/runs/gbdt-rel-v6-mix-train-s1",
}
TWIN_EVALS = {
    "c01-nn-v6mix": "scratch/s2r3/eval/ref-c01-nn-v6-mix",
    "c02-nn-v4prior": "scratch/s2r3/eval/ref-c02-nn-v4-prior",
    "c03-nnrel-v6mix": "scratch/s2r3/eval/ref-c03-nn-rel-v6-mix",
    "c04-gbdt-v6mix": "scratch/s2r3/eval/ref-c04-gbdt-v6-mix",
    "c05-gbdt-v7relchan": "scratch/s2r3/eval/gbdt-v7-relchan-train-s1",
    "c06-gbdt-v8mixrel": "scratch/s2r3/eval/gbdt-v8-mix-relchan-train-s1",
    "c07-ens-nnrel-gbdt-v6mix": "scratch/s2r4/eval/ens-nnrel-gbdt-v6-mix-train",
    "c08-ens-gbdt-v6mix-s5": "scratch/s2r4/eval/ens-gbdt-v6-mix-train-s5",
}
EVAL_FILES = ("scores16.csv", "evaluation.json")


def recipe() -> dict[str, Any]:
    """The recipe of the write-up's model with the candidate's lambda (``writeup/MODEL.txt``)."""
    record = yaml.safe_load(MODEL_RECORD.read_text(encoding="utf-8"))
    return {
        **record["recipe"],
        "lambda": float(record["calibration"]["lambda"]),
        "lambda_source": str(record["calibration"]["lambda_source"]),
    }


def variants() -> list[str]:
    from vnoise.sim import variants as registry

    return [*registry.list_variants(), *registry.list_variants_b()]


def _say(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", flush=True)


def _save(path: Path, **arrays: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **arrays)
    _say(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.1f} MB)")


# --- train --------------------------------------------------------------------------------------


def cmd_train(args: argparse.Namespace) -> int:
    from vnoise import train as stage2
    from vnoise.analysis import fit

    if not args.allow_dirty:
        dirty = stage2.git_dirty(*DIRTY_PATHS)
        if dirty:
            print(f"commit first; uncommitted changes:\n{dirty}")
            return 1
    model = fit.train_holdout_model(
        Path(args.root),
        recipe(),
        steps=args.steps,
        windows=args.windows,
        members_only=args.members_only,
    )
    print(f"held-out model: {model}" + (" (members only)" if args.members_only else ""))
    return 0


# --- design -------------------------------------------------------------------------------------


def cmd_design(_: argparse.Namespace) -> int:
    """Tables of the held-out design and the released station table, for the result tables."""
    from vnoise.analysis import holdout
    from vnoise.io.paths import SA_RAW

    HOLDOUT.mkdir(parents=True, exist_ok=True)
    holdout.window_table().to_csv(HOLDOUT / "window_table.csv", index=False)
    holdout.clip_table().to_csv(HOLDOUT / "clip_table.csv", index=False)
    index = holdout.index_with_roles()
    usable = (index["n_valid_minutes"] >= holdout.MIN_VALID) & (index["n_error_rows"] == 0)
    frame = index.loc[usable.to_numpy(), ["site_id", "recorder", "design_role", "t0"]].copy()
    frame["day"] = frame["t0"].to_numpy().astype("datetime64[D]")
    recorders = frame.groupby(["site_id", "recorder", "design_role"])["day"].agg(
        anchors="size", days="nunique", first_day="min", last_day="max"
    )
    recorders.reset_index().to_csv(HOLDOUT / "recorder_table.csv", index=False)
    days = frame.groupby(["site_id", "day", "design_role"]).size().rename("anchors")
    days.reset_index().to_csv(HOLDOUT / "day_table.csv", index=False)
    shutil.copyfile(SA_RAW / "stations.csv", CACHE / "stations.csv")
    _say(f"design tables and stations.csv written under {CACHE.relative_to(ROOT)}")
    return 0


# --- simulate -----------------------------------------------------------------------------------


def cmd_simulate(_: argparse.Namespace) -> int:
    """The 16 controlled sets and the baseline values fitted on the fit pools."""
    from scipy.stats import spearmanr
    from sklearn.isotonic import IsotonicRegression

    from vnoise import baselines
    from vnoise import eval as ev
    from vnoise.analysis import controlled, fit, holdout, realdata

    for variant in variants():
        for tier in TIERS:
            built = controlled.build_set(variant, tier, sources=holdout.sources(tier))
            path = controlled.save_set(built, CONTROLLED)
            _say(
                f"{path.name}: n={len(built.y_share)} seed={built.seed} "
                f"zero={1.0 - built.y_added.mean():.3f} mean share={built.y_share.mean():.3f}"
            )
    make = fit.pool_make(holdout.sources("fit"))
    constants = {
        variant: baselines.constant_share(variant, n=FIT_N, seed=FIT_SEED, make=make)
        for variant in variants()
    }
    q, q_errors = baselines.fit_physics_q(PROBE_VARIANT, n=FIT_N, seed=FIT_SEED, make=make)
    batch = make(PROBE_VARIANT, FIT_N, "train", FIT_SEED)
    level = realdata.window_level_db(batch.X)
    # The direction of the monotone map is the sign of the rank correlation on the fit windows.
    rank_correlation = float(spearmanr(level, batch.y_share)[0])
    increasing = rank_correlation >= 0.0
    isotonic = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=increasing, out_of_bounds="clip")
    isotonic.fit(level, batch.y_share)
    fitted = isotonic.predict(level)
    record = {
        "fit_pool": "fit backgrounds and fit hulls of the design (vnoise.analysis.holdout)",
        "fit_n": FIT_N,
        "fit_seed": FIT_SEED,
        "constants": constants,
        "physics_variant": PROBE_VARIANT,
        "physics_q": q,
        "physics_q_rmse": {str(key): value for key, value in q_errors.items()},
        "level_variant": PROBE_VARIANT,
        "level_increasing": increasing,
        "level_rank_correlation": rank_correlation,
        "level_thresholds_db": [float(v) for v in isotonic.X_thresholds_],
        "level_thresholds_share": [float(v) for v in isotonic.y_thresholds_],
        "level_fit_rmse": ev.rmse(batch.y_share, fitted),
        "constant_fit_rmse": ev.rmse(batch.y_share, np.full(FIT_N, constants[PROBE_VARIANT])),
    }
    BASELINE_FIT.write_text(json.dumps(record, indent=2) + "\n")
    _say(f"baseline fit: q={q}, constants={ {k: round(v, 4) for k, v in constants.items()} }")
    return 0


# --- real ---------------------------------------------------------------------------------------


def cmd_real(_: argparse.Namespace) -> int:
    """The unaugmented windows of the evidence and their band levels."""
    from vnoise.analysis import realdata

    frame = realdata.evaluated_windows()
    X = realdata.load_windows(frame)
    REAL.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(REAL / "windows.parquet", index=False)
    _save(REAL / "X.npz", X=X)
    counts = frame.groupby(["tier", "site_id"]).size()
    _say(f"real windows: {len(frame)}\n{counts.to_string()}")
    return 0


# --- twins --------------------------------------------------------------------------------------


def cmd_twins(_: argparse.Namespace) -> int:
    """Copy the twin runs and their 16-set validation scores into the cache."""
    from vnoise.io.checksums import file_digest
    from vnoise.predict import read_record

    missing = []
    sources: dict[str, Any] = {}
    for name, source in TWIN_RUNS.items():
        origin, target = ROOT / source, TWINS / name
        if not target.exists():
            if not origin.is_dir():
                missing.append(f"{name}: {source} is gone; train the twin again with vnoise.train")
                continue
            shutil.copytree(origin, target)
        record = read_record(target)
        sources[name] = {
            "source": source,
            "family": record.get("config_name"),
            "variants": record.get("variants") or [record.get("variant")],
            "split": record.get("split"),
            "seed": record.get("seed"),
            "git_commit": record.get("git_commit"),
            "run_json_sha256": file_digest(target / "run.json"),
        }
        _say(f"twin {name}: {record.get('config_name')} on {sources[name]['variants']}")
    for cid, source in TWIN_EVALS.items():
        target = TWINS_EVAL / cid
        target.mkdir(parents=True, exist_ok=True)
        for file in EVAL_FILES:
            if (target / file).exists():
                continue
            origin = ROOT / source / file
            if not origin.is_file():
                missing.append(f"{cid}: {source}/{file} is gone")
                continue
            shutil.copyfile(origin, target / file)
        sources.setdefault(cid, {})["evaluation_source"] = source
    (TWINS / "SOURCES.json").write_text(json.dumps(sources, indent=2) + "\n")
    for line in missing:
        print(f"MISSING {line}")
    return 1 if missing else 0


# --- predict ------------------------------------------------------------------------------------


class HeldOut:
    """The held-out ensemble and its two members, predicted once per window."""

    def __init__(self) -> None:
        from vnoise.predict import load_predictor, read_record

        record = read_record(HOLDOUT_MODEL)
        self.record = record
        self.members = [
            (
                str(member["family"]),
                float(member["weight"]),
                load_predictor(HOLDOUT_MODEL / str(member["dir"])),
                HOLDOUT_MODEL / str(member["dir"]),
            )
            for member in record["members"]
        ]
        self.lam = float(record["calibration"]["lambda"])
        self.prior_mean = float(record["calibration"]["prior_mean"])
        self.full = load_predictor(HOLDOUT_MODEL)

    def member_dir(self, family: str) -> Path:
        return next(folder for name, _, _, folder in self.members if name == family)

    def predict(self, X: np.ndarray) -> dict[str, np.ndarray]:
        """Shares of the members and of the ensemble (``ens``), and their scores."""
        from vnoise.predict import shrink

        X = np.asarray(X, dtype=np.float32)
        out: dict[str, np.ndarray] = {}
        blend = np.zeros(len(X), dtype=np.float64)
        for family, weight, predict, _ in self.members:
            share, score = predict(X)
            out[family], out[f"{family}_score"] = share, score
            blend += weight * np.asarray(share, dtype=np.float64)
        blend = np.clip(blend, 0.0, 1.0)
        out["ens"], out["ens_score"] = shrink(blend, self.lam, self.prior_mean), blend
        return out

    def self_check(self, X: np.ndarray) -> float:
        """Largest gap between ``predict`` and the saved ensemble's own predictor."""
        share, score = self.full(np.asarray(X, dtype=np.float32))
        mine = self.predict(X)
        return float(
            max(np.abs(share - mine["ens"]).max(), np.abs(score - mine["ens_score"]).max())
        )


def _baselines() -> dict[str, Callable[[np.ndarray], np.ndarray]]:
    from vnoise import baselines
    from vnoise.analysis import realdata

    fitted = json.loads(BASELINE_FIT.read_text())
    q = float(fitted["physics_q"])
    xs = np.asarray(fitted["level_thresholds_db"])
    ys = np.asarray(fitted["level_thresholds_share"])
    fallback = float(fitted["constants"][PROBE_VARIANT])

    def level(X: np.ndarray) -> np.ndarray:
        received = realdata.window_level_db(X)
        return np.where(np.isfinite(received), np.interp(received, xs, ys), fallback)

    return {"physics": lambda X: baselines.excess_energy_share(X, q), "level": level}


def _flat(prefix: str, values: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    return {f"{prefix}__{key}": value for key, value in values.items()}


def cmd_predict(args: argparse.Namespace) -> int:
    from vnoise import eval as ev
    from vnoise.analysis import controlled, interpret, perturb
    from vnoise.features import feature_names, window_features
    from vnoise.models.gbdt import GBDTModel
    from vnoise.predict import load_predictor, read_record
    from vnoise.train_lovo import all_frozen_sets

    model = HeldOut()
    simple = _baselines()
    parts = set(
        args.parts
        or [
            "controlled",
            "selection",
            "real",
            "ablations",
            "probe",
            "occlusion",
            "interpret",
            "twins",
        ]
    )

    def everything(X: np.ndarray) -> dict[str, np.ndarray]:
        out = model.predict(X)
        for name, function in simple.items():
            out[name] = function(X)
        return out

    sets = {
        (variant, tier): controlled.load_set(controlled.set_path(CONTROLLED, variant, tier))
        for variant in variants()
        for tier in TIERS
    }
    probe_sets = [sets[(PROBE_VARIANT, tier)] for tier in TIERS]
    gap = model.self_check(probe_sets[0].X[:500])
    _say(f"ensemble self-check on 500 windows: largest difference {gap:.2e}")
    if gap > 1e-9:
        raise RuntimeError("the member blend differs from the saved ensemble's predictor")

    if "controlled" in parts:
        arrays: dict[str, np.ndarray] = {}
        for (variant, tier), data in sets.items():
            arrays.update(_flat(f"{variant}__{tier}", everything(data.X)))
            _say(f"controlled {variant}/{tier}")
        _save(PREDICTIONS / "controlled.npz", **arrays)

    if "selection" in parts:
        arrays = {}
        for variant, split in all_frozen_sets():
            valset = ev.load_val(variant, split)
            key = f"{variant}__{split}"
            arrays.update(_flat(key, everything(valset.X)))
            arrays[f"{key}__y_share"] = valset.y_share
            arrays[f"{key}__y_added"] = valset.y_added
            arrays[f"{key}__bg_cluster"] = valset.meta["bg_cluster"].to_numpy(dtype=str)
            arrays[f"{key}__hull_id"] = valset.meta["hull_id"].to_numpy(dtype=str)
            arrays[f"{key}__site_id"] = valset.meta["site_id"].to_numpy().astype(np.int64)
            _say(f"selection {variant}/{split}")
        _save(PREDICTIONS / "selection.npz", **arrays)

    if "real" in parts:
        with np.load(REAL / "X.npz") as data:
            X = data["X"]
        out = everything(X)
        contributions, share = interpret.nn_cell_contributions(model.member_dir("nn"), X)
        gap = float(np.abs(np.clip(share, 0.0, 1.0) - out["nn"]).max())
        _say(f"real: {len(X)} windows; contributions against the member's share: {gap:.2e}")
        _save(PREDICTIONS / "real.npz", nn_contrib=contributions.astype(np.float16), **out)

    if "ablations" in parts:
        arrays = {}
        for index, data in enumerate(probe_sets):
            for number, condition in enumerate(perturb.ABLATIONS):
                rng = np.random.default_rng(
                    [perturb.PROBE_SEED, index, ABLATION_SEED_OFFSET + number]
                )
                X, y, added = perturb.perturb(data, condition, rng)
                key = f"{condition}__{data.tier}"
                arrays.update(_flat(key, everything(X)))
                arrays[f"{key}__y_share"], arrays[f"{key}__y_added"] = y, added
            _say(f"ablations {data.tier}")
        _save(PREDICTIONS / "ablations.npz", **arrays)

    if "probe" in parts:
        arrays = {}
        for index, data in enumerate(probe_sets):
            for condition in perturb.PROBE_CONDITIONS:
                X, y, added = perturb.perturb(data, condition, perturb.probe_rng(index, condition))
                key = f"{condition}__{data.tier}"
                arrays.update(_flat(key, everything(X)))
                arrays[f"{key}__y_share"], arrays[f"{key}__y_added"] = y, added
            _say(f"probe on the fresh sets: {data.tier}")
        _save(PREDICTIONS / "probe_heldout.npz", **arrays)

    if "occlusion" in parts:
        arrays = {}
        for data in probe_sets:
            for name, keep in interpret.occlusion_keeps().items():
                X, y, added = perturb.mask_cells(data, keep)
                key = f"{name}__{data.tier}"
                arrays.update(_flat(key, model.predict(X)))
                arrays[f"{key}__y_share"], arrays[f"{key}__y_added"] = y, added
            _say(f"occlusion {data.tier}")
        _save(PREDICTIONS / "occlusion.npz", **arrays)

    if "interpret" in parts:
        arrays = {}
        tables = []
        tree = GBDTModel.load(model.member_dir("gbdt") / "model.joblib")
        if list(tree.feature_names) != feature_names():
            raise RuntimeError("the tree member was fitted on other feature columns")
        for data in probe_sets:
            contributions, _ = interpret.nn_cell_contributions(model.member_dir("nn"), data.X)
            arrays[f"nn_contrib__{data.tier}"] = contributions
            table = interpret.permutation_importance(
                tree.predict, window_features(data.X), data.y_share, interpret.feature_groups()
            )
            table.insert(0, "tier", data.tier)
            tables.append(table)
            _say(f"interpret {data.tier}")
        _save(PREDICTIONS / "interpret.npz", **arrays)
        pd.concat(tables, ignore_index=True).to_csv(
            PREDICTIONS / "interpret_gbdt_groups.csv", index=False
        )

    if "twins" in parts:
        arrays = {}
        predictors = {name: load_predictor(TWINS / name) for name in TWIN_RUNS}
        described = {
            name: {"family": read_record(TWINS / name).get("config_name")} for name in TWIN_RUNS
        }
        (PREDICTIONS / "probe_twins.json").write_text(json.dumps(described, indent=2) + "\n")
        for index, split in enumerate(TIERS):
            valset = ev.load_val(PROBE_VARIANT, split)
            for condition in perturb.PROBE_CONDITIONS:
                X, y, added = perturb.perturb(
                    valset, condition, perturb.probe_rng(index, condition)
                )
                key = f"{condition}__{split}"
                arrays[f"{key}__y_share"], arrays[f"{key}__y_added"] = y, added
                for name, predict in predictors.items():
                    share, score = predict(X)
                    arrays[f"{key}__{name}"] = share
                    arrays[f"{key}__{name}_score"] = score
                _say(f"probe with the twins: {condition}/{split}")
        _save(PREDICTIONS / "probe_twins.npz", **arrays)
    return 0


# --- manifest -----------------------------------------------------------------------------------


def cmd_manifest(_: argparse.Namespace) -> int:
    """SHA-256 of every cache file, committed so that results are tied to an exact cache."""
    from vnoise.io.checksums import file_digest

    rows = []
    for path in sorted(p for p in CACHE.rglob("*") if p.is_file() and p.name != ".DS_Store"):
        rows.append(
            {
                "path": path.relative_to(CACHE).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": file_digest(path),
            }
        )
    CACHE_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(CACHE_MANIFEST, index=False)
    total = sum(row["bytes"] for row in rows)
    _say(f"wrote {CACHE_MANIFEST.relative_to(ROOT)}: {len(rows)} files, {total / 1e6:.1f} MB")
    return 0


def cmd_all(args: argparse.Namespace) -> int:
    for command in (cmd_design, cmd_simulate, cmd_real, cmd_twins, cmd_predict, cmd_manifest):
        code = command(args)
        if code:
            return code
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/code/build_cache.py")
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="train the held-out model of DECISIONS D-036")
    train.add_argument("--root", default=str(HOLDOUT), help="folder of the held-out model")
    train.add_argument("--steps", type=int, default=None, help="network steps (smoke runs)")
    train.add_argument("--windows", type=int, default=None, help="tree windows (smoke runs)")
    train.add_argument("--members-only", action="store_true", help="leave the ensemble for later")
    train.add_argument("--allow-dirty", action="store_true", help="smoke runs only")
    train.set_defaults(run=cmd_train)
    for name, command, text in (
        ("design", cmd_design, "tables of the held-out design, station table"),
        ("simulate", cmd_simulate, "controlled sets and baseline fits"),
        ("real", cmd_real, "unaugmented held-out windows"),
        ("twins", cmd_twins, "copy the stage-S2 twins and their scores"),
        ("manifest", cmd_manifest, "write writeup/results/cache_manifest.csv"),
    ):
        sub.add_parser(name, help=text).set_defaults(run=command, parts=None)
    for name, command in (("predict", cmd_predict), ("all", cmd_all)):
        part = sub.add_parser(name, help="model predictions" if name == "predict" else "all")
        part.add_argument("--parts", nargs="*", default=None, help="only these parts")
        part.set_defaults(run=command)
    args = parser.parse_args(argv)
    return int(args.run(args))


if __name__ == "__main__":
    sys.exit(main())

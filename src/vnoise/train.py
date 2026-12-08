"""Training, evaluation and candidate records of stage S2.

Command line (``./run python -m vnoise.train <command>``)::

    fit --config configs/models/gbdt-hgb.yaml --variant v6-mix --split train --seed 1 --out DIR
    fit --config ... --split all --cid <cid>      # final version of a declared candidate
    evaluate DIR [DIR ...]                         # frozen validation sets -> DIR/scores.csv
    select --runs DIR [DIR ...]                    # candidate-pair rule of DECISIONS D-020
    card <cid> --twin DIR                          # submission + candidates/<cid>/card.yaml
    report --round N --runs DIR [DIR ...] --baselines CSV --out reports/s2_r<N>.md
        [--stress-baselines CSV --selection CSV --c6-reference DIR --cids CID ...]

Network configurations may name an input design (``inputs``, DECISIONS D-023; default
``standard``) and tree configurations a feature set (``features``; default
``vnoise.features.window_features``); both are kept in ``run.json`` and read back by
``vnoise.predict``. The stress battery of round 2 lives in ``vnoise.train_stress``.

Training data: every window is simulated on the fly by ``vnoise.sim.make_batch`` from
the split named on the command line. ``train`` (training backgrounds and hulls) is
used by every model whose validation scores are reported; ``all`` only by the final
version of a declared candidate, after its validation (FACTS F-27, DECISIONS D-010).
The frozen validation sets of ``vnoise.eval`` only score finished models; the monitor
windows of a network run are fresh windows of the held-out splits, logged and never
used to choose anything automatically.

A final version (``--cid``) refuses to train unless ``chain/DECISIONS.md`` at HEAD
holds exactly one entry naming the candidate and ``src/``, ``configs/`` and the
decision file have no uncommitted change (SPEC AC5); the commit is recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import resource
import subprocess
import sys
import time
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from itertools import count
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from vnoise import eval as ev
from vnoise.features import (
    DEFAULT_TREE_FEATURES,
    cell_fractions,
    energy_weights,
    nn_input_design,
    tree_feature_set,
)
from vnoise.io.checksums import file_digest, write_manifest
from vnoise.io.paths import CANDIDATES, ROOT
from vnoise.predict import ARTIFACTS, RUN_RECORD, load_predictor, predict_candidate, read_record
from vnoise.sim import make_batch
from vnoise.sim import variants as registry

TRAIN_SPLITS = ("train", "all")
DECISIONS = ROOT / "chain" / "DECISIONS.md"
MANIFEST = "MANIFEST.sha256"
CALIBRATION_SPLIT = (
    "data/processed/val (frozen validation sets of vnoise.eval; used only to score and "
    "choose between declared models; no calibration parameter is fitted)"
)
HARDWARE_NOTE = "MacBook Air, Apple M5, 10 CPU cores, macOS arm64 (SPEC Constraints)"


# --- configuration and bookkeeping ------------------------------------------------------------


def load_config(path: str | Path) -> dict[str, Any]:
    """A model configuration of ``configs/models/``: name, family and its sections."""
    path = Path(path)
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("family") not in ("gbdt", "nn"):
        raise ValueError(f"{path}: 'family' must be gbdt or nn")
    for key in ("name", "data"):
        if key not in config:
            raise ValueError(f"{path}: missing key {key!r}")
    needed = ("params",) if config["family"] == "gbdt" else ("model", "train", "monitor")
    for key in needed:
        if key not in config:
            raise ValueError(f"{path}: missing key {key!r}")
    if config["family"] == "nn":
        nn_input_design(str(config.get("inputs", "standard")))
    else:
        tree_feature_set(str(config.get("features", DEFAULT_TREE_FEATURES)))
    return config


def input_design_name(config: dict[str, Any]) -> str:
    """The network input design of a configuration (``standard`` when it names none)."""
    return str(config.get("inputs", "standard"))


def feature_set_name(config: dict[str, Any]) -> str:
    """The tree feature set of a configuration (the standard one when it names none)."""
    return str(config.get("features", DEFAULT_TREE_FEATURES))


def _rel(path: str | Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def git_head() -> str:
    try:
        return _git("rev-parse", "HEAD")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def git_dirty(*paths: str) -> str:
    try:
        return _git("status", "--porcelain", "--", *(paths or ("src", "configs")))
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def chunk_seed(config: dict[str, Any], seed: int, chunk: int) -> int:
    """Seed of chunk ``chunk`` of a run with seed ``seed``: base + stride x seed + chunk."""
    data = config["data"]
    return int(data["seed_base"]) + int(data["seed_stride"]) * int(seed) + int(chunk)


def _peak_rss_mb() -> float:
    unit = 1024 * 1024 if sys.platform == "darwin" else 1024
    own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    children = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(own, children) / unit, 1)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _versions() -> dict[str, str]:
    import numpy
    import scipy

    found = {"python": platform.python_version(), "numpy": numpy.__version__}
    found["scipy"] = scipy.__version__
    try:
        import sklearn

        found["scikit-learn"] = sklearn.__version__
    except ImportError:
        pass
    try:
        import torch

        found["torch"] = torch.__version__
    except ImportError:
        pass
    return found


class _Log:
    def __init__(self, path: Path):
        self.path = path

    def __call__(self, message: str) -> None:
        line = f"{_now()} {message}"
        print(line, flush=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


# --- declared candidates ----------------------------------------------------------------------


def decision_entries(text: str) -> dict[str, str]:
    """``{D-xxx: heading and body}`` of every entry of a DECISIONS text."""
    from vnoise.checks.s1 import decision_entries as parse

    return parse(text)


def entries_naming(text: str, cid: str) -> list[str]:
    """Ids of the DECISIONS entries that name candidate ``cid`` in backquotes."""
    return [key for key, body in decision_entries(text).items() if f"`{cid}`" in body]


def require_declared(cid: str) -> tuple[str, str]:
    """``(decision id, HEAD commit)`` for the final version of candidate ``cid``.

    Refuses when the decision file, ``src/`` or ``configs/`` has uncommitted changes, or
    when the committed decision file does not name the candidate in exactly one entry.
    """
    dirty = git_dirty("src", "configs", "chain/DECISIONS.md")
    if dirty:
        raise RuntimeError(f"commit first; uncommitted changes:\n{dirty}")
    head = git_head()
    text = _git("show", "HEAD:chain/DECISIONS.md")
    named = entries_naming(text, cid)
    if len(named) != 1:
        raise RuntimeError(
            f"candidate {cid!r} must be named in exactly one committed DECISIONS entry, "
            f"found {named}"
        )
    return named[0], head


# --- gradient-boosted trees ---------------------------------------------------------------


def fit_gbdt(
    config: dict[str, Any],
    variant: str,
    split: str,
    seed: int,
    out_dir: Path,
    log: Callable[[str], None],
    *,
    make: Callable[..., Any] = make_batch,
) -> dict[str, Any]:
    from vnoise.models.gbdt import GBDTModel

    data = config["data"]
    feature_set = tree_feature_set(feature_set_name(config))
    total, size = int(data["windows"]), int(data["chunk"])
    features, targets = [], []
    for chunk in range(math.ceil(total / size)):
        n = min(size, total - chunk * size)
        batch = make(variant, n, split, chunk_seed(config, seed, chunk))
        features.append(feature_set.function(batch.X))
        targets.append(np.asarray(batch.y_share, dtype=np.float64))
        log(f"chunk {chunk}: {n} windows simulated and summarised")
    F = np.concatenate(features)
    y = np.concatenate(targets)
    log(f"fitting trees on {F.shape[0]} windows x {F.shape[1]} features ({feature_set.name})")
    model = GBDTModel(dict(config["params"]), feature_set.names()).fit(F, y, seed=seed)
    model.save(out_dir / "model.joblib")
    fitted = model.predict(F)
    log(f"trees: {model.n_iter} iterations; training RMSE {ev.rmse(y, fitted):.4f}")
    return {
        "model_file": "model.joblib",
        "n_windows": int(len(y)),
        "n_iter": model.n_iter,
        "train_rmse": ev.rmse(y, fitted),
        "train_mean_target": float(y.mean()),
    }


# --- network ------------------------------------------------------------------------------------


def nn_chunk_from_batch(batch: Any, inputs: str = "standard") -> dict[str, np.ndarray]:
    """Network inputs (design ``inputs``) and targets of a batch made with ``components=True``."""
    if batch.added is None or batch.mixture is None:
        raise ValueError("the batch needs components=True")
    cells, side, mask = nn_input_design(inputs).function(batch.X)
    return {
        "cells": cells,
        "side": side,
        "mask": mask,
        "weights": energy_weights(batch.X),
        "fraction": cell_fractions(batch.added, batch.mixture),
        "y_share": np.asarray(batch.y_share, dtype=np.float32),
        "y_added": np.asarray(batch.y_added, dtype=np.float32),
    }


def make_nn_chunk(
    variant: str, split: str, seed: int, n: int, inputs: str = "standard"
) -> dict[str, np.ndarray]:
    """One chunk of simulated training windows turned into network inputs and targets."""
    return nn_chunk_from_batch(make_batch(variant, n, split, seed, components=True), inputs)


class ChunkStream:
    """Chunks in a fixed seed order, simulated ahead by worker threads.

    Results are taken in submission order, so the data a run sees does not depend on
    timing. Threads, not processes: the development sandbox refuses the semaphore-limit
    query of Python's process pool, and torch releases the interpreter lock while it
    computes, so one simulating thread keeps up with the optimiser. ``producers = 0``
    simulates in the calling thread (tests).
    """

    def __init__(
        self,
        variant: str,
        split: str,
        seeds: Iterator[int],
        n: int,
        *,
        producers: int,
        lookahead: int,
        make: Callable[..., dict[str, np.ndarray]] = make_nn_chunk,
    ):
        self.args = (variant, split)
        self.seeds = seeds
        self.n = n
        self.make = make
        self.lookahead = max(1, lookahead)
        self.pool = ThreadPoolExecutor(max_workers=producers) if producers > 0 else None
        self.pending: deque[Future] = deque()

    def __iter__(self) -> Iterator[dict[str, np.ndarray]]:
        if self.pool is None:
            for seed in self.seeds:
                yield self.make(*self.args, seed, self.n)
            return
        exhausted = False
        while True:
            while not exhausted and len(self.pending) < self.lookahead:
                try:
                    seed = next(self.seeds)
                except StopIteration:
                    exhausted = True
                    break
                self.pending.append(self.pool.submit(self.make, *self.args, seed, self.n))
            if not self.pending:
                return
            yield self.pending.popleft().result()

    def close(self) -> None:
        if self.pool is not None:
            for future in self.pending:
                future.cancel()
            self.pool.shutdown(wait=True, cancel_futures=True)


def lr_factor(step: int, total: int, warmup_fraction: float, final_fraction: float) -> float:
    """Learning-rate multiplier: linear warm-up, then cosine decay to ``final_fraction``."""
    warmup = max(1, int(round(warmup_fraction * total)))
    if step < warmup:
        return (step + 1) / warmup
    progress = min(1.0, (step - warmup) / max(1, total - warmup))
    return final_fraction + (1.0 - final_fraction) * 0.5 * (1.0 + math.cos(math.pi * progress))


def monitor_sets(
    config: dict[str, Any], variant: str, *, make: Callable[..., Any] = make_batch
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Fresh windows of the run's variant from the held-out splits, for the training log."""
    monitor = config["monitor"]
    sets = {}
    for split in ev.VAL_SPLITS:
        batch = make(variant, int(monitor["windows"]), split, int(monitor["seed"]))
        sets[split] = (batch.X, np.asarray(batch.y_share))
    return sets


def fit_nn(
    config: dict[str, Any],
    variant: str,
    split: str,
    seed: int,
    out_dir: Path,
    log: Callable[[str], None],
    *,
    device: str = "cpu",
    make_chunk: Callable[..., dict[str, np.ndarray]] | None = None,
    make: Callable[..., Any] = make_batch,
) -> dict[str, Any]:
    import torch

    from vnoise.models import nn as network
    from vnoise.predict import nn_forward

    train, data = config["train"], config["data"]
    design = nn_input_design(input_design_name(config))
    sizes = network.MixerConfig(**config["model"])
    if (sizes.channels_in, sizes.side_in) != (len(design.channels), len(design.side)):
        raise ValueError(
            f"input design {design.name!r} gives {len(design.channels)} channels and "
            f"{len(design.side)} side values; the network expects {sizes.channels_in} and "
            f"{sizes.side_in}"
        )
    if make_chunk is None:
        make_chunk = partial(make_nn_chunk, inputs=design.name)
    steps, batch_size = int(train["steps"]), int(train["batch"])
    torch.manual_seed(int(seed))
    torch.set_num_threads(int(train["threads"]))
    model = network.TFMixer(sizes).to(device)
    optimiser = torch.optim.AdamW(
        model.parameters(), lr=float(train["lr"]), weight_decay=float(train["weight_decay"])
    )
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimiser,
        lambda s: lr_factor(
            s, steps, float(train["warmup_fraction"]), float(train["final_lr_fraction"])
        ),
    )
    monitor = monitor_sets(config, variant, make=make)
    stream = ChunkStream(
        variant,
        split,
        (chunk_seed(config, seed, c) for c in count()),
        int(data["chunk"]),
        producers=int(data["producers"]),
        lookahead=int(data["lookahead"]),
        make=make_chunk,
    )
    rng = np.random.default_rng([int(seed), 7919])
    every, monitor_every = int(train["log_every"]), int(config["monitor"]["every"])
    step, start = 0, time.perf_counter()
    running: dict[str, float] = {}
    history: list[dict[str, Any]] = []
    try:
        for chunk in stream:
            order = rng.permutation(len(chunk["y_share"]))
            for first in range(0, len(order) - batch_size + 1, batch_size):
                rows = order[first : first + batch_size]
                t = {key: torch.from_numpy(value[rows]).to(device) for key, value in chunk.items()}
                share, fraction, logit = model(t["cells"], t["side"], t["mask"], t["weights"])
                loss, parts = network.loss_terms(
                    share,
                    fraction,
                    logit,
                    t["y_share"],
                    t["fraction"],
                    t["weights"],
                    t["y_added"],
                    cell_weight=float(train["cell_weight"]),
                    presence_weight=float(train["presence_weight"]),
                )
                if not torch.isfinite(loss):
                    raise FloatingPointError(f"loss is not finite at step {step}")
                optimiser.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), float(train["grad_clip"]))
                optimiser.step()
                schedule.step()
                step += 1
                for key, value in parts.items():
                    running[key] = running.get(key, 0.0) + value
                if step % every == 0:
                    rate = step * batch_size / (time.perf_counter() - start)
                    means = " ".join(f"{k}={v / every:.5f}" for k, v in running.items())
                    log(f"step {step}/{steps} {means} lr={schedule.get_last_lr()[0]:.2e} "
                        f"windows/s={rate:.0f}")  # fmt: skip
                    running = {}
                if step % monitor_every == 0 or step == steps:
                    scores = {}
                    for name, (X, y) in monitor.items():
                        predicted, _ = nn_forward(
                            model, X, threads=int(train["threads"]), inputs=design.name
                        )
                        scores[name] = 1.0 - ev.rmse(y, predicted)
                    history.append({"step": step, **scores})
                    log(
                        f"monitor step {step}: "
                        + ", ".join(f"{k} 1-RMSE {v:.4f}" for k, v in scores.items())
                    )
                if step >= steps:
                    break
            if step >= steps:
                break
    finally:
        stream.close()
    seconds = time.perf_counter() - start
    model = model.to("cpu")
    extra = {"variant": variant, "split": split, "seed": seed, "inputs": design.name}
    network.save(model, out_dir / "model.pt", extra=extra)
    return {
        "model_file": "model.pt",
        "n_windows": steps * batch_size,
        "steps": steps,
        "params": network.count_parameters(model),
        "train_seconds": round(seconds, 1),
        "windows_per_s": round(steps * batch_size / seconds, 1),
        "monitor_history": history,
    }


# --- one run ------------------------------------------------------------------------------------


def fit(
    config_path: str | Path,
    variant: str,
    split: str,
    seed: int,
    *,
    out: str | Path | None = None,
    cid: str | None = None,
    steps: int | None = None,
    device: str = "cpu",
) -> Path:
    """Train one model and write its directory: weights, ``run.json``, log and manifest."""
    config = load_config(config_path)
    if variant not in registry.list_variants():
        raise ValueError(
            f"unknown variant {variant!r}; frozen variants: {registry.list_variants()}"
        )
    if split not in TRAIN_SPLITS:
        raise ValueError(f"training split must be one of {TRAIN_SPLITS}, got {split!r}")
    if steps is not None:
        if config["family"] != "nn":
            raise ValueError("--steps applies to network runs only")
        config["train"]["steps"] = int(steps)
    decision, head = None, git_head()
    if cid is not None:
        decision, head = require_declared(cid)
        out_dir = ARTIFACTS / cid
        if (out_dir / RUN_RECORD).exists():
            raise RuntimeError(f"{out_dir} already holds a trained model; it is never overwritten")
    elif out is None:
        raise ValueError("give --out for a run that is not a declared candidate")
    else:
        out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    log = _Log(out_dir / "train.log")
    record: dict[str, Any] = {
        "run_id": out_dir.name,
        "family": config["family"],
        "config_name": config["name"],
        "config_path": _rel(config_path),
        "config_sha256": file_digest(Path(config_path)),
        "config": config,
        "variant": variant,
        "variant_sha256": registry.config_sha256(variant),
        "split": split,
        "seed": int(seed),
        "cid": cid,
        "decision": decision,
        "git_commit": head,
        "git_dirty": bool(git_dirty()),
        "started_utc": _now(),
        "device": device,
        "hardware": HARDWARE_NOTE,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "versions": _versions(),
    }
    log(f"fit {config['name']} on {variant}/{split} seed {seed} -> {_rel(out_dir)}")
    start = time.perf_counter()
    if config["family"] == "gbdt":
        result = fit_gbdt(config, variant, split, seed, out_dir, log)
    else:
        result = fit_nn(config, variant, split, seed, out_dir, log, device=device)
    record.update(result)
    model_path = out_dir / record["model_file"]
    record.update(
        {
            "seconds": round(time.perf_counter() - start, 1),
            "finished_utc": _now(),
            "peak_rss_mb": _peak_rss_mb(),
            "model_bytes": model_path.stat().st_size,
            "model_sha256": file_digest(model_path),
        }
    )
    (out_dir / RUN_RECORD).write_text(json.dumps(record, indent=2, default=str) + "\n")
    write_manifest([model_path, out_dir / RUN_RECORD], out_dir, out_dir / MANIFEST)
    log(f"done in {record['seconds']} s; peak memory {record['peak_rss_mb']} MB")
    return out_dir


# --- evaluation ------------------------------------------------------------------------------


def _memo(predict: Callable[[np.ndarray], Any]) -> Callable[[np.ndarray], Any]:
    cache: dict[str, Any] = {}

    def cached(X: np.ndarray) -> Any:
        key = hashlib.sha1(np.ascontiguousarray(X).tobytes()).hexdigest()
        if key not in cache:
            cache[key] = predict(X)
        return cache[key]

    return cached


def evaluate_run(
    run_dir: str | Path, *, b: int = ev.BOOTSTRAP_B, out_dir: str | Path | None = None
) -> pd.DataFrame:
    """Score a run on every frozen set; write ``scores.csv``, ``by_station.csv`` and the
    validation predictions (``val_predictions.npz``) into ``out_dir`` (default: the run)."""
    run_dir = Path(run_dir)
    target = Path(out_dir) if out_dir is not None else run_dir
    target.mkdir(parents=True, exist_ok=True)
    predict = _memo(load_predictor(run_dir))
    table = ev.evaluate(predict, b=b)
    by_station = ev.evaluate_by_station(predict)
    predictions = {}
    for variant, split in ev.frozen_sets():
        share, score = predict(ev.load_val(variant, split).X)
        predictions[f"{variant}__{split}__share"] = share
        predictions[f"{variant}__{split}__score"] = score
    table.to_csv(target / "scores.csv", index=False)
    by_station.to_csv(target / "by_station.csv", index=False)
    np.savez_compressed(target / "val_predictions.npz", **predictions)
    return table


def load_scores(run_dir: str | Path) -> pd.DataFrame:
    return pd.read_csv(Path(run_dir) / "scores.csv")


def baseline_table(cache: Path) -> pd.DataFrame:
    """The two S1 baselines on every frozen set (recomputed once with ``vnoise.baselines``)."""
    if cache.is_file():
        return pd.read_csv(cache)
    from vnoise import baselines

    table, _ = baselines.run_baselines()
    cache.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(cache, index=False)
    return table


def c6_verdict(scores: pd.DataFrame, baselines: pd.DataFrame) -> pd.DataFrame:
    """Per frozen set: the model's 1 - RMSE against both baselines (criterion C6)."""
    wide = baselines.pivot_table(
        index=["variant", "split"], columns="baseline", values="one_minus_rmse"
    ).reset_index()
    merged = scores[["variant", "split", "one_minus_rmse"]].merge(wide, on=["variant", "split"])
    merged["beats_both"] = (merged["one_minus_rmse"] > merged["constant"]) & (
        merged["one_minus_rmse"] > merged["physics"]
    )
    return merged


def _val_shares(run_dir: str | Path) -> np.ndarray:
    with np.load(Path(run_dir) / "val_predictions.npz") as data:
        return np.concatenate(
            [data[f"{variant}__{split}__share"] for variant, split in ev.frozen_sets()]
        )


def select_pair(
    runs: dict[str, Path], baselines: pd.DataFrame, combined: str = "v6-mix"
) -> tuple[str, pd.DataFrame]:
    """The pair rule of DECISIONS D-020 over one tree model per variant.

    Among the single variants whose model beats both baselines on every frozen set,
    choose the one whose validation predictions differ most (root mean square over all
    frozen windows) from the combined variant's model.
    """
    reference = _val_shares(runs[combined])
    rows = []
    for variant, run_dir in sorted(runs.items()):
        if variant == combined:
            continue
        difference = float(np.sqrt(np.mean((_val_shares(run_dir) - reference) ** 2)))
        verdict = c6_verdict(load_scores(run_dir), baselines)
        rows.append(
            {
                "variant": variant,
                "rms_difference": difference,
                "passes_c6": bool(verdict["beats_both"].all()),
                "mean_one_minus_rmse": float(
                    np.mean(load_scores(run_dir)["one_minus_rmse"].to_numpy())
                ),
            }
        )
    ranking = pd.DataFrame(rows).sort_values("rms_difference", ascending=False, ignore_index=True)
    passing = ranking[ranking["passes_c6"]]
    if passing.empty:
        raise RuntimeError("no single-variant model passes C6")
    return str(passing.iloc[0]["variant"]), ranking


# --- candidate card ------------------------------------------------------------------------------


def write_card(
    cid: str,
    twin_dir: str | Path,
    *,
    artifacts: Path = ARTIFACTS,
    candidates: Path = CANDIDATES,
    predict: Callable[..., dict[str, Any]] = predict_candidate,
) -> dict[str, Any]:
    """Write the candidate's submission (through ``vnoise.predict``) and its ``card.yaml``."""
    final_dir = Path(artifacts) / cid
    record = read_record(final_dir)
    twin = read_record(twin_dir)
    if record.get("cid") != cid or not record.get("decision"):
        raise RuntimeError(f"{final_dir} is not the final version of declared candidate {cid}")
    same = ("config_sha256", "variant", "seed", "family")
    differs = [key for key in same if record[key] != twin[key]]
    if differs or twin["split"] != "train":
        raise RuntimeError(f"the twin must be the same recipe on split train; differs in {differs}")
    inference = predict(cid, artifacts=artifacts, candidates=candidates)
    scores = load_scores(twin_dir)
    sets = {
        f"{row['variant']}/{row['split']}": {
            "one_minus_rmse": round(float(row["one_minus_rmse"]), 4),
            "ci95": [round(float(row["ci_low"]), 4), round(float(row["ci_high"]), 4)],
            "auc": round(float(row["auc"]), 3),
        }
        for row in scores.to_dict("records")
    }
    weights = [
        {"path": _rel(final_dir / record["model_file"]), "sha256": record["model_sha256"],
         "bytes": record["model_bytes"]}
    ]  # fmt: skip
    card = {
        "cid": cid,
        "created_utc": _now(),
        "git_commit": git_head(),
        "variant_ids": [record["variant"]],
        "family": record["config_name"],
        "seeds": [record["seed"]],
        "train_data": (
            f"{record['n_windows']:,} windows simulated during training by "
            f"vnoise.sim.make_batch('{record['variant']}', split='{record['split']}', seeds "
            f"from {record['config_path']}): released South African backgrounds and VTUAD "
            "v1.3.2 vessel clips of the split"
            + (
                " (split all: every station and every hull; FACTS F-27, final model after "
                "validation)"
                if record["split"] == "all"
                else ""
            )
        ),
        "val_scores": {
            "source": "twin: the same recipe and seed trained on split train",
            "twin_run": twin["run_id"],
            "mean_one_minus_rmse": round(float(np.mean(scores["one_minus_rmse"].to_numpy())), 4),
            "sets": sets,
        },
        "calibration_split": CALIBRATION_SPLIT,
        "infer_cmd": f"./run python -m vnoise.predict {cid}",
        "submission_sha256": inference["sha256"],
        "decision": record["decision"],
        "train_commit": record["git_commit"],
        "trained_utc": record["started_utc"],
        "config": record["config_path"],
        "config_sha256": record["config_sha256"],
        "weights": weights,
        "training": {
            "device": record["device"],
            "hardware": record["hardware"],
            "seconds": record["seconds"],
            "windows": record["n_windows"],
            "peak_rss_mb": record["peak_rss_mb"],
            "nondeterminism": (
                "seeded (torch, numpy, simulator); training is not guaranteed bit-exact "
                "across machines or thread counts; inference is (CPU, fixed threads and batch)"
            ),
        },
        "inference": {
            "device": "cpu",
            "seconds": inference["seconds"],
            "peak_rss_mb": inference["peak_rss_mb"],
            "model_bytes": record["model_bytes"],
        },
        "versions": record["versions"],
    }
    target = Path(candidates) / cid / "card.yaml"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(yaml.safe_dump(card, sort_keys=False, allow_unicode=True))
    return card


# --- command line ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.train")
    sub = parser.add_subparsers(dest="command", required=True)
    fit_cmd = sub.add_parser("fit", help="train one model")
    fit_cmd.add_argument("--config", type=Path, required=True)
    fit_cmd.add_argument("--variant", required=True)
    fit_cmd.add_argument("--split", default="train", choices=TRAIN_SPLITS)
    fit_cmd.add_argument("--seed", type=int, default=1)
    fit_cmd.add_argument("--out", type=Path, default=None)
    fit_cmd.add_argument("--cid", default=None, help="final version of a declared candidate")
    fit_cmd.add_argument("--steps", type=int, default=None, help="network steps (pilot runs)")
    fit_cmd.add_argument("--device", default="cpu")
    evaluate_cmd = sub.add_parser("evaluate", help="score runs on the frozen validation sets")
    evaluate_cmd.add_argument("runs", nargs="+", type=Path)
    evaluate_cmd.add_argument("--out", type=Path, default=None, help="output folder (one run)")
    select_cmd = sub.add_parser("select", help="candidate-pair rule over tree runs")
    select_cmd.add_argument("--runs", nargs="+", type=Path, required=True)
    select_cmd.add_argument("--baselines", type=Path, required=True)
    select_cmd.add_argument("--save", type=Path, default=None, help="write the ranking as CSV")
    report_cmd = sub.add_parser("report", help="write the round report")
    report_cmd.add_argument("--round", type=int, required=True)
    report_cmd.add_argument("--runs", nargs="+", type=Path, required=True)
    report_cmd.add_argument("--baselines", type=Path, required=True)
    report_cmd.add_argument("--pair-ranking", type=Path, default=None)
    report_cmd.add_argument("--smoke", nargs="*", type=Path, default=None)
    report_cmd.add_argument(
        "--stress-baselines",
        type=Path,
        default=None,
        help="baselines under the stress battery (vnoise.train_stress)",
    )
    report_cmd.add_argument(
        "--selection", type=Path, default=None, help="ranking of the round's candidate rule (CSV)"
    )
    report_cmd.add_argument(
        "--c6-reference",
        type=Path,
        default=None,
        help="twin of the best previous candidate (second part of C6)",
    )
    report_cmd.add_argument(
        "--cids",
        nargs="*",
        default=None,
        help="candidates of this round (default: every card of stage S2)",
    )
    report_cmd.add_argument("--out", type=Path, required=True)
    card_cmd = sub.add_parser("card", help="write a candidate's submission and card")
    card_cmd.add_argument("cid")
    card_cmd.add_argument("--twin", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "fit":
        out_dir = fit(args.config, args.variant, args.split, args.seed, out=args.out,
                      cid=args.cid, steps=args.steps, device=args.device)  # fmt: skip
        print(f"run written to {_rel(out_dir)}")
        return 0
    if args.command == "evaluate":
        if args.out is not None and len(args.runs) != 1:
            parser.error("--out needs exactly one run")
        for run_dir in args.runs:
            table = evaluate_run(run_dir, out_dir=args.out)
            print(f"== {_rel(run_dir)}")
            print(ev.format_table(table))
            print(f"mean 1-RMSE over {len(table)} sets: {table['one_minus_rmse'].mean():.4f}")
        return 0
    if args.command == "select":
        runs = {read_record(run_dir)["variant"]: Path(run_dir) for run_dir in args.runs}
        chosen, ranking = select_pair(runs, baseline_table(args.baselines))
        print(ranking.to_string(index=False))
        print(f"chosen single variant: {chosen}")
        if args.save is not None:
            ranking.to_csv(args.save, index=False)
        return 0
    if args.command == "report":
        from vnoise.train_report import write_report

        write_report(args.round, args.runs, args.baselines, args.out,
                     pair_ranking=args.pair_ranking, smoke=args.smoke,
                     stress_baselines=args.stress_baselines, selection=args.selection,
                     c6_reference=args.c6_reference, cids=args.cids)  # fmt: skip
        print(f"report written to {_rel(args.out)}")
        return 0
    card = write_card(args.cid, args.twin)
    print(f"wrote candidates/{args.cid}/card.yaml: submission_sha256={card['submission_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Training, evaluation and candidate records of stage S2.

Command line (``./run python -m vnoise.train <command>``)::

    fit --config configs/models/gbdt-hgb.yaml --variant v6-mix --split train --seed 1 --out DIR
    fit --config ... --variant v1-base v2-trajectory ... --out DIR   # equal-part mixture
    fit --config ... --split all --cid <cid> [--lovo-table CSV]     # final version of a candidate
    fit --config ... --split all --member-of <cid> --out DIR        # member of a declared ensemble
    ensemble --members DIR DIR ... (--out DIR | --cid <cid> [--lovo-table CSV])
    evaluate DIR [DIR ...]                         # frozen validation sets -> DIR/scores.csv
    select --runs DIR [DIR ...]                    # candidate-pair rule of DECISIONS D-020
    card <cid> --twin DIR [--twin-eval DIR]        # submission + candidates/<cid>/card.yaml
    report --round N --runs DIR [DIR ...] --baselines CSV --out reports/s2_r<N>.md
        [--stress-baselines CSV --selection CSV --c6-reference DIR --cids CID ...]

Network configurations may name an input design (``inputs``, DECISIONS D-023; default
``standard``) and tree configurations a feature set (``features``; default
``vnoise.features.window_features``); both are kept in ``run.json`` and read back by
``vnoise.predict``. The stress battery of round 2 lives in ``vnoise.train_stress``; the
leave-one-variant-out table and the shrink of round 3 (DECISIONS D-030) in
``vnoise.train_lovo``.

Training data: every window is simulated on the fly by ``vnoise.sim.make_batch`` from
the split named on the command line, from one frozen variant of either set
(``configs/variants`` or ``configs/variants-b``) or from several in equal parts. ``train``
(training backgrounds and hulls) is used by every model whose validation scores are
reported; ``all`` only by the final version of a declared candidate, after its validation
(FACTS F-27, DECISIONS D-010). The frozen validation sets of ``vnoise.eval`` only score
finished models; the monitor windows of a network run are fresh windows of the held-out
splits, logged and never used to choose anything automatically. ``run.json`` records the
mean share of the windows a model was trained on (``train_mean_share``), the prior mean of
the shrink of DECISIONS D-103.

A final version (``--cid``) refuses to train unless ``chain/DECISIONS.md`` at HEAD
holds exactly one entry naming the candidate and ``src/``, ``configs/`` and the
decision file have no uncommitted change (SPEC AC5); the commit is recorded. With
``--lovo-table`` (candidates built after the plan change), the committed
leave-one-variant-out table fixes lambda and the run records the shrink in ``run.json``,
which ``vnoise.predict`` applies.

An ensemble (round 4, DECISIONS D-033) is a run folder that holds copies of its members'
weights and records under ``members/`` and a ``run.json`` of family ``ensemble`` with
fixed weights (equal unless given); ``vnoise.predict`` averages the members' raw shares.
Its training mean share is the weighted mean of the members' values. The final version of
an ensemble candidate (``ensemble --cid``) takes only members trained on split ``all``
under a declaration: final versions of earlier candidates, or runs made with
``fit --member-of <cid>``, which checks the candidate's declaration like ``--cid`` does.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import resource
import shutil
import subprocess
import sys
import time
from collections import deque
from collections.abc import Callable, Iterator, Sequence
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
from vnoise.predict import (
    ARTIFACTS,
    ENSEMBLE,
    RUN_RECORD,
    WEIGHT_TOLERANCE,
    load_predictor,
    predict_candidate,
    read_record,
)
from vnoise.sim import Batch, make_batch
from vnoise.sim import variants as registry

TRAIN_SPLITS = ("train", "all")
DECISIONS = ROOT / "chain" / "DECISIONS.md"
MANIFEST = "MANIFEST.sha256"
MEMBERS_DIR = "members"  # sub-folder of an ensemble run that holds its members
MEMBER_FAMILIES = ("gbdt", "nn")
CALIBRATION_SPLIT = (
    "data/processed/val (frozen validation sets of vnoise.eval; used only to score and "
    "choose between declared models; no calibration parameter is fitted)"
)
CALIBRATION_SPLIT_SHRINK = (
    "data/processed/val and data/processed/val-b (frozen validation sets of vnoise.eval): "
    "lambda of the shrink comes from the leave-one-variant-out table on these sets named in "
    "'calibration'; prior_mean is the mean share of the candidate's own training windows "
    "(DECISIONS D-103, D-030)"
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


# --- training variants: one, or several in equal parts ---------------------------------------


def known_variants() -> list[str]:
    """Every frozen variant id: set A (``configs/variants``), then set B
    (``configs/variants-b``)."""
    return [*registry.list_variants(), *registry.list_variants_b()]


def variant_tuple(variant: str | Sequence[str]) -> tuple[str, ...]:
    """The training variants of a run: one id, or several ids mixed in equal parts."""
    ids = (variant,) if isinstance(variant, str) else tuple(str(v) for v in variant)
    if not ids:
        raise ValueError("name at least one training variant")
    if len(set(ids)) != len(ids):
        raise ValueError(f"a training variant is named twice: {list(ids)}")
    return ids


def variant_label(variant: str | Sequence[str]) -> str:
    """The id of a single variant, or the ids of a mixture joined by '+'."""
    return "+".join(variant_tuple(variant))


def mixture_counts(n: int, k: int) -> list[int]:
    """Windows per variant when ``n`` windows are shared by ``k`` variants as evenly as
    possible; the first ``n mod k`` variants get one window more."""
    base, extra = divmod(int(n), int(k))
    return [base + (1 if i < extra else 0) for i in range(int(k))]


def make_mixture(
    variant: str | Sequence[str],
    n: int,
    split: str,
    seed: int,
    *,
    components: bool = False,
    make: Callable[..., Any] = make_batch,
) -> Any:
    """``n`` simulated windows of one variant, or of several in equal parts, in the order named.

    A single variant gives exactly ``make(variant, n, split, seed)``, so a single-variant run
    sees the same windows as before mixtures existed. Every part of a mixture uses the same
    seed; the simulator's window generators also depend on the variant id
    (``vnoise.sim.core.window_rng``), so the parts are independent draws.
    """
    ids = variant_tuple(variant)
    if len(ids) == 1:
        return make(ids[0], n, split, seed, components=components)
    parts = [
        make(v, m, split, seed, components=components)
        for v, m in zip(ids, mixture_counts(n, len(ids)), strict=True)
        if m > 0
    ]
    if not parts:
        return make(ids[0], 0, split, seed, components=components)

    def joined(name: str) -> np.ndarray | None:
        values = [getattr(part, name) for part in parts]
        return None if any(value is None for value in values) else np.concatenate(values)

    return Batch(
        X=np.concatenate([part.X for part in parts]),
        y_share=np.concatenate([part.y_share for part in parts]),
        y_added=np.concatenate([part.y_added for part in parts]),
        meta=pd.concat([part.meta for part in parts], ignore_index=True),
        background=joined("background"),
        added=joined("added"),
        mixture=joined("mixture"),
    )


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
    variant: str | Sequence[str],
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
        batch = make_mixture(variant, n, split, chunk_seed(config, seed, chunk), make=make)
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
        "train_mean_share": float(y.mean()),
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
    variant: str | Sequence[str], split: str, seed: int, n: int, inputs: str = "standard"
) -> dict[str, np.ndarray]:
    """One chunk of simulated training windows (one variant, or several in equal parts)
    turned into network inputs and targets."""
    return nn_chunk_from_batch(make_mixture(variant, n, split, seed, components=True), inputs)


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
        variant: str | Sequence[str],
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
    config: dict[str, Any],
    variant: str | Sequence[str],
    *,
    make: Callable[..., Any] = make_batch,
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Fresh windows of the run's variant(s) from the held-out splits, for the training log."""
    monitor = config["monitor"]
    sets = {}
    for split in ev.VAL_SPLITS:
        batch = make_mixture(variant, int(monitor["windows"]), split, int(monitor["seed"]),
                             make=make)  # fmt: skip
        sets[split] = (batch.X, np.asarray(batch.y_share))
    return sets


def fit_nn(
    config: dict[str, Any],
    variant: str | Sequence[str],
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
    share_sum, share_count = 0.0, 0  # mean share of the windows actually trained on
    try:
        for chunk in stream:
            order = rng.permutation(len(chunk["y_share"]))
            for first in range(0, len(order) - batch_size + 1, batch_size):
                rows = order[first : first + batch_size]
                share_sum += float(chunk["y_share"][rows].astype(np.float64).sum())
                share_count += len(rows)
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
    extra = {
        "variant": variant_label(variant),
        "variants": list(variant_tuple(variant)),
        "split": split,
        "seed": seed,
        "inputs": design.name,
    }
    network.save(model, out_dir / "model.pt", extra=extra)
    return {
        "model_file": "model.pt",
        "n_windows": steps * batch_size,
        "steps": steps,
        "params": network.count_parameters(model),
        "train_seconds": round(seconds, 1),
        "windows_per_s": round(steps * batch_size / seconds, 1),
        "monitor_history": history,
        "train_mean_share": share_sum / share_count if share_count else float("nan"),
    }


def nn_training_mean_share(
    record: dict[str, Any], *, make: Callable[..., Any] = make_batch
) -> float:
    """Mean share of the windows a finished network run trained on, rebuilt from its record.

    Replays the run's chunk seeds and batch order (``fit_nn``) without training, for runs
    written before ``train_mean_share`` was recorded. The value equals what ``fit_nn``
    records for the same run.
    """
    config = record["config"]
    seed, split = int(record["seed"]), str(record["split"])
    variants = record.get("variants") or [record["variant"]]
    steps, batch_size = int(config["train"]["steps"]), int(config["train"]["batch"])
    n = int(config["data"]["chunk"])
    if n < batch_size or steps < 1:
        raise ValueError("a chunk must hold at least one batch and the run at least one step")
    rng = np.random.default_rng([seed, 7919])
    total, used, step = 0.0, 0, 0
    for chunk in count():
        y = np.asarray(
            make_mixture(variants, n, split, chunk_seed(config, seed, chunk), make=make).y_share,
            dtype=np.float32,
        )
        order = rng.permutation(len(y))
        for first in range(0, len(order) - batch_size + 1, batch_size):
            rows = order[first : first + batch_size]
            total += float(y[rows].astype(np.float64).sum())
            used += len(rows)
            step += 1
            if step >= steps:
                return total / used
    raise AssertionError("unreachable")  # pragma: no cover


# --- one run ------------------------------------------------------------------------------------


def committed_table(path: str | Path) -> tuple[Path, str]:
    """``(path, repository-relative path)`` of a leave-one-variant-out table that is tracked by
    git and has no uncommitted change; anything else is refused."""
    table = Path(path)
    if not table.is_file():
        raise FileNotFoundError(f"no table at {table}")
    rel = _rel(table)
    try:
        tracked = _git("ls-files", "--", rel)
    except (OSError, subprocess.CalledProcessError):
        tracked = ""
    if not tracked:
        raise RuntimeError(f"commit the table first (git add -f {rel}); it is not tracked")
    dirty = git_dirty(rel)
    if dirty:
        raise RuntimeError(f"commit the table first; uncommitted change:\n{dirty}")
    return table, rel


def fit(
    config_path: str | Path,
    variant: str | Sequence[str],
    split: str,
    seed: int,
    *,
    out: str | Path | None = None,
    cid: str | None = None,
    steps: int | None = None,
    device: str = "cpu",
    lovo_table: str | Path | None = None,
    member_of: str | None = None,
) -> Path:
    """Train one model and write its directory: weights, ``run.json``, log and manifest.

    ``member_of`` names the declared ensemble candidate this run will be a member of: the
    candidate's declaration is checked as for ``cid`` and recorded, and the run is written
    to ``out``.
    """
    if member_of is not None and cid is not None:
        raise ValueError("--member-of and --cid exclude each other")
    config = load_config(config_path)
    variants = variant_tuple(variant)
    unknown = [v for v in variants if v not in known_variants()]
    if unknown:
        raise ValueError(f"unknown variant {unknown}; frozen variants: {known_variants()}")
    if split not in TRAIN_SPLITS:
        raise ValueError(f"training split must be one of {TRAIN_SPLITS}, got {split!r}")
    if steps is not None:
        if config["family"] != "nn":
            raise ValueError("--steps applies to network runs only")
        config["train"]["steps"] = int(steps)
    if lovo_table is not None and cid is None:
        raise ValueError("--lovo-table applies to the final version of a declared candidate")
    shrink_lambda, table, table_rel = None, None, None
    if lovo_table is not None:
        from vnoise.train_lovo import lambda_from_table

        table, table_rel = committed_table(lovo_table)
        shrink_lambda = lambda_from_table(table)
    decision, head = None, git_head()
    if cid is not None:
        decision, head = require_declared(cid)
        out_dir = ARTIFACTS / cid
        if (out_dir / RUN_RECORD).exists():
            raise RuntimeError(f"{out_dir} already holds a trained model; it is never overwritten")
    elif out is None:
        raise ValueError("give --out for a run that is not a declared candidate")
    else:
        if member_of is not None:
            decision, head = require_declared(member_of)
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
        "variant": variant_label(variants),
        "variants": list(variants),
        "variant_sha256": (
            registry.config_sha256(variants[0])
            if len(variants) == 1
            else {v: registry.config_sha256(v) for v in variants}
        ),
        "split": split,
        "seed": int(seed),
        "cid": cid,
        "member_of": member_of,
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
    label = variant_label(variants)
    log(f"fit {config['name']} on {label}/{split} seed {seed} -> {_rel(out_dir)}")
    start = time.perf_counter()
    if config["family"] == "gbdt":
        result = fit_gbdt(config, variants, split, seed, out_dir, log)
    else:
        result = fit_nn(config, variants, split, seed, out_dir, log, device=device)
    record.update(result)
    if table is not None and shrink_lambda is not None:
        from vnoise.train_lovo import METHOD_DECISION

        record["calibration"] = {
            "lambda": float(shrink_lambda),
            "prior_mean": float(record["train_mean_share"]),
            "table_path": table_rel,
            "table_sha256": file_digest(table),
            "rule": METHOD_DECISION,
        }
        log(
            f"shrink: lambda {shrink_lambda:.1f} from {table_rel}; prior mean "
            f"{record['train_mean_share']:.6f}"
        )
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


# --- ensembles ---------------------------------------------------------------------------------


def member_mean_share(
    record: dict[str, Any], *, make: Callable[..., Any] = make_batch
) -> tuple[float, str]:
    """Mean share of the windows a member was trained on, and where the value comes from.

    Read from the member's record; a network run written before that value was recorded
    gets it rebuilt from its seeds (``nn_training_mean_share``).
    """
    for key in ("train_mean_share", "train_mean_target"):
        value = record.get(key)
        if value is not None:
            return float(value), RUN_RECORD
    if record.get("family") == "nn":
        mean = float(nn_training_mean_share(record, make=make))
        return mean, "replayed from the run's seeds (vnoise.train.nn_training_mean_share)"
    raise ValueError(f"run {record.get('run_id')!r} records no training mean share")


def ensemble_name(config_names: Sequence[str]) -> str:
    """``ensemble(a + b)``, or ``ensemble(5 x a)`` for several members of one recipe."""
    counts: dict[str, int] = {}
    for name in config_names:
        counts[name] = counts.get(name, 0) + 1
    parts = [name if number == 1 else f"{number} x {name}" for name, number in counts.items()]
    return "ensemble(" + " + ".join(parts) + ")"


def _ensemble_variants(lists: Sequence[Sequence[str]]) -> list[str]:
    """The members' common variant list, or the union of their lists in registry order."""
    if len({tuple(variants) for variants in lists}) == 1:
        return list(lists[0])
    named = {variant for variants in lists for variant in variants}
    order = known_variants()
    return [v for v in order if v in named] + sorted(named - set(order))


def assemble_ensemble(
    members: Sequence[str | Path],
    *,
    out: str | Path | None = None,
    cid: str | None = None,
    weights: Sequence[float] | None = None,
    lovo_table: str | Path | None = None,
) -> Path:
    """Write an ensemble run from trained member runs and return its folder.

    The members' weights and records are copied under ``members/``, so the folder stands on
    its own; ``run.json`` (family ``ensemble``) lists them with their weights (equal unless
    given) and the weighted mean of their training mean shares. Members must be tree models
    or networks trained on the same split.

    With ``cid`` the folder is ``artifacts/<cid>`` and the run is the final version of a
    declared candidate: the declaration is checked as in ``fit``, every member must have been
    trained on split ``all`` under a declaration with no uncommitted change, and
    ``lovo_table`` (a committed leave-one-variant-out table) fixes the lambda of the shrink.
    """
    sources = [Path(member) for member in members]
    if len(sources) < 2:
        raise ValueError("an ensemble needs at least two members")
    records = [read_record(source) for source in sources]
    for source, record in zip(sources, records, strict=True):
        if record.get("family") not in MEMBER_FAMILIES:
            raise ValueError(f"{source}: a member must be a tree model or a network")
    splits = sorted({str(record.get("split")) for record in records})
    if len(splits) != 1:
        raise ValueError(f"the members were trained on different splits: {splits}")
    split = splits[0]
    shares = [1.0 / len(sources)] * len(sources) if weights is None else [float(w) for w in weights]
    if len(shares) != len(sources):
        raise ValueError("give one weight per member")
    if any(not w > 0.0 for w in shares) or abs(sum(shares) - 1.0) > WEIGHT_TOLERANCE:
        raise ValueError(f"member weights must be positive and sum to 1, got {shares}")
    if lovo_table is not None and cid is None:
        raise ValueError("--lovo-table applies to the final version of a declared candidate")
    shrink_lambda, table, table_rel = None, None, None
    if lovo_table is not None:
        from vnoise.train_lovo import lambda_from_table

        table, table_rel = committed_table(lovo_table)
        shrink_lambda = lambda_from_table(table)
    decision, head = None, git_head()
    if cid is not None:
        decision, head = require_declared(cid)
        if split != "all":
            raise RuntimeError("the final version of a candidate takes members of split all")
        for source, record in zip(sources, records, strict=True):
            if not record.get("decision"):
                raise RuntimeError(f"{source}: not trained under a declared candidate")
            if record.get("git_dirty"):
                raise RuntimeError(f"{source}: trained with uncommitted changes")
        out_dir = ARTIFACTS / cid
    elif out is None:
        raise ValueError("give --out for an ensemble that is not a declared candidate")
    else:
        out_dir = Path(out)
    if (out_dir / RUN_RECORD).exists():
        raise RuntimeError(f"{out_dir} already holds a run; it is never overwritten")
    start, started = time.perf_counter(), _now()
    out_dir.mkdir(parents=True, exist_ok=True)
    log = _Log(out_dir / "train.log")
    entries: list[dict[str, Any]] = []
    files: list[Path] = []
    for index, (source, record, weight) in enumerate(
        zip(sources, records, shares, strict=True), start=1
    ):
        name = f"{index:02d}-{record.get('run_id') or source.name}"
        target = out_dir / MEMBERS_DIR / name
        target.mkdir(parents=True, exist_ok=True)
        model_file = str(record["model_file"])
        shutil.copyfile(source / model_file, target / model_file)
        shutil.copyfile(source / RUN_RECORD, target / RUN_RECORD)
        digest = file_digest(target / model_file)
        if record.get("model_sha256") not in (None, digest):
            raise RuntimeError(f"{source}: the weights differ from the SHA-256 of its record")
        mean, mean_source = member_mean_share(record)
        entries.append(
            {
                "name": name,
                "dir": f"{MEMBERS_DIR}/{name}",
                "weight": weight,
                "family": record["family"],
                "config_name": record.get("config_name"),
                "config_path": record.get("config_path"),
                "config_sha256": record.get("config_sha256"),
                "variants": list(record.get("variants") or [record.get("variant")]),
                "split": split,
                "seed": record.get("seed"),
                "model_file": model_file,
                "model_sha256": digest,
                "model_bytes": (target / model_file).stat().st_size,
                "n_windows": record.get("n_windows"),
                "train_mean_share": mean,
                "train_mean_share_source": mean_source,
                "seconds": record.get("seconds"),
                "peak_rss_mb": record.get("peak_rss_mb"),
                "source_run": _rel(source),
                "source_cid": record.get("cid"),
                "member_of": record.get("member_of"),
                "decision": record.get("decision"),
                "git_commit": record.get("git_commit"),
            }
        )
        files += [target / model_file, target / RUN_RECORD]
        log(f"member {name}: weight {weight:.6f}, training mean share {mean:.6f} ({mean_source})")
    variants = _ensemble_variants([entry["variants"] for entry in entries])
    record_out: dict[str, Any] = {
        "run_id": out_dir.name,
        "family": ENSEMBLE,
        "config_name": ensemble_name([str(entry["config_name"]) for entry in entries]),
        "config_path": [entry["config_path"] for entry in entries],
        "config_sha256": [entry["config_sha256"] for entry in entries],
        "variant": variant_label(variants),
        "variants": variants,
        "split": split,
        "seed": [entry["seed"] for entry in entries],
        "weights": shares,
        "members": entries,
        "cid": cid,
        "decision": decision,
        "git_commit": head,
        "git_dirty": bool(git_dirty()),
        "started_utc": started,
        "device": "cpu",
        "hardware": HARDWARE_NOTE,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "versions": _versions(),
        "n_windows": sum(int(entry["n_windows"] or 0) for entry in entries),
        "train_mean_share": float(
            sum(w * entry["train_mean_share"] for w, entry in zip(shares, entries, strict=True))
        ),
        "member_train_seconds": round(sum(float(e["seconds"] or 0.0) for e in entries), 1),
        "member_peak_rss_mb": max(float(e["peak_rss_mb"] or 0.0) for e in entries),
        "model_bytes": sum(int(entry["model_bytes"]) for entry in entries),
    }
    if table is not None and shrink_lambda is not None:
        from vnoise.train_lovo import METHOD_DECISION

        record_out["calibration"] = {
            "lambda": float(shrink_lambda),
            "prior_mean": float(record_out["train_mean_share"]),
            "table_path": table_rel,
            "table_sha256": file_digest(table),
            "rule": METHOD_DECISION,
        }
        log(
            f"shrink: lambda {shrink_lambda:.1f} from {table_rel}; prior mean "
            f"{record_out['train_mean_share']:.6f}"
        )
    record_out.update({"seconds": round(time.perf_counter() - start, 1), "finished_utc": _now()})
    (out_dir / RUN_RECORD).write_text(json.dumps(record_out, indent=2, default=str) + "\n")
    write_manifest([*files, out_dir / RUN_RECORD], out_dir, out_dir / MANIFEST)
    log(f"ensemble {record_out['config_name']} of {len(entries)} members -> {_rel(out_dir)}")
    return out_dir


def _member_recipes(record: dict[str, Any]) -> list[dict[str, Any]] | None:
    """What an ensemble and its twin must share, member by member (``None``: no ensemble)."""
    if record.get("family") != ENSEMBLE:
        return None
    return [
        {
            "config_sha256": member.get("config_sha256"),
            "variants": list(member.get("variants") or []),
            "seed": member.get("seed"),
            "family": member.get("family"),
            "weight": float(member.get("weight", 0.0)),
        }
        for member in record.get("members", [])
    ]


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


def _shrunk_twin_scores(
    twin_eval: str | Path, lam: float
) -> tuple[dict[str, dict[str, Any]], dict[str, float]]:
    """Per-set scores of the twin's shrunk share at ``lam`` (``vnoise.train_lovo`` evaluation
    folder: ``scores_lambda.csv`` for 1 - RMSE and its interval, ``scores16.csv`` for AUC)."""
    grid = pd.read_csv(Path(twin_eval) / "scores_lambda.csv")
    raw = pd.read_csv(Path(twin_eval) / "scores16.csv")
    chosen = [r for r in grid.to_dict("records") if abs(float(r["lambda"]) - lam) < 1e-9]
    if len(chosen) != len(raw):
        raise RuntimeError(f"{twin_eval}: lambda {lam} is not on the evaluated grid for every set")
    auc = {(r["variant"], r["split"]): float(r["auc"]) for r in raw.to_dict("records")}
    sets = {
        f"{row['variant']}/{row['split']}": {
            "one_minus_rmse": round(float(row["one_minus_rmse"]), 4),
            "ci95": [round(float(row["ci_low"]), 4), round(float(row["ci_high"]), 4)],
            "auc": round(auc[(row["variant"], row["split"])], 3),
        }
        for row in chosen
    }
    set_b = set(registry.list_variants_b())
    in_b = [float(r["one_minus_rmse"]) for r in chosen if r["variant"] in set_b]
    in_a = [float(r["one_minus_rmse"]) for r in chosen if r["variant"] not in set_b]
    means = {
        "set_a": float(np.mean(in_a)) if in_a else float("nan"),
        "set_b": float(np.mean(in_b)) if in_b else float("nan"),
    }
    return sets, means


def _unique(values: Sequence[Any]) -> list[Any]:
    """The values in their first-seen order, each once."""
    seen: list[Any] = []
    for value in values:
        if value not in seen:
            seen.append(value)
    return seen


def _ensemble_card_fields(
    record: dict[str, Any], final_dir: Path, split_note: str
) -> dict[str, Any]:
    """The card entries of an ensemble candidate that come from its members."""
    members = record["members"]
    parts = [
        f"{member['config_name']} seed {member['seed']} on {'+'.join(member['variants'])} "
        f"({int(member.get('n_windows') or 0):,} windows, weight {float(member['weight']):.4f})"
        for member in members
    ]
    return {
        "weights": [
            {
                "path": _rel(final_dir / member["dir"] / member["model_file"]),
                "sha256": member["model_sha256"],
                "bytes": member["model_bytes"],
            }
            for member in members
        ],
        "seeds": sorted({int(member["seed"]) for member in members}),
        "train_data": (
            f"ensemble of {len(members)} models, exported share = weighted mean of the "
            f"members' shares: {'; '.join(parts)}. Every member was trained on windows "
            f"simulated by vnoise.sim.make_batch(split='{record['split']}', seeds from its "
            "configuration): released South African backgrounds and VTUAD v1.3.2 vessel clips "
            "of the split" + split_note
        ),
        "config": _unique([member["config_path"] for member in members]),
        "config_sha256": _unique([member["config_sha256"] for member in members]),
        "seconds": record["member_train_seconds"],
        "peak_rss_mb": record["member_peak_rss_mb"],
        "members": [
            {
                "name": member["name"],
                "family": member["config_name"],
                "variant_ids": list(member["variants"]),
                "seed": member["seed"],
                "weight": float(member["weight"]),
                "weights": _rel(final_dir / member["dir"] / member["model_file"]),
                "sha256": member["model_sha256"],
                "train_mean_share": float(member["train_mean_share"]),
                "train_mean_share_source": member["train_mean_share_source"],
                "decision": member.get("decision"),
                "trained_commit": member.get("git_commit"),
                "source_run": member.get("source_run"),
                "source_cid": member.get("source_cid"),
                "member_of": member.get("member_of"),
            }
            for member in members
        ],
    }


def write_card(
    cid: str,
    twin_dir: str | Path,
    *,
    twin_eval: str | Path | None = None,
    artifacts: Path = ARTIFACTS,
    candidates: Path = CANDIDATES,
    predict: Callable[..., dict[str, Any]] = predict_candidate,
) -> dict[str, Any]:
    """Write the candidate's submission (through ``vnoise.predict``) and its ``card.yaml``.

    A final version that records a shrink (``calibration`` in ``run.json``, candidates built
    after the plan change) needs ``twin_eval``, the twin's evaluation folder written by
    ``vnoise.train_lovo evaluate``: its scores are reported at the candidate's lambda, with the
    twin's own prior mean.
    """
    final_dir = Path(artifacts) / cid
    record = read_record(final_dir)
    twin = read_record(twin_dir)
    if record.get("cid") != cid or not record.get("decision"):
        raise RuntimeError(f"{final_dir} is not the final version of declared candidate {cid}")
    ensemble = record.get("family") == ENSEMBLE
    if ensemble or twin.get("family") == ENSEMBLE:
        differs = [] if _member_recipes(record) == _member_recipes(twin) else ["members"]
    else:
        same = ("config_sha256", "variant", "seed", "family")
        differs = [key for key in same if record[key] != twin[key]]
    if differs or twin["split"] != "train":
        raise RuntimeError(f"the twin must be the same recipe on split train; differs in {differs}")
    calibration = record.get("calibration")
    if calibration is not None and twin_eval is None:
        raise RuntimeError(f"{cid} records a shrink; give the twin's evaluation folder")
    inference = predict(cid, artifacts=artifacts, candidates=candidates)
    if calibration is None:
        scores = load_scores(twin_dir)
        sets = {
            f"{row['variant']}/{row['split']}": {
                "one_minus_rmse": round(float(row["one_minus_rmse"]), 4),
                "ci95": [round(float(row["ci_low"]), 4), round(float(row["ci_high"]), 4)],
                "auc": round(float(row["auc"]), 3),
            }
            for row in scores.to_dict("records")
        }
        val_scores: dict[str, Any] = {
            "source": "twin: the same recipe and seed trained on split train",
            "twin_run": twin["run_id"],
            "mean_one_minus_rmse": round(float(np.mean(scores["one_minus_rmse"].to_numpy())), 4),
            "sets": sets,
        }
    else:
        assert twin_eval is not None
        lam = float(calibration["lambda"])
        sets, means = _shrunk_twin_scores(twin_eval, lam)
        evaluation = json.loads((Path(twin_eval) / "evaluation.json").read_text())
        val_scores = {
            "source": (
                "twin: the same recipe and seed trained on split train; its share shrunk with "
                "the candidate's lambda towards the twin's own prior mean (exported share = "
                "prior_mean + lambda x (prediction - prior_mean)); AUC of the unshrunk score"
            ),
            "twin_run": twin["run_id"],
            "twin_prior_mean": round(float(evaluation["prior_mean"]), 6),
            "lambda": lam,
            "mean_one_minus_rmse_set_a": round(means["set_a"], 4),
            "mean_one_minus_rmse_set_b": round(means["set_b"], 4),
            "sets": sets,
        }
    split_note = (
        " (split all: every station and every hull; FACTS F-27, final model after validation)"
        if record["split"] == "all"
        else ""
    )
    if ensemble:
        fields = _ensemble_card_fields(record, final_dir, split_note)
    else:
        fields = {
            "weights": [
                {"path": _rel(final_dir / record["model_file"]), "sha256": record["model_sha256"],
                 "bytes": record["model_bytes"]}
            ],
            "seeds": [record["seed"]],
            "train_data": (
                f"{record['n_windows']:,} windows simulated during training by "
                f"vnoise.sim.make_batch('{record['variant']}', split='{record['split']}', seeds "
                f"from {record['config_path']}): released South African backgrounds and VTUAD "
                "v1.3.2 vessel clips of the split" + split_note
            ),
            "config": record["config_path"],
            "config_sha256": record["config_sha256"],
            "seconds": record["seconds"],
            "peak_rss_mb": record["peak_rss_mb"],
        }  # fmt: skip
    variant_ids = list(record.get("variants") or [record["variant"]])
    card = {
        "cid": cid,
        "created_utc": _now(),
        "git_commit": git_head(),
        "variant_ids": variant_ids,
        "family": record["config_name"],
        "seeds": fields["seeds"],
        "train_data": fields["train_data"],
        "val_scores": val_scores,
        "calibration_split": CALIBRATION_SPLIT if calibration is None else CALIBRATION_SPLIT_SHRINK,
        "infer_cmd": f"./run python -m vnoise.predict {cid}",
        "submission_sha256": inference["sha256"],
        "decision": record["decision"],
        "train_commit": record["git_commit"],
        "trained_utc": record["started_utc"],
        "config": fields["config"],
        "config_sha256": fields["config_sha256"],
        "weights": fields["weights"],
        "training": {
            "device": record["device"],
            "hardware": record["hardware"],
            "seconds": fields["seconds"],
            "windows": record["n_windows"],
            "peak_rss_mb": fields["peak_rss_mb"],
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
    if ensemble:
        card["members"] = fields["members"]
    if calibration is not None:
        card["calibration"] = {
            "lambda": float(calibration["lambda"]),
            "prior_mean": float(calibration["prior_mean"]),
            "table_path": str(calibration["table_path"]),
            "table_sha256": str(calibration["table_sha256"]),
            "rule": str(calibration.get("rule", "")),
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
    fit_cmd.add_argument(
        "--variant", nargs="+", required=True, help="one variant, or several mixed in equal parts"
    )
    fit_cmd.add_argument("--split", default="train", choices=TRAIN_SPLITS)
    fit_cmd.add_argument("--seed", type=int, default=1)
    fit_cmd.add_argument("--out", type=Path, default=None)
    fit_cmd.add_argument("--cid", default=None, help="final version of a declared candidate")
    fit_cmd.add_argument("--steps", type=int, default=None, help="network steps (pilot runs)")
    fit_cmd.add_argument("--device", default="cpu")
    fit_cmd.add_argument(
        "--lovo-table",
        type=Path,
        default=None,
        help="committed leave-one-variant-out table that fixes the shrink (with --cid)",
    )
    fit_cmd.add_argument(
        "--member-of",
        default=None,
        help="declared ensemble candidate this run is a member of (checked like --cid)",
    )
    ensemble_cmd = sub.add_parser("ensemble", help="assemble an ensemble run from trained runs")
    ensemble_cmd.add_argument("--members", nargs="+", type=Path, required=True)
    ensemble_cmd.add_argument(
        "--weights", nargs="+", type=float, default=None, help="default: equal weights"
    )
    ensemble_cmd.add_argument("--out", type=Path, default=None)
    ensemble_cmd.add_argument("--cid", default=None, help="final version of a declared candidate")
    ensemble_cmd.add_argument(
        "--lovo-table",
        type=Path,
        default=None,
        help="committed leave-one-variant-out table that fixes the shrink (with --cid)",
    )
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
    card_cmd.add_argument(
        "--twin-eval",
        type=Path,
        default=None,
        help="twin's evaluation folder (vnoise.train_lovo evaluate); needed with a shrink",
    )
    args = parser.parse_args(argv)

    if args.command == "fit":
        variant = args.variant[0] if len(args.variant) == 1 else args.variant
        out_dir = fit(args.config, variant, args.split, args.seed, out=args.out, cid=args.cid,
                      steps=args.steps, device=args.device, lovo_table=args.lovo_table,
                      member_of=args.member_of)  # fmt: skip
        print(f"run written to {_rel(out_dir)}")
        return 0
    if args.command == "ensemble":
        out_dir = assemble_ensemble(args.members, out=args.out, cid=args.cid,
                                    weights=args.weights, lovo_table=args.lovo_table)  # fmt: skip
        print(f"ensemble written to {_rel(out_dir)}")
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
    card = write_card(args.cid, args.twin, twin_eval=args.twin_eval)
    print(f"wrote candidates/{args.cid}/card.yaml: submission_sha256={card['submission_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

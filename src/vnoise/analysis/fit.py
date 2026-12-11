"""Training of the held-out model of the write-up (stage W1, DECISIONS D-036 item 5).

The held-out model is the declared recipe of the write-up's candidate (the model
configurations, variant, seed and member weights named in ``writeup/MODEL.txt``), trained
again on simulator pools that leave out the held-out stations, weeks and hulls
(``vnoise.analysis.holdout``). Nothing of the recipe is changed and nothing is tuned.

``vnoise.train.fit`` always draws its windows from a split of ``vnoise.splits``. Its
building blocks ``fit_gbdt`` and ``fit_nn`` accept the window maker, so ``train_member``
calls them with ``vnoise.sim.make_batch(..., sources=...)`` on the given pools and writes
the same kind of run folder: weights, ``run.json``, ``train.log`` and a manifest. A
network's monitor windows (logged, never used to choose anything) come from the first
split's own held-out pools, as in every earlier run, so its log can be read next to the
twin's.

``assemble`` builds the ensemble with ``vnoise.train.assemble_ensemble`` and records the
shrink of DECISIONS D-103: lambda as given (the candidate's own value) and the prior mean
of this model's own training windows. ``vnoise.predict.load_predictor`` then applies the
fixed prediction procedure of the candidates.
"""

from __future__ import annotations

import json
import os
import platform
import resource
import sys
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np

from vnoise import train
from vnoise.analysis import holdout
from vnoise.features import nn_input_design
from vnoise.io.checksums import file_digest, write_manifest
from vnoise.io.paths import ROOT
from vnoise.predict import RUN_RECORD, read_record, shrink
from vnoise.sim import Batch, make_batch
from vnoise.sim import variants as registry
from vnoise.sim.sources import Sources

DECISION = "D-036"
TRAIN_SPLIT = "train"
MANIFEST = "MANIFEST.sha256"
DESIGN_FILE = "design.json"
SHRINK_RULE = "D-103"
_VERSIONED = ("numpy", "scipy", "scikit-learn", "torch")


def pool_make(sources: Sources, monitor: Sources | None = None) -> Callable[..., Batch]:
    """A window maker with the signature of ``make_batch`` whose training windows come from
    ``sources``.

    Windows of any other split (the monitor windows of a network run) come from
    ``monitor`` when given (tests), else from the first split's own pools of that split.
    """

    def make(variant: Any, n: int, split: str, seed: int, components: bool = False) -> Batch:
        if split == TRAIN_SPLIT:
            return make_batch(variant, n, split, seed, components=components, sources=sources)
        return make_batch(variant, n, split, seed, components=components, sources=monitor)

    return make


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rel(path: str | Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _versions() -> dict[str, str]:
    found = {"python": platform.python_version()}
    for name in _VERSIONED:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return found


def _peak_rss_mb() -> float:
    unit = 1024 * 1024 if sys.platform == "darwin" else 1024
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / unit, 1)


def _logger(path: Path) -> Callable[[str], None]:
    def log(message: str) -> None:
        line = f"{_now()} {message}"
        print(line, flush=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    return log


def train_member(
    config_path: str | Path,
    out_dir: str | Path,
    *,
    sources: Sources,
    design_sha256: str,
    variant: str | Sequence[str] = "v6-mix",
    seed: int = 1,
    steps: int | None = None,
    windows: int | None = None,
    monitor: Sources | None = None,
) -> Path:
    """Train one member on ``sources`` and write its run folder; return the folder.

    ``steps`` (network) and ``windows`` (trees) shorten a run for smoke tests; the real
    run leaves them out, so the configuration decides. A folder that already holds a run
    is never overwritten.
    """
    config = train.load_config(config_path)
    variants = train.variant_tuple(variant)
    if steps is not None and config["family"] == "nn":
        config["train"]["steps"] = int(steps)
    if windows is not None and config["family"] == "gbdt":
        config["data"]["windows"] = int(windows)
    out_dir = Path(out_dir)
    if (out_dir / RUN_RECORD).exists():
        raise RuntimeError(f"{out_dir} already holds a trained model; it is never overwritten")
    out_dir.mkdir(parents=True, exist_ok=True)
    log = _logger(out_dir / "train.log")
    make = pool_make(sources, monitor)
    record: dict[str, Any] = {
        "run_id": out_dir.name,
        "family": config["family"],
        "config_name": config["name"],
        "config_path": _rel(config_path),
        "config_sha256": file_digest(Path(config_path)),
        "config": config,
        "variant": train.variant_label(variants),
        "variants": list(variants),
        "variant_sha256": {v: registry.config_sha256(v) for v in variants},
        "split": TRAIN_SPLIT,
        "seed": int(seed),
        "cid": None,
        "member_of": None,
        "decision": DECISION,
        "holdout_design_sha256": str(design_sha256),
        "pool_anchors": int(len(sources.backgrounds.anchors)),
        "pool_clips": int(len(sources.references.clips)),
        "pool_hulls": len(set(sources.references.clips["hull_id"].astype(str).tolist())),
        "git_commit": train.git_head(),
        "git_dirty": bool(train.git_dirty("src", "configs", "chain/DECISIONS.md", "writeup")),
        "started_utc": _now(),
        "device": "cpu",
        "hardware": train.HARDWARE_NOTE,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "versions": _versions(),
    }
    label = train.variant_label(variants)
    log(
        f"fit {config['name']} on {label}/{TRAIN_SPLIT} seed {seed} from "
        f"{record['pool_anchors']} background anchors and {record['pool_clips']} clips of "
        f"{record['pool_hulls']} hulls -> {_rel(out_dir)}"
    )
    start = time.perf_counter()
    if config["family"] == "gbdt":
        result = train.fit_gbdt(config, variants, TRAIN_SPLIT, int(seed), out_dir, log, make=make)
    else:
        design = nn_input_design(train.input_design_name(config))

        def make_chunk(
            chunk_variant: Any, split: str, chunk_seed: int, n: int
        ) -> dict[str, np.ndarray]:
            batch = train.make_mixture(chunk_variant, n, split, chunk_seed, components=True,
                                       make=make)  # fmt: skip
            return train.nn_chunk_from_batch(batch, design.name)

        result = train.fit_nn(
            config,
            variants,
            TRAIN_SPLIT,
            int(seed),
            out_dir,
            log,
            device="cpu",
            make_chunk=make_chunk,
            make=make,
        )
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


def assemble(
    members: Sequence[str | Path],
    out_dir: str | Path,
    *,
    lam: float,
    lam_source: str,
    weights: Sequence[float] | None = None,
) -> Path:
    """The ensemble of ``members`` (equal weights unless given) with the shrink recorded.

    ``lam`` is the candidate's lambda; the prior mean is the weighted mean of the members'
    own training mean shares, as ``vnoise.train.assemble_ensemble`` computes it.
    """
    out = train.assemble_ensemble(members, out=out_dir, weights=weights)
    record = read_record(out)
    prior_mean = float(record["train_mean_share"])
    shrink(np.zeros(1), lam, prior_mean)  # refuses values outside [0, 1]
    record["decision"] = DECISION
    record["calibration"] = {
        "lambda": float(lam),
        "prior_mean": prior_mean,
        "lambda_source": str(lam_source),
        "rule": SHRINK_RULE,
    }
    (out / RUN_RECORD).write_text(json.dumps(record, indent=2, default=str) + "\n")
    files = [out / RUN_RECORD]
    for member in record["members"]:
        folder = out / str(member["dir"])
        files += [folder / str(member["model_file"]), folder / RUN_RECORD]
    write_manifest(files, out, out / MANIFEST)
    return out


def _json_ready(value: Any) -> Any:
    return json.loads(json.dumps(value))


def train_holdout_model(
    root: str | Path,
    recipe: dict[str, Any],
    *,
    steps: int | None = None,
    windows: int | None = None,
    members_only: bool = False,
) -> Path:
    """Train the recipe's members on the fit pools of the design and assemble them.

    ``recipe`` holds ``members`` (each with ``config`` and ``config_sha256``), ``weights``,
    ``variant``, ``seed``, ``lambda`` and ``lambda_source``. ``root`` receives
    ``design.json``, ``members/<configuration name>/`` and ``model/`` (the ensemble). A
    member that was already trained under the same design and configuration is kept, so an
    interrupted run can be resumed; the saved design must equal the declared one. Tree
    members are trained first (they take minutes, the network half an hour); the ensemble
    lists the members in the recipe's order. With ``members_only`` the ensemble is left
    for a later call.
    """
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    design = _json_ready(holdout.design_record())
    design_path = root / DESIGN_FILE
    if design_path.exists():
        if json.loads(design_path.read_text()) != design:
            raise RuntimeError(f"{design_path} differs from the declared design")
    else:
        design_path.write_text(json.dumps(design, indent=2) + "\n")
    pools = holdout.sources("fit")
    planned = []
    for entry in recipe["members"]:
        config_path = ROOT / str(entry["config"])
        digest = file_digest(config_path)
        if digest != entry["config_sha256"]:
            raise RuntimeError(f"{entry['config']} differs from the SHA-256 of the model record")
        config = train.load_config(config_path)
        planned.append((config_path, digest, root / "members" / str(config["name"]), config))
    folders = [folder for _, _, folder, _ in planned]
    for config_path, digest, folder, _ in sorted(planned, key=lambda p: p[3]["family"] != "gbdt"):
        if (folder / RUN_RECORD).exists():
            done = read_record(folder)
            same = (
                done.get("holdout_design_sha256") == design["sha256"]
                and done.get("config_sha256") == digest
                and done.get("variants") == list(train.variant_tuple(recipe["variant"]))
                and int(done.get("seed", -1)) == int(recipe["seed"])
            )
            if not same:
                raise RuntimeError(f"{folder} holds a run of another design or recipe")
            print(f"keeping the finished member {_rel(folder)}", flush=True)
        else:
            train_member(
                config_path,
                folder,
                sources=pools,
                design_sha256=design["sha256"],
                variant=recipe["variant"],
                seed=int(recipe["seed"]),
                steps=steps,
                windows=windows,
            )
    model = root / "model"
    if not members_only and not (model / RUN_RECORD).exists():
        assemble(
            folders,
            model,
            lam=float(recipe["lambda"]),
            lam_source=str(recipe["lambda_source"]),
            weights=[float(w) for w in recipe["weights"]],
        )
    return model

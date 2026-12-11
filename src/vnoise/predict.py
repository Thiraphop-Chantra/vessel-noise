"""Inference: one fixed prediction procedure applied to each scored window (stage S2).

``predict_candidate`` reads the scored windows through ``vnoise.infer.load_test``,
the project's single reader of that file (SPEC AC2, test firewall), applies the
candidate's saved model window by window and writes ``candidates/<cid>/submission.csv``
with ``vnoise.submit.write_submission``. Nothing is computed from the scored windows
except the model's predictions: no statistic is printed or stored, and nothing is
fitted, calibrated or matched (FACTS F-21, F-26).

``predict_windows`` is the same procedure on any array of windows; training and
validation use it, so validation scores come from exactly the inference code.

Inference runs on CPU in float32 with a fixed thread count and batch size, so a
submission regenerates bit for bit from the saved weights (SPEC AC7,
``python -m vnoise.checks repro``).

A model whose ``run.json`` records a ``calibration`` (candidates built after the plan
change, DECISIONS D-103 and D-030) exports the shrunk share
``prior_mean + lambda * (share - prior_mean)`` (``shrink``); ``lambda`` comes from our
leave-one-variant-out table and ``prior_mean`` is the mean share of the model's own
training windows, so nothing about the scored windows enters it. The score output is
never shrunk.

An ensemble (family ``ensemble`` in ``run.json``, DECISIONS D-033) lists member models
saved in sub-folders with fixed weights that sum to 1; its share is the weighted mean of
the members' raw shares, shrunk with the ensemble's own calibration, and its score is
the unshrunk mean. The weights are part of the declared recipe, never fitted to anything.

Command line: ``./run python -m vnoise.predict <cid> [--out PATH]``
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from vnoise.features import (
    DEFAULT_TREE_FEATURES,
    energy_weights,
    nn_input_design,
    tree_feature_set,
)
from vnoise.infer import load_test
from vnoise.io.paths import CANDIDATES, ROOT, SAMPLE_SUBMISSION
from vnoise.submit import sample_ids, write_submission

ARTIFACTS = ROOT / "artifacts"
RUN_RECORD = "run.json"
INFER_THREADS = 1
INFER_BATCH = 256
ENSEMBLE = "ensemble"  # family of a run whose record lists member models
WEIGHT_TOLERANCE = 1e-9


def read_record(model_dir: str | Path) -> dict[str, Any]:
    """The ``run.json`` written by ``vnoise.train`` next to the weights."""
    return json.loads((Path(model_dir) / RUN_RECORD).read_text())


def nn_forward(
    model: Any, X: np.ndarray, *, threads: int = INFER_THREADS, inputs: str = "standard"
) -> tuple[np.ndarray, np.ndarray]:
    """Share and score of a ``vnoise.models.nn.TFMixer`` on CPU, batch by batch.

    ``inputs`` names the input design the network was trained with
    (``vnoise.features.nn_input_design``). The thread count and the batch size are
    fixed so that the same weights give the same numbers on every run (SPEC AC7).
    """
    import torch

    cells, side, mask = nn_input_design(inputs).function(X)
    weights = energy_weights(X)
    previous = torch.get_num_threads()
    torch.set_num_threads(threads)
    was_training = model.training
    model.eval()
    shares, scores = [], []
    try:
        with torch.no_grad():
            for start in range(0, len(cells), INFER_BATCH):
                part = slice(start, start + INFER_BATCH)
                share, _, logit = model(
                    torch.from_numpy(cells[part]),
                    torch.from_numpy(side[part]),
                    torch.from_numpy(mask[part]),
                    torch.from_numpy(weights[part]),
                )
                shares.append(share.numpy().astype(np.float64))
                scores.append(torch.sigmoid(logit).numpy().astype(np.float64))
    finally:
        torch.set_num_threads(previous)
        model.train(was_training)
    if not shares:
        return np.zeros(0), np.zeros(0)
    return np.clip(np.concatenate(shares), 0.0, 1.0), np.clip(np.concatenate(scores), 0.0, 1.0)


def _configured(record: dict[str, Any], key: str) -> str | None:
    value = (record.get("config") or {}).get(key)
    return None if value is None else str(value)


def _nn_predictor(model_dir: Path, record: dict[str, Any]) -> Callable[[np.ndarray], Any]:
    """The network's input design comes from its weights file and its record; a model
    that names none (every model of round 1) uses the standard inputs."""
    from vnoise.models import nn as network

    model, extra = network.load(model_dir / record["model_file"])
    saved, configured = extra.get("inputs"), _configured(record, "inputs")
    if saved is not None and configured is not None and saved != configured:
        raise ValueError(f"{model_dir}: weights say inputs {saved!r}, run.json says {configured!r}")
    design = nn_input_design(str(saved or configured or "standard"))
    if (model.config.channels_in, model.config.side_in) != (len(design.channels), len(design.side)):
        raise ValueError(f"{model_dir}: the network does not fit input design {design.name!r}")

    def predict(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return nn_forward(model, X, inputs=design.name)

    return predict


def _gbdt_predictor(model_dir: Path, record: dict[str, Any]) -> Callable[[np.ndarray], Any]:
    """The tree model's feature set comes from its record (standard when none is named) and
    must give the very columns the model was fitted on."""
    from vnoise.models.gbdt import GBDTModel

    model = GBDTModel.load(model_dir / record["model_file"])
    feature_set = tree_feature_set(_configured(record, "features") or DEFAULT_TREE_FEATURES)
    if list(model.feature_names) != feature_set.names():
        raise ValueError(
            f"{model_dir}: the model was fitted on other feature columns than {feature_set.name}"
        )

    def predict(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        share = model.predict(feature_set.function(X)).astype(np.float64)
        return share, share.copy()

    return predict


def shrink(share: Any, lam: float, prior_mean: float) -> np.ndarray:
    """The exported share of DECISIONS D-103: ``prior_mean + lam * (share - prior_mean)``.

    ``lam`` and ``prior_mean`` lie in [0, 1], so a share in [0, 1] stays there; the result
    is clipped to [0, 1] against rounding all the same.
    """
    lam, prior_mean = float(lam), float(prior_mean)
    if not (0.0 <= lam <= 1.0 and 0.0 <= prior_mean <= 1.0):
        raise ValueError(f"lambda {lam} and prior mean {prior_mean} must lie in [0, 1]")
    values = np.asarray(share, dtype=np.float64)
    return np.clip(prior_mean + lam * (values - prior_mean), 0.0, 1.0)


def _calibrated(
    predict: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]], calibration: dict[str, Any]
) -> Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]:
    lam, prior_mean = float(calibration["lambda"]), float(calibration["prior_mean"])
    shrink(np.zeros(1), lam, prior_mean)  # refuse values outside [0, 1] when loading

    def shrunk(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        share, score = predict(X)
        return shrink(share, lam, prior_mean), score

    return shrunk


def ensemble_members(record: dict[str, Any]) -> list[dict[str, Any]]:
    """The members of an ensemble record, checked: each has a folder inside the ensemble's own
    folder and a positive weight, and the weights sum to 1."""
    members = record.get("members")
    if not isinstance(members, list) or not members:
        raise ValueError("an ensemble record lists no member")
    total = 0.0
    for member in members:
        relative = Path(str(member.get("dir", "")))
        if not relative.parts or relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"member folder {str(relative)!r} is not inside the ensemble folder")
        weight = float(member.get("weight", 0.0))
        if not weight > 0.0:
            raise ValueError(f"member weight {weight} is not positive")
        total += weight
    if abs(total - 1.0) > WEIGHT_TOLERANCE:
        raise ValueError(f"member weights sum to {total}; they must sum to 1")
    return members


def _ensemble_predictor(
    model_dir: Path, record: dict[str, Any]
) -> Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """The weighted mean of the members' raw shares (DECISIONS D-033).

    Each member is a tree model or a network saved in its own folder under the ensemble's
    folder; a member's own calibration is not applied, because the ensemble is shrunk as a
    whole with its own lambda and prior mean. The score is the unshrunk mean share.
    """
    members = []
    for member in ensemble_members(record):
        member_dir = model_dir / str(member["dir"])
        member_record = read_record(member_dir)
        if member_record.get("family") == ENSEMBLE:
            raise ValueError(f"{member_dir}: nested ensembles are not supported")
        members.append((float(member["weight"]), _raw_predictor(member_dir, member_record)))

    def predict(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        blend = np.zeros(len(X), dtype=np.float64)
        for weight, member_predict in members:
            share, _ = member_predict(X)
            blend += weight * np.asarray(share, dtype=np.float64)
        blend = np.clip(blend, 0.0, 1.0)
        return blend, blend.copy()

    return predict


def _raw_predictor(
    model_dir: Path, record: dict[str, Any]
) -> Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """The model's own share and score, before any shrink."""
    family = record["family"]
    if family == "nn":
        return _nn_predictor(model_dir, record)
    if family == "gbdt":
        return _gbdt_predictor(model_dir, record)
    if family == ENSEMBLE:
        return _ensemble_predictor(model_dir, record)
    raise ValueError(f"unknown model family {family!r} in {model_dir / RUN_RECORD}")


def load_predictor(model_dir: str | Path) -> Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """``predict(X) -> (share, score)`` of the model saved in ``model_dir``.

    When the model's record holds a ``calibration``, the share is the shrunk one
    (``shrink``); the score is the model's own. An ensemble record (family ``ensemble``)
    gives the weighted mean of its members' raw shares, shrunk with the ensemble's own
    calibration.
    """
    model_dir = Path(model_dir)
    record = read_record(model_dir)
    predictor = _raw_predictor(model_dir, record)
    calibration = record.get("calibration")
    return predictor if not calibration else _calibrated(predictor, calibration)


def predict_windows(model_dir: str | Path, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Share and score of every window of ``X`` (float32 dB ``[n, 15, 25]``, NaN = missing)."""
    return load_predictor(model_dir)(np.asarray(X, dtype=np.float32))


def predict_candidate(
    cid: str,
    *,
    out: str | Path | None = None,
    test_path: str | Path | None = None,
    sample_path: Path = SAMPLE_SUBMISSION,
    artifacts: Path = ARTIFACTS,
    candidates: Path = CANDIDATES,
) -> dict[str, Any]:
    """Write the submission of candidate ``cid`` and return its path, SHA-256 and costs.

    ``test_path`` and ``sample_path`` replace the competition files (used by tests).
    """
    start = time.perf_counter()
    model_dir = Path(artifacts) / cid
    predictor = load_predictor(model_dir)
    if test_path is None:
        ids, X = load_test()
    else:
        ids, X = load_test(test_path, expected_ids=sample_ids(sample_path))
    if X is None:
        raise RuntimeError("the reader returned no window values")
    share, score = predictor(X)
    target = Path(out) if out is not None else Path(candidates) / cid / "submission.csv"
    digest = write_submission(
        [str(i) for i in ids], share.tolist(), score.tolist(), target, sample_path=sample_path
    )
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "path": str(target),
        "sha256": digest,
        "rows": len(ids),
        "seconds": round(time.perf_counter() - start, 2),
        "peak_rss_mb": round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.predict")
    parser.add_argument("cid", help="candidate id; weights are read from artifacts/<cid>/")
    parser.add_argument(
        "--out", type=Path, default=None, help="default candidates/<cid>/submission.csv"
    )
    args = parser.parse_args(argv)
    result = predict_candidate(args.cid, out=args.out)
    print(
        f"wrote {result['path']}: rows={result['rows']} sha256={result['sha256']} "
        f"seconds={result['seconds']} peak_rss_mb={result['peak_rss_mb']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

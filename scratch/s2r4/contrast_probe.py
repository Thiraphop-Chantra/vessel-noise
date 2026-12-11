"""Supplementary probe of S2 round 4 (DECISIONS D-033 item 10): stored twins on perturbed
copies of two frozen validation sets.

Not a criterion and not used to choose anything. The frozen sets v6-mix/period and
v6-mix/station are read as they are (nothing is written back); each set stores its
background and added energies, so the target of a perturbed window is computed again with
the official definition (vnoise.sim.target.share). Only inference runs here: no model is
trained and no scored window is read.

Conditions (fixed seed 20261211):

none                     the frozen windows as they are
minute_shuffle           the 15 minutes of each window in a random order (target unchanged)
bg_minute_jitter_<s>     the background of each minute scaled by its own Normal(0, s dB) gain,
                         the same for every band; the addition is untouched
bg_cell_jitter_<s>       the background of each cell scaled by its own Normal(0, s dB) gain
flat_addition            the addition replaced, band by band, by its mean over the observed
                         minutes: the same added energy in every minute, the clip's spectrum kept
flat_matched_addition    the addition replaced by a constant multiple of the background's median
                         spectrum, with the same total added energy: constant over the window and
                         shaped like the background, so no contrast is left inside the window

Run:  ./run python scratch/s2r4/contrast_probe.py
Writes scratch/s2r4/contrast_probe.csv and scratch/s2r4/contrast_probe.md.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise.predict import load_predictor
from vnoise.sim.target import added_present, share

HERE = Path(__file__).resolve().parent
SEED = 20261211
SETS = [("v6-mix", "period"), ("v6-mix", "station")]
CONDITIONS = [
    "none",
    "minute_shuffle",
    "bg_minute_jitter_1",
    "bg_minute_jitter_3",
    "bg_minute_jitter_6",
    "bg_cell_jitter_1",
    "bg_cell_jitter_3",
    "flat_addition",
    "flat_matched_addition",
]
RUNS = {
    "twin of c01 (nn-tfmixer, v6-mix)": "scratch/s2r1/runs/nn-v6-mix-train-s1",
    "twin of c03 (nn-tfmixer-rel, v6-mix)": "scratch/s2r2/runs/nn-rel-v6-mix-train-s1",
    "twin of c04 (gbdt-hgb, v6-mix)": "scratch/s2r1/runs/gbdt-v6-mix-train-s1",
    "gbdt-hgb-rel on v6-mix (round 2, not a candidate)": "scratch/s2r2/runs/gbdt-rel-v6-mix-train-s1",
    "twin of c06 (gbdt-hgb, v8-mix-relchan)": "scratch/s2r3/runs/gbdt-v8-mix-relchan-train-s1",
    "twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb)": "scratch/s2r4/runs/ens-nnrel-gbdt-v6-mix-train",
    "twin of c08 (ensemble 5 x gbdt-hgb)": "scratch/s2r4/runs/ens-gbdt-v6-mix-train-s5",
}


def levels(mixture: np.ndarray) -> np.ndarray:
    """dB levels on the 0.1 dB grid of the released export."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.round(10.0 * np.log10(mixture), 1).astype(np.float32)


def perturb(valset, condition: str, rng: np.random.Generator):
    """(X, y_share, y_added) of a frozen set under one condition."""
    X = np.asarray(valset.X, dtype=np.float32)
    y = np.asarray(valset.y_share, dtype=np.float64)
    ya = np.asarray(valset.y_added).astype(bool)
    if condition == "none":
        return X, y, ya
    if condition == "minute_shuffle":
        order = np.argsort(rng.random((len(X), X.shape[1])), axis=1)
        return np.take_along_axis(X, order[:, :, None], axis=1), y, ya
    background = 10.0 ** (np.asarray(valset.background_db, dtype=np.float64) / 10.0)
    added = np.asarray(valset.added, dtype=np.float64)
    observed = np.isfinite(X)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        if condition.startswith("bg_minute_jitter_"):
            sd = float(condition.rsplit("_", 1)[1])
            gain = 10.0 ** (rng.normal(0.0, sd, size=(len(X), X.shape[1], 1)) / 10.0)
            mixture = background * gain + added
        elif condition.startswith("bg_cell_jitter_"):
            sd = float(condition.rsplit("_", 1)[1])
            gain = 10.0 ** (rng.normal(0.0, sd, size=X.shape) / 10.0)
            mixture = background * gain + added
        elif condition == "flat_addition":
            seen = np.where(observed, added, np.nan)
            per_band = np.nan_to_num(np.nanmean(seen, axis=1, keepdims=True))
            added = np.where(observed, np.broadcast_to(per_band, seen.shape), np.nan)
            mixture = background + added
        elif condition == "flat_matched_addition":
            seen = np.where(observed, added, 0.0)
            spectrum = np.nan_to_num(
                np.nanmedian(np.where(observed, background, np.nan), axis=1, keepdims=True)
            )
            shape = np.where(observed, np.broadcast_to(spectrum, seen.shape), 0.0)
            total_added, total_shape = seen.sum(axis=(1, 2)), shape.sum(axis=(1, 2))
            scale = np.divide(
                total_added, total_shape, out=np.zeros_like(total_added), where=total_shape > 0
            )
            added = np.where(observed, shape * scale[:, None, None], np.nan)
            mixture = background + added
        else:
            raise ValueError(f"unknown condition {condition!r}")
    mixture = np.where(observed, mixture, np.nan)
    added = np.where(observed, added, np.nan)
    y_new = np.asarray(share(added, mixture), dtype=np.float64)
    ya_new = np.asarray(added_present(added, mixture)).astype(bool)
    return levels(mixture), y_new, ya_new


def main() -> None:
    valsets = {s: ev.load_val(*s) for s in SETS}
    predictors = {name: load_predictor(path) for name, path in RUNS.items()}
    rows = []
    for c, condition in enumerate(CONDITIONS):
        data = {}
        for i, s in enumerate(SETS):
            rng = np.random.default_rng([SEED, i, c])
            data[s] = perturb(valsets[s], condition, rng)
        for name, predict in predictors.items():
            for s in SETS:
                X, y, ya = data[s]
                pred, score = predict(X)
                rows.append(
                    {
                        "condition": condition,
                        "model": name,
                        "variant": s[0],
                        "split": s[1],
                        "n": len(y),
                        "one_minus_rmse": 1.0 - ev.rmse(y, pred),
                        "auc": ev.roc_auc(ya, score),
                        "mean_prediction_added": float(pred[ya].mean()),
                        "mean_prediction_not_added": float(pred[~ya].mean()),
                        "mean_target": float(y.mean()),
                        "best_constant": 1.0 - float(np.sqrt(np.mean((y - y.mean()) ** 2))),
                    }
                )
        print(f"scored {condition}", flush=True)
    table = pd.DataFrame(rows)
    table.to_csv(HERE / "contrast_probe.csv", index=False)

    def mean_of(frame: pd.DataFrame, column: str) -> float:
        return float(np.mean(frame[column].to_numpy(dtype=np.float64)))

    lines = [
        "## Supplementary: twins on perturbed copies of v6-mix/period and v6-mix/station",
        "",
        "Written by `./run python scratch/s2r4/contrast_probe.py` (DECISIONS D-033 item 10); "
        "full rows in `scratch/s2r4/contrast_probe.csv`. Not a criterion and not used to choose "
        "anything: the frozen sets are perturbed in memory, the target is computed again from the "
        "stored background and added energies, and only inference runs. Each number is the mean of "
        "the two sets (2,000 windows each). 'Best constant' is 1 - RMSE of predicting the "
        "perturbed set's own mean target, an upper bound for any constant.",
        "",
        "Conditions: `minute_shuffle` puts the 15 minutes in a random order; `bg_minute_jitter_s` "
        "scales the background of each minute by a Normal(0, s dB) gain common to all bands; "
        "`bg_cell_jitter_s` does so per cell; `flat_addition` spreads the addition evenly over the "
        "observed minutes of each band (the clip's spectrum is kept); `flat_matched_addition` "
        "replaces the addition by a constant multiple of the background's median spectrum with "
        "the same total added energy, so the addition leaves no contrast inside the window.",
        "",
    ]
    for condition in CONDITIONS:
        part = pd.DataFrame([r for r in rows if r["condition"] == condition])
        best, target = mean_of(part, "best_constant"), mean_of(part, "mean_target")
        lines += [
            f"### {condition} (mean target {target:.3f}; best constant {best:.4f})",
            "",
            "| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |",
            "|---|---|---|---|---|",
        ]
        for name in RUNS:
            own = pd.DataFrame([r for r in rows if r["condition"] == condition and r["model"] == name])
            lines.append(
                f"| {name} | {mean_of(own, 'one_minus_rmse'):.4f} | {mean_of(own, 'auc'):.3f} | "
                f"{mean_of(own, 'mean_prediction_added'):.3f} | "
                f"{mean_of(own, 'mean_prediction_not_added'):.3f} |"
            )
        lines.append("")
    (HERE / "contrast_probe.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {HERE / 'contrast_probe.md'}")


if __name__ == "__main__":
    main()

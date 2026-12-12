"""Public score against our validation, for the handoff and gate report of round 5 (report only).

Nothing here chooses, fits or calibrates anything. The public scores are typed by hand from the
upload lines of chain/LEDGER.md (I6) and from the Log lines that quote the Submissions page (AUC);
this script does not read the ledger. Validation numbers come from the stored evaluation folders
of the twins (rounds 1 to 4) and, for the constant 0.1, from the frozen validation sets.

    ./run python scratch/s2r5/public_vs_val.py > scratch/s2r5/public_vs_val.md
"""

from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from vnoise import eval as ev
from vnoise.train_lovo import all_frozen_sets

# cid -> (public 1 - RMSE, public AUC of the score, twin evaluation folder)
UPLOADED = {
    "c01-nn-v6mix": (0.650029874, 0.506, "scratch/s2r3/eval/ref-c01-nn-v6-mix"),
    "c02-nn-v4prior": (0.653424844, 0.515, "scratch/s2r3/eval/ref-c02-nn-v4-prior"),
    "c03-nnrel-v6mix": (0.664866347, 0.543, "scratch/s2r3/eval/ref-c03-nn-rel-v6-mix"),
    "c04-gbdt-v6mix": (0.686611885, 0.501, "scratch/s2r3/eval/ref-c04-gbdt-v6-mix"),
    "c05-gbdt-v7relchan": (0.670460021, 0.4948, "scratch/s2r3/eval/gbdt-v7-relchan-train-s1"),
    "c06-gbdt-v8mixrel": (0.672549878, 0.5026, "scratch/s2r3/eval/gbdt-v8-mix-relchan-train-s1"),
    "c07-ens-nnrel-gbdt-v6mix": (
        0.679822677,
        0.510466666,
        "scratch/s2r4/eval/ens-nnrel-gbdt-v6-mix-train",
    ),
}
CONSTANT = ("c00-constant", 0.788895253, 0.5, 0.1)  # cid, public, public AUC, exported share
NOT_UPLOADED = {"c08-ens-gbdt-v6mix-s5": "scratch/s2r4/eval/ens-gbdt-v6-mix-train-s5"}
SET_B = ("v7-relchan", "v8-mix-relchan")


def twin_scores(folder: str) -> pd.DataFrame:
    return pd.read_csv(Path(folder) / "scores16.csv")


def constant_scores(value: float) -> pd.DataFrame:
    rows = []
    for variant, split in all_frozen_sets():
        y = ev.load_val(variant, split).y_share
        rmse = float(np.sqrt(np.mean((y - value) ** 2)))
        rows.append({"variant": variant, "split": split, "one_minus_rmse": 1 - rmse, "auc": np.nan})
    return pd.DataFrame(rows)


def summary(scores: pd.DataFrame) -> dict[str, float]:
    variants = scores["variant"].to_numpy(dtype=str)
    values = scores["one_minus_rmse"].to_numpy(dtype=float)
    in_b = np.isin(variants, SET_B)
    out: dict[str, float] = {v: float(np.mean(values[variants == v])) for v in ev_variants()}
    out["set A (12)"] = float(np.mean(values[~in_b]))
    out["set B (4)"] = float(np.mean(values[in_b]))
    out["16 sets"] = float(np.mean(values))
    out["min AUC"] = float(np.min(scores["auc"].to_numpy(dtype=float)))
    return out


def main() -> None:
    rows = {cid: summary(twin_scores(folder)) for cid, (_, _, folder) in UPLOADED.items()}
    const = summary(constant_scores(CONSTANT[3]))
    extra = {cid: summary(twin_scores(folder)) for cid, folder in NOT_UPLOADED.items()}
    columns = ["set A (12)", "v6-mix", "v7-relchan", "v8-mix-relchan", "16 sets", "min AUC"]

    print("## Public score against validation (twins on split train; constant on the sets)")
    print()
    print("| cid | public 1 - RMSE | public AUC | " + " | ".join(columns) + " |")
    print("|---|---|---|" + "---|" * len(columns))
    order = sorted(UPLOADED, key=lambda c: -UPLOADED[c][0])
    cells = [f"{const[c]:.4f}" if c != "min AUC" else "—" for c in columns]
    print(f"| {CONSTANT[0]} (share 0.1) | {CONSTANT[1]:.4f} | {CONSTANT[2]:.3f} | "
          + " | ".join(cells) + " |")  # fmt: skip
    for cid in order:
        public, auc, _ = UPLOADED[cid]
        cells = [
            f"{rows[cid][c]:.4f}" if c != "min AUC" else f"{rows[cid][c]:.3f}" for c in columns
        ]
        print(f"| {cid} | {public:.4f} | {auc:.3f} | " + " | ".join(cells) + " |")
    for cid, values in extra.items():
        cells = [f"{values[c]:.4f}" if c != "min AUC" else f"{values[c]:.3f}" for c in columns]
        print(f"| {cid} (not uploaded) | — | — | " + " | ".join(cells) + " |")
    print()

    print("## Rank agreement of the 7 uploaded models (21 pairs)")
    print()
    print("| validation column | order by validation | pairs in the same order as public |")
    print("|---|---|---|")
    keys = [*ev_variants(), "set A (12)", "set B (4)", "16 sets"]
    for key in keys:
        by_val = sorted(UPLOADED, key=lambda c: -rows[c][key])
        same = sum(
            1
            for a, b in combinations(UPLOADED, 2)
            if (rows[a][key] - rows[b][key]) * (UPLOADED[a][0] - UPLOADED[b][0]) > 0
        )
        short = " > ".join(c.split("-")[0] for c in by_val)
        print(f"| {key} | {short} | {same} |")
    short = " > ".join(c.split("-")[0] for c in order)
    print(f"| public (upload lines) | {short} | — |")


def ev_variants() -> list[str]:
    seen: list[str] = []
    for variant, _ in all_frozen_sets():
        if variant not in seen:
            seen.append(variant)
    return seen


if __name__ == "__main__":
    main()

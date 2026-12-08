"""Round report of stage S2: every model tried, scored on the frozen validation sets.

    ./run python -m vnoise.train report --round 1 --runs DIR [DIR ...] --baselines CSV
        [--pair-ranking CSV] [--smoke DIR ...] --out reports/s2_r1.md

Everything is read from files written by ``vnoise.train``: each run's ``run.json`` and
``scores.csv`` (``by_station.csv`` for candidate twins), the recomputed S1 baselines,
the ranking of the candidate-pair rule and every card of stage S2. The smoke
evaluations of final versions (trained on split ``all``, which holds the validation
backgrounds and hulls) are shown apart and are not validation scores.

From round 2 (DECISIONS D-023) the report can also show the stress battery of
``vnoise.train_stress`` (each run's ``stress.csv`` and the baselines' table), the
ranking of the round's candidate rule, and the second part of criterion C6: a
candidate's twin may not score lower than the best previous candidate's twin, on the
combined-variant sets, by more than half the width of that twin's interval.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from vnoise import eval as ev
from vnoise.io.paths import CANDIDATES, ROOT

COMBINED_SETS = (("v6-mix", "period"), ("v6-mix", "station"))


def _fmt(value: Any, digits: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return "nan" if not np.isfinite(number) else f"{number:.{digits}f}"


def _rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _label(record: dict[str, Any]) -> str:
    return (
        f"`{record['run_id']}` ({record['config_name']} · {record['variant']} · "
        f"{record['split']} · seed {record['seed']})"
    )


def _set_names() -> list[str]:
    return [f"{variant}/{split}" for variant, split in ev.frozen_sets()]


def _wide(columns: dict[str, pd.DataFrame]) -> list[str]:
    """Sets as rows, models as columns, point estimates of 1 - RMSE, and a mean row."""
    names = list(columns)
    lines = ["| set | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for set_name in _set_names():
        variant, split = set_name.split("/")
        cells = []
        for table in columns.values():
            row = table[(table["variant"] == variant) & (table["split"] == split)]
            cells.append(_fmt(row["one_minus_rmse"].iloc[0]) if len(row) else "")
        lines.append(f"| {set_name} | " + " | ".join(cells) + " |")
    means = [_fmt(np.mean(table["one_minus_rmse"].to_numpy())) for table in columns.values()]
    lines.append("| **mean of 12 sets** | " + " | ".join(f"**{m}**" for m in means) + " |")
    return lines


def _detail(title: str, table: pd.DataFrame) -> list[str]:
    lines = [
        f"#### {title}",
        "",
        "| set | n | 1 - RMSE | 95% CI | RMSE | AUC | AUC 95% CI |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in table.to_dict("records"):
        lines.append(
            f"| {row['variant']}/{row['split']} | {int(row['n'])} | "
            f"{_fmt(row['one_minus_rmse'])} | "
            f"[{_fmt(row['ci_low'])}, {_fmt(row['ci_high'])}] | {_fmt(row['rmse'])} | "
            f"{_fmt(row['auc'], 3)} | [{_fmt(row['auc_low'], 3)}, {_fmt(row['auc_high'], 3)}] |"
        )
    return [*lines, ""]


def _cross_variant(runs: list[tuple[dict[str, Any], pd.DataFrame]]) -> list[str]:
    variants = sorted({variant for variant, _ in ev.frozen_sets()})
    lines = [
        "| trained on ↓ / scored on → | " + " | ".join(variants) + " | mean |",
        "|---|" + "---|" * (len(variants) + 1),
    ]
    for record, table in runs:
        per_variant = table.groupby("variant")["one_minus_rmse"].mean()
        cells = [_fmt(per_variant.get(v, float("nan"))) for v in variants]
        lines.append(
            f"| {record['config_name']} {record['variant']} | " + " | ".join(cells)
            + f" | {_fmt(np.mean(table['one_minus_rmse'].to_numpy()))} |"
        )  # fmt: skip
    return lines


def _c6(cid: str, scores: pd.DataFrame, baselines: pd.DataFrame) -> list[str]:
    from vnoise.train import c6_verdict

    verdict = c6_verdict(scores, baselines)
    lines = [
        f"#### {cid}",
        "",
        "| set | twin 1 - RMSE | constant | physics | beats both |",
        "|---|---|---|---|---|",
    ]
    for row in verdict.to_dict("records"):
        lines.append(
            f"| {row['variant']}/{row['split']} | {_fmt(row['one_minus_rmse'])} | "
            f"{_fmt(row['constant'])} | {_fmt(row['physics'])} | "
            f"{'yes' if row['beats_both'] else '**no**'} |"
        )
    passed = bool(verdict["beats_both"].all())
    lines += ["", f"C6 for {cid}: {'PASS' if passed else 'FAIL'} "
              f"({int(verdict['beats_both'].sum())}/{len(verdict)} sets)", ""]  # fmt: skip
    return lines


def c6_reference_thresholds(
    scores: pd.DataFrame, sets: tuple[tuple[str, str], ...] = COMBINED_SETS
) -> dict[str, float]:
    """Lowest score allowed per combined-variant set: the reference twin's point estimate
    minus half the width of its 95% interval (second part of criterion C6)."""
    thresholds = {}
    for variant, split in sets:
        row = scores[(scores["variant"] == variant) & (scores["split"] == split)].iloc[0]
        half = (float(row["ci_high"]) - float(row["ci_low"])) / 2.0
        thresholds[f"{variant}/{split}"] = float(row["one_minus_rmse"]) - half
    return thresholds


def _stress_section(models: list[tuple[str, pd.DataFrame]]) -> list[str]:
    from vnoise import train_stress as stress

    conditions = list(stress.CONDITIONS)

    def table(title: str, column: str, digits: int, *, score: bool = False) -> list[str]:
        header = "| model | " + " | ".join(conditions) + (" | stress score |" if score else " |")
        rule = "|---|" + "---|" * (len(conditions) + int(score))
        rows = [title, "", header, rule]
        for label, frame in models:
            if column == "gap":
                values = stress.condition_means(frame, "mean_prediction") - stress.condition_means(
                    frame, "mean_target"
                )
            else:
                values = stress.condition_means(frame, column)
            cells = [_fmt(values.get(c, float("nan")), digits) for c in conditions]
            if score:
                cells.append(_fmt(stress.stress_score(frame)))
            rows.append(f"| {label} | " + " | ".join(cells) + " |")
        return [*rows, ""]

    return [
        "## Stress battery (DECISIONS D-023)",
        "",
        "Both v6-mix frozen sets under eight fixed perturbations (`vnoise.train_stress`); "
        "targets recomputed from the stored components. Every value is the mean of the period "
        "and station sets; the stress score is the mean 1 - RMSE over every condition and set.",
        "",
        *table("1 - RMSE:", "one_minus_rmse", 4, score=True),
        *table("AUC of the score:", "auc", 3),
        *table("Mean prediction minus mean target:", "gap", 3),
    ]


def _selection_section(ranking: pd.DataFrame) -> list[str]:
    lines = [
        "## Candidate rule (DECISIONS D-023)",
        "",
        "Eligible: beats both S1 baselines on every frozen set (first part of C6). First "
        "candidate: highest stress score; second: highest stress score of the other family.",
        "",
        "| run | family | configuration | first part of C6 | sets beaten | mean of frozen sets "
        "| stress score | worst condition | worst score | role |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in ranking.to_dict("records"):
        role = row.get("role")
        lines.append(
            f"| `{row['run_id']}` | {row['family']} | {row['config_name']} | "
            f"{'pass' if row['passes_c6'] else 'fail'} | {row['sets_beaten']} | "
            f"{_fmt(row['mean_frozen_sets'])} | {_fmt(row['stress_score'])} | "
            f"{row['worst_condition']} | {_fmt(row['worst_score'])} | "
            f"{role if isinstance(role, str) else ''} |"
        )
    return [*lines, ""]


def _c6_second(cid: str, scores: pd.DataFrame, thresholds: dict[str, float]) -> list[str]:
    lines = [
        f"#### {cid}",
        "",
        "| set | twin 1 - RMSE | lowest allowed | holds |",
        "|---|---|---|---|",
    ]
    held = 0
    for name, threshold in thresholds.items():
        variant, split = name.split("/")
        row = scores[(scores["variant"] == variant) & (scores["split"] == split)]
        value = float(row["one_minus_rmse"].iloc[0]) if len(row) else float("nan")
        holds = bool(np.isfinite(value) and value >= threshold)
        held += int(holds)
        lines.append(
            f"| {name} | {_fmt(value)} | {_fmt(threshold)} | {'yes' if holds else '**no**'} |"
        )
    verdict = "PASS" if held == len(thresholds) else "FAIL"
    return [*lines, "", f"{cid}: {verdict} ({held}/{len(thresholds)} sets)", ""]


def write_report(
    round_number: int,
    runs: list[Path],
    baselines_csv: Path,
    out: Path,
    *,
    pair_ranking: Path | None = None,
    smoke: list[Path] | None = None,
    candidates: Path = CANDIDATES,
    stress_baselines: Path | None = None,
    selection: Path | None = None,
    c6_reference: Path | None = None,
    cids: list[str] | None = None,
) -> None:
    baselines = pd.read_csv(baselines_csv)
    loaded = []
    for run_dir in runs:
        record = json.loads((Path(run_dir) / "run.json").read_text())
        loaded.append((Path(run_dir), record, pd.read_csv(Path(run_dir) / "scores.csv")))
    build = json.loads((ev.VAL_ROOT / ev.BUILD).read_text())
    lines = [
        f"# S2 round {round_number}: validation of every model tried",
        "",
        f"Generated by `./run python -m vnoise.train report --round {round_number} ...` from the "
        "run folders listed below and the frozen validation sets of `vnoise.eval` "
        f"(built at commit `{build['git_commit'][:12]}`; 12 sets × 2,000 windows). Every model was "
        "trained on windows simulated from split `train` only; no scored window is read. "
        "1 - RMSE of `share_added_vessel` with every window weighted equally (FACTS F-04); 95% "
        "two-way cluster-bootstrap intervals over background days and vessel hulls (D-017); AUC "
        "of the score against whether energy was added (diagnostic).",
        "",
        "## Models",
        "",
        "| run | family | variant | split | seed | training windows | seconds | peak MB "
        "| details |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for run_dir, record, _ in loaded:
        if record["family"] == "gbdt":
            detail = f"{record.get('n_iter')} trees; training RMSE {_fmt(record.get('train_rmse'))}"
        else:
            detail = (
                f"{record.get('steps')} steps, {record.get('params')} weights, "
                f"{_fmt(record.get('windows_per_s'), 0)} windows/s on {record.get('device')}"
            )
        lines.append(
            f"| `{_rel(run_dir)}` | {record['config_name']} | {record['variant']} | "
            f"{record['split']} | {record['seed']} | {record.get('n_windows'):,} | "
            f"{_fmt(record.get('seconds'), 0)} | {_fmt(record.get('peak_rss_mb'), 0)} | {detail} |"
        )
    columns: dict[str, pd.DataFrame] = {}
    for name in ("constant", "physics"):
        columns[f"baseline {name}"] = baselines[baselines["baseline"] == name]
    for _, record, table in loaded:
        columns[record["run_id"]] = table
    lines += [
        "",
        "## 1 - RMSE on every frozen set (point estimates)",
        "",
        *_wide(columns),
        "",
        "## Cross-variant table of the tree models (mean of the period and station sets)",
        "",
        *_cross_variant([(r, t) for _, r, t in loaded if r["family"] == "gbdt"]),
        "",
    ]
    if pair_ranking is not None and Path(pair_ranking).is_file():
        ranking = pd.read_csv(pair_ranking)
        lines += [
            "## Candidate-pair rule (DECISIONS D-020)",
            "",
            "RMS difference between each single-variant tree model's validation predictions and "
            "the v6-mix tree model's, over all 24,000 frozen windows; the most different model "
            "that passes C6 names the variant of the second candidate.",
            "",
            "| variant | RMS difference | passes C6 | mean 1 - RMSE |",
            "|---|---|---|---|",
            *[
                f"| {row['variant']} | {_fmt(row['rms_difference'])} | "
                f"{'yes' if row['passes_c6'] else 'no'} | {_fmt(row['mean_one_minus_rmse'])} |"
                for row in ranking.to_dict("records")
            ],
            "",
        ]
    stress_models = []
    for run_dir, record, _ in loaded:
        stress_file = run_dir / "stress.csv"
        if stress_file.is_file():
            stress_models.append((f"`{record['run_id']}`", pd.read_csv(stress_file)))
    if stress_baselines is not None and Path(stress_baselines).is_file():
        for name, part in pd.read_csv(stress_baselines).groupby("model", sort=True):
            stress_models.append((str(name), part))
    if stress_models:
        lines += _stress_section(stress_models)
    if selection is not None and Path(selection).is_file():
        lines += _selection_section(pd.read_csv(selection))
    cards = []
    for card_path in sorted(Path(candidates).glob("*/card.yaml")):
        card = yaml.safe_load(card_path.read_text(encoding="utf-8")) or {}
        if card.get("decision") and (cids is None or card.get("cid") in cids):
            cards.append(card)
    if cids is not None:
        cards.sort(key=lambda card: cids.index(card["cid"]))
    by_id = {record["run_id"]: (run_dir, table) for run_dir, record, table in loaded}
    if cards:
        lines += ["## Criterion C6 for the proposed candidates (twin trained on split train)", ""]
        for card in cards:
            twin_id = str(card["val_scores"]["twin_run"])
            if twin_id in by_id:
                lines += _c6(card["cid"], by_id[twin_id][1], baselines)
        if c6_reference is not None:
            reference = json.loads((Path(c6_reference) / "run.json").read_text())
            thresholds = c6_reference_thresholds(pd.read_csv(Path(c6_reference) / "scores.csv"))
            lines += [
                "## Criterion C6, second part (against the best previous candidate's twin)",
                "",
                f"Reference: twin `{reference['run_id']}`. Lowest allowed = its 1 - RMSE minus "
                "half the width of its 95% interval, on the combined-variant sets.",
                "",
            ]
            for card in cards:
                twin_id = str(card["val_scores"]["twin_run"])
                if twin_id in by_id:
                    lines += _c6_second(card["cid"], by_id[twin_id][1], thresholds)
        lines += ["## Per station (twins of the proposed candidates)", ""]
        for card in cards:
            twin_id = str(card["val_scores"]["twin_run"])
            if twin_id not in by_id or not (by_id[twin_id][0] / "by_station.csv").is_file():
                continue
            stations = pd.read_csv(by_id[twin_id][0] / "by_station.csv")
            lines += [
                f"#### {card['cid']} (twin `{twin_id}`)",
                "",
                "| set | station | n | 1 - RMSE | AUC |",
                "|---|---|---|---|---|",
                *[
                    f"| {r['variant']}/{r['split']} | {r['site_id']} | {r['n']} | "
                    f"{_fmt(r['one_minus_rmse'])} | {_fmt(r['auc'], 3)} |"
                    for r in stations.to_dict("records")
                ],
                "",
            ]
    nn_runs = [(run_dir, record) for run_dir, record, _ in loaded if record["family"] == "nn"]
    if nn_runs:
        lines += [
            "## Network training logs (monitor windows: fresh period and station windows)",
            "",
        ]
        for _, record in nn_runs:
            history = record.get("monitor_history") or []
            lines += [
                f"#### {_label(record)}",
                "",
                "| step | period 1 - RMSE | station 1 - RMSE |",
                "|---|---|---|",
                *[
                    f"| {h['step']} | {_fmt(h.get('period'))} | {_fmt(h.get('station'))} |"
                    for h in history
                ],
                "",
            ]
    if smoke:
        lines += [
            "## Final versions on split `all`: smoke check (not validation scores)",
            "",
            "These models were trained on every background and hull, including those of the "
            "frozen sets, so their scores below only show that training worked; they must not be "
            "lower than their twins'.",
            "",
        ]
        for folder in smoke:
            table = pd.read_csv(Path(folder) / "scores.csv")
            lines.append(
                f"- `{_rel(Path(folder))}`: mean 1 - RMSE over 12 sets "
                f"{_fmt(np.mean(table['one_minus_rmse'].to_numpy()))}"
            )
        lines.append("")
    lines += ["## Details per model", ""]
    for _, record, table in loaded:
        lines += _detail(_label(record), table)
    for name in ("constant", "physics"):
        lines += _detail(f"S1 baseline {name}", baselines[baselines["baseline"] == name])
    Path(out).write_text("\n".join(lines) + "\n")

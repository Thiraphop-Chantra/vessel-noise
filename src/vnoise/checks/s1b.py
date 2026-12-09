"""Stage S1b check (SPEC AC5, AC6; DECISIONS D-101, D-102, D-026 to D-029): simulator set B.

1. Set A unchanged (criterion C1): every file under ``data/processed/val/`` and
   ``configs/variants/`` has the SHA-256 recorded in ``scratch/s1b_before.sha256`` at the
   start of the stage (and that snapshot agrees with the committed ``MANIFEST.sha256`` and
   ``build.json``); the twelve frozen sets, rebuilt in a temporary folder from their
   variants, hold arrays whose contents have the same SHA-256 as the stored files. Array
   contents are compared, not file bytes, because a rebuilt ``.npz`` can differ in its
   file metadata.
2. Set-B registry (C8): ``configs/variants-b`` holds exactly ``v7-relchan.yaml`` (the
   hypothesis variant) and ``v8-mix-relchan.yaml`` (the combined variant); each differs
   from its base (v1-base, v6-mix) only in id, decision, description, channel modes and
   the ``channel.relative`` block; each names a DECISIONS entry that names the file back;
   D-026 to D-029 exist and cite no forbidden source (the patterns of ``checks.s1``).
3. Order (C4): every set-B decision and every commit of a set-B file come strictly before
   the commit that first added ``data/processed/val-b/MANIFEST.sha256``.
4. Set-B sets: the manifest matches the files and is unchanged since that commit; the
   decisions are unchanged since then (trailing blank lines aside); ``build.json`` uses
   the declared seeds and size; the four sets are rebuilt in a temporary folder and every
   array matches; validation hulls only, held-out stations only in ``station``, none in
   ``period``, and every background anchor belongs to its split.
5. Twins (C9): ``reports/s1b_twins.md`` holds a finite score of each of the four twins on
   each set-B set.

Command line::

    ./run python -m vnoise.checks s1b                # the whole check (also in ``all``)
    ./run python -m vnoise.checks.s1b rebuild        # item 1 only
    ./run python -m vnoise.checks.s1b twins [--report reports/s1b_twins.md]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from vnoise.checks import CheckResult
from vnoise.checks.s1 import (
    DECISIONS_REL,
    GitLog,
    SubprocessGit,
    build_record_problems,
    commit_order_problems,
    decision_entries,
    forbidden_citations,
)
from vnoise.io import paths
from vnoise.io.checksums import file_digest, parse_sums, verify_sums

BEFORE_REL = "scratch/s1b_before.sha256"
VAL_REL = "data/processed/val"
VARIANTS_REL = "configs/variants"
SET_A_FOLDERS = (VAL_REL, VARIANTS_REL)
VARIANTS_B_REL = "configs/variants-b"
VAL_B_REL = "data/processed/val-b"
VAL_B_MANIFEST_REL = f"{VAL_B_REL}/MANIFEST.sha256"
TWINS_REPORT_REL = "reports/s1b_twins.md"
TWINS_COMMAND = "./run python -m vnoise.checks.s1b twins"

S1B_DECISIONS = ("D-026", "D-027", "D-028", "D-029")
# id: (base variant of set A, combined, channel modes after normalisation)
SET_B = {
    "v7-relchan": ("v1-base", False, {"relative": 1.0}),
    "v8-mix-relchan": (
        "v6-mix",
        True,
        {"mild": 0.25, "none": 0.25, "relative": 0.25, "wide": 0.25},
    ),
}
FREE_KEYS = frozenset({"id", "decision", "description", "channel.modes", "channel.relative"})


def _free(key: str) -> bool:
    """A key that a set-B variant may change relative to its base (a free key or below it)."""
    return any(key == free or key.startswith(f"{free}.") for free in FREE_KEYS)


# The twins of the four candidates (the runs whose validation scores their cards cite).
TWINS = {
    "c01-nn-v6mix": "scratch/s2r1/runs/nn-v6-mix-train-s1",
    "c02-nn-v4prior": "scratch/s2r1/runs/nn-v4-prior-train-s1",
    "c03-nnrel-v6mix": "scratch/s2r2/runs/nn-rel-v6-mix-train-s1",
    "c04-gbdt-v6mix": "scratch/s2r1/runs/gbdt-v6-mix-train-s1",
}
REFERENCE_SETS = (
    ("v1-base", "period"),
    ("v1-base", "station"),
    ("v6-mix", "period"),
    ("v6-mix", "station"),
)
SCORE_COLUMNS = ("one_minus_rmse", "ci_low", "ci_high", "auc", "auc_low", "auc_high")
REFERENCE_TOLERANCE = 1e-9


# --- 1. set A unchanged (C1) --------------------------------------------------------------------


def _array_digest(array: np.ndarray) -> str:
    array = np.ascontiguousarray(array)
    digest = hashlib.sha256(f"{array.dtype.str}|{array.shape}|".encode())
    digest.update(array.tobytes())
    return digest.hexdigest()


def array_digests(path: Path) -> dict[str, str]:
    """``{array name: SHA-256 of its dtype, shape and C-order bytes}`` of an ``.npz`` file."""
    with np.load(path, allow_pickle=False) as data:
        return {name: _array_digest(data[name]) for name in sorted(data.files)}


def _hidden(path: Path, base: Path) -> bool:
    """True for a file or folder whose name, or a folder above it, starts with a dot
    (``.DS_Store`` and the like are not part of the frozen sets)."""
    return any(part.startswith(".") for part in path.relative_to(base).parts)


def file_hashes(root: Path, folders: Iterable[str] = SET_A_FOLDERS) -> dict[str, str]:
    """``{path relative to root: SHA-256}`` of every file under the given folders (hidden
    files aside)."""
    root = Path(root)
    found = {}
    for folder in folders:
        for path in sorted((root / folder).rglob("*")):
            if path.is_file() and not _hidden(path, root / folder):
                found[path.relative_to(root).as_posix()] = file_digest(path)
    return found


def before_problems(
    before: Mapping[str, str],
    current: Mapping[str, str],
    manifest: Mapping[str, str],
    build: Mapping[str, Any],
) -> list[str]:
    """Differences between the start-of-stage snapshot and the files now, and between the
    snapshot and what git froze with set A (``MANIFEST.sha256``, ``build.json``)."""
    problems = []
    for path in sorted(set(before) | set(current)):
        if path not in current:
            problems.append(f"{path}: missing now (it is in the snapshot)")
        elif path not in before:
            problems.append(f"{path}: not in the snapshot (a file was added)")
        elif before[path] != current[path]:
            problems.append(f"{path}: SHA-256 changed since the snapshot")
    for name, digest in manifest.items():
        if before.get(f"{VAL_REL}/{name}") != digest:
            problems.append(f"snapshot of {VAL_REL}/{name} differs from {VAL_REL}/MANIFEST.sha256")
    for variant_id, record in build["variants"].items():
        rel = f"{VARIANTS_REL}/{variant_id}.yaml"
        if before.get(rel) != record["config_sha256"]:
            problems.append(f"snapshot of {rel} differs from {VAL_REL}/build.json")
    return problems


def rebuild_problems(
    variants: Sequence[str],
    stored_root: Path,
    tmp: Path,
    *,
    build: Callable[..., Mapping[str, Any]] | None = None,
) -> tuple[list[str], int]:
    """Rebuild the frozen sets of ``variants`` under ``tmp``; compare every array with the
    stored set. Returns the problems and the number of sets compared."""
    if build is None:
        from vnoise import eval as ev

        build = ev.build_val_sets
    record = build(list(variants), root=Path(tmp), require_clean=False)
    stored_root = Path(stored_root)
    problems, compared = [], 0
    rebuilt = set()
    for entry in record["sets"]:
        rebuilt.add(entry["file"])
        stored_path = stored_root / entry["file"]
        if not stored_path.is_file():
            problems.append(f"{entry['file']}: rebuilt, but no stored set")
            continue
        fresh, stored = array_digests(Path(tmp) / entry["file"]), array_digests(stored_path)
        differing = sorted(k for k in fresh.keys() | stored.keys() if fresh.get(k) != stored.get(k))
        if differing:
            problems.append(f"{entry['file']}: arrays differ after the rebuild: {differing}")
        compared += 1
    stored_sets = json.loads((stored_root / "build.json").read_text())["sets"]
    for entry in stored_sets:
        if entry["file"] not in rebuilt:
            problems.append(f"{entry['file']}: stored, but not rebuilt")
    return problems, compared


def snapshot_check(lines: list[str], problems: list[str], root: Path = paths.ROOT) -> None:
    """Item 1, first half: the files of set A against the snapshot of the stage's start."""
    root = Path(root)
    snapshot = root / BEFORE_REL
    if not snapshot.is_file():
        problems.append(
            f"{BEFORE_REL} is missing; it is committed, restore it with "
            f"`git checkout -- {BEFORE_REL}`"
        )
    else:
        before = parse_sums(snapshot.read_text())
        current = file_hashes(root)
        manifest = parse_sums((root / VAL_REL / "MANIFEST.sha256").read_text())
        build = json.loads((root / VAL_REL / "build.json").read_text())
        found = before_problems(before, current, manifest, build)
        problems.extend(found)
        lines.append(
            f"set A files: {len(current)} under {VAL_REL}/ and {VARIANTS_REL}/, "
            f"{len(before)} in {BEFORE_REL}: {'all identical' if not found else 'DIFFERENT'}"
        )


def set_a_unchanged(lines: list[str], problems: list[str], root: Path = paths.ROOT) -> None:
    """Item 1 on the real repository: the snapshot comparison and the full rebuild of set A."""
    from vnoise import eval as ev
    from vnoise.sim import variants as registry

    snapshot_check(lines, problems, root)
    with tempfile.TemporaryDirectory(prefix="s1b-rebuild-") as tmp:
        found, compared = rebuild_problems(registry.list_variants(), ev.VAL_ROOT, Path(tmp))
    problems.extend(found)
    lines.append(
        f"set A rebuilt in a temporary folder: {compared} sets, "
        + ("every array identical to the stored file" if not found else "ARRAYS DIFFER")
    )


# --- 2. the set-B registry (C8) ------------------------------------------------------------------


def differences(new: Mapping[str, Any], old: Mapping[str, Any], prefix: str = "") -> list[str]:
    """Sorted dotted keys whose values differ between two nested mappings."""
    found = []
    for key in sorted(set(new) | set(old), key=str):
        dotted = f"{prefix}{key}"
        a, b = new.get(key), old.get(key)
        if isinstance(a, Mapping) and isinstance(b, Mapping) and key in new and key in old:
            found.extend(differences(a, b, f"{dotted}."))
        elif key not in new or key not in old or a != b:
            found.append(dotted)
    return found


def variant_b_problems(set_a_dir: Path, set_b_dir: Path, decisions: Mapping[str, str]) -> list[str]:
    """Exactly the two declared set-B files, each a one-axis change of its set-A base."""
    from vnoise.sim.variants import parse_variant

    set_a_dir, set_b_dir = Path(set_a_dir), Path(set_b_dir)
    problems = []
    files = set_b_dir.iterdir() if set_b_dir.is_dir() else ()
    held = sorted(p.name for p in files if p.is_file() and not p.name.startswith("."))
    expected = sorted(f"{variant_id}.yaml" for variant_id in SET_B)
    if held != expected:
        problems.append(f"{VARIANTS_B_REL} holds {held}; expected {expected}")
    for name in sorted(set(held) & {path.name for path in set_a_dir.glob("*.yaml")}):
        problems.append(f"{name} is in both {VARIANTS_REL} and {VARIANTS_B_REL}")
    for variant_id, (base, combined, modes) in SET_B.items():
        path = set_b_dir / f"{variant_id}.yaml"
        if not path.is_file():
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        try:
            spec = parse_variant(data, source=path.name, set_b=True)
        except ValueError as exc:
            problems.append(f"{variant_id}: {exc}")
            continue
        base_data = yaml.safe_load((set_a_dir / f"{base}.yaml").read_text(encoding="utf-8"))
        extra = [key for key in differences(data, base_data) if not _free(key)]
        if extra:
            problems.append(f"{variant_id}: differs from {base} in {extra}")
        if spec.id != variant_id:
            problems.append(f"{path.name}: id {spec.id!r} differs from the file name")
        if spec.combined is not combined:
            problems.append(f"{variant_id}: combined is {spec.combined}, expected {combined}")
        if spec.channel.modes != modes:
            problems.append(f"{variant_id}: channel modes {spec.channel.modes}, expected {modes}")
        entry = decisions.get(spec.decision)
        if entry is None:
            problems.append(f"{variant_id}: decision {spec.decision} is not in {DECISIONS_REL}")
        elif f"{VARIANTS_B_REL}/{variant_id}.yaml" not in entry:
            problems.append(f"{spec.decision} does not name {VARIANTS_B_REL}/{variant_id}.yaml")
    return problems


def decision_problems(entries: Mapping[str, str]) -> list[str]:
    """D-026 to D-029 exist and cite no score, participant or scored input (``checks.s1``)."""
    problems = []
    for decision in S1B_DECISIONS:
        if decision not in entries:
            problems.append(f"{decision} is not in {DECISIONS_REL}")
            continue
        problems.extend(f"{decision} cites {p!r}" for p in forbidden_citations(entries[decision]))
    return problems


# --- 3 and 4. order and the frozen set-B sets ---------------------------------------------------


def order_problems(git: GitLog, specs: Mapping[str, Any]) -> list[str]:
    """Every set-B decision and file commit strictly before the first set-B manifest commit."""
    entries = [(f"{VARIANTS_B_REL}/{v}.yaml", spec.decision) for v, spec in specs.items()]
    problems = commit_order_problems(git, entries, manifest_rel=VAL_B_MANIFEST_REL)
    manifest = git.first_add(VAL_B_MANIFEST_REL)
    for decision in S1B_DECISIONS:
        if decision in {spec.decision for spec in specs.values()} or manifest is None:
            continue
        added = git.first_with_text(DECISIONS_REL, f"### {decision} ")
        if added is None or not git.is_strict_ancestor(added, manifest):
            problems.append(f"{decision} was not committed before {VAL_B_MANIFEST_REL}")
    return problems


def frozen_text_problems(then_text: str, now_text: str, decisions: Sequence[str]) -> list[str]:
    """Decision entries must read as they did at the freeze; trailing blank lines aside, so a
    later entry appended after a blank line does not count as a change."""
    then, now = decision_entries(then_text), decision_entries(now_text)
    return [
        f"{decision} changed after the set-B validation sets were frozen"
        for decision in decisions
        if (then.get(decision) or "").rstrip() != (now.get(decision) or "").rstrip()
    ]


def val_b_manifest_problems(root: Path) -> list[str]:
    manifest = Path(root) / VAL_B_MANIFEST_REL
    if not manifest.is_file():
        return [f"{VAL_B_MANIFEST_REL} is missing (set B is not frozen)"]
    results = verify_sums(parse_sums(manifest.read_text()), manifest.parent)
    return [f"{VAL_B_MANIFEST_REL}: {name} {status}" for name, status in results if status != "OK"]


def split_problems(valsets: Iterable[Any]) -> list[str]:
    """Validation hulls only; held-out stations exactly in ``station``; anchors of the split."""
    from vnoise import splits
    from vnoise.io import vtuad

    bank = vtuad.load_bank_index()
    roles = splits.clip_roles(bank)
    val_hulls = set(bank["hull_id"][roles == "val"].astype(str))
    held_out = set(splits.HELD_OUT_SITES)
    anchors: dict[str, set[int]] = {}
    problems = []
    for valset in valsets:
        name, meta = f"{valset.variant}/{valset.split}", valset.meta
        hulls = set(meta["hull_id"].astype(str)) - {""}
        if not hulls <= val_hulls:
            problems.append(f"{name}: hulls outside validation: {sorted(hulls - val_hulls)[:5]}")
        sites = set(meta["site_id"].astype(int))
        if valset.split == "station" and not sites <= held_out:
            problems.append(f"{name}: stations {sorted(sites - held_out)} are not held out")
        if valset.split == "period" and sites & held_out:
            problems.append(f"{name}: held-out stations {sorted(sites & held_out)} in period")
        if valset.split not in anchors:
            frame = splits.background_anchors(valset.split)
            anchors[valset.split] = set(frame["index_row"].astype(int))
        outside = set(meta["index_row"].astype(int)) - anchors[valset.split]
        if outside:
            problems.append(f"{name}: {len(outside)} background anchors outside the split")
    return problems


def set_b_frozen(
    lines: list[str], problems: list[str], specs: Mapping[str, Any], git: GitLog, root: Path
) -> list[tuple[str, str]]:
    """Items 3 and 4 on the real repository; returns the frozen set-B (variant, split) pairs."""
    from vnoise import eval as ev
    from vnoise.sim import variants as registry

    found = order_problems(git, specs)
    problems.extend(found)
    lines.append(
        "set-B order: every set-B decision and file precede the set-B manifest commit"
        if not found
        else "set-B order: problems found"
    )
    found = val_b_manifest_problems(root)
    problems.extend(found)
    if any("is missing" in problem for problem in found):
        return []
    manifest_text = (root / VAL_B_MANIFEST_REL).read_text()
    first = git.first_add(VAL_B_MANIFEST_REL)
    if first is not None:
        if git.show(first, VAL_B_MANIFEST_REL) != manifest_text:
            problems.append(f"{VAL_B_MANIFEST_REL} differs from its first commit ({first[:7]})")
        then = git.show(first, DECISIONS_REL) or ""
        now = (root / DECISIONS_REL).read_text(encoding="utf-8")
        problems.extend(frozen_text_problems(then, now, S1B_DECISIONS))
    build = json.loads((root / VAL_B_REL / "build.json").read_text())
    pairs = [(entry["variant"], entry["split"]) for entry in build["sets"]]
    valsets = [ev.load_val(variant, split, root=root / VAL_B_REL) for variant, split in pairs]
    lengths = {
        entry["file"]: len(valset.y_share)
        for entry, valset in zip(build["sets"], valsets, strict=True)
    }
    problems.extend(
        build_record_problems(build, git, S1B_DECISIONS, ev.VAL_N, ev.val_seed, lengths)
    )
    for variant_id in specs:
        if build["variants"].get(variant_id, {}).get("config_sha256") != (
            registry.config_sha256(variant_id)
        ):
            problems.append(f"{variant_id}: variant file differs from the one val-b was built from")
        for split in ev.VAL_SPLITS:
            if (variant_id, split) not in pairs:
                problems.append(f"no set-B validation set for {variant_id}/{split}")
    with tempfile.TemporaryDirectory(prefix="s1b-rebuild-b-") as tmp:
        found, compared = rebuild_problems(list(specs), root / VAL_B_REL, Path(tmp))
    problems.extend(found)
    found = split_problems(valsets)
    problems.extend(found)
    lines.append(
        f"set-B sets: {len(pairs)} (n={build['n']} each, built at {build['git_commit'][:7]}); "
        f"manifest and decisions unchanged since the freeze; {compared} rebuilt with identical "
        f"arrays; splits {'respected' if not found else 'VIOLATED'}"
    )
    return pairs


# --- 5. twins (C9) --------------------------------------------------------------------------------

_TWIN_ROW = re.compile(
    r"^\| (c\d\d-[a-z0-9-]+) \| [^|]+ \| (v\d-[a-z0-9-]+) \| (period|station) \| (\d+) \| "
    r"(\S+) \| \[(\S+), (\S+)\] \| (\S+) \| \[(\S+), (\S+)\] \|$"
)


def twins_table(
    sets: Sequence[tuple[str, str]], twins: Mapping[str, str] = TWINS, root: Path = paths.ROOT
) -> pd.DataFrame:
    """Score every twin (no training) on the given frozen sets with ``vnoise.eval.evaluate``."""
    from vnoise import eval as ev
    from vnoise.predict import load_predictor

    tables = []
    for twin, run in twins.items():
        table = ev.evaluate(load_predictor(Path(root) / run), sets=list(sets))
        table.insert(0, "run", run)
        table.insert(0, "twin", twin)
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def reference_problems(
    table: pd.DataFrame, twins: Mapping[str, str] = TWINS, root: Path = paths.ROOT
) -> list[str]:
    """Rows of set-A sets must equal the scores recorded when each twin was trained."""
    problems = []
    for twin, run in twins.items():
        recorded = pd.read_csv(Path(root) / run / "scores.csv").set_index(["variant", "split"])
        for row in table[table["twin"] == twin].to_dict("records"):
            key = (row["variant"], row["split"])
            if key not in recorded.index:
                continue
            for column in ("one_minus_rmse", "auc"):
                then = float(recorded.loc[key, column])
                if abs(float(row[column]) - then) > REFERENCE_TOLERANCE:
                    problems.append(
                        f"{twin} on {key[0]}/{key[1]}: {column} {row[column]:.10g} differs "
                        f"from the recorded {then:.10g}"
                    )
    return problems


def _number(value: float, digits: int) -> str:
    return "nan" if not math.isfinite(value) else f"{value:.{digits}f}"


def format_twins_report(table: pd.DataFrame, reference_problems: Sequence[str]) -> str:
    """Markdown of the twin scores: every row, a summary per variant, and the reference check."""
    lines = [
        "# S1b: the four existing twins on the set-B validation sets",
        "",
        f"Generated by `{TWINS_COMMAND}`. No model was trained: each twin is the run whose "
        "validation scores its candidate's card cites (DECISIONS D-021, D-022, D-024, D-025), "
        "loaded with `vnoise.predict.load_predictor` and scored with `vnoise.eval.evaluate` "
        "(1 - RMSE of the share with a 95% two-way cluster-bootstrap interval, ROC AUC of the "
        "score). The v1-base and v6-mix rows are the frozen set-A sets, for comparison.",
        "",
        "| twin of | run | variant | split | n | 1 - RMSE | 95% CI | AUC | AUC 95% CI |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in table.to_dict("records"):
        lines.append(
            f"| {row['twin']} | {row['run']} | {row['variant']} | {row['split']} | "
            f"{int(row['n'])} | {_number(row['one_minus_rmse'], 4)} | "
            f"[{_number(row['ci_low'], 4)}, {_number(row['ci_high'], 4)}] | "
            f"{_number(row['auc'], 3)} | [{_number(row['auc_low'], 3)}, "
            f"{_number(row['auc_high'], 3)}] |"
        )
    variants = list(dict.fromkeys(table["variant"]))
    lines += [
        "",
        "## Mean over the period and station sets",
        "",
        "| twin of | " + " | ".join(f"{v} 1 - RMSE | {v} AUC" for v in variants) + " |",
        "|---|" + "---|" * (2 * len(variants)),
    ]
    for twin in dict.fromkeys(table["twin"]):
        cells = []
        for variant in variants:
            part = table[(table["twin"] == twin) & (table["variant"] == variant)]
            cells += [
                _number(float(np.mean(part["one_minus_rmse"].to_numpy())), 4),
                _number(float(np.mean(part["auc"].to_numpy())), 3),
            ]
        lines.append(f"| {twin} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Check against the scores recorded at training",
        "",
        (
            "The set-A rows equal the twins' recorded `scores.csv` (1 - RMSE and AUC, "
            f"tolerance {REFERENCE_TOLERANCE:g}), so these are the same models and scorer."
            if not reference_problems
            else "Differences from the recorded `scores.csv`: " + "; ".join(reference_problems)
        ),
        "",
    ]
    return "\n".join(lines)


def twins_report_problems(
    text: str, twins: Mapping[str, str], pairs: Sequence[tuple[str, str]]
) -> list[str]:
    """Every twin has one row with finite numbers on every set-B (variant, split)."""
    rows: dict[tuple[str, str, str], list[str]] = {}
    for line in text.splitlines():
        match = _TWIN_ROW.match(line)
        if match:
            twin, variant, split = match.group(1, 2, 3)
            rows[(twin, variant, split)] = list(match.group(5, 6, 7, 8, 9, 10))
    problems = []
    for twin in twins:
        for variant, split in pairs:
            values = rows.get((twin, variant, split))
            if values is None:
                problems.append(f"{twin} on {variant}/{split}: no row in the twins report")
            elif not all(math.isfinite(float(value)) for value in values):
                problems.append(f"{twin} on {variant}/{split}: a value is not finite")
    return problems


# --- run ----------------------------------------------------------------------------------------


def run() -> CheckResult:
    from vnoise.sim import variants as registry

    root = paths.ROOT
    lines: list[str] = []
    problems: list[str] = []
    set_a_unchanged(lines, problems, root)
    entries = decision_entries((root / DECISIONS_REL).read_text(encoding="utf-8"))
    found = variant_b_problems(root / VARIANTS_REL, root / VARIANTS_B_REL, entries)
    found += decision_problems(entries)
    problems.extend(found)
    specs = {}
    for variant_id in registry.list_variants_b():
        try:
            specs[variant_id] = registry.load_variant(variant_id)
        except (ValueError, FileNotFoundError) as exc:
            problems.append(f"variant {variant_id}: {exc}")
    lines.append(
        "set-B variants: "
        + ", ".join(
            f"{v} ({s.decision}, {'combined' if s.combined else 'hypothesis'})"
            for v, s in specs.items()
        )
        + f"; decisions {', '.join(S1B_DECISIONS)} scanned"
        + ("" if not found else "; problems found")
    )
    pairs = set_b_frozen(lines, problems, specs, SubprocessGit(root), root)
    report = root / TWINS_REPORT_REL
    if not report.is_file():
        problems.append(f"{TWINS_REPORT_REL} is missing")
    elif pairs:
        found = twins_report_problems(report.read_text(encoding="utf-8"), TWINS, pairs)
        problems.extend(found)
        lines.append(
            f"twins report: {len(TWINS)} twins x {len(pairs)} set-B sets, "
            + ("every score finite" if not found else "rows missing")
        )
    lines.extend(f"  PROBLEM: {problem}" for problem in problems)
    return CheckResult("s1b", not problems, lines)


# --- command line -------------------------------------------------------------------------------


def _report(name: str, lines: list[str], problems: list[str]) -> int:
    for line in lines:
        print(line)
    for problem in problems:
        print(f"  PROBLEM: {problem}")
    print(f"[{'PASS' if not problems else 'FAIL'}] {name}")
    return 0 if not problems else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.checks.s1b")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rebuild", help="item 1 only: set-A files and rebuilt arrays unchanged")
    twins = sub.add_parser("twins", help="score the four twins on set B and write the report")
    twins.add_argument("--report", type=Path, default=paths.ROOT / TWINS_REPORT_REL)
    args = parser.parse_args(argv)
    if args.command == "rebuild":
        lines: list[str] = []
        problems: list[str] = []
        set_a_unchanged(lines, problems)
        return _report("s1b rebuild", lines, problems)
    from vnoise import eval as ev

    pairs = ev.frozen_sets(ev.VAL_B_ROOT)
    table = twins_table([*pairs, *REFERENCE_SETS])
    mismatches = reference_problems(table)
    args.report.write_text(format_twins_report(table, mismatches))
    print(ev.format_table(table.drop(columns=["run"]).rename(columns={"twin": "baseline"})))
    for problem in mismatches:
        print(f"  PROBLEM: {problem}")
    print(f"report written to {args.report}")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())

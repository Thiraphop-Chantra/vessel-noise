"""Stage S1 check (criterion C4; SPEC AC5, AC6): the frozen variants and validation sets.

1. Registry: at most six variant files, exactly one combined, every file valid; each
   names a DECISIONS entry that names the file back; no variant rationale cites a
   leaderboard score, a participant claim (FACTS F-42, F-43) or the scored inputs.
2. Commit order: every variant's DECISIONS heading and every commit that touched a
   variant file come strictly before the commit that first added
   ``data/processed/val/MANIFEST.sha256``.
3. Validation sets: the manifest matches the files on disk, ``build.json`` records
   the current SHA-256 of every variant file, and every variant has a set for each
   validation split.
4. Reproducibility: the first windows of every set are generated again with the
   recorded seed and must be identical (the simulator and the variants did not
   change after the sets were frozen).
5. Split invariants on the real stores: no hull in both train and validation, no
   held-out station or its recorders in train, and held-out weeks at least 23.5
   hours away from train windows.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

from vnoise import splits
from vnoise.checks import CheckResult
from vnoise.io import paths, vtuad
from vnoise.io.checksums import parse_sums, verify_sums

MANIFEST_REL = "data/processed/val/MANIFEST.sha256"
BUILD_REL = "data/processed/val/build.json"
DECISIONS_REL = "chain/DECISIONS.md"
REGENERATED_WINDOWS = 32
MIN_PERIOD_GAP_HOURS = 23.5

FORBIDDEN_PATTERNS = (
    re.compile(r"(?i)leaderboard"),
    re.compile(r"(?i)public\s+score"),
    re.compile(r"(?i)participant"),
    re.compile(r"\bF-4[23]\b"),
    re.compile(r"(?i)\btest[^a-z0-9]?csv\b"),
)
_HEADING = re.compile(r"^### (D-\d{3}) ")
# Every DECISIONS entry written by stage S1: scanned for forbidden citations and frozen
# together with the validation sets.
S1_DECISIONS = tuple(f"D-{number:03d}" for number in range(9, 20))


class GitLog(Protocol):
    def first_add(self, path: str) -> str | None: ...
    def first_with_text(self, path: str, text: str) -> str | None: ...
    def touching(self, path: str) -> list[str]: ...
    def is_strict_ancestor(self, older: str, newer: str) -> bool: ...
    def is_ancestor(self, older: str, newer: str) -> bool: ...
    def show(self, commit: str, path: str) -> str | None: ...


class SubprocessGit:
    """``GitLog`` over the repository's history (read-only git commands)."""

    def __init__(self, root: Path = paths.ROOT):
        self.root = Path(root)

    def _lines(self, *args: str) -> list[str]:
        out = subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, text=True, check=True
        )
        return [line for line in out.stdout.splitlines() if line.strip()]

    def first_add(self, path: str) -> str | None:
        commits = self._lines("log", "--format=%H", "--diff-filter=A", "--", path)
        return commits[-1] if commits else None

    def first_with_text(self, path: str, text: str) -> str | None:
        commits = self._lines("log", "--format=%H", "--reverse", "-S", text, "--", path)
        return commits[0] if commits else None

    def touching(self, path: str) -> list[str]:
        return self._lines("log", "--format=%H", "--", path)

    def is_ancestor(self, older: str, newer: str) -> bool:
        result = subprocess.run(
            ["git", "merge-base", "--is-ancestor", older, newer], cwd=self.root, capture_output=True
        )
        return result.returncode == 0

    def is_strict_ancestor(self, older: str, newer: str) -> bool:
        return older != newer and self.is_ancestor(older, newer)

    def show(self, commit: str, path: str) -> str | None:
        result = subprocess.run(
            ["git", "show", f"{commit}:{path}"], cwd=self.root, capture_output=True, text=True
        )
        return result.stdout if result.returncode == 0 else None


def decision_entries(text: str) -> dict[str, str]:
    """``{D-xxx: heading and body}`` of every DECISIONS entry."""
    entries: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        match = _HEADING.match(line)
        if match:
            current = match.group(1)
            entries[current] = [line]
        elif line.startswith("#"):
            current = None
        elif current is not None:
            entries[current].append(line)
    return {key: "\n".join(lines) for key, lines in entries.items()}


def forbidden_citations(text: str) -> list[str]:
    """Phrases in a rationale that cite scores, participants or the scored inputs."""
    return [match.group(0) for pattern in FORBIDDEN_PATTERNS for match in pattern.finditer(text)]


def commit_order_problems(
    git: GitLog, entries: list[tuple[str, str]], manifest_rel: str = MANIFEST_REL
) -> list[str]:
    """Problems with the order of (variant file, decision id) commits and the manifest commit."""
    manifest = git.first_add(manifest_rel)
    if manifest is None:
        return [f"{manifest_rel} is not committed"]
    problems = []
    for config_rel, decision in entries:
        added = git.first_with_text(DECISIONS_REL, f"### {decision} ")
        if added is None:
            problems.append(f"{decision} has no committed heading in {DECISIONS_REL}")
        elif not git.is_strict_ancestor(added, manifest):
            problems.append(f"{decision} was committed in {added[:7]}, not before the manifest")
        commits = git.touching(config_rel)
        if not commits:
            problems.append(f"{config_rel} is not committed")
        for commit in commits:
            if not git.is_strict_ancestor(commit, manifest):
                problems.append(f"{config_rel} changed in {commit[:7]}, at or after the manifest")
    return problems


def frozen_content_problems(
    git: GitLog,
    decisions: Sequence[str],
    manifest_text: str,
    decisions_text: str,
    manifest_rel: str = MANIFEST_REL,
) -> list[str]:
    """The manifest and the decision texts must be what they were when the sets were frozen."""
    commit = git.first_add(manifest_rel)
    if commit is None:
        return []  # reported by commit_order_problems
    problems = []
    if git.show(commit, manifest_rel) != manifest_text:
        problems.append(f"{manifest_rel} differs from its first committed version ({commit[:7]})")
    then = decision_entries(git.show(commit, DECISIONS_REL) or "")
    now = decision_entries(decisions_text)
    for decision in decisions:
        if then.get(decision) != now.get(decision):
            problems.append(f"{decision} changed after the validation sets were frozen")
    return problems


def build_record_problems(
    build: Mapping,
    git: GitLog,
    decisions: Sequence[str],
    expected_n: int,
    seed_of: Callable[[str, str], int],
    lengths: Mapping[str, int],
) -> list[str]:
    """``build.json`` must use the declared seeds and size, from a commit holding the decisions."""
    problems = []
    if build["n"] != expected_n:
        problems.append(f"build.json n is {build['n']}, D-017 declares {expected_n}")
    for entry in build["sets"]:
        name = f"{entry['variant']}/{entry['split']}"
        if entry["seed"] != seed_of(entry["variant"], entry["split"]):
            problems.append(f"{name}: seed {entry['seed']} is not the declared seed")
        if entry["n"] != expected_n or lengths.get(entry["file"]) != expected_n:
            problems.append(
                f"{name}: {lengths.get(entry['file'])} windows stored, "
                f"n {entry['n']} recorded, {expected_n} declared"
            )
    for decision in decisions:
        commit = git.first_with_text(DECISIONS_REL, f"### {decision} ")
        if commit is None or not git.is_ancestor(commit, build["git_commit"]):
            problems.append(f"{decision} is not in the commit the sets were built from")
    return problems


def _registry(lines: list[str], problems: list[str], entries: Mapping[str, str]) -> dict:
    from vnoise.sim import variants

    ids = variants.list_variants()
    specs = {}
    for variant_id in ids:
        try:
            specs[variant_id] = variants.load_variant(variant_id)
        except (ValueError, FileNotFoundError) as exc:
            problems.append(f"variant {variant_id}: {exc}")
    if not 1 <= len(ids) <= variants.MAX_VARIANTS:
        problems.append(f"{len(ids)} variant files; expected 1 to {variants.MAX_VARIANTS}")
    combined = [v for v, spec in specs.items() if spec.combined]
    if len(combined) != 1:
        problems.append(f"expected exactly one combined variant, found {combined}")
    for variant_id, spec in specs.items():
        entry = entries.get(spec.decision)
        if entry is None:
            problems.append(f"{variant_id}: decision {spec.decision} is not in {DECISIONS_REL}")
            continue
        if f"configs/variants/{variant_id}.yaml" not in entry:
            problems.append(f"{spec.decision} does not name configs/variants/{variant_id}.yaml")
    lines.append(
        "variants: "
        + ", ".join(
            f"{v} ({s.decision}{', combined' if s.combined else ''})" for v, s in specs.items()
        )
    )
    return specs


def _validation_sets(
    specs: dict, lines: list[str], problems: list[str], git: GitLog, decisions: Sequence[str]
) -> None:
    from vnoise import eval as ev
    from vnoise.sim import make_batch, variants

    manifest = paths.ROOT / MANIFEST_REL
    if not manifest.is_file():
        problems.append(f"{MANIFEST_REL} is missing")
        return
    results = verify_sums(parse_sums(manifest.read_text()), manifest.parent)
    bad = [f"{name}: {status}" for name, status in results if status != "OK"]
    problems.extend(f"manifest: {entry}" for entry in bad[:10])
    lines.append(f"validation manifest: {len(results) - len(bad)}/{len(results)} files match")
    build = json.loads((paths.ROOT / BUILD_REL).read_text())
    for variant_id in specs:
        recorded = build["variants"].get(variant_id, {}).get("config_sha256")
        if recorded != variants.config_sha256(variant_id):
            problems.append(
                f"{variant_id}: variant file differs from the one the sets were built from"
            )
        for split in ev.VAL_SPLITS:
            if not any(s["variant"] == variant_id and s["split"] == split for s in build["sets"]):
                problems.append(f"no validation set for {variant_id}/{split}")
    regenerated, lengths = 0, {}
    for entry in build["sets"]:
        stored = ev.load_val(entry["variant"], entry["split"])
        lengths[entry["file"]] = len(stored.y_share)
        fresh = make_batch(entry["variant"], REGENERATED_WINDOWS, entry["split"], entry["seed"])
        same = (
            np.array_equal(stored.X[:REGENERATED_WINDOWS], fresh.X, equal_nan=True)
            and np.array_equal(stored.y_share[:REGENERATED_WINDOWS], fresh.y_share)
            and np.array_equal(stored.y_added[:REGENERATED_WINDOWS], fresh.y_added)
        )
        if not same:
            problems.append(
                f"{entry['file']}: the first {REGENERATED_WINDOWS} windows no longer regenerate"
            )
        regenerated += 1
    problems.extend(build_record_problems(build, git, decisions, ev.VAL_N, ev.val_seed, lengths))
    lines.append(
        f"validation sets: {len(build['sets'])} (n={build['n']} each, built at "
        f"{build['git_commit'][:7]}); first {REGENERATED_WINDOWS} windows regenerated for "
        f"{regenerated} sets"
    )


def _split_invariants(lines: list[str], problems: list[str]) -> None:
    bank = vtuad.load_bank_index()
    roles = splits.clip_roles(bank)
    train_hulls = set(bank["hull_id"][roles == "train"])
    val_hulls = set(bank["hull_id"][roles == "val"])
    if train_hulls & val_hulls:
        problems.append(f"hulls in both train and validation: {sorted(train_hulls & val_hulls)}")
    train = splits.background_anchors("train")
    station = splits.background_anchors("station")
    period = splits.background_anchors("period")
    if set(train["site_id"]) & set(splits.HELD_OUT_SITES):
        problems.append("a held-out station has train windows")
    if set(train["recorder"]) & set(station["recorder"]):
        problems.append("a recorder of a held-out station has train windows")
    window_ms = 15 * 60_000
    smallest = np.inf
    for site_id in set(period["site_id"]):
        starts = np.sort(
            train.loc[train["site_id"] == site_id, "t0"]
            .to_numpy()
            .astype("datetime64[ms]")
            .astype(np.int64)
        )
        probe = (
            period.loc[period["site_id"] == site_id, "t0"]
            .to_numpy()
            .astype("datetime64[ms]")
            .astype(np.int64)
        )
        if starts.size == 0 or probe.size == 0:
            continue
        position = np.searchsorted(starts, probe)
        before = starts[np.clip(position - 1, 0, starts.size - 1)]
        after = starts[np.clip(position, 0, starts.size - 1)]
        gap_before = np.where(position > 0, probe - (before + window_ms), np.inf)
        gap_after = np.where(position < starts.size, after - (probe + window_ms), np.inf)
        smallest = min(smallest, float(np.minimum(gap_before, gap_after).min()))
    hours = smallest / 3_600_000
    if hours < MIN_PERIOD_GAP_HOURS:
        problems.append(f"a held-out week is {hours:.2f} h from a train window")
    lines.append(
        f"splits: train hulls {len(train_hulls)}, validation hulls {len(val_hulls)}, shared 0; "
        f"held-out stations {list(splits.HELD_OUT_SITES)}; smallest period-train gap {hours:.1f} h"
    )


def run() -> CheckResult:
    lines: list[str] = []
    problems: list[str] = []
    decisions_text = (paths.ROOT / DECISIONS_REL).read_text(encoding="utf-8")
    entries = decision_entries(decisions_text)
    specs = _registry(lines, problems, entries)
    stage_decisions = [decision for decision in S1_DECISIONS if decision in entries]
    for decision in stage_decisions:
        for phrase in forbidden_citations(entries[decision]):
            problems.append(f"{decision} cites {phrase!r}")
    lines.append(f"stage decisions scanned for forbidden citations: {', '.join(stage_decisions)}")
    git = SubprocessGit()
    order = commit_order_problems(
        git,
        [(f"configs/variants/{name}.yaml", spec.decision) for name, spec in specs.items()],
    )
    problems.extend(order)
    lines.append(
        "commit order: every variant decision and file precede the manifest commit"
        if not order
        else "commit order: problems found"
    )
    manifest = paths.ROOT / MANIFEST_REL
    if manifest.is_file():
        frozen = frozen_content_problems(git, stage_decisions, manifest.read_text(), decisions_text)
        problems.extend(frozen)
        if not frozen:
            lines.append("frozen content: manifest and stage decisions unchanged since the freeze")
        _validation_sets(specs, lines, problems, git, stage_decisions)
    else:
        problems.append(f"{MANIFEST_REL} is missing")
    _split_invariants(lines, problems)
    lines.extend(f"  PROBLEM: {problem}" for problem in problems)
    return CheckResult("s1", not problems, lines)

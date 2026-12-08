"""Candidate check of stage S2 (criteria C4 and C5; SPEC AC1, AC5, AC6, AC7).

Every ``candidates/<cid>/card.yaml``:

1. holds the SPEC I5 fields (``vnoise.submit.CARD_FIELDS``) with ``cid`` equal to its
   folder name, and its ``submission.csv`` passes ``vnoise.submit.validate`` and has the
   SHA-256 the card records.

Every candidate of stage S2 (a card from ``c01`` on) also:

2. lists in ``variant_ids`` a non-empty subset of the frozen variants (``configs/variants``);
3. is named (in backquotes) by exactly one ``chain/DECISIONS.md`` entry, which is the
   card's ``decision``; that entry's heading was committed strictly before the commit that
   first added the card, and is contained in the card's ``train_commit`` (the commit the
   final version was trained at);
4. points ``calibration_split`` at our frozen validation sets (``data/processed/val``);
5. has the weights its card lists under ``artifacts/<cid>/`` with the recorded SHA-256;
6. regenerates its submission from those weights within 1e-6 (``vnoise.checks.repro``).

Over all code under ``src/`` and all configuration under ``configs/``, and every card:

7. nothing reads the ledger or its upload lines (C5). This check's own file is the one
   exemption, since it has to spell the patterns it looks for.

The constant candidate written by stage S0 (``c00-constant``: family constant, no variant,
no training, calibration none) is exempt from 2 to 6 (DECISIONS D-020).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from vnoise.checks import CheckResult
from vnoise.checks.s1 import GitLog, SubprocessGit, decision_entries
from vnoise.io.checksums import file_digest
from vnoise.io.paths import CANDIDATES, ROOT

DECISIONS_REL = "chain/DECISIONS.md"
VAL_PREFIX = "data/processed/val"
S0_CONSTANT = "c00-constant"
_CID = re.compile(r"^c(\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*$")
# Every piece of code and configuration that could choose, fit or calibrate anything.
SCANNED_GLOBS = (
    "src/**/*.py",
    "configs/**/*.yaml",
    "configs/**/*.yml",
    "configs/**/*.json",
    "candidates/*/card.yaml",
)
SCAN_EXEMPT = ("src/vnoise/checks/candidates.py",)
LEDGER_PATTERNS = (
    re.compile(r"(?i)ledger"),
    re.compile(r"(?i)gate\s+verdicts"),
    re.compile(r"\bH2\b"),
    re.compile(r"(?i)uploaded\s+c\d{2}"),
)


def is_s0_constant(cid: str, card: dict[str, Any]) -> bool:
    """The constant candidate of stage S0, which has no model, data or calibration."""
    return (
        cid == S0_CONSTANT
        and card.get("family") == "constant"
        and not card.get("variant_ids")
        and str(card.get("calibration_split")) == "none"
    )


def card_problems(cid: str, card: Any) -> list[str]:
    from vnoise.submit import CARD_FIELDS

    if not isinstance(card, dict):
        return ["card.yaml is not a mapping"]
    problems = [f"missing field {name!r}" for name in CARD_FIELDS if name not in card]
    if card.get("cid") != cid:
        problems.append(f"cid {card.get('cid')!r} differs from the folder name {cid!r}")
    if not _CID.match(cid):
        problems.append(f"folder name {cid!r} is not c<NN>-<words>")
    return problems


def submission_problems(folder: Path, card: dict[str, Any]) -> list[str]:
    from vnoise.submit import validate

    submission = folder / "submission.csv"
    if not submission.is_file():
        return ["submission.csv is missing"]
    problems = [f"submission: {problem}" for problem in validate(submission)]
    digest = file_digest(submission)
    if card.get("submission_sha256") != digest:
        problems.append("submission_sha256 differs from the file")
    return problems


def variant_problems(card: dict[str, Any], frozen: list[str]) -> list[str]:
    ids = card.get("variant_ids")
    if not isinstance(ids, list) or not ids:
        return ["variant_ids is empty"]
    unknown = sorted(set(map(str, ids)) - set(frozen))
    return [f"variant_ids not in configs/variants: {unknown}"] if unknown else []


def decision_problems(
    git: GitLog, cid: str, card: dict[str, Any], decisions_text: str, card_rel: str
) -> tuple[list[str], str | None]:
    """Problems with the declaration of a candidate, and the entry that declares it."""
    named = [key for key, body in decision_entries(decisions_text).items() if f"`{cid}`" in body]
    if len(named) != 1:
        return [f"expected one DECISIONS entry naming `{cid}`, found {named}"], None
    entry = named[0]
    problems = []
    if card.get("decision") != entry:
        problems.append(f"card decision {card.get('decision')!r} is not {entry}")
    heading = git.first_with_text(DECISIONS_REL, f"### {entry} ")
    added = git.first_add(card_rel)
    if heading is None:
        problems.append(f"{entry} is not committed")
    if added is None:
        problems.append(f"{card_rel} is not committed")
    if heading is not None and added is not None and not git.is_strict_ancestor(heading, added):
        problems.append(f"{entry} ({heading[:7]}) was not committed before the card ({added[:7]})")
    train_commit = str(card.get("train_commit") or "")
    if heading is not None and (not train_commit or not git.is_ancestor(heading, train_commit)):
        problems.append(f"{entry} is not in train_commit {train_commit[:7] or '(missing)'}")
    return problems, entry


def calibration_problems(card: dict[str, Any]) -> list[str]:
    value = str(card.get("calibration_split") or "")
    if not value.startswith(VAL_PREFIX):
        return [f"calibration_split does not point at {VAL_PREFIX}: {value!r}"]
    return []


def weight_problems(card: dict[str, Any], root: Path = ROOT) -> list[str]:
    weights = card.get("weights")
    if not isinstance(weights, list) or not weights:
        return ["no weights listed"]
    problems = []
    for entry in weights:
        path = root / str(entry.get("path", ""))
        if not path.is_file():
            problems.append(f"weights {entry.get('path')} are missing")
        elif file_digest(path) != entry.get("sha256"):
            problems.append(f"weights {entry.get('path')} differ from the recorded SHA-256")
    return problems


def ledger_reads(root: Path = ROOT) -> list[str]:
    """``path:line`` of every scanned line that names the ledger or its upload lines."""
    found = []
    files = sorted({path for pattern in SCANNED_GLOBS for path in Path(root).glob(pattern)})
    for path in files:
        relative = path.relative_to(root).as_posix()
        exempt = any(relative == e or relative.endswith("/" + e) for e in SCAN_EXEMPT)
        if not path.is_file() or exempt:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            if any(pattern.search(line) for pattern in LEDGER_PATTERNS):
                found.append(f"{relative}:{number}")
    return found


def run(
    *,
    candidates: Path = CANDIDATES,
    root: Path = ROOT,
    git: GitLog | None = None,
    reproduce: Any = None,
) -> CheckResult:
    import vnoise.checks.repro as repro
    from vnoise.sim import variants

    git = git or SubprocessGit(root)
    reproduce = reproduce or repro.reproduce
    decisions_text = (root / DECISIONS_REL).read_text(encoding="utf-8")
    frozen = variants.list_variants()
    lines: list[str] = []
    problems_total = 0
    folders = sorted(path.parent for path in Path(candidates).glob("*/card.yaml"))
    for folder in folders:
        cid = folder.name
        card = yaml.safe_load((folder / "card.yaml").read_text(encoding="utf-8"))
        problems = card_problems(cid, card)
        if problems:
            lines += [f"FAIL {cid}"] + [f"    {problem}" for problem in problems]
            problems_total += len(problems)
            continue
        problems = submission_problems(folder, card)
        if is_s0_constant(cid, card):
            status = "PASS" if not problems else "FAIL"
            lines.append(f"{status} {cid}: stage S0 constant candidate (no model; exempt, D-020)")
        else:
            problems += variant_problems(card, frozen)
            card_rel = (folder / "card.yaml").resolve().relative_to(Path(root).resolve()).as_posix()
            found, entry = decision_problems(git, cid, card, decisions_text, card_rel)
            problems += found + calibration_problems(card) + weight_problems(card, root)
            if not problems:
                passed, summary = reproduce(cid, candidates=candidates)
                if not passed:
                    problems.append(f"regeneration: {summary}")
            status = "PASS" if not problems else "FAIL"
            lines.append(
                f"{status} {cid}: variants {card.get('variant_ids')}, decision {entry}, "
                f"family {card.get('family')}"
            )
        lines += [f"    {problem}" for problem in problems]
        problems_total += len(problems)
    reads = ledger_reads(root)
    lines.append(
        "ledger reads in code (src/), configuration (configs/) and cards: "
        + (", ".join(reads) if reads else "none")
    )
    problems_total += len(reads)
    lines.append(f"cards checked: {len(folders)}")
    return CheckResult("candidates", problems_total == 0, lines)

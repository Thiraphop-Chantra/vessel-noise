"""Criteria C2 and C4 of stage W1: ``writeup/RESULTS.md`` holds every required part.

    ./run python writeup/code/check_results.py

C2 (SPEC AC9; FACTS F-33 to F-38): the held-out design table, controlled metrics with
intervals, the real-data summary by station, the baseline comparison, at least five case
studies that include weak activity, interference, missing data and a failure, the site map
with its coverage table, the interpretability figure, the table of public scores against
our validation with every uploaded candidate, the timeline of plan change PC1 with its
events, and the list of limitations.

C4 (SPEC AC2): no file of the stage (``writeup/results``, ``writeup/figures``,
``writeup/code``, ``writeup/RESULTS.md``) names the scored input file.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

from vnoise.checks.firewall import LITERAL

ROOT = Path(__file__).resolve().parents[2]
WRITEUP = ROOT / "writeup"
RESULTS_MD = WRITEUP / "RESULTS.md"
RESULTS = WRITEUP / "results"
FIGURES = WRITEUP / "figures"
CODE = WRITEUP / "code"
TEXT_SUFFIXES = {".md", ".csv", ".json", ".py", ".txt", ".yaml", ".yml", ".svg"}
MAX_CODE_MB = 10.0

SECTIONS = {
    "design": "held-out design",
    "controlled": "controlled evidence",
    "real": "real unaugmented data",
    "cases": "case studies",
    "controls": "controls",
    "map": "site-level map",
    "uncertainty": "uncertainty",
    "interpretability": "interpretability",
    "public": "public score",
    "timeline": "timeline of plan change",
    "limitations": "limitations",
}
CASE_KINDS = ("weak activity", "interference", "missing data", "failure")
MIN_CASES = 5
TIMELINE_EVENTS = (
    "first_public_score",
    "pc1_approved",
    "set_b_variants_declared",
    "set_b_validation_frozen",
    "s1b_review_pass",
    "first_set_b_upload",
)
LIMITATIONS = {
    "no labels": ("label",),
    "unlabelled data are not confirmed negatives": ("confirmed negative",),
    "AIS is not used": ("AIS",),
    "levels are not calibrated": ("calibrat",),
    "our validation is not an estimate of the scored performance": ("not an estimate",),
    "the cause of the gap is unknown": ("cause of the gap", "unknown"),
}
_FIGURE = re.compile(r"`writeup/figures/([^`]+)`")
_SOURCE = re.compile(r"`writeup/results/([^`]+)`")


def split(text: str) -> dict[str, str]:
    """``{key: body}`` of the required sections found in the text (by their titles)."""
    found: dict[str, str] = {}
    heading, lines = "", []
    for line in [*text.splitlines(), "## end"]:
        if line.startswith("## "):
            for key, title in SECTIONS.items():
                if title in heading.lower() and key not in found:
                    found[key] = "\n".join(lines)
            heading, lines = line[3:], []
        else:
            lines.append(line)
    return found


def table_rows(body: str) -> list[str]:
    """Data rows of the markdown tables of a section (header and rule lines left out)."""
    rows, previous = [], ""
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            rule = set(stripped) <= set("|-: ")
            header = not previous.startswith("|")
            if not rule and not header:
                rows.append(stripped)
            previous = stripped
        else:
            previous = ""
    return rows


def check(text: str, results: Path = RESULTS, figures: Path = FIGURES) -> list[str]:
    """Problems of a results document; an empty list means criteria C2 and C4 hold for it."""
    problems: list[str] = []
    parts = split(text)
    for key, title in SECTIONS.items():
        if key not in parts:
            problems.append(f"missing section: {title}")
    cites = {key: set(_SOURCE.findall(body)) for key, body in parts.items()}

    def needs_table(key: str, source: str) -> None:
        if key not in parts:
            return
        if not table_rows(parts[key]):
            problems.append(f"section '{SECTIONS[key]}' has no table")
        if source not in cites[key]:
            problems.append(f"section '{SECTIONS[key]}' does not cite {source}")

    def needs_figure(key: str, stem: str) -> None:
        if key not in parts:
            return
        named = [name for name in _FIGURE.findall(parts[key]) if name.startswith(stem)]
        if not named:
            problems.append(f"section '{SECTIONS[key]}' names no figure {stem}")
        for name in named:
            path = figures / name
            if not path.is_file() or path.stat().st_size == 0:
                problems.append(f"figure {name} is missing or empty")

    needs_table("design", "holdout_design.csv")
    needs_table("controlled", "controlled_metrics.csv")
    if "controlled" in parts and "95% CI" not in parts["controlled"]:
        problems.append("controlled metrics come without a 95% CI")
    needs_table("real", "real_by_station.csv")
    needs_table("cases", "case_studies.csv")
    if "cases" in parts:
        rows = table_rows(parts["cases"])
        if len(rows) < MIN_CASES:
            problems.append(f"case studies: {len(rows)} listed, at least {MIN_CASES} needed")
        joined = "\n".join(rows).lower()
        problems += [
            f"case studies lack the kind '{kind}'" for kind in CASE_KINDS if kind not in joined
        ]
    needs_table("controls", "baseline_comparison.csv")
    if "controls" in parts:
        body = parts["controls"].lower()
        if "ablations_mean.csv" not in cites["controls"]:
            problems.append("controls do not cite ablations_mean.csv")
        for baseline in ("excess energy", "received"):
            if baseline not in body:
                problems.append(f"controls do not name the baseline '{baseline}'")
    needs_figure("map", "fig_site_map")
    if "map" in parts:
        if not table_rows(parts["map"]):
            problems.append("the site map comes without a coverage table")
        if not cites["map"] & {"site_coverage.csv", "site_map.csv"}:
            problems.append("the site map does not cite site_map.csv or site_coverage.csv")
    needs_figure("interpretability", "fig_interpretability")
    if "public" in parts:
        uploads = results / "public_scores.csv"
        if not uploads.is_file():
            problems.append("public_scores.csv is missing")
        else:
            for cid in pd.read_csv(uploads)["cid"]:
                if str(cid) not in parts["public"]:
                    problems.append(f"the public-score table lacks {cid}")
    if "timeline" in parts:
        body = parts["timeline"]
        problems += [
            f"the timeline lacks the event {event}"
            for event in TIMELINE_EVENTS
            if event not in body
        ]
        if "after the freeze" not in body.lower():
            problems.append("the timeline does not report changes after the freeze")
    if "limitations" in parts:
        body = parts["limitations"]
        for name, words in LIMITATIONS.items():
            if not all(word.lower() in body.lower() for word in words):
                problems.append(f"limitations do not state: {name} ({', '.join(words)})")
    if LITERAL.search(text):
        problems.append("the document names the scored file")
    return problems


def scored_file_mentions(folders: tuple[Path, ...] = (RESULTS, FIGURES, CODE)) -> list[str]:
    """Stage files whose text names the scored input file (criterion C4)."""
    found = []
    for folder in folders:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            if path.suffix in TEXT_SUFFIXES and LITERAL.search(
                path.read_text(encoding="utf-8", errors="replace")
            ):
                found.append(path.relative_to(ROOT).as_posix())
    return found


def missing_files(text: str) -> list[str]:
    """Result and figure files that the document names but that do not exist."""
    named = [f"results/{name}" for name in _SOURCE.findall(text)]
    named += [f"figures/{name}" for name in _FIGURE.findall(text)]
    return sorted({name for name in named if not (WRITEUP / name).is_file()})


def main() -> int:
    text = RESULTS_MD.read_text(encoding="utf-8")
    problems = check(text)
    parts = split(text)
    for key, title in SECTIONS.items():
        rows = len(table_rows(parts[key])) if key in parts else 0
        print(f"{'found  ' if key in parts else 'MISSING'} {title}: {rows} table rows")
    problems += [f"named file does not exist: writeup/{name}" for name in missing_files(text)]
    problems += [f"names the scored file: {path}" for path in scored_file_mentions()]
    size = sum(p.stat().st_size for p in CODE.rglob("*") if p.is_file()) / 1e6
    print(f"writeup/code: {size:.2f} MB (limit {MAX_CODE_MB:g} MB)")
    if size > MAX_CODE_MB:
        problems.append(f"writeup/code is larger than {MAX_CODE_MB:g} MB")
    for problem in problems:
        print(f"PROBLEM {problem}")
    print("PASS" if not problems else f"FAIL ({len(problems)} problems)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())

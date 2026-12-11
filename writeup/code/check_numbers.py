"""Criterion C3 of stage W1: every number of ``writeup/RESULTS.md`` is in its source files.

    ./run python writeup/code/check_numbers.py        # prints PASS, or the numbers not found

``RESULTS.md`` is cut into its ``## `` sections. A section names the files that hold its
numbers on lines that start with ``Sources:`` (paths in backquotes). Every number in the
section's text must equal, at the precision it is written with, a value found in one of
those files or in ``writeup/results/constants.json`` (the fixed quantities of the design).
A value is found as a numeric cell of a CSV file, a number of a JSON file, or a number
inside a text cell. ``12.3%`` may also match 0.123. Dates and times must appear verbatim.

Not treated as numbers: text in backquotes (file names, identifiers), headings, the
numbering of list items, and digits that are part of a name (``c07``, ``v6-mix``,
``D-036``, ``S2.4``, ``1k``).
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RESULTS_MD = ROOT / "writeup" / "RESULTS.md"
RESULTS = ROOT / "writeup" / "results"
CONSTANTS = "constants.json"

_CODE = re.compile(r"`[^`]*`")
_LINK = re.compile(r"\]\([^)]*\)")
_LIST_ITEM = re.compile(r"^\s*\d+\.\s", re.M)
_WHEN = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?Z?)?|\b\d{2}:\d{2}(?::\d{2})?Z?\b"
)
_NUMBER = re.compile(r"(?<![\w.,/])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(%?)(?![\w/]|[.,]\d)")
_PLAIN = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
_SOURCE_PATH = re.compile(r"`(writeup/results/[^`]+)`")
_MINUS = "−"


@dataclass(frozen=True)
class Problem:
    section: str
    token: str
    reason: str


def sections(text: str) -> list[tuple[str, str]]:
    """``(heading, body)`` of every ``## `` section; text before the first one is 'preamble'."""
    parts: list[tuple[str, list[str]]] = [("preamble", [])]
    for line in text.splitlines():
        if line.startswith("## "):
            parts.append((line[3:].strip(), []))
        elif not line.startswith("#"):
            parts[-1][1].append(line)
    return [(heading, "\n".join(lines)) for heading, lines in parts]


def _values_of(node: Any, out: list[float]) -> None:
    if isinstance(node, bool) or node is None:
        return
    if isinstance(node, int | float):
        out.append(float(node))
    elif isinstance(node, str):
        out.extend(float(found) for found in _PLAIN.findall(node))
    elif isinstance(node, dict):
        for value in node.values():
            _values_of(value, out)
    elif isinstance(node, list | tuple):
        for value in node:
            _values_of(value, out)


def file_values(path: Path) -> tuple[np.ndarray, str]:
    """Every number a result file holds, and the file's text (for dates and times)."""
    raw = path.read_text(encoding="utf-8")
    values: list[float] = []
    if path.suffix == ".json":
        _values_of(json.loads(raw), values)
    else:
        values.extend(float(found) for found in _PLAIN.findall(raw))
    array = np.asarray(values, dtype=np.float64)
    return array[np.isfinite(array)], raw


def _sign(body: str, start: int) -> float:
    """-1 when the number at ``start`` carries a minus sign, +1 otherwise, 0 for a name part."""
    before = body[start - 1] if start > 0 else ""
    if before == _MINUS:
        return -1.0
    if before == "-":
        earlier = body[start - 2] if start > 1 else " "
        return 0.0 if earlier.isalnum() else -1.0
    return 1.0


def tokens(body: str) -> tuple[list[tuple[str, float, int, bool]], list[str]]:
    """Numbers ``(text, value, decimals, percent)`` and date or time strings of a section body."""
    lines = [line for line in body.splitlines() if not line.lstrip().startswith("Sources:")]
    cleaned = _LIST_ITEM.sub(" ", _LINK.sub("] ", _CODE.sub(" ", "\n".join(lines))))
    whens = _WHEN.findall(cleaned)
    cleaned = _WHEN.sub(" ", cleaned)
    numbers = []
    for found in _NUMBER.finditer(cleaned):
        sign = _sign(cleaned, found.start())
        if sign == 0.0:
            continue
        whole, fraction, percent = found.group(1), found.group(2) or "", found.group(3)
        value = sign * float(whole.replace(",", "") + fraction)
        text = ("-" if sign < 0 else "") + found.group(0)
        numbers.append((text, value, max(len(fraction) - 1, 0), bool(percent)))
    return numbers, whens


def _found(value: float, decimals: int, percent: bool, values: np.ndarray) -> bool:
    if values.size == 0:
        return False
    tolerance = 0.5 * 10.0 ** (-decimals) * (1.0 + 1e-9) + 1e-12
    if np.any(np.abs(values - value) <= tolerance):
        return True
    return percent and bool(np.any(np.abs(values * 100.0 - value) <= tolerance))


def check(text: str, results: Path = RESULTS) -> list[Problem]:
    """Numbers, dates and times of ``text`` that its cited files do not hold."""
    problems: list[Problem] = []
    constants = results / CONSTANTS
    base_values, base_text = file_values(constants) if constants.is_file() else (np.zeros(0), "")
    for heading, body in sections(text):
        arrays, raw = [base_values], [base_text]
        for relative in _SOURCE_PATH.findall(body):
            path = results / Path(relative).name
            if not path.is_file():
                problems.append(Problem(heading, relative, f"source file {relative} is missing"))
                continue
            values, content = file_values(path)
            arrays.append(values)
            raw.append(content)
        values = np.concatenate(arrays)
        everything = "\n".join(raw)
        numbers, whens = tokens(body)
        for when in whens:
            if when not in everything:
                problems.append(Problem(heading, when, "date or time not in the cited files"))
        for token, value, decimals, percent in numbers:
            if not _found(value, decimals, percent, values):
                problems.append(Problem(heading, token, "number not in the cited files"))
    return problems


def main() -> int:
    text = RESULTS_MD.read_text(encoding="utf-8")
    problems = check(text)
    counted = 0
    for heading, body in sections(text):
        numbers, whens = tokens(body)
        bad = [problem for problem in problems if problem.section == heading]
        counted += len(numbers) + len(whens)
        status = "ok" if not bad else f"{len(bad)} NOT FOUND"
        print(f"{heading}: {len(numbers)} numbers, {len(whens)} dates or times: {status}")
        for problem in bad:
            print(f"    {problem.token}: {problem.reason}")
    print(f"checked {counted} numbers, dates and times against writeup/results/")
    print("PASS" if not problems else f"FAIL ({len(problems)} not found)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())

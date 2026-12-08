"""Test-firewall check (SPEC AC2, S0 criterion C5).

Two rules over every code and configuration file of the repository:

``literal``
    The name of the competition's test inputs, ``Test.csv`` (any letter case),
    may appear only in the files of ``LITERAL_ALLOWED``.
``reader``
    The reader's names (``load_test`` and its private path constant) may appear
    only in the files of ``READER_ALLOWED``: the reader itself, the inference
    entry point ``src/vnoise/predict.py`` and its tests, and the firewall's own
    files. Text is searched, not just code, so a comment counts too.

A path is allowed when it equals an allow-list entry or ends with ``/<entry>``,
so a packaged copy such as ``release/code/src/vnoise/infer.py`` is treated like
the original. Markdown and other prose are not scanned.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from vnoise.checks import CheckResult
from vnoise.io.paths import ROOT

LITERAL = re.compile(r"(?i)(?<![A-Za-z0-9_-])test\.csv")
READER = re.compile(r"(?<![A-Za-z0-9_])(load_test|_TEST_FILE)(?![A-Za-z0-9_])")

SCAN_SUFFIXES = frozenset(
    {".py", ".ipynb", ".sh", ".toml", ".yaml", ".yml", ".json", ".cfg", ".ini"}
)
SCAN_NAMES = frozenset({"run"})
# Skipped wherever they occur: version control, environments and tool caches.
SKIP_ANYWHERE = frozenset(
    {".git", ".venv", ".cache", ".claude", ".superpowers", "__pycache__", ".pytest_cache",
     ".ruff_cache", ".mypy_cache", "node_modules"}
)  # fmt: skip
# Skipped at the repository root only: data and outputs that are not code.
SKIP_AT_ROOT = frozenset({"data", "artifacts", "scratch"})

LITERAL_ALLOWED = (
    "src/vnoise/infer.py",
    "src/vnoise/checks/firewall.py",
    "tests/test_firewall.py",
    "compliance/sources.yaml",
)
READER_ALLOWED = (
    "src/vnoise/infer.py",
    "src/vnoise/predict.py",
    "src/vnoise/checks/firewall.py",
    "tests/test_infer.py",
    "tests/test_predict.py",
    "tests/test_firewall.py",
    "compliance/sources.yaml",
)


@dataclass(frozen=True)
class Finding:
    """One line that names the test inputs or their reader."""

    path: str  # POSIX path relative to the scanned root
    rule: str  # "literal" or "reader"
    line: int
    allowed: bool


def _allowed(path: str, allow: tuple[str, ...]) -> bool:
    return any(path == entry or path.endswith("/" + entry) for entry in allow)


def iter_files(root: Path) -> Iterator[Path]:
    """Yield the files the firewall scans, in sorted order."""
    root = Path(root)
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        parts = relative.parts
        if any(part in SKIP_ANYWHERE for part in parts[:-1]) or parts[0] in SKIP_AT_ROOT:
            continue
        if path.is_file() and (path.suffix in SCAN_SUFFIXES or relative.as_posix() in SCAN_NAMES):
            yield path


def scan(root: Path) -> list[Finding]:
    """Return every finding under ``root``, allowed or not, ordered by path and line."""
    findings = []
    for path in iter_files(root):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            if LITERAL.search(line):
                allowed = _allowed(relative, LITERAL_ALLOWED)
                findings.append(Finding(relative, "literal", number, allowed))
            if READER.search(line):
                allowed = _allowed(relative, READER_ALLOWED)
                findings.append(Finding(relative, "reader", number, allowed))
    return findings


def run() -> CheckResult:
    files = list(iter_files(ROOT))
    findings = scan(ROOT)
    lines = [f"files scanned: {len(files)} (code and configuration; Markdown is not scanned)"]
    by_file: dict[str, list[Finding]] = {}
    for finding in findings:
        by_file.setdefault(finding.path, []).append(finding)
    for path, group in sorted(by_file.items()):
        bad = [finding for finding in group if not finding.allowed]
        counts = ", ".join(
            f"{rule} on {sum(f.rule == rule for f in group)} line(s)"
            for rule in ("literal", "reader")
            if any(f.rule == rule for f in group)
        )
        lines.append(f"{'VIOLATION' if bad else 'ALLOWED  '} {path}: {counts}")
        lines.extend(f"    line {finding.line}: {finding.rule}" for finding in bad)
    violations = [finding for finding in findings if not finding.allowed]
    lines.append(
        f"files that name the test inputs or their reader: {len(by_file)}; "
        f"violations: {len(violations)}"
    )
    return CheckResult("firewall", not violations, lines)

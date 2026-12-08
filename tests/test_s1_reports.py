"""S1 reports (criteria C6 and C8).

``reports/s1_simulator.md`` maps official statements to code: every ``path:line``
reference must still point at the symbol it names and every named test must exist.
``reports/s1_baselines.md`` must score both baselines on all twelve frozen sets.
"""

import re

from conftest import ROOT

SIMULATOR_REPORT = ROOT / "reports" / "s1_simulator.md"
BASELINE_REPORT = ROOT / "reports" / "s1_baselines.md"
CODE_REF = re.compile(r"`((?:src|tests)/[^`:]+\.py):(\d+)` \(`([^`]+)`\)")
TEST_REF = re.compile(r"`(tests/test_[a-z0-9_]+\.py)::([a-z0-9_]+)`")
TEST_FILE_REF = re.compile(r"`(tests/test_[a-z0-9_]+\.py)`")
STATEMENTS = ("F-02", "F-03", "F-11", "F-12", "F-13", "F-28")


def test_every_code_reference_points_at_its_symbol():
    text = SIMULATOR_REPORT.read_text(encoding="utf-8")
    references = CODE_REF.findall(text)
    assert len(references) >= 30
    for path, line, symbol in references:
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        assert symbol in lines[int(line) - 1], f"{path}:{line} does not contain {symbol!r}"


def test_every_named_test_exists():
    text = SIMULATOR_REPORT.read_text(encoding="utf-8")
    references = TEST_REF.findall(text)
    assert len(references) >= 20
    for path, name in references:
        source = (ROOT / path).read_text(encoding="utf-8")
        assert re.search(rf"^def {name}\(", source, re.MULTILINE), f"{path}::{name} not found"
    for path in TEST_FILE_REF.findall(text):
        assert (ROOT / path).is_file(), path


def test_all_required_statements_present():
    rows = [
        line for line in SIMULATOR_REPORT.read_text(encoding="utf-8").splitlines()
        if line.startswith("| F-")
    ]  # fmt: skip
    for statement in STATEMENTS:
        assert any(row.startswith(f"| {statement}") for row in rows), statement


def test_baseline_report_covers_every_set():
    text = BASELINE_REPORT.read_text(encoding="utf-8")
    assert text.count("| constant |") == 12
    assert text.count("| physics |") == 12
    assert "./run python -m vnoise.eval baselines" in text

"""S1b reports (criterion C3, and the report parts of C9).

``reports/s1b_coverage.md`` has one row per reading of DECISIONS D-102 (R1-R7). Every row
cites its evidence: ``configs/variants/<id>.yaml`` key = value citations must match the
variant files, and ``path:line`` (``symbol``) code references must still point at the
symbol they name. Only the H-R row (R7) may say "not covered".
"""

import re

import yaml
from conftest import ROOT

COVERAGE_REPORT = ROOT / "reports" / "s1b_coverage.md"
ROW = re.compile(r"^\| (R\d+) \| ")
CONFIG_REF = re.compile(
    r"`(configs/variants/[a-z0-9-]+\.yaml)` `([a-z0-9_]+(?:\.[a-z0-9_]+)*)` = `([^`]+)`"
)
CODE_REF = re.compile(r"`((?:src|tests)/[^`:]+\.py):(\d+)` \(`([^`]+)`\)")


def _coverage_rows() -> dict[str, list[str]]:
    rows = {}
    for line in COVERAGE_REPORT.read_text(encoding="utf-8").splitlines():
        match = ROW.match(line)
        if match:
            rows[match.group(1)] = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return rows


def _check_code_refs(text: str, minimum: int) -> None:
    references = CODE_REF.findall(text)
    assert len(references) >= minimum
    for path, line, symbol in references:
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        assert symbol in lines[int(line) - 1], f"{path}:{line} does not contain {symbol!r}"


def test_coverage_has_seven_rows_and_only_hr_not_covered():
    rows = _coverage_rows()
    assert sorted(rows) == [f"R{number}" for number in range(1, 8)]
    for row_id, cells in rows.items():
        verdict = cells[2]
        assert verdict == ("not covered" if row_id == "R7" else "covered"), row_id
        evidence = " | ".join(cells)
        assert CONFIG_REF.search(evidence) or CODE_REF.search(evidence), f"{row_id} cites nothing"
    assert "H-R" in rows["R7"][1]


def test_coverage_config_citations_match_yaml():
    references = CONFIG_REF.findall(COVERAGE_REPORT.read_text(encoding="utf-8"))
    assert len(references) >= 20
    for path, key, value in references:
        node = yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))
        for part in key.split("."):
            node = node[part]
        assert node == yaml.safe_load(value), f"{path} {key}: file has {node!r}, report {value!r}"


def test_coverage_code_refs_point_at_symbols():
    _check_code_refs(COVERAGE_REPORT.read_text(encoding="utf-8"), minimum=10)


# --- reports/s1b_simulator.md: statements F-11, F-12, F-28 and the code of the new channel ------

SIMULATOR_REPORT = ROOT / "reports" / "s1b_simulator.md"
TEST_REF = re.compile(r"`(tests/test_[a-z0-9_]+\.py)::([a-z0-9_]+)`")


def test_s1b_simulator_refs_point_at_symbols():
    _check_code_refs(SIMULATOR_REPORT.read_text(encoding="utf-8"), minimum=25)


def test_s1b_simulator_named_tests_exist():
    references = TEST_REF.findall(SIMULATOR_REPORT.read_text(encoding="utf-8"))
    assert len(references) >= 10
    for path, name in references:
        source = (ROOT / path).read_text(encoding="utf-8")
        assert re.search(rf"^def {name}\(", source, re.MULTILINE), f"{path}::{name} not found"


def test_s1b_required_statements_present():
    rows = [
        line for line in SIMULATOR_REPORT.read_text(encoding="utf-8").splitlines()
        if line.startswith("| F-")
    ]  # fmt: skip
    for statement in ("F-11", "F-12", "F-28"):
        assert any(row.startswith(f"| {statement}") for row in rows), statement


# --- reports/s1b_baselines.md and reports/s1b_twins.md (criterion C9) ---------------------------

BASELINE_B_REPORT = ROOT / "reports" / "s1b_baselines.md"
TWINS_REPORT = ROOT / "reports" / "s1b_twins.md"
SET_B_PAIRS = [(v, s) for v in ("v7-relchan", "v8-mix-relchan") for s in ("period", "station")]


def test_s1b_baseline_report_has_four_rows_each():
    text = BASELINE_B_REPORT.read_text(encoding="utf-8")
    assert text.count("| constant |") == 4 and text.count("| physics |") == 4
    assert "./run python -m vnoise.eval baselines --report-b reports/s1b_baselines.md" in text
    for variant, split in SET_B_PAIRS:
        assert f"| constant | {variant} | {split} |" in text
        assert f"| physics | {variant} | {split} |" in text


def test_s1b_twins_report_scores_every_twin_on_every_set_b_set():
    from vnoise.checks import s1b

    text = TWINS_REPORT.read_text(encoding="utf-8")
    assert s1b.twins_report_problems(text, s1b.TWINS, SET_B_PAIRS) == []
    assert "The set-A rows equal the twins' recorded `scores.csv`" in text

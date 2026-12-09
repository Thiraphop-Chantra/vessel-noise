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

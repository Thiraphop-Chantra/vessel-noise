"""Tests of the paper's tables that reword rows of the results document."""

from __future__ import annotations

from pathlib import Path

import make_macros as mm
import paper_spec
import pytest

ROOT = Path(__file__).resolve().parents[2]
RESULTS = (ROOT / "writeup" / "RESULTS.md").read_text(encoding="utf-8")
NO_ANSWER = "no answer was recorded in the ledger at the time of this snapshot"


def timeline_rows(text: str) -> list[list[str]]:
    return mm.parse(text)["10"].tables[0].rows


def test_timeline_shows_every_row_of_the_results_document_in_its_order() -> None:
    table = paper_spec.table_timeline(mm.parse(RESULTS))
    rows = timeline_rows(RESULTS)
    lines = [line for line in table.latex.splitlines() if " & " in line][1:]  # without the header
    assert len(lines) == len(rows) == len(paper_spec.EVENTS)
    headers = mm.parse(RESULTS)["10"].tables[0].headers
    when, commit = headers.index("time (UTC)"), headers.index("commit")
    for line, row in zip(lines, rows, strict=True):
        assert mm.tex(row[when]) in line
        if row[commit]:
            assert mm.tex(row[commit]) in line


def test_a_reworded_row_that_changes_in_the_results_document_stops_the_build() -> None:
    assert NO_ANSWER in RESULTS
    changed = RESULTS.replace(NO_ANSWER, "the organisers answered that the addition is permitted")
    with pytest.raises(mm.SpecError, match="u2_question_posted"):
        paper_spec.table_timeline(mm.parse(changed))


def test_a_row_shown_verbatim_may_change_its_detail() -> None:
    old = "c05-gbdt-v7relchan public 0.670460021 (11:05 UTC in the log)"
    assert old in RESULTS
    changed = RESULTS.replace(old, "c05-gbdt-v7relchan public 0.670460021 (11:06 UTC in the log)")
    latex = paper_spec.table_timeline(mm.parse(changed)).latex
    assert mm.tex("(11:06 UTC in the log)") in latex
    assert mm.tex("(11:05 UTC in the log); c06") not in latex


def test_an_event_without_wording_stops_the_build() -> None:
    row = next(
        line for line in RESULTS.splitlines() if line.startswith("| `evidence_design_declared`")
    )
    extra = row.replace("evidence_design_declared", "later_uploads_2026-12-12")
    changed = RESULTS.replace(row, row + "\n" + extra)
    with pytest.raises(mm.SpecError, match="later_uploads_2026-12-12"):
        paper_spec.table_timeline(mm.parse(changed))

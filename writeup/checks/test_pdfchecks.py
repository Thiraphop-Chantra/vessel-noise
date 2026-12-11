"""Tests of the PDF checks on small made-up documents, and on the built paper when it exists."""

from __future__ import annotations

from pathlib import Path

import check_pdf as cp
import check_pdf_numbers as cn
import pdftext as pt
import pytest

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "writeup" / "final" / "paper.pdf"
A4 = (595.28, 841.89)
BODY_FONT = "NimbusRomNo9L-Regu"
BOLD_FONT = "NimbusRomNo9L-Medi"
MONO_FONT = "LMMono10-Regular"
RESULTS = """## 2. Controlled
| variant | 1 − RMSE | 95% CI | bias |
|---|---|---|---|
| v6-mix | 0.9062 | [0.8959, 0.9153] | -0.0086 |
Real windows: 42,097; fraction 0.092; frozen at 2026-12-09T17:09:02Z; 15-minute windows.
"""
DECLARATION = """- DOI: 10.5281/zenodo.23037895
- URL: https://zenodo.org/records/23037895
- Version: 1.3.2
- Licence: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)
- Upstream data: Ocean Networks Canada, Oceans 3.0 (https://doi.org/10.17616/R3RW43)
"""


def line(
    page: int,
    text: str,
    y: float = 700.0,
    x: float = 92.0,
    width: float | None = None,
    size: float = 9.96,
    font: str = BODY_FONT,
    mono: bool = False,
    black: bool = True,
) -> pt.Line:
    wide = 420.0 if width is None else width
    return pt.Line(page, text, x, y, x + wide, y + size, font, size, (mono,) * len(text), black)


def heading(page: int, text: str, y: float = 750.0) -> pt.Line:
    return line(page, text, y=y, width=90.0, size=11.96, font=BOLD_FONT)


def document(
    lines: list[pt.Line], pages: int, figures: list[pt.Figure] | None = None
) -> pt.Document:
    return pt.Document([A4] * pages, lines, figures or [])


def body(pages: int, per_page: int = 40) -> list[pt.Line]:
    return [
        line(page, f"Body text of page {page} line {row} without any result", y=730.0 - 12.0 * row)
        for page in range(1, pages + 1)
        for row in range(per_page)
    ]


# --- fonts -------------------------------------------------------------------------------


def test_font_classes() -> None:
    assert pt.is_serif("NimbusRomNo9L-Regu") and not pt.is_serif("DejaVuSans")
    assert pt.is_mono("LMMono10-Regular") and not pt.is_mono("NimbusRomNo9L-Regu")
    assert pt.is_bold("NimbusRomNo9L-Medi") and not pt.is_bold("NimbusRomNo9L-ReguItal")
    assert pt.base_font("BZIVMZ+NimbusRomNo9L-Regu") == "NimbusRomNo9L-Regu"


# --- page counts -------------------------------------------------------------------------


def test_body_pages_when_references_open_a_page() -> None:
    doc = document(
        [*body(6), heading(7, "References", y=750.0), line(7, "[1] A. Author", y=740)], 9
    )
    assert cp.body_pages(doc) == 6


def test_body_pages_when_references_start_in_mid_page() -> None:
    lines = [*body(6), line(7, "Last body paragraph", y=750), heading(7, "References", y=700)]
    assert cp.body_pages(document(lines, 9)) == 7


def test_a_figure_above_the_references_heading_counts_as_body() -> None:
    lines = [*body(6), heading(7, "References", y=300.0)]
    figure = pt.Figure(7, 92.0, 400.0, 500.0, 750.0)
    assert cp.body_pages(document(lines, 9, [figure])) == 7


def test_page_limits() -> None:
    six = document([*body(6), heading(7, "References")], 9)
    assert cp.check_page_limits(six).ok
    seven = document([*body(7), heading(8, "References")], 9)
    assert not cp.check_page_limits(seven).ok
    eleven = document([*body(6), heading(7, "References")], 11)
    assert not cp.check_page_limits(eleven).ok
    short = document([*body(3), heading(4, "References")], 5)
    assert not cp.check_page_limits(short).ok
    assert not cp.check_page_limits(document(body(6), 6)).ok  # no reference list at all


def test_body_floats_must_come_before_the_references() -> None:
    lines = [*body(6), heading(7, "References", y=750.0)]
    late = line(7, "Figure 3: A body figure that floated too far", y=500, size=8.97)
    assert cp.check_page_limits(document(lines, 9)).ok
    assert not cp.check_page_limits(document([*lines, late], 9)).ok
    supplement = line(8, "Figure A1: A figure of the supplement", y=500, size=8.97)
    assert cp.check_page_limits(document([*lines, supplement], 9)).ok


# --- format ------------------------------------------------------------------------------


def test_page_size_must_be_a4() -> None:
    assert cp.check_page_size(document(body(1), 1)).ok
    letter = pt.Document([(612.0, 792.0)], body(1), [])
    assert not cp.check_page_size(letter).ok


def test_body_font_must_be_serif_ten_to_eleven_points() -> None:
    doc = document([*body(2), heading(3, "References")], 3)
    result = cp.check_body_font(doc)
    assert result.ok and "NimbusRomNo9L-Regu" in result.detail
    small = [line(1, "x" * 60, y=700 - 12 * row, size=8.97) for row in range(40)]
    assert not cp.check_body_font(document([*small, heading(2, "References")], 2)).ok
    sans = [line(1, "x" * 60, y=700 - 12 * row, font="DejaVuSans") for row in range(40)]
    assert not cp.check_body_font(document([*sans, heading(2, "References")], 2)).ok


def test_two_columns_are_detected() -> None:
    one = document([*body(2), heading(3, "References")], 3)
    assert cp.check_single_column(one).ok
    left = [line(1, "left column text here", y=740 - 12 * r, x=60, width=220) for r in range(40)]
    right = [line(1, "right column text here", y=740 - 12 * r, x=310, width=220) for r in range(40)]
    two = document([*left, *right, heading(2, "References")], 2)
    assert not cp.check_single_column(two).ok


def test_margins_and_line_spacing() -> None:
    doc = document([*body(2), heading(3, "References")], 3)
    assert cp.check_margins(doc).ok
    assert cp.check_line_spacing(doc).ok
    wide = [line(1, "text into the margin", y=700, x=20.0, width=560.0)]
    assert not cp.check_margins(document([*body(1), *wide, heading(2, "References")], 2)).ok
    double = [line(1, "x" * 50, y=740 - 24 * row) for row in range(25)]
    assert not cp.check_line_spacing(document([*double, heading(2, "References")], 2)).ok


def test_headings_must_be_bold_and_black() -> None:
    titles = ["Research question", "References"]
    good = document([heading(1, "Research question"), *body(1), heading(2, "References")], 2)
    assert cp.check_headings(good, titles).ok
    plain = line(1, "Research question", y=750, width=90, size=11.96)
    assert not cp.check_headings(
        document([plain, *body(1), heading(2, "References")], 2), titles
    ).ok
    grey = line(1, "Research question", y=750, width=90, size=11.96, font=BOLD_FONT, black=False)
    assert not cp.check_headings(document([grey, *body(1), heading(2, "References")], 2), titles).ok
    assert not cp.check_headings(document([*body(1), heading(2, "References")], 2), titles).ok


def test_every_figure_and_table_needs_a_caption() -> None:
    figure = pt.Figure(1, 92.0, 500.0, 500.0, 740.0)
    caption = line(1, "Figure 1: Something with axes", y=480, size=8.97)
    table = line(1, "Table 1: Something else", y=300, size=8.97)
    lines = [caption, table, heading(2, "References")]
    assert cp.check_captions(document(lines, 2, [figure]), figures=1, tables=1).ok
    assert not cp.check_captions(document(lines, 2, [figure]), figures=2, tables=1).ok
    assert not cp.check_captions(document([table], 2, [figure]), figures=1, tables=1).ok
    assert not cp.check_captions(document([caption], 2, [figure]), figures=1, tables=1).ok


def test_template_leftovers_and_unresolved_references() -> None:
    clean = document([*body(1), heading(2, "References")], 2)
    assert cp.check_leftovers(clean).ok
    for text in (
        "See Figure ?? for details",
        "Using this outline. Use this optional",
        "[Manuscript title]",
    ):
        assert not cp.check_leftovers(document([line(1, text)], 1)).ok


# --- numbers -----------------------------------------------------------------------------


def scan(lines: list[pt.Line], pages: int = 3) -> cn.Report:
    doc = document([*lines, heading(pages, "References", y=750.0)], pages)
    return cn.scan(doc, RESULTS, DECLARATION)


def test_numbers_of_the_results_document_pass() -> None:
    report = scan(
        [
            line(1, "The model reaches a 1 − RMSE of 0.9062 [0.8959, 0.9153] on 42,097 windows,"),
            line(1, "with a bias of −0.0086; 9.2% of the 15-minute windows are active.", y=688),
            line(1, "Frozen at 2026-12-09T17:09:02Z.", y=676),
        ]
    )
    assert report.problems == []
    assert len(report.checked) == 9  # 1, 0.9062, two bounds, 42,097, bias, 9.2%, 15, the time


def test_a_number_that_is_not_in_the_results_document_fails() -> None:
    report = scan([line(1, "The model reaches 0.9162 on 42,097 windows.")])
    assert len(report.problems) == 1 and "0.9162" in report.problems[0]
    assert "page 1" in report.problems[0]
    assert scan([line(1, "It reaches 0.906 there.")]).problems  # fewer decimals is another number
    assert scan([line(1, "Frozen at 2026-12-09T17:09:03Z.")]).problems


def test_labels_citations_and_page_numbers_are_not_results() -> None:
    report = scan(
        [
            line(1, "As Figure 3 and Table 2 show [4, 7], and Fig. 1c confirms [12]."),
            line(1, "Figure 3: A caption.", y=600, size=8.97),
            line(1, "7", y=40.0, x=295.0, width=5.0),
        ]
    )
    assert report.problems == []
    assert report.checked == []
    assert report.excluded["figure and table labels"] == 4
    assert report.excluded["citation numbers"] == 3
    assert report.excluded["page numbers"] == 1


def test_an_interval_is_not_taken_for_a_citation() -> None:
    report = scan([line(1, "The gain is large [0.2659, 0.3047] and the bias small.")])
    assert len(report.problems) == 2  # both bounds are checked, and neither is in RESULTS


def test_reference_list_is_not_checked_but_the_supplement_is() -> None:
    doc = document(
        [
            line(1, "Body with 0.9062."),
            heading(2, "References", y=750.0),
            line(2, "[1] A. Author. Title. Journal, 34(12):1936-1956, 1962.", y=740),
            heading(3, "Supplementary material", y=750.0),
            line(3, "A supplement value of 0.1234 that is not a result.", y=740),
        ],
        3,
    )
    report = cn.scan(doc, RESULTS, DECLARATION)
    assert len(report.problems) == 1 and "0.1234" in report.problems[0]
    assert report.excluded["reference list"] >= 4


def test_identifiers_of_the_external_source_follow_the_declaration() -> None:
    report = scan(
        [
            line(1, "VTUAD v1.3.2, licence CC BY 4.0, derived from Oceans 3.0, DOI"),
            line(1, "10.5281/zenodo.23037895", y=688, mono=True, font=MONO_FONT),
            line(1, "(https://zenodo.org/records/23037895)", y=676, mono=True, font=MONO_FONT),
        ]
    )
    assert report.problems == []
    assert report.excluded["names of the external source"] == 2
    wrong = scan([line(1, "licence CC BY 3.0 for the data")])
    assert any("CC BY 3.0" in problem for problem in wrong.problems)
    typo = scan([line(1, "10.5281/zenodo.23037896", mono=True, font=MONO_FONT)])
    assert any("23037896" in problem for problem in typo.problems)


def test_a_link_broken_over_two_lines_is_read_as_one() -> None:
    broken = scan(
        [
            line(1, "see https://zenodo.org/records/", mono=True, font=MONO_FONT),
            line(1, "23037895 for the data", y=688, mono=True, font=MONO_FONT),
        ]
    )
    assert broken.problems == []
    wrong = scan(
        [
            line(1, "see https://zenodo.org/records/", mono=True, font=MONO_FONT),
            line(1, "23037896 for the data", y=688, mono=True, font=MONO_FONT),
        ]
    )
    assert any("23037896" in problem for problem in wrong.problems)


def test_monospace_identifiers_are_not_results() -> None:
    report = scan(
        [
            line(
                1,
                "commit 61bb33c in configs/variants-b/v7-relchan.yaml 123",
                mono=True,
                font=MONO_FONT,
            )
        ]
    )
    assert report.problems == []
    assert report.excluded["monospace identifiers"] == 1


# --- the built paper ---------------------------------------------------------------------

needs_paper = pytest.mark.skipif(not PAPER.is_file(), reason="writeup/final/paper.pdf is not built")


@needs_paper
def test_the_built_paper_is_read_with_its_fonts_and_figures() -> None:
    doc = pt.read(PAPER)
    assert len(doc.pages) >= 4 and doc.figures
    assert pt.references_heading(doc) is not None
    assert any(mono for row in doc.lines for mono in row.mono)


@needs_paper
def test_a_changed_number_in_the_built_paper_is_caught() -> None:
    doc = pt.read(PAPER)
    results = (ROOT / "writeup" / "RESULTS.md").read_text(encoding="utf-8")
    declaration = (ROOT / "compliance" / "DECLARATION.md").read_text(encoding="utf-8")
    assert cn.scan(doc, results, declaration).problems == []
    target = next(i for i, row in enumerate(doc.lines) if "0.9062" in row.text)
    row = doc.lines[target]
    changed = pt.Line(
        row.page, row.text.replace("0.9062", "0.9162"), row.x0, row.y0, row.x1, row.y1,
        row.font, row.size, row.mono, row.black,
    )  # fmt: skip
    broken = pt.Document(
        doc.pages, [*doc.lines[:target], changed, *doc.lines[target + 1 :]], doc.figures
    )
    problems = cn.scan(broken, results, declaration).problems
    assert len(problems) == 1 and "0.9162" in problems[0]

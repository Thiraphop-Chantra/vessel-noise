"""Tests of the PDF viewer tool (outline and page images)."""

from __future__ import annotations

from pathlib import Path

import pdftext as pt
import pytest
import show_pdf
from test_pdfchecks import document, heading, line

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "writeup" / "final" / "paper.pdf"
needs_paper = pytest.mark.skipif(not PAPER.is_file(), reason="writeup/final/paper.pdf is not built")


def test_outline_lists_headings_and_captions_in_reading_order() -> None:
    doc = document(
        [
            heading(1, "Research question"),
            line(1, "Body text that is neither a heading nor a caption", y=700.0),
            line(1, "Figure 1: Six cases: observed band signal and prediction.", y=400.0),
            heading(2, "References"),
            line(3, "Table A1: Held-out design. Counts are windows.", y=700.0),
        ],
        pages=3,
    )
    assert show_pdf.outline(doc) == [
        show_pdf.Entry(1, "heading", "Research question"),
        show_pdf.Entry(1, "caption", "Figure 1: Six cases: observed band signal and prediction."),
        show_pdf.Entry(2, "heading", "References"),
        show_pdf.Entry(3, "caption", "Table A1: Held-out design. Counts are windows."),
    ]


def test_outline_shortens_a_long_caption() -> None:
    doc = document([line(1, "Table 2: " + "word " * 40, y=700.0)], pages=1)
    (entry,) = show_pdf.outline(doc, width=30)
    assert entry.text == "Table 2: word word word word …" and len(entry.text) == 30


def test_a_bold_line_of_body_size_is_not_a_heading() -> None:
    title = "Simulator."
    bold_body = pt.Line(
        1, title, 92.0, 700.0, 150.0, 710.0, "NimbusRomNo9L-Medi", 9.96, (False,) * len(title), True
    )
    assert bold_body.bold
    assert show_pdf.outline(document([bold_body], pages=1)) == []


@needs_paper
def test_outline_of_the_built_paper() -> None:
    entries = show_pdf.outline(pt.read(PAPER))
    headings = [entry.text for entry in entries if entry.kind == "heading"]
    assert "References" in headings and "Reproducibility" in headings
    assert any(entry.text.startswith("Figure 1:") for entry in entries)
    assert [entry.page for entry in entries] == sorted(entry.page for entry in entries)


@needs_paper
def test_pages_are_written_as_png_files(tmp_path: Path) -> None:
    written = show_pdf.render(PAPER, tmp_path, scale=0.3, pages=[1, 2])
    assert [path.name for path in written] == ["page-01.png", "page-02.png"]
    assert all(path.stat().st_size > 1000 for path in written)

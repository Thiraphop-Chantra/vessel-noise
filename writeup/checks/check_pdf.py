"""Criterion C1 of stage W2: the PDF of the write-up has the required format (FACTS F-32).

    ./run python writeup/checks/check_pdf.py writeup/final/paper.pdf     # prints PASS or FAIL

Checked on the PDF itself:

* every page is A4;
* the body takes 4 to 6 pages and the whole file at most 10. The body runs from the first
  page to the heading "References": a page on which that heading does not come first is a
  body page, and no figure or table of the body may come after the heading;
* the text is set in one column;
* the body font is a serif font of 10 to 11 pt. LaTeX sizes are TeX points (72.27 to the
  inch) and a PDF measures in points of 1/72 inch, so 10 pt of the template is 9.96 in the
  PDF; the size is converted before it is compared and both values are printed;
* margins of about 3 cm (no text or figure closer than 25 mm to a page edge);
* near-single line spacing;
* bold black headings; a caption for every figure and table;
* no leftover text of the template and no unresolved reference;
* all fonts are embedded;
* the PDF is the one built from the current sources (``writeup/tex/build.json``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pdftext
from pdftext import Document, Line

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "writeup" / "final" / "paper.pdf"
TEX = ROOT / "writeup" / "tex"
A4 = (595.276, 841.89)
MM = 72.0 / 25.4
TEX_POINTS = 72.27 / 72.0
BODY_PAGES = (4, 6)
MAX_PAGES = 10
MIN_MARGIN_MM = 25.0
FONT_SIZE_PT = (10.0, 11.0)
LEADING = (1.0, 1.35)
_CAPTION = re.compile(r"^(Figure|Table) (A?)(\d+):")
_LEFTOVERS = (
    "??",
    "Using this outline",
    "Suggested length",
    "Suggested formatting",
    "Evidence guide",
    "Manuscript title",
    "Author names or team name",
    "Zindi usernames and affiliations",
)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def _content_lines(document: Document) -> list[Line]:
    return [line for line in document.lines if not line.is_page_number]


def _body_lines(document: Document) -> list[Line]:
    """Lines before the heading 'References' (all lines when there is no such heading)."""
    heading = pdftext.references_heading(document)
    lines = _content_lines(document)
    if heading is None:
        return lines
    return [line for line in lines if pdftext.before(line, heading)]


def body_pages(document: Document) -> int:
    """Pages of the body: up to the heading 'References' (see the module text)."""
    heading = pdftext.references_heading(document)
    if heading is None:
        raise ValueError("the PDF has no bold heading 'References'")
    above = any(
        line.page == heading.page and line is not heading and line.y0 >= heading.y1 - 1.0
        for line in _content_lines(document)
    ) or any(
        figure.page == heading.page and figure.y0 >= heading.y1 - 1.0 for figure in document.figures
    )
    return heading.page if above else heading.page - 1


def check_page_size(document: Document) -> Check:
    bad = [
        f"page {number}: {width:.1f} x {height:.1f}"
        for number, (width, height) in enumerate(document.pages, start=1)
        if abs(width - A4[0]) > 1.0 or abs(height - A4[1]) > 1.0
    ]
    detail = "every page is 595.3 x 841.9 points (210 x 297 mm)" if not bad else "; ".join(bad)
    return Check("A4 pages", not bad, detail)


def check_page_limits(document: Document) -> Check:
    total = len(document.pages)
    heading = pdftext.references_heading(document)
    if heading is None:
        return Check("page limits", False, "no bold heading 'References' was found")
    body = body_pages(document)
    late = [
        line.text[:40]
        for line in _content_lines(document)
        if (found := _CAPTION.match(line.text)) and not found.group(2)
        if not pdftext.before(line, heading)
    ]
    ok = BODY_PAGES[0] <= body <= BODY_PAGES[1] and total <= MAX_PAGES and not late
    detail = (
        f"body {body} pages (limit {BODY_PAGES[0]} to {BODY_PAGES[1]}), references from page "
        f"{heading.page}, {total} pages in all (limit {MAX_PAGES})"
    )
    if late:
        detail += f"; body float after the references: {late}"
    return Check("page limits", ok, detail)


def _body_font(document: Document) -> tuple[str, float, float]:
    counts: Counter[tuple[str, float]] = Counter()
    for line in _body_lines(document):
        counts[(line.font, round(line.size, 2))] += len(line.text.replace(" ", ""))
    (font, size), count = counts.most_common(1)[0]
    return font, size, count / sum(counts.values())


def check_body_font(document: Document) -> Check:
    font, size, share = _body_font(document)
    points = size * TEX_POINTS
    ok = pdftext.is_serif(font) and FONT_SIZE_PT[0] - 0.06 <= points <= FONT_SIZE_PT[1] + 0.06
    detail = (
        f"{font} at {points:.2f} pt ({size:.2f} PDF points), {share:.0%} of the characters "
        f"before the references; serif: {'yes' if pdftext.is_serif(font) else 'no'}"
    )
    return Check("body font serif, 10 to 11 pt", ok, detail)


def _is_body(line: Line, font: str, size: float) -> bool:
    return line.font == font and abs(line.size - size) <= 0.15


def check_single_column(document: Document) -> Check:
    font, size, _ = _body_font(document)
    rows: dict[tuple[int, int], list[Line]] = defaultdict(list)
    for line in _body_lines(document):
        if _is_body(line, font, size):
            rows[(line.page, round(line.y0))].append(line)
    side_by_side = 0
    for lines in rows.values():
        lines.sort(key=lambda line: line.x0)
        for left, right in zip(lines, lines[1:], strict=False):
            wide = min(left.x1 - left.x0, right.x1 - right.x0) > 60.0
            if right.x0 - left.x1 > 15.0 and wide:
                side_by_side += 1
                break
    share = side_by_side / max(len(rows), 1)
    detail = f"{side_by_side} of {len(rows)} text rows hold two blocks side by side"
    return Check("one column", share <= 0.02, detail)


def check_margins(document: Document) -> Check:
    smallest = {"left": 1e9, "right": 1e9, "top": 1e9, "bottom": 1e9}
    for number, (width, height) in enumerate(document.pages, start=1):
        boxes = [(i.x0, i.y0, i.x1, i.y1) for i in _content_lines(document) if i.page == number]
        boxes += [(f.x0, f.y0, f.x1, f.y1) for f in document.figures if f.page == number]
        if not boxes:
            continue
        smallest["left"] = min(smallest["left"], min(box[0] for box in boxes))
        smallest["bottom"] = min(smallest["bottom"], min(box[1] for box in boxes))
        smallest["right"] = min(smallest["right"], width - max(box[2] for box in boxes))
        smallest["top"] = min(smallest["top"], height - max(box[3] for box in boxes))
    in_mm = {side: value / MM for side, value in smallest.items()}
    ok = all(value >= MIN_MARGIN_MM - 0.2 for value in in_mm.values())
    detail = "smallest margins: " + ", ".join(f"{s} {v:.1f} mm" for s, v in in_mm.items())
    return Check(f"margins of about 3 cm (at least {MIN_MARGIN_MM:g} mm)", ok, detail)


def check_line_spacing(document: Document) -> Check:
    font, size, _ = _body_font(document)
    lines = [line for line in _body_lines(document) if _is_body(line, font, size)]
    lines.sort(key=lambda line: (line.page, -line.y0))
    steps = [
        upper.y0 - lower.y0
        for upper, lower in zip(lines, lines[1:], strict=False)
        if upper.page == lower.page and 0.8 * size < upper.y0 - lower.y0 < 3.5 * size
    ]
    if not steps:
        return Check("near-single line spacing", False, "no consecutive body lines were found")
    ratio = statistics.median(steps) / size
    ok = LEADING[0] <= ratio <= LEADING[1]
    detail = f"median distance of the baselines is {ratio:.2f} times the font size"
    return Check("near-single line spacing", ok, detail)


def check_headings(document: Document, titles: list[str]) -> Check:
    problems = []
    for title in titles:
        found = [line for line in document.lines if line.text.strip() == title]
        if not found:
            problems.append(f"'{title}' is missing")
        elif not all(line.bold for line in found):
            problems.append(f"'{title}' is not bold")
        elif not all(line.black for line in found):
            problems.append(f"'{title}' is not black")
    detail = f"{len(titles)} headings are bold and black" if not problems else "; ".join(problems)
    return Check("bold black headings", not problems, detail)


def check_captions(document: Document, figures: int, tables: int) -> Check:
    captions = [(line, found) for line in document.lines if (found := _CAPTION.match(line.text))]
    of_figures = [line for line, found in captions if found.group(1) == "Figure"]
    of_tables = [line for line, found in captions if found.group(1) == "Table"]
    problems = []
    if len(document.figures) != figures:
        problems.append(f"{len(document.figures)} figures in the PDF, {figures} in the source")
    if len(of_figures) != figures:
        problems.append(f"{len(of_figures)} figure captions for {figures} figures")
    if len(of_tables) != tables:
        problems.append(f"{len(of_tables)} table captions for {tables} tables")
    for figure in document.figures:
        below = [
            line
            for line in of_figures
            if line.page == figure.page and -2.0 <= figure.y0 - line.y1 < 40.0
        ]
        if not below:
            problems.append(f"the figure on page {figure.page} has no caption under it")
    detail = f"{figures} figures and {tables} tables, each with a caption"
    return Check("captions", not problems, detail if not problems else "; ".join(problems))


def check_leftovers(document: Document) -> Check:
    found = sorted(
        {phrase for line in document.lines for phrase in _LEFTOVERS if phrase in line.text}
    )
    detail = "none" if not found else f"found: {found}"
    return Check("no template text, no unresolved reference", not found, detail)


def font_problems(path: Path) -> list[str]:
    """Names of fonts that the PDF uses without embedding them."""
    from pdfminer.pdfdocument import PDFDocument
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdfparser import PDFParser
    from pdfminer.pdftypes import resolve1

    missing: set[str] = set()

    def visit(resources: Any, depth: int) -> None:
        resources = resolve1(resources) or {}
        for reference in (resolve1(resources.get("Font")) or {}).values():
            font = resolve1(reference) or {}
            if "Type3" in str(font.get("Subtype")):
                continue
            descendants = resolve1(font.get("DescendantFonts"))
            for target in [resolve1(item) for item in descendants] if descendants else [font]:
                descriptor = resolve1(target.get("FontDescriptor")) or {}
                if not any(key in descriptor for key in ("FontFile", "FontFile2", "FontFile3")):
                    missing.add(str(resolve1(target.get("BaseFont"))))
        if depth < 3:
            for reference in (resolve1(resources.get("XObject")) or {}).values():
                attributes = getattr(resolve1(reference), "attrs", {})
                if "Resources" in attributes:
                    visit(attributes["Resources"], depth + 1)

    with path.open("rb") as handle:
        for page in PDFPage.create_pages(PDFDocument(PDFParser(handle))):
            visit(page.resources, 0)
    return sorted(missing)


def check_fonts_embedded(path: Path) -> Check:
    missing = font_problems(path)
    detail = "every font is embedded" if not missing else f"not embedded: {missing}"
    return Check("fonts embedded", not missing, detail)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_fresh(path: Path, tex: Path = TEX) -> Check:
    """The PDF and the sources are those of the last build recorded in ``build.json``."""
    record_path = tex / "build.json"
    if not record_path.is_file():
        return Check("built from the current sources", False, f"{record_path} is missing")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    problems = []
    if sha256(path) != record["pdf_sha256"]:
        problems.append("the PDF is not the file of the last build")
    for name, digest in record["sources"].items():
        source = ROOT / name
        if not source.is_file() or sha256(source) != digest:
            problems.append(f"{name} changed after the last build")
    results = ROOT / "writeup" / "RESULTS.md"
    if sha256(results) != record["results_md_sha256"]:
        problems.append("writeup/RESULTS.md changed after the last build")
    detail = f"{len(record['sources'])} source files and the PDF match writeup/tex/build.json"
    return Check(
        "built from the current sources",
        not problems,
        detail if not problems else "; ".join(problems),
    )


def source_counts(tex: Path = TEX) -> tuple[int, int, list[str]]:
    """Figures, tables and section titles of ``main.tex`` (comments left out)."""
    text = "\n".join(
        re.sub(r"(?<!\\)%.*", "", line)
        for line in (tex / "main.tex").read_text(encoding="utf-8").splitlines()
    )
    titles = re.findall(r"\\section\*\{([^}]*)\}", text) + ["References"]
    return (
        len(re.findall(r"\\includegraphics", text)),
        len(re.findall(r"\\begin\{table\}", text)),
        titles,
    )


def run(path: Path, tex: Path = TEX) -> list[Check]:
    document = pdftext.read(path)
    figures, tables, titles = source_counts(tex)
    return [
        check_page_size(document),
        check_page_limits(document),
        check_single_column(document),
        check_body_font(document),
        check_margins(document),
        check_line_spacing(document),
        check_headings(document, titles),
        check_captions(document, figures, tables),
        check_leftovers(document),
        check_fonts_embedded(path),
        check_fresh(path, tex),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/checks/check_pdf.py")
    parser.add_argument("pdf", nargs="?", default=str(PAPER), help="the PDF of the write-up")
    args = parser.parse_args(argv)
    path = Path(args.pdf).resolve()
    checks = run(path)
    for check in checks:
        print(f"{'ok  ' if check.ok else 'FAIL'} {check.name}: {check.detail}")
    size = path.stat().st_size / 1e6
    print(f"file: {size:.2f} MB")
    failed = [check for check in checks if not check.ok]
    print("PASS" if not failed else f"FAIL ({len(failed)} of {len(checks)} checks)")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

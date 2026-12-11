"""Criterion C3 of stage W2: every number of the paper is in ``writeup/RESULTS.md``.

    ./run python writeup/checks/check_pdf_numbers.py writeup/final/paper.pdf          # PASS / FAIL
    ./run python writeup/checks/check_pdf_numbers.py writeup/final/paper.pdf --list   # every token

What is read. Every number, date and time that LaTeX typeset on the pages: running text,
tables, captions and the supplement. A number passes when ``RESULTS.md`` holds a number with
the same value and the same count of decimals (``9.2%`` may match the fraction ``0.092``);
a date or time must occur there verbatim. The rules for what a number is are those of
``numtext.py`` (digits inside a name such as ``c07``, ``v6-mix`` or ``D-036`` are not one).

What is not a result, and is counted apart instead of being compared:

* labels of figures and tables ("Figure 2", "Table A1") and citation numbers ("[4, 7]");
* page numbers, and the reference list (from the heading "References" to the next heading);
* text in the monospace font: URLs, DOIs, file names and commit hashes;
* the two names of the external source that hold digits ("CC BY 4.0", "Oceans 3.0").

Identifiers of the external data are held to another file: a DOI or URL typeset before the
reference list, and each of the two names above, must occur verbatim in
``compliance/DECLARATION.md``.

Text inside the included figure files is not read: the figures are the files of stage W1,
and this script confirms that by comparing their SHA-256 with ``writeup/MANIFEST.csv``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numtext
import pdftext
from pdftext import Document, Line

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "writeup" / "final" / "paper.pdf"
RESULTS_MD = ROOT / "writeup" / "RESULTS.md"
DECLARATION = ROOT / "compliance" / "DECLARATION.md"
MANIFEST = ROOT / "writeup" / "MANIFEST.csv"
TEX_FIGURES = ROOT / "writeup" / "tex" / "figures"

LABELS = "figure and table labels"
CITATIONS = "citation numbers"
PAGE_NUMBERS = "page numbers"
REFERENCES = "reference list"
NAMES = "names of the external source"
MONOSPACE = "monospace identifiers"
_LABEL = re.compile(r"\b(?:Figures?|Figs?\.|Tables?)\s+A?\d+[a-z]?\b")
_CITATION = re.compile(r"\[\d+(?:\s*[,–-]\s*\d+)*\]")
_NAME = re.compile(r"CC\s+BY(?:-[A-Z]{2})*\s+\d\.\d|Oceans\s+\d\.\d")
_LINK = re.compile(r"https?://[^\s,;()]+|\b10\.\d{4,9}/[^\s,;()]+")


@dataclass(frozen=True)
class Found:
    page: int
    text: str
    context: str


@dataclass
class Report:
    checked: list[Found] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    excluded: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    skipped: list[tuple[str, Found]] = field(default_factory=list)  # for --list


def _blank(text: str, pattern: re.Pattern[str]) -> tuple[str, list[str]]:
    """The text with every match replaced by spaces, and the matches."""
    matches = [found.group(0) for found in pattern.finditer(text)]
    return pattern.sub(lambda found: " " * len(found.group(0)), text), matches


def _links(lines: list[Line]) -> list[str]:
    """DOIs and URLs typeset in monospace; a link broken over two lines is joined again."""
    joined = ""
    open_end = False  # the monospace text of the line before ran up to the end of that line
    for line in lines:
        mono = "".join(
            char if flag else " " for char, flag in zip(line.text, line.mono, strict=False)
        )
        starts_mono = bool(line.mono) and line.mono[0] and not line.text[:1].isspace()
        joined += mono.strip() if open_end and starts_mono else " " + mono.strip()
        stripped = line.text.rstrip()
        open_end = bool(stripped) and line.mono[len(stripped) - 1]
    return [found.group(0).rstrip(".") for found in _LINK.finditer(joined)]


def scan(document: Document, results_text: str, declaration_text: str) -> Report:
    """Compare the typeset numbers of a document with the results document."""
    report = Report()
    reference = numtext.Reference(results_text)
    by_page: dict[int, list[Line]] = defaultdict(list)
    body_mono: list[Line] = []
    heading = pdftext.references_heading(document)
    for line in document.lines:
        if line.is_page_number:
            report.excluded[PAGE_NUMBERS] += 1
        elif pdftext.in_reference_list(document, line):
            count = len(numtext.numbers(line.text)) + len(numtext.whens(line.text))
            report.excluded[REFERENCES] += count
        else:
            by_page[line.page].append(line)
            if any(line.mono) and (heading is None or pdftext.before(line, heading)):
                body_mono.append(line)

    for link in _links(body_mono):
        if link not in declaration_text:
            report.problems.append(
                f"the link {link} is typeset before the references but is not in "
                "compliance/DECLARATION.md"
            )

    for page in sorted(by_page):
        lines = by_page[page]
        text = " ".join(line.text for line in lines)
        mono: list[bool] = []
        for line in lines:
            mono.extend(line.mono)
            mono.append(False)

        text, labels = _blank(text, _LABEL)
        report.excluded[LABELS] += len(labels)
        text, citations = _blank(text, _CITATION)
        report.excluded[CITATIONS] += sum(len(re.findall(r"\d+", item)) for item in citations)
        text, names = _blank(text, _NAME)
        for name in names:
            plain = " ".join(name.split())
            if plain in declaration_text:
                report.excluded[NAMES] += 1
            else:
                report.problems.append(
                    f"page {page}: the name '{plain}' is not in compliance/DECLARATION.md"
                )

        tokens = [(n.start, n.end, n.text, n.context, n) for n in numtext.numbers(text)]
        tokens += [(start, end, when, when, None) for start, end, when in numtext.when_spans(text)]
        for start, end, shown, context, number in sorted(tokens, key=lambda token: token[0]):
            found = Found(page, shown, context)
            flags = mono[start:end]
            if flags and all(flags):
                report.excluded[MONOSPACE] += 1
                report.skipped.append((MONOSPACE, found))
            elif number is not None and reference.has(number):
                report.checked.append(found)
            elif number is None and reference.has_when(shown):
                report.checked.append(found)
            else:
                kind = "number" if number is not None else "date or time"
                report.problems.append(
                    f"page {page}: the {kind} {shown} is not in writeup/RESULTS.md ({context})"
                )
    return report


def figure_problems(document: Document) -> tuple[int, list[str]]:
    """Included figures: files next to the manuscript must be those of the manifest."""
    with MANIFEST.open(newline="", encoding="utf-8") as handle:
        recorded = {row["path"]: row["sha256"] for row in csv.DictReader(handle)}
    files = sorted(path for path in TEX_FIGURES.iterdir() if path.is_file())
    problems = []
    for path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if recorded.get(f"writeup/figures/{path.name}") != digest:
            problems.append(f"writeup/tex/figures/{path.name} is not a figure of the manifest")
    if len(files) != len(document.figures):
        problems.append(f"{len(document.figures)} figures in the PDF, {len(files)} figure files")
    return len(files), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/checks/check_pdf_numbers.py")
    parser.add_argument("pdf", nargs="?", default=str(PAPER), help="the PDF of the write-up")
    parser.add_argument("--list", action="store_true", help="print every token and its fate")
    args = parser.parse_args(argv)
    document = pdftext.read(Path(args.pdf).resolve())
    report = scan(
        document,
        RESULTS_MD.read_text(encoding="utf-8"),
        DECLARATION.read_text(encoding="utf-8"),
    )
    count, problems = figure_problems(document)
    report.problems += problems
    if args.list:
        for found in report.checked:
            print(f"checked   page {found.page}: {found.text}  ({found.context})")
        for kind, found in report.skipped:
            print(f"not read  page {found.page}: {found.text}  [{kind}]")
    print(f"typeset numbers, dates and times found in writeup/RESULTS.md: {len(report.checked)}")
    for kind in (LABELS, CITATIONS, PAGE_NUMBERS, REFERENCES, MONOSPACE, NAMES):
        print(f"not compared, {kind}: {report.excluded[kind]}")
    print(
        f"figure files: {count} included, text inside them not read; SHA-256 equal to "
        "writeup/MANIFEST.csv" + ("" if not problems else " -- NO")
    )
    for problem in report.problems:
        print(f"PROBLEM {problem}")
    print("PASS" if not report.problems else f"FAIL ({len(report.problems)} problems)")
    return 0 if not report.problems else 1


if __name__ == "__main__":
    sys.exit(main())

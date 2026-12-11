"""Reading a PDF for the checks of the write-up: text lines with their fonts, and figures.

Text that LaTeX typeset on a page is returned as lines. An included figure file (a PDF or an
image placed by ``\\includegraphics``) arrives as one ``Figure`` with its bounding box; the
text inside such a file is *not* part of the lines. The checks rely on that split: numbers
drawn inside the figures of stage W1 (axis ticks, scale bars) are not typeset text.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numtext

_SUBSET = re.compile(r"^[A-Z]{6}\+")
_MONO = re.compile(r"mono|courier|typewriter|cmtt|lmtt|inconsolata|consolas", re.I)
_BOLD = re.compile(r"bold|medi|demi|heavy|black|cmbx", re.I)
_SANS = re.compile(r"sans|helvet|arial|dejavu|cmss|lmss|verdana|gothic|grotesk", re.I)
_SERIF = re.compile(
    r"nimbusrom|times|termes|cmr\d|lmroman|stix|palatin|pagella|charter|utopia|libertin"
    r"|garamond|georgia|cambria|baskerville|bookman|century|minion|caslon|newtx|ptmr|utmr",
    re.I,
)
PAGE_NUMBER_BELOW = 75.0  # points from the bottom edge


def base_font(name: str) -> str:
    """Font name without the six-letter prefix of an embedded subset."""
    return _SUBSET.sub("", name)


def is_mono(font: str) -> bool:
    return bool(_MONO.search(font))


def is_bold(font: str) -> bool:
    return bool(_BOLD.search(font))


def is_serif(font: str) -> bool:
    return bool(_SERIF.search(font)) and not _SANS.search(font) and not is_mono(font)


@dataclass(frozen=True)
class Line:
    """One line of typeset text; coordinates are PDF points from the bottom-left corner."""

    page: int  # counted from 1
    text: str  # normalised with numtext.normalise
    x0: float
    y0: float
    x1: float
    y1: float
    font: str  # the font of most of its characters
    size: float  # and their size in PDF points
    mono: tuple[bool, ...]  # per character: typeset in a monospace font
    black: bool  # every character is filled black

    @property
    def bold(self) -> bool:
        return is_bold(self.font)

    @property
    def is_page_number(self) -> bool:
        return self.text.strip().isdigit() and self.y1 < PAGE_NUMBER_BELOW


@dataclass(frozen=True)
class Figure:
    """An included figure file: page and bounding box."""

    page: int
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True)
class Document:
    pages: list[tuple[float, float]]  # width and height of every page, PDF points
    lines: list[Line]  # in reading order
    figures: list[Figure]


def _is_black(colour: Any) -> bool:
    if colour is None:
        return True
    values: list[Any] = list(colour) if isinstance(colour, list | tuple) else [colour]
    try:
        numbers = [float(value) for value in values]
    except (TypeError, ValueError):
        return True
    if len(numbers) == 4:  # CMYK
        return numbers[:3] == [0.0, 0.0, 0.0] and numbers[3] >= 0.99
    return all(value <= 0.01 for value in numbers)


def _line(page: int, row: Any) -> Line | None:
    from pdfminer.layout import LTAnno, LTChar

    pieces: list[str] = []
    flags: list[bool] = []
    fonts: Counter[tuple[str, float]] = Counter()
    black = True
    for item in row:
        if isinstance(item, LTChar):
            piece = numtext.normalise(item.get_text())
            font = base_font(item.fontname)
            fonts[(font, round(item.size, 2))] += len(piece)
            pieces.append(piece)
            flags.extend([is_mono(font)] * len(piece))
            black = black and _is_black(getattr(item.graphicstate, "ncolor", None))
        elif isinstance(item, LTAnno):
            piece = item.get_text().replace("\n", "")
            pieces.append(piece)
            flags.extend([False] * len(piece))
    if not fonts:
        return None
    text = "".join(pieces)
    (font, size), _ = fonts.most_common(1)[0]
    x0, y0, x1, y1 = row.bbox
    return Line(page, text, x0, y0, x1, y1, font, size, tuple(flags), black)


def read(path: Path | str) -> Document:
    """Lines and figures of a PDF file."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LAParams, LTFigure, LTTextContainer, LTTextLine

    pages, lines, figures = [], [], []
    for number, page in enumerate(extract_pages(str(path), laparams=LAParams()), start=1):
        pages.append((float(page.width), float(page.height)))
        for item in page:
            if isinstance(item, LTFigure):
                figures.append(Figure(number, *item.bbox))
            elif isinstance(item, LTTextContainer):
                for row in item:
                    if isinstance(row, LTTextLine):
                        made = _line(number, row)
                        if made is not None and made.text.strip():
                            lines.append(made)
    lines.sort(key=lambda line: (line.page, -line.y1, line.x0))
    return Document(pages, lines, figures)


def before(first: Line, second: Line) -> bool:
    """True when ``first`` comes before ``second`` in reading order."""
    return (first.page, -first.y1) < (second.page, -second.y1)


def references_heading(document: Document) -> Line | None:
    """The bold line 'References' that opens the reference list."""
    for line in document.lines:
        if line.text.strip() == "References" and line.bold:
            return line
    return None


def heading_after(document: Document, heading: Line) -> Line | None:
    """The next heading of the same kind (bold, at least as large) after ``heading``."""
    for line in document.lines:
        if (
            before(heading, line)
            and line.bold
            and line.size >= heading.size - 0.6
            and len(line.text) < 80
        ):
            return line
    return None


def in_reference_list(document: Document, line: Line) -> bool:
    """True for a line between the heading 'References' and the heading after it."""
    start = references_heading(document)
    if start is None or line is start or not before(start, line):
        return False
    end = heading_after(document, start)
    return end is None or before(line, end)

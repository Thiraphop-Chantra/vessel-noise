"""Look at a built PDF: its outline with page numbers, and its pages as PNG files.

    ./run python writeup/checks/show_pdf.py writeup/final/paper.pdf
    ./run python writeup/checks/show_pdf.py writeup/final/paper.pdf --png scratch/w2/pages/review

The outline lists every section heading and every caption of a figure or table with its page,
which is what a table that maps judging criteria to the paper needs. The PNG files are for
reading the figures and the layout where no PDF viewer is at hand. This is a viewer, not a
check: it never fails a paper.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from pdftext import Document, read

_CAPTION = re.compile(r"^(Figure|Table) A?\d+:")
HEADING_MIN_SIZE = 11.0  # PDF points; the body is set in 9.96 and section headings in 11.96


@dataclass(frozen=True)
class Entry:
    page: int
    kind: str  # "heading" or "caption"
    text: str


def _short(text: str, width: int) -> str:
    """The text on one line, cut at a word boundary and marked when longer than ``width``."""
    text = " ".join(text.split())
    if len(text) <= width:
        return text
    cut = text[: width - 2]
    if text[width - 2] != " " and " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip() + " …"


def outline(document: Document, width: int = 90) -> list[Entry]:
    """Section headings and captions in reading order (page, then top to bottom)."""
    found = []
    for line in document.lines:
        text = line.text.strip()
        if not text or line.is_page_number:
            continue
        if _CAPTION.match(text):
            kind = "caption"
        elif line.bold and line.size >= HEADING_MIN_SIZE:
            kind = "heading"
        else:
            continue
        found.append((line.page, -line.y1, Entry(line.page, kind, _short(text, width))))
    return [entry for _, _, entry in sorted(found, key=lambda item: item[:2])]


def render(
    pdf: Path, folder: Path, scale: float = 1.5, pages: list[int] | None = None
) -> list[Path]:
    """Write the pages (all, or the 1-based ``pages``) as ``page-NN.png`` into ``folder``."""
    import pypdfium2 as pdfium

    folder.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(str(pdf))
    numbers = pages if pages is not None else list(range(1, len(document) + 1))
    written = []
    for number in numbers:
        # pypdfium2 documents scale as a float; a type checker infers int from its default
        page = document[number - 1]
        image = page.render(scale=scale).to_pil()  # pyright: ignore[reportArgumentType]
        path = folder / f"page-{number:02d}.png"
        image.save(path)
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--png", type=Path, help="folder for one PNG file per page")
    parser.add_argument("--scale", type=float, default=1.5, help="1.0 is 72 dots per inch")
    args = parser.parse_args(argv)
    document = read(args.pdf)
    print(f"{args.pdf}: {len(document.pages)} pages")
    for entry in outline(document):
        print(f"page {entry.page:2d}  {entry.kind:8s} {entry.text}")
    if args.png:
        for path in render(args.pdf, args.png, args.scale):
            print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

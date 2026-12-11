"""Numbers and tables of the paper, generated from the results document of stage W1.

    ./run python writeup/tex/make_macros.py          # write writeup/tex/generated/
    ./run python writeup/tex/make_macros.py --check  # exit 1 when the files on disk differ

Every value is a cell of a table of ``writeup/RESULTS.md`` (picked by section, table, row and
column) or a number captured from one of its sentences. Nothing is typed by hand: a value
that does not occur verbatim in ``RESULTS.md`` stops the build, and so does a number typed
into ``main.tex`` outside the short list ``literals_allowed.txt``.

The paper cites a value as ``\\num{key}``; the keys are listed in ``paper_spec.py``.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEX = ROOT / "writeup" / "tex"
GENERATED = TEX / "generated"
RESULTS_MD = ROOT / "writeup" / "RESULTS.md"
MAIN = TEX / "main.tex"
ALLOWED = TEX / "literals_allowed.txt"

sys.path.insert(0, str(ROOT / "writeup" / "checks"))
import numtext  # noqa: E402


class SpecError(ValueError):
    """A key of the paper cannot be resolved, or a value is not in the results document."""


# --------------------------------------------------------------------------------------
# Reading RESULTS.md
# --------------------------------------------------------------------------------------


def _plain(cell: str) -> str:
    return cell.replace("`", "").strip()


@dataclass
class Table:
    headers: list[str]
    rows: list[list[str]]
    where: str = "table"

    def _index(self, column: str) -> int:
        if column not in self.headers:
            raise SpecError(f"{self.where}: no column {column!r} among {self.headers}")
        return self.headers.index(column)

    def row(self, where: Mapping[str, str]) -> list[str]:
        """The one row whose cells equal ``where`` (backquotes of the cells left aside)."""
        picks = [(self._index(name), value) for name, value in where.items()]
        found = [row for row in self.rows if all(_plain(row[i]) == v for i, v in picks)]
        if not found:
            raise SpecError(f"{self.where}: no row with {dict(where)}")
        if len(found) > 1:
            raise SpecError(f"{self.where}: {len(found)} rows with {dict(where)}")
        return found[0]

    def cell(self, where: Mapping[str, str], column: str) -> str:
        return self.row(where)[self._index(column)]


@dataclass
class Section:
    title: str
    text: str = ""
    tables: list[Table] = field(default_factory=list)


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse(text: str) -> dict[str, Section]:
    """Sections of the results document by their number; text before the first is 'preamble'."""
    sections = {"preamble": Section("preamble")}
    key = "preamble"
    lines: list[str] = []
    block: list[str] = []

    def close_block() -> None:
        if len(block) >= 2:
            section = sections[key]
            where = f"section {key}, table {len(section.tables)}"
            rows = [_cells(line) for line in block[2:]]
            section.tables.append(Table(_cells(block[0]), rows, where))
        block.clear()

    def close_section() -> None:
        close_block()
        sections[key].text = "\n".join(lines)
        lines.clear()

    for line in text.splitlines():
        if line.startswith("## "):
            close_section()
            title = line[3:].strip()
            key = title.split(".", 1)[0].strip()
            sections[key] = Section(title)
            continue
        lines.append(line)
        if line.lstrip().startswith("|"):
            block.append(line)
        else:
            close_block()
    close_section()
    return sections


# --------------------------------------------------------------------------------------
# Sources of a value
# --------------------------------------------------------------------------------------

_PART = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ][\d:]+Z?)?|-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?")


@dataclass(frozen=True)
class Cell:
    """A cell of a table; ``part`` picks one number of a cell such as ``[low, high]``."""

    section: str
    table: int
    column: str
    where: tuple[tuple[str, str], ...]
    part: int | None = None

    def resolve(self, sections: Mapping[str, Section]) -> str:
        if self.section not in sections:
            raise SpecError(f"no section {self.section!r}")
        tables = sections[self.section].tables
        if not 0 <= self.table < len(tables):
            raise SpecError(f"section {self.section} has no table {self.table}")
        value = _plain(tables[self.table].cell(dict(self.where), self.column))
        if self.part is None:
            return value
        parts = _PART.findall(value)
        if not 0 <= self.part < len(parts):
            raise SpecError(f"cell {value!r} has no part {self.part}")
        return parts[self.part]


def T(  # noqa: N802 (a short name keeps the specification readable)
    section: str,
    table: int,
    column: str,
    where: Mapping[str, str] | None = None,
    part: int | None = None,
    **more: str,
) -> Cell:
    """A table cell: section number, table index within it, column header and row cells."""
    pairs = {**(where or {}), **more}
    return Cell(section, table, column, tuple(pairs.items()), part)


@dataclass(frozen=True)
class X:
    """A number in a sentence of a section: the first group of a regular expression."""

    section: str
    pattern: str

    def resolve(self, sections: Mapping[str, Section]) -> str:
        if self.section not in sections:
            raise SpecError(f"no section {self.section!r}")
        found = {m.group(1) for m in re.finditer(self.pattern, sections[self.section].text)}
        if not found:
            raise SpecError(f"section {self.section}: pattern not found: {self.pattern}")
        if len(found) > 1:
            raise SpecError(f"section {self.section}: pattern is ambiguous: {self.pattern}")
        return found.pop()


@dataclass(frozen=True)
class Pct:
    """A fraction of the results document written as a percentage: 0.092 becomes 9.2%."""

    source: Cell | X

    def resolve(self, sections: Mapping[str, Section]) -> str:
        value = self.source.resolve(sections)
        if not re.fullmatch(r"\d+\.\d{2,}", value):
            raise SpecError(f"cannot write {value!r} as a percentage")
        decimals = len(value.split(".")[1]) - 2
        return f"{Decimal(value) * 100:.{decimals}f}%"


Source = Cell | X | Pct


@dataclass(frozen=True)
class TableText:
    """A generated table: its cells as in the results document, and its LaTeX."""

    raw: str
    latex: str


# --------------------------------------------------------------------------------------
# From a value to LaTeX
# --------------------------------------------------------------------------------------

_SPECIALS = {"%": r"\%", "&": r"\&", "#": r"\#", "_": r"\_", "$": r"\$"}
_UNICODE = {
    "\u2212": r"\textminus{}",
    "\u00d7": r"$\times$",
    "\u2265": r"$\geq$",
    "\u2264": r"$\leq$",
    "\u2013": "--",
    "\u2014": "---",
    "\u00b0": r"\textdegree{}",
    "\u2018": "`",
    "\u2019": "'",
    "\u201c": "``",
    "\u201d": "''",
}
_PROTECTED = re.compile(r"`[^`]*`|" + numtext.WHEN.pattern)
_ONE_MINUS_RMSE = re.compile(r"\b1\s*[-\u2212]\s*RMSE\b")
_NEGATIVE = re.compile(r"(?<![\w)\].])-(?=\d)")
_RANGE = re.compile(r"(?<=\d)-(?=\d)")


def _escape(text: str) -> str:
    return "".join(_SPECIALS.get(char, char) for char in text)


def _plain_tex(text: str) -> str:
    text = _escape(text)
    text = _ONE_MINUS_RMSE.sub(lambda _: r"1\,\textminus\,RMSE", text)
    text = _NEGATIVE.sub(lambda _: r"\textminus{}", text)
    text = _RANGE.sub("--", text)
    text = text.replace(" \u00d7 ", r"\,$\times$\,")
    return "".join(_UNICODE.get(char, char) for char in text)


def tex(value: str) -> str:
    """LaTeX for a cell of the results document (code spans, dates, signs and specials)."""
    bad = sorted({char for char in value if ord(char) > 126 and char not in _UNICODE})
    if bad:
        raise SpecError(f"cannot typeset the character(s) {bad} of {value!r}")
    out, position = [], 0
    for found in _PROTECTED.finditer(value):
        out.append(_plain_tex(value[position : found.start()]))
        token = found.group(0)
        if token.startswith("`"):
            code = _escape(token[1:-1]).replace("/", r"/\allowbreak{}")
            out.append(r"\texttt{" + code + "}")
        else:
            out.append(r"\mbox{" + token + "}")
        position = found.end()
    out.append(_plain_tex(value[position:]))
    return "".join(out)


def verify(values: Mapping[str, str], results_text: str) -> None:
    """Stop when a value holds a number, date or time that the results document lacks."""
    reference = numtext.Reference(results_text)
    for key, value in values.items():
        for number in numtext.numbers(value):
            if not reference.has(number):
                raise SpecError(f"{key}: the number {number.text} is not in RESULTS.md")
        for when in numtext.whens(value):
            if not reference.has_when(when):
                raise SpecError(f"{key}: the date or time {when} is not in RESULTS.md")


def numbers_file(values: Mapping[str, str], results_sha256: str) -> str:
    lines = [
        "% Generated by writeup/tex/make_macros.py. Do not edit: run the build again.",
        f"% Source: writeup/RESULTS.md (SHA-256 {results_sha256}).",
    ]
    lines += [f"\\definenum{{{key}}}{{{tex(values[key])}}}" for key in sorted(values)]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------
# The manuscript: keys it uses and numbers typed by hand
# --------------------------------------------------------------------------------------

_COMMENT = re.compile(r"(?<!\\)%.*")
_KEY = re.compile(r"\\num\{([^}]*)\}")
# Commands whose arguments are not prose: name -> count of leading {arguments} to drop.
_SILENT = {
    "num": 1, "label": 1, "ref": 1, "eqref": 1, "pageref": 1, "autoref": 1, "cite": 1,
    "citep": 1, "citet": 1, "citealp": 1, "nocite": 1, "includegraphics": 1, "input": 1,
    "bibliographystyle": 1, "bibliography": 1, "vspace": 1, "hspace": 1, "setlength": 2,
    "addtolength": 2, "fontsize": 2, "rule": 2, "multicolumn": 2, "cmidrule": 1, "parbox": 1,
    "enlargethispage": 1, "raisebox": 1, "scalebox": 1, "resizebox": 2, "setcounter": 2,
    "addtocounter": 2, "url": 1, "href": 1, "renewcommand": 2, "captionsetup": 1,
}  # fmt: skip
_TABULAR = {"tabular": 1, "tabularx": 2, "tabular*": 2, "longtable": 1, "minipage": 1}
_COMMAND = re.compile(r"\\([A-Za-z]+)\*?")
_BEGIN = re.compile(r"\\begin\{([A-Za-z*]+)\}")
_ROW_SKIP = re.compile(r"\\\\\s*\[[^\]]*\]")


def strip_comments(source: str) -> str:
    return "\n".join(_COMMENT.sub("", line) for line in source.splitlines())


def used_keys(source: str) -> list[str]:
    """Keys of ``\\num{...}`` in a LaTeX source, in order of first use."""
    seen: dict[str, None] = {}
    for key in _KEY.findall(strip_comments(source)):
        seen.setdefault(key, None)
    return list(seen)


def _skip_group(text: str, position: int, opening: str, closing: str) -> int:
    """Index after the balanced group that starts at ``position``, or ``position`` if none."""
    if position >= len(text) or text[position] != opening:
        return position
    depth = 0
    for index in range(position, len(text)):
        if text[index] == opening and (index == 0 or text[index - 1] != "\\"):
            depth += 1
        elif text[index] == closing and text[index - 1] != "\\":
            depth -= 1
            if depth == 0:
                return index + 1
    return len(text)


def _skip_arguments(text: str, position: int, count: int) -> int:
    for _ in range(4):  # optional arguments and rule trimming such as (lr)
        moved = _skip_group(text, position, "[", "]")
        moved = _skip_group(text, moved, "(", ")")
        if moved == position:
            break
        position = moved
    for _ in range(count):
        position = _skip_group(text, position, "{", "}")
        position = _skip_group(text, position, "[", "]")
    return position


def prose(source: str) -> str:
    """The text of a manuscript without comments, preamble and layout arguments."""
    text = strip_comments(source)
    if "\\begin{document}" in text:
        text = text.split("\\begin{document}", 1)[1]
    text = _ROW_SKIP.sub(r"\\\\", text)
    out, position = [], 0
    while position < len(text):
        begin = _BEGIN.match(text, position)
        if begin:
            end = begin.end()
            if begin.group(1) in _TABULAR:
                end = _skip_arguments(text, end, _TABULAR[begin.group(1)])
            else:
                end = _skip_group(text, end, "[", "]")
            out.append(" ")
            position = end
            continue
        command = _COMMAND.match(text, position)
        if command and command.group(1) in _SILENT:
            position = _skip_arguments(text, command.end(), _SILENT[command.group(1)])
            out.append(" ")
            continue
        if command:
            out.append(" ")
            position = command.end()
            continue
        out.append(text[position])
        position += 1
    return "".join(out)


def lint(source: str, allowed: set[str]) -> list[numtext.Number]:
    """Numbers, dates and times typed by hand into a manuscript and not in ``allowed``."""
    text = prose(source)
    found = [number for number in numtext.numbers(text) if number.text not in allowed]
    for when in numtext.whens(text):
        if when not in allowed:
            found.append(numtext.Number(when, Decimal(0), 0, False, when))
    return found


def read_allowed(path: Path = ALLOWED) -> set[str]:
    """Literals of ``literals_allowed.txt``: one per line before a tab or two spaces; # comments."""
    if not path.is_file():
        return set()
    allowed = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            allowed.add(re.split(r"\t| {2,}", line, maxsplit=1)[0].strip())
    return allowed


# --------------------------------------------------------------------------------------
# Building the generated files
# --------------------------------------------------------------------------------------


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build(results_text: str | None = None) -> dict[str, str]:
    """``{file name: content}`` of everything under ``generated/``."""
    import paper_spec

    text = RESULTS_MD.read_text(encoding="utf-8") if results_text is None else results_text
    sections = parse(text)
    values = {}
    for key, source in paper_spec.NUMBERS.items():
        try:
            values[key] = source.resolve(sections)
        except SpecError as error:
            raise SpecError(f"{key}: {error}") from None
    verify(values, text)
    files = {"numbers.tex": numbers_file(values, sha256_text(text))}
    for name, maker in paper_spec.TABLES.items():
        content = maker(sections)
        verify({name: content.raw}, text)
        files[name] = content.latex
    return files


def write(files: Mapping[str, str], folder: Path = GENERATED) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.tex"):
        if old.name not in files:
            old.unlink()
    for name, content in files.items():
        (folder / name).write_text(content, encoding="utf-8")


def stale(files: Mapping[str, str], folder: Path = GENERATED) -> list[str]:
    """Generated files that are missing on disk or differ from what the build gives now."""
    names = []
    for name, content in files.items():
        path = folder / name
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            names.append(name)
    on_disk = {path.name for path in folder.glob("*.tex")} if folder.is_dir() else set()
    return sorted(set(names) | (on_disk - set(files)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/tex/make_macros.py")
    parser.add_argument("--check", action="store_true", help="compare with the files on disk")
    args = parser.parse_args(argv)
    try:
        files = build()
    except SpecError as error:
        print(f"FAIL {error}")
        return 1
    source = MAIN.read_text(encoding="utf-8")
    import paper_spec

    missing = [key for key in used_keys(source) if key not in paper_spec.NUMBERS]
    typed = lint(source, read_allowed())
    for key in missing:
        print(f"FAIL main.tex uses the unknown key {key}")
    for number in typed:
        print(f"FAIL number typed by hand in main.tex: {number.text}  ({number.context})")
    if args.check:
        differing = stale(files)
        for name in differing:
            print(f"FAIL generated/{name} is not up to date")
        problems = bool(missing or typed or differing)
    else:
        write(files)
        problems = bool(missing or typed)
    unused = sorted(set(paper_spec.NUMBERS) - set(used_keys(source)))
    print(f"numbers: {len(files['numbers.tex'].splitlines()) - 2} keys, {len(unused)} unused")
    print(f"tables: {', '.join(sorted(name for name in files if name != 'numbers.tex'))}")
    print("FAIL" if problems else "OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

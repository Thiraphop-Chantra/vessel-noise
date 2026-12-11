"""Build the paper: numbers and tables, figures, PDF.

    ./run python writeup/tex/build.py             # offline: only cached TeX files are used
    ./run python writeup/tex/build.py --online    # Tectonic may fetch TeX files it lacks

Steps:
1. ``make_macros.py`` writes ``generated/`` from ``writeup/RESULTS.md`` and stops on an
   unknown key, on a value that is not in the results document, or on a number typed by
   hand into ``main.tex``.
2. The figures that ``main.tex`` includes are copied from ``writeup/figures/`` (the outputs
   of stage W1) after their SHA-256 is compared with ``writeup/MANIFEST.csv``.
3. Tectonic compiles ``main.tex`` (LaTeX and BibTeX). The build fails on an undefined
   reference or citation, a missing character or text that sticks out of the margin.
4. The PDF goes to ``writeup/final/paper.pdf`` and ``build.json`` records the SHA-256 of the
   PDF and of every source, so ``writeup/checks/check_pdf.py`` can tell a stale PDF.

The compiler is Tectonic (https://tectonic-typesetting.github.io). It is looked up in the
environment variable ``TECTONIC``, then in ``.cache/tools/`` of the repository, then on the
PATH. The same folder also compiles with ``latexmk -pdf main.tex`` (pdfLaTeX), as the
organisers' template does.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import make_macros

ROOT = make_macros.ROOT
TEX = make_macros.TEX
FIGURES_OUT = TEX / "figures"
FIGURES_IN = ROOT / "writeup" / "figures"
MANIFEST = ROOT / "writeup" / "MANIFEST.csv"
FINAL_PDF = ROOT / "writeup" / "final" / "paper.pdf"
RECORD = TEX / "build.json"
WORK = ROOT / "scratch" / "w2" / "build"
LOCAL_TECTONIC = ROOT / ".cache" / "tools" / "tectonic-0.17.0" / "bin" / "tectonic"
# A fixed date makes two builds of the same sources give the same PDF.
SOURCE_DATE_EPOCH = "1796947200"  # 2026-12-11T00:00:00Z
MAX_OVERFULL_PT = 2.0

_GRAPHIC = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{figures/([^}]+)\}")
_OVERFULL = re.compile(r"Overfull \\hbox \(([\d.]+)pt too wide\)")
_BAD_LOG = (
    "undefined references",
    "Citation `",
    "Reference `",
    "Missing character",
    "multiply defined",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_tectonic() -> str:
    named = os.environ.get("TECTONIC")
    if named:
        return named
    if LOCAL_TECTONIC.is_file():
        return str(LOCAL_TECTONIC)
    found = shutil.which("tectonic")
    if not found:
        raise SystemExit("Tectonic was not found: set TECTONIC or install it (see README)")
    return found


def included_figures(source: str) -> list[str]:
    """File names under ``figures/`` that the manuscript includes, in order."""
    return list(dict.fromkeys(_GRAPHIC.findall(make_macros.strip_comments(source))))


def copy_figures(names: list[str]) -> list[str]:
    """Copy the figures of stage W1 next to the manuscript; refuse a file not in the manifest."""
    with MANIFEST.open(newline="", encoding="utf-8") as handle:
        recorded = {row["path"]: row["sha256"] for row in csv.DictReader(handle)}
    problems = []
    FIGURES_OUT.mkdir(parents=True, exist_ok=True)
    for old in FIGURES_OUT.iterdir():
        if old.name not in names:
            old.unlink()
    for name in names:
        source = FIGURES_IN / name
        key = f"writeup/figures/{name}"
        if not source.is_file() or key not in recorded:
            problems.append(f"{key} is not a figure of the manifest")
        elif sha256(source) != recorded[key]:
            problems.append(f"{key} differs from writeup/MANIFEST.csv")
        else:
            shutil.copyfile(source, FIGURES_OUT / name)
    return problems


def compile_pdf(online: bool) -> tuple[int, str]:
    WORK.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ)
    environment.setdefault("TECTONIC_CACHE_DIR", str(ROOT / ".cache" / "tectonic"))
    environment["SOURCE_DATE_EPOCH"] = SOURCE_DATE_EPOCH
    command = [find_tectonic(), "--keep-logs", "--keep-intermediates", "--outdir", str(WORK)]
    if not online:
        command.append("--only-cached")
    command.append(str(make_macros.MAIN))
    done = subprocess.run(command, capture_output=True, text=True, env=environment, check=False)
    return done.returncode, done.stdout + done.stderr


def log_problems(log: str) -> list[str]:
    """Lines of a LaTeX log that must stop the build."""
    problems = [line.strip() for line in log.splitlines() if any(bad in line for bad in _BAD_LOG)]
    for found in _OVERFULL.finditer(log):
        if float(found.group(1)) > MAX_OVERFULL_PT:
            problems.append(f"text sticks out of its box by {found.group(1)} pt (overfull hbox)")
    return problems


def source_files() -> list[Path]:
    files = [make_macros.MAIN, TEX / "references.bib", make_macros.ALLOWED]
    files += sorted(make_macros.GENERATED.glob("*.tex")) + sorted(FIGURES_OUT.iterdir())
    return files


def page_count(pdf: Path) -> int:
    from pdfminer.pdfpage import PDFPage

    with pdf.open("rb") as handle:
        return sum(1 for _ in PDFPage.get_pages(handle))


def record(pdf: Path, tectonic_version: str) -> dict[str, object]:
    return {
        "pdf": pdf.relative_to(ROOT).as_posix(),
        "pdf_sha256": sha256(pdf),
        "pages": page_count(pdf),
        "tectonic": tectonic_version,
        "source_date_epoch": SOURCE_DATE_EPOCH,
        "results_md_sha256": sha256(make_macros.RESULTS_MD),
        "sources": {path.relative_to(ROOT).as_posix(): sha256(path) for path in source_files()},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/tex/build.py")
    parser.add_argument("--online", action="store_true", help="let Tectonic fetch TeX files")
    args = parser.parse_args(argv)

    if make_macros.main([]) != 0:
        return 1
    source = make_macros.MAIN.read_text(encoding="utf-8")
    names = included_figures(source)
    problems = copy_figures(names)
    for problem in problems:
        print(f"FAIL {problem}")
    if problems:
        return 1
    print(f"figures: {len(names)} copied from writeup/figures (SHA-256 equal to the manifest)")

    code, output = compile_pdf(args.online)
    (WORK / "tectonic.out").write_text(output, encoding="utf-8")
    log_path = WORK / "main.log"
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    problems = log_problems(log) if code == 0 else [f"Tectonic exit code {code}"]
    if code != 0:
        print("\n".join(output.splitlines()[-25:]))
    for problem in problems:
        print(f"FAIL {problem}")
    if problems:
        return 1

    FINAL_PDF.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(WORK / "main.pdf", FINAL_PDF)
    version = subprocess.run(
        [find_tectonic(), "--version"], capture_output=True, text=True, check=False
    ).stdout.strip()
    made = record(FINAL_PDF, version)
    RECORD.write_text(json.dumps(made, indent=2) + "\n", encoding="utf-8")
    size = FINAL_PDF.stat().st_size / 1e6
    print(f"paper: {made['pdf']} ({made['pages']} pages, {size:.2f} MB), {version}")
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Criterion C6 of stage W2: the code archive and the PDF can be submitted and the code runs.

    ./run python writeup/checks/check_package.py            # prints PASS or FAIL
    ./run python writeup/checks/check_package.py --keep     # keep the unpacked folder

Run in the project repository. Steps:

1. ``writeup/final/paper.pdf`` and ``writeup/final/code.zip`` are at most 10 MB each.
2. ``code.zip`` equals what ``make_code_zip.py`` builds from the files of the repository now,
   holds the files a reader needs (README, versions, scripts, package) and holds no data,
   weights or caches.
3. The archive is unpacked into a new temporary folder. The cache ``artifacts/writeup`` of
   the repository is linked into it: the cache is 212.5 MB, so it cannot be in the archive,
   and ``run_all.py`` verifies every cache file against ``cache_manifest.csv`` itself.
4. The commands of the README's marked block are read from the README inside the archive
   and run in that folder, one by one. Every command must exit with code 0.

Not run here: building the cache from the raw data (README, step 2), which needs the data
and about an hour.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FINAL = ROOT / "writeup" / "final"
sys.path.insert(0, str(FINAL))
import make_code_zip  # noqa: E402

PAPER = FINAL / "paper.pdf"
ARCHIVE = FINAL / "code.zip"
CACHE = ROOT / "artifacts"
MAX_BYTES = 10 * 1000 * 1000
REQUIRED = (
    "README.md",
    "DEPENDENCIES.txt",
    "pyproject.toml",
    "uv.lock",
    "run",
    "rebuild_cache.sh",
    "build_data.sh",
    "src/vnoise/__init__.py",
    "writeup/code/run_all.py",
    "writeup/code/build_cache.py",
    "writeup/code/README.md",
    "writeup/RESULTS.md",
    "writeup/MANIFEST.csv",
    "writeup/tex/main.tex",
    "compliance/DECLARATION.md",
)
FORBIDDEN_ROOTS = ("data", "artifacts", "scratch", "models")
FORBIDDEN_SUFFIXES = (
    ".npz", ".npy", ".parquet", ".wav", ".flac", ".pt", ".pth", ".joblib", ".pkl", ".h5",
    ".zip", ".pyc",
)  # fmt: skip
README_SECTIONS = ("How to run", "Dependency versions", "Data")
_BLOCK = re.compile(r"<!-- check:begin -->(.*?)<!-- check:end -->", re.S)


def readme_commands(text: str) -> list[str]:
    """Commands of the README block between ``check:begin`` and ``check:end``."""
    found = _BLOCK.search(text)
    if not found:
        raise ValueError("the README has no block between check:begin and check:end")
    commands = []
    for line in found.group(1).splitlines():
        line = line.split(" #", 1)[0].strip()
        if line and not line.startswith(("```", "#")):
            commands.append(line)
    return commands


def readme_problems(text: str) -> list[str]:
    missing = [name for name in README_SECTIONS if not re.search(rf"^#+ .*{name}", text, re.M)]
    return [f"the README has no section '{name}'" for name in missing]


def content_problems(names: list[str]) -> list[str]:
    """Rules on the names in the archive: required files, and nothing that is data."""
    problems = [f"the archive lacks {name}" for name in REQUIRED if name not in names]
    for name in names:
        parts = Path(name).parts
        if parts[0] in FORBIDDEN_ROOTS or "__pycache__" in parts:
            problems.append(f"the archive must not hold {name}")
        elif name.endswith(FORBIDDEN_SUFFIXES):
            problems.append(f"the archive must not hold a file like {name}")
    return problems


def unpack(archive: Path, target: Path) -> None:
    """Extract the archive and restore the Unix modes that ``zipfile`` drops."""
    with zipfile.ZipFile(archive) as handle:
        handle.extractall(target)
        for info in handle.infolist():
            mode = (info.external_attr >> 16) & 0o777
            if mode:
                (target / info.filename).chmod(mode)


def run_commands(commands: list[str], folder: Path) -> list[tuple[str, int, float, str]]:
    """Run the README commands in the folder: ``(command, exit code, seconds, last lines)``."""
    environment = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    environment.pop("UV_PROJECT_ENVIRONMENT", None)
    results = []
    for command in commands:
        start = time.perf_counter()
        done = subprocess.run(
            command, shell=True, cwd=folder, env=environment, capture_output=True, text=True,
            check=False,
        )  # fmt: skip
        lines = [
            line
            for line in (done.stdout + done.stderr).splitlines()
            if line.strip() and "sysctlbyname" not in line
        ]
        results.append((command, done.returncode, time.perf_counter() - start, lines[-1:]))
        if done.returncode != 0:
            results[-1] = (command, done.returncode, results[-1][2], lines[-12:])
            break
    return [(c, code, seconds, "\n".join(tail)) for c, code, seconds, tail in results]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/checks/check_package.py")
    parser.add_argument("--keep", action="store_true", help="keep the unpacked folder")
    args = parser.parse_args(argv)
    problems: list[str] = []

    for path in (PAPER, ARCHIVE):
        if not path.is_file():
            problems.append(f"{path.relative_to(ROOT)} is missing")
            continue
        size = path.stat().st_size
        print(f"size  {path.relative_to(ROOT)}: {size / 1e6:.2f} MB (limit 10 MB)")
        if size > MAX_BYTES:
            problems.append(f"{path.relative_to(ROOT)} is larger than 10 MB")
    if problems:
        print("\n".join(f"PROBLEM {problem}" for problem in problems))
        print(f"FAIL ({len(problems)} problems)")
        return 1

    data, with_large = make_code_zip.build()
    if ARCHIVE.read_bytes() != data:
        problems.append("code.zip differs from the files of the repository: rebuild it")
    with zipfile.ZipFile(ARCHIVE) as handle:
        names = handle.namelist()
        readme = handle.read("README.md").decode("utf-8") if "README.md" in names else ""
    problems += content_problems(names)
    problems += readme_problems(readme)
    note = "with" if with_large else "without"
    print(f"files {len(names)} in the archive, {note} the two tables of window identifiers")
    print(f"fresh {'yes' if ARCHIVE.read_bytes() == data else 'NO'}: equal to a new build")

    commands = readme_commands(readme) if readme else []
    folder = Path(tempfile.mkdtemp(prefix="vnoise-code-"))
    try:
        unpack(ARCHIVE, folder)
        if not (CACHE / "writeup").is_dir():
            problems.append("the cache artifacts/writeup is missing in the repository")
        else:
            (folder / "artifacts").symlink_to(CACHE, target_is_directory=True)
            print(f"cache artifacts/writeup linked from the repository into {folder}")
        if not problems:
            for command, code, seconds, tail in run_commands(commands, folder):
                print(f"{'ok  ' if code == 0 else 'FAIL'}  $ {command}   [{seconds:.0f} s]")
                print("\n".join(f"        {line}" for line in tail.splitlines()))
                if code != 0:
                    problems.append(f"'{command}' ended with exit code {code}")
    finally:
        if args.keep:
            print(f"kept  {folder}")
        else:
            shutil.rmtree(folder, ignore_errors=True)

    for problem in problems:
        print(f"PROBLEM {problem}")
    print("PASS" if not problems else f"FAIL ({len(problems)} problems)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())

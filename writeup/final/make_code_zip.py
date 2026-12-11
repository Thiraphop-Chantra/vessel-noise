"""Build ``writeup/final/code.zip``: the runnable code of the write-up, without data.

    ./run python writeup/final/make_code_zip.py            # write code.zip
    ./run python writeup/final/make_code_zip.py --check    # exit 1 when code.zip is stale

The archive holds the scripts of the evidence, the package they call, the configurations,
the results the paper cites, the paper's source and its checks, the environment files and a
README (``PACKAGE_README.md`` of this folder). It holds no raw data, no processed data and no
model weights. The same files always give the same bytes: names are sorted and the time
stamps are fixed.

The two tables of window identifiers are large; they are left out when the archive would
otherwise exceed ``SOFT_LIMIT`` (``run_all.py`` writes them again).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FINAL = ROOT / "writeup" / "final"
TARGET = FINAL / "code.zip"
README = FINAL / "PACKAGE_README.md"
SCRIPT = FINAL / "rebuild_cache.sh"  # in the archive as rebuild_cache.sh at the root
DATA_SCRIPT = FINAL / "build_data.sh"  # in the archive as build_data.sh at the root
SOFT_LIMIT = 9_000_000  # bytes; the form accepts 10 MB per file
STAMP = (2026, 12, 11, 0, 0, 0)
EXECUTABLE = {"run", "rebuild_cache.sh", "build_data.sh"}
SKIP_NAMES = {".DS_Store"}
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
LARGE = (
    "writeup/results/heldout_windows_real.csv",
    "writeup/results/heldout_windows_controlled.csv",
)
SINGLE_FILES = (
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "run",
    "writeup/MODEL.txt",
    "writeup/MANIFEST.csv",
    "writeup/RESULTS.md",
    "compliance/DECLARATION.md",
    "compliance/sources.yaml",
)
TREES = (
    "src/vnoise",
    "configs",
    "writeup/code",
    "writeup/results",
    "writeup/figures",
    "writeup/tex",
    "writeup/checks",
)


def tree(root: Path, folder: str) -> dict[str, Path]:
    """Files under ``folder`` by archive name, without caches and system files."""
    found = {}
    for path in sorted((root / folder).rglob("*")):
        relative = path.relative_to(root)
        if not path.is_file() or path.name in SKIP_NAMES or path.suffix == ".pyc":
            continue
        if any(part in SKIP_PARTS for part in relative.parts):
            continue
        found[relative.as_posix()] = path
    return found


def dependency_list(lock_text: str, python: str) -> str:
    """Plain list of the locked package versions (the project itself left out)."""
    packages = tomllib.loads(lock_text).get("package", [])
    lines = [
        "# Versions of every package in uv.lock (the authoritative file, with hashes).",
        f"# Python {python}",
    ]
    for package in sorted(packages, key=lambda item: item["name"].lower()):
        source = package.get("source", {})
        if "editable" in source or "virtual" in source:
            continue
        lines.append(f"{package['name']}=={package['version']}")
    return "\n".join(lines) + "\n"


def selection(root: Path = ROOT, with_large: bool = True) -> dict[str, bytes]:
    """Every file of the archive by its name in the archive."""
    files: dict[str, bytes] = {
        "README.md": README.read_bytes(),
        "rebuild_cache.sh": SCRIPT.read_bytes(),
        "build_data.sh": DATA_SCRIPT.read_bytes(),
    }
    python = (root / ".python-version").read_text(encoding="utf-8").strip()
    lock = (root / "uv.lock").read_text(encoding="utf-8")
    files["DEPENDENCIES.txt"] = dependency_list(lock, python).encode("utf-8")
    for name in SINGLE_FILES:
        files[name] = (root / name).read_bytes()
    for card in sorted((root / "candidates").glob("*/card.yaml")):
        files[card.relative_to(root).as_posix()] = card.read_bytes()
    for folder in TREES:
        for name, path in tree(root, folder).items():
            if with_large or name not in LARGE:
                files[name] = path.read_bytes()
    return files


def archive(files: dict[str, bytes]) -> bytes:
    """A zip of the files with sorted names, fixed time stamps and Unix modes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as handle:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix, so that the mode below is honoured
            info.external_attr = (0o755 if name in EXECUTABLE else 0o644) << 16
            handle.writestr(info, files[name])
    return buffer.getvalue()


def build(root: Path = ROOT) -> tuple[bytes, bool]:
    """The archive, and whether the large identifier tables are in it."""
    data = archive(selection(root, with_large=True))
    if len(data) <= SOFT_LIMIT:
        return data, True
    return archive(selection(root, with_large=False)), False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python writeup/final/make_code_zip.py")
    parser.add_argument("--check", action="store_true", help="compare with the file on disk")
    args = parser.parse_args(argv)
    data, with_large = build()
    digest = hashlib.sha256(data).hexdigest()
    if args.check:
        fresh = TARGET.is_file() and TARGET.read_bytes() == data
        print("code.zip is up to date" if fresh else "code.zip is stale: run make_code_zip.py")
        return 0 if fresh else 1
    TARGET.write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as handle:
        count = len(handle.namelist())
    note = "with" if with_large else "without"
    print(f"code.zip: {count} files, {len(data) / 1e6:.2f} MB, {note} the window identifiers")
    print(f"SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

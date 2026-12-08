"""File hashing, checksum-list verification and manifests.

Checksum lists use the ``shasum`` / ``sha256sum`` text format: one line per
file, ``<hex digest>  <relative path>``.

Command line::

    ./run python -I -m vnoise.io.checksums verify <sums-file> --base <dir> [--missing-ok] [--quiet]
    ./run python -I -m vnoise.io.checksums manifest <dir> --out <file>
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

_LINE = re.compile(r"^([0-9A-Fa-f]+)[ \t]+\*?(.+)$")


def file_digest(path: Path, algo: str = "sha256") -> str:
    """Hex digest of a file, read in 1 MiB blocks."""
    digest = hashlib.new(algo)
    with Path(path).open("rb") as fh:
        while block := fh.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def parse_sums(text: str) -> dict[str, str]:
    """Parse a checksum list into ``{relative path: lower-case hex digest}``, in file order."""
    sums: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _LINE.match(line)
        if match is None:
            raise ValueError(f"line {number} is not '<hex digest>  <path>': {raw!r}")
        sums[match.group(2)] = match.group(1).lower()
    return sums


def verify_sums(
    sums: Mapping[str, str], base: Path, *, algo: str = "sha256", missing_ok: bool = False
) -> list[tuple[str, str]]:
    """Check every listed file under ``base``.

    Returns ``(relative path, status)`` in list order, with status ``OK``,
    ``FAILED`` (digest differs) or ``MISSING``. ``missing_ok`` does not change
    the statuses; it only documents the caller's intent and is used by the CLI
    exit code. A listed path that points outside ``base`` raises ``ValueError``.
    """
    del missing_ok
    root = Path(base).resolve()
    results = []
    for relative, expected in sums.items():
        target = (root / relative).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f"checksum entry points outside the base directory: {relative!r}")
        if not target.is_file():
            results.append((relative, "MISSING"))
        elif file_digest(target, algo) == expected.lower():
            results.append((relative, "OK"))
        else:
            results.append((relative, "FAILED"))
    return results


def write_manifest(paths: Iterable[Path], base: Path, out: Path, *, algo: str = "sha256") -> int:
    """Write ``<digest>  <path relative to base>`` for every regular file, sorted by path."""
    root = Path(base)
    files = sorted({Path(p) for p in paths if Path(p).is_file()}, key=lambda p: p.as_posix())
    lines = [f"{file_digest(p, algo)}  {p.relative_to(root).as_posix()}\n" for p in files]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines))
    return len(lines)


def summarise(results: list[tuple[str, str]], *, missing_ok: bool) -> tuple[str, bool]:
    """Return the summary line and whether the verification passed."""
    ok = sum(status == "OK" for _, status in results)
    failed = sum(status == "FAILED" for _, status in results)
    missing = sum(status == "MISSING" for _, status in results)
    if missing_ok:
        text = f"{ok}/{ok + failed} OK"
        if missing:
            text += f", {missing} not present"
        return text, failed == 0
    return f"{ok}/{len(results)} OK", failed == 0 and missing == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.io.checksums")
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify", help="verify files against a checksum list")
    verify.add_argument("sums_file", type=Path)
    verify.add_argument("--base", type=Path, required=True)
    verify.add_argument("--algo", default="sha256")
    verify.add_argument("--missing-ok", action="store_true", help="absent files do not fail")
    verify.add_argument("--quiet", action="store_true", help="print only problems and the summary")
    manifest = sub.add_parser("manifest", help="write a checksum manifest of a directory tree")
    manifest.add_argument("directory", type=Path)
    manifest.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "manifest":
        count = write_manifest(args.directory.rglob("*"), args.directory, args.out)
        print(f"wrote {count} entries to {args.out}")
        return 0

    results = verify_sums(parse_sums(args.sums_file.read_text()), args.base, algo=args.algo)
    for relative, status in results:
        if not (args.quiet and status == "OK"):
            print(f"{relative}: {status}")
    text, passed = summarise(results, missing_ok=args.missing_ok)
    print(text)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

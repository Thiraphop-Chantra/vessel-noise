"""Stage checks, run with ``./run python -m vnoise.checks <name>... | all``.

How to add a check (later stages do this without editing any existing file):
create ``src/vnoise/checks/<name>.py`` that defines ``run() -> CheckResult``.
The module is discovered automatically; ``all`` runs every discovered check
in alphabetical order. Module names starting with ``_`` are ignored.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import cast


@dataclass
class CheckResult:
    """Outcome of one check: its name, pass/fail, and the evidence lines to print."""

    name: str
    ok: bool
    lines: list[str] = field(default_factory=list)


def discover() -> dict[str, Callable[[], CheckResult]]:
    """Return ``{name: run}`` for every check module in this package, sorted by name."""
    found: dict[str, Callable[[], CheckResult]] = {}
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        run = getattr(module, "run", None)
        if callable(run):
            found[info.name] = cast("Callable[[], CheckResult]", run)
    return dict(sorted(found.items()))


def main(argv: list[str]) -> int:
    """Run the named checks (or ``all``). Exit code: 0 all pass, 1 any fail, 2 usage error."""
    registry = discover()
    if not argv:
        print(
            f"usage: python -m vnoise.checks <name>... | all   (available: {', '.join(registry)})"
        )
        return 2
    names = sorted(registry) if "all" in argv else list(argv)
    unknown = [name for name in names if name not in registry]
    if unknown:
        print(f"unknown check(s): {', '.join(unknown)}   (available: {', '.join(registry)})")
        return 2
    failed = False
    for name in names:
        try:
            result = registry[name]()
        except Exception as exc:  # a crashing check is a failed check, never a silent pass
            result = CheckResult(name, False, [f"check crashed: {exc!r}"])
        for line in result.lines:
            print(line)
        print(f"[{'PASS' if result.ok else 'FAIL'}] {name}")
        failed = failed or not result.ok
    return 1 if failed else 0

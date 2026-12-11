"""Lets the tests of this folder import the check modules and the paper's build scripts."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in (HERE, HERE.parent / "tex", HERE.parent / "final"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

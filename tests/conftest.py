"""Shared test helpers.

Tests that need the real data stores call ``require_path`` so that a checkout
without ``data/`` skips them with a clear reason instead of failing obscurely.
The stage check ``python -m vnoise.checks s0`` is the place that insists on the
data being present.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def require_path(path: Path) -> Path:
    """Skip the calling test when a data file or directory is absent."""
    if not path.exists():
        pytest.skip(f"needs {path.relative_to(ROOT)} (build the data stores first)")
    return path


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return ROOT

"""Tests of the code archive builder and of the archive check (no archive is unpacked here)."""

from __future__ import annotations

import io
import zipfile

import check_package as cp
import make_code_zip as mz
import pytest

README = """# Code

## How to run

<!-- check:begin -->
```sh
uv sync --locked
./run python writeup/code/run_all.py   # rebuild
# a comment line

./run python writeup/code/check_results.py
```
<!-- check:end -->

Later, optional:

```sh
./run python writeup/tex/build.py
```

## Dependency versions

## Data
"""


def test_commands_are_read_from_the_marked_block_of_the_readme() -> None:
    assert cp.readme_commands(README) == [
        "uv sync --locked",
        "./run python writeup/code/run_all.py",
        "./run python writeup/code/check_results.py",
    ]


def test_a_readme_without_the_block_is_refused() -> None:
    with pytest.raises(ValueError, match="check:begin"):
        cp.readme_commands("# Code\n\nNo commands here.\n")


def test_readme_must_tell_how_to_run_versions_and_data() -> None:
    assert cp.readme_problems(README) == []
    assert cp.readme_problems("# Code\n\n## How to run\n") != []


def test_content_rules_refuse_data_and_weights() -> None:
    good = [*cp.REQUIRED, "writeup/results/public_scores.csv", "src/vnoise/sim/core.py"]
    assert cp.content_problems(good) == []
    for bad in (
        "data/raw/zindi/sample_submission.csv",
        "artifacts/writeup/holdout/model/model.pt",
        "scratch/w2/notes.txt",
        "src/vnoise/model.joblib",
        "writeup/results/windows.parquet",
        "src/vnoise/__pycache__/sim.cpython-313.pyc",
    ):
        assert cp.content_problems([*good, bad]), bad
    missing = [name for name in good if name != "uv.lock"]
    assert any("uv.lock" in problem for problem in cp.content_problems(missing))


def test_archive_is_deterministic_and_keeps_the_executable_bit() -> None:
    files = {"run": b"#!/bin/sh\n", "README.md": b"# x\n", "src/vnoise/__init__.py": b""}
    first, second = mz.archive(files), mz.archive(dict(reversed(files.items())))
    assert first == second
    with zipfile.ZipFile(io.BytesIO(first)) as handle:
        assert handle.namelist() == sorted(files)
        modes = {info.filename: (info.external_attr >> 16) & 0o777 for info in handle.infolist()}
    assert modes["run"] == 0o755 and modes["README.md"] == 0o644


def test_dependency_list_names_every_locked_package() -> None:
    lock = (
        '[[package]]\nname = "numpy"\nversion = "2.5.5"\n\n'
        '[[package]]\nname = "vnoise"\nversion = "0.1.0"\nsource = { editable = "." }\n'
    )
    text = mz.dependency_list(lock, "3.13")
    assert "numpy==2.5.5" in text and "Python 3.13" in text
    assert "vnoise==" not in text


def test_selection_skips_caches_and_keeps_scripts(tmp_path) -> None:
    (tmp_path / "src" / "vnoise" / "__pycache__").mkdir(parents=True)
    (tmp_path / "src" / "vnoise" / "__init__.py").write_text("")
    (tmp_path / "src" / "vnoise" / "__pycache__" / "x.cpython-313.pyc").write_bytes(b"0")
    (tmp_path / "src" / "vnoise" / ".DS_Store").write_bytes(b"0")
    found = mz.tree(tmp_path, "src/vnoise")
    assert list(found) == ["src/vnoise/__init__.py"]

"""Tests of the code archive builder and of the archive check (no archive is unpacked here)."""

from __future__ import annotations

import io
import re
import sys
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


# --- the script that rebuilds the cache from the data stores -----------------------------------


def _script_folders() -> str:
    """The rebuild script with its folder variables written out and quotes removed."""
    text = mz.SCRIPT.read_text(encoding="utf-8")
    variables = dict(re.findall(r"^([RE]\d)=(\S+)$", text, flags=re.MULTILINE))
    assert set(variables) == {"R1", "R2", "R3", "R4", "E3", "E4"}
    expanded = re.sub(r"\$([RE]\d)", lambda found: variables[found.group(1)], text)
    return expanded.replace('"', "")


def test_rebuild_script_is_in_the_archive_and_executable() -> None:
    files = mz.selection()
    assert files["rebuild_cache.sh"] == mz.SCRIPT.read_bytes()
    assert "rebuild_cache.sh" in cp.REQUIRED
    with zipfile.ZipFile(io.BytesIO(mz.archive(files))) as handle:
        mode = (handle.getinfo("rebuild_cache.sh").external_attr >> 16) & 0o777
    assert mode == 0o755


def test_rebuild_script_makes_every_folder_that_the_cache_builder_copies() -> None:
    sys.path.insert(0, str(mz.ROOT / "writeup" / "code"))
    import build_cache

    script = _script_folders()
    for folder in build_cache.TWIN_RUNS.values():
        assert re.search(
            rf"^(fit|ensemble) .*{re.escape(folder)}( |$)", script, flags=re.MULTILINE
        ), folder
    for folder in build_cache.TWIN_EVALS.values():
        assert re.search(rf"^evaluate \S+ {re.escape(folder)}( |$)", script, flags=re.MULTILINE), (
            folder
        )


def test_rebuild_script_runs_the_training_step_outside_a_repository() -> None:
    script = mz.SCRIPT.read_text(encoding="utf-8")
    assert "build_cache.py train --allow-dirty" in script
    assert "build_cache.py all" in script and "run_all.py" in script


def test_readme_of_the_package_points_to_the_rebuild_script() -> None:
    readme = mz.README.read_text(encoding="utf-8")
    assert "sh rebuild_cache.sh" in readme
    assert "build_cache.py train " not in readme.replace("build_cache.py train --allow-dirty", "")


# --- the script that builds the data stores and the frozen validation sets ---------------------

DATA_COMMANDS = (
    "vnoise.io.sa extract",
    "vnoise.io.sa build",
    "vnoise.io.fetch vtuad",
    "vnoise.io.vtuad verify-raw",
    "vnoise.io.vtuad assemble",
    "vnoise.io.vtuad extract",
    "vnoise.io.vtuad build-bank",
)


def _data_script_code() -> str:
    """The data script without its comment lines."""
    lines = mz.DATA_SCRIPT.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith("#"))


def test_data_script_is_in_the_archive_and_executable() -> None:
    files = mz.selection()
    assert files["build_data.sh"] == mz.DATA_SCRIPT.read_bytes()
    assert "build_data.sh" in cp.REQUIRED
    with zipfile.ZipFile(io.BytesIO(mz.archive(files))) as handle:
        mode = (handle.getinfo("build_data.sh").external_attr >> 16) & 0o777
    assert mode == 0o755


def test_data_script_runs_every_data_step_in_order() -> None:
    code = _data_script_code()
    places = [code.index(f"./run python -I -m {command}") for command in DATA_COMMANDS]
    assert places == sorted(places)


def test_data_script_builds_the_validation_sets_without_asking_git() -> None:
    code = _data_script_code()
    assert code.count("build_val_sets(") == 2 and code.count("require_clean=False") == 2
    assert "list_variants_b()" in code and "VAL_B_ROOT" in code
    assert "-m vnoise.eval build" not in code


def test_names_used_by_the_data_script_exist_in_the_package() -> None:
    import inspect

    from vnoise import eval as ev

    assert "require_clean" in inspect.signature(ev.build_val_sets).parameters
    assert callable(ev.registry.list_variants_b)
    assert (ev.VAL_ROOT.name, ev.VAL_B_ROOT.name) == ("val", "val-b")


def test_readme_of_the_package_points_to_the_data_script() -> None:
    readme = mz.README.read_text(encoding="utf-8")
    assert "sh build_data.sh" in readme
    assert "vnoise.eval build" not in readme

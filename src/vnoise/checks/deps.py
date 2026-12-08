"""Dependency check (S0 criterion C1, SPEC AC8, FACTS F-19).

Passes when the environment was built from ``uv.lock``, the lock is up to date
with ``pyproject.toml``, every locked package comes from PyPI, and neither the
lock nor the environment contains an AutoML framework or a client of a paid
service or external API.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Mapping
from importlib import metadata
from pathlib import Path

from vnoise.checks import CheckResult
from vnoise.io.paths import ROOT

PYPI = "https://pypi.org/simple"

# AutoML frameworks (F-19: "AutoML tools are not permitted").
AUTOML_NAMES = frozenset(
    {
        "auto-sklearn", "autosklearn", "tpot", "tpot2", "flaml", "pycaret", "autokeras",
        "auto-pytorch", "autopytorch", "mljar-supervised", "lightautoml", "evalml", "ludwig",
        "mlbox", "hyperopt-sklearn", "autoviml", "auto-ml", "automl", "gama", "autogoal",
        "autots", "fedot", "autoxgb", "nni",
    }
)  # fmt: skip
AUTOML_PREFIXES = ("autogluon", "h2o")

# Clients of paid services or external APIs (F-19: nothing in the pipeline may need them).
PAID_CLIENT_NAMES = frozenset(
    {
        "openai", "anthropic", "cohere", "mistralai", "groq", "together", "replicate",
        "google-generativeai", "google-genai", "vertexai", "boto3", "botocore", "awscli",
        "s3fs", "gcsfs", "adlfs", "sagemaker", "wandb", "comet-ml", "clearml",
        "snowflake-connector-python",
    }
)  # fmt: skip
PAID_CLIENT_PREFIXES = ("google-cloud", "azure", "azureml", "neptune", "databricks")

DENY_NAMES = AUTOML_NAMES | PAID_CLIENT_NAMES
DENY_PREFIXES = AUTOML_PREFIXES + PAID_CLIENT_PREFIXES


def normalise(name: str) -> str:
    """PEP 503 normalised distribution name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def find_denied(names: Iterable[str]) -> list[str]:
    """Return the given names that are on the deny list, in input order."""
    denied = []
    for name in names:
        n = normalise(name)
        if n in DENY_NAMES or any(n == p or n.startswith(p + "-") for p in DENY_PREFIXES):
            denied.append(name)
    return denied


def locked_packages(lock_path: Path) -> dict[str, dict]:
    """Parse ``uv.lock`` into ``{normalised name: {"version": ..., "source": {...}}}``."""
    with lock_path.open("rb") as fh:
        data = tomllib.load(fh)
    return {
        normalise(pkg["name"]): {"version": pkg.get("version"), "source": pkg.get("source", {})}
        for pkg in data.get("package", [])
    }


def installed_packages() -> dict[str, str]:
    """Return ``{normalised name: version}`` of every distribution in this environment."""
    found = {}
    for dist in metadata.distributions():
        name = dist.metadata.get("Name")
        if name:
            found[normalise(name)] = dist.version
    return found


def compare_installed(installed: Mapping[str, str], locked: Mapping[str, str]) -> list[str]:
    """List every installed distribution that is missing from the lock or at another version."""
    problems = []
    for name, version in sorted(installed.items()):
        n = normalise(name)
        if n not in locked:
            problems.append(f"{n}=={version} is installed but is not in uv.lock")
        elif locked[n] != version:
            problems.append(f"{n}: installed {version}, uv.lock has {locked[n]}")
    return problems


def source_problems(packages: Mapping[str, dict], project: str) -> list[str]:
    """List every locked package that does not come from PyPI (the project itself excepted)."""
    problems = []
    for name, info in sorted(packages.items()):
        source = info.get("source", {})
        if name == project and ("editable" in source or "virtual" in source):
            continue
        if source.get("registry") != PYPI:
            problems.append(f"{name}: source {source} is not the PyPI registry")
    return problems


def _licence(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression
    classifiers = [
        c.split("::")[-1].strip()
        for c in meta.get_all("Classifier") or []
        if c.startswith("License ::")
    ]
    if classifiers:
        return "; ".join(classifiers)
    text = (meta.get("License") or "").strip().splitlines()
    return text[0][:60] if text else "not stated in metadata"


def _environment_label() -> str:
    prefix = Path(sys.prefix).resolve()
    try:
        return str(prefix.relative_to(ROOT))
    except ValueError:
        return prefix.name


def run() -> CheckResult:
    lines: list[str] = []
    ok = True
    lock_path = ROOT / "uv.lock"
    if not lock_path.is_file():
        return CheckResult("deps", False, ["uv.lock is missing"])
    lines.append(f"python {sys.version.split()[0]}, environment {_environment_label()}")

    uv = os.environ.get("UV") or shutil.which("uv")
    if uv is None:
        ok = False
        lines.append("uv not found: cannot verify that uv.lock is up to date with pyproject.toml")
    else:
        proc = subprocess.run([uv, "lock", "--check"], cwd=ROOT, capture_output=True, text=True)
        lines.append(f"uv lock --check: exit {proc.returncode}")
        if proc.returncode != 0:
            ok = False
            lines.extend("  " + line for line in proc.stderr.strip().splitlines()[-5:])

    with (ROOT / "pyproject.toml").open("rb") as fh:
        project = normalise(tomllib.load(fh)["project"]["name"])
    packages = locked_packages(lock_path)
    not_pypi = source_problems(packages, project)
    lines.append(
        f"locked packages: {len(packages)} "
        f"({len(packages) - 1 - len(not_pypi)} from the PyPI registry, 1 = this project)"
    )
    if not_pypi:
        ok = False
        lines.extend("  " + p for p in not_pypi)

    installed = installed_packages()
    mismatches = compare_installed(installed, {n: i["version"] for n, i in packages.items()})
    if mismatches:
        ok = False
        lines.append(f"installed distributions: {len(installed)}, NOT all from uv.lock:")
        lines.extend("  " + p for p in mismatches)
    else:
        lines.append(
            f"installed distributions: {len(installed)}, all in uv.lock at the locked version"
        )

    denied = find_denied(sorted(set(packages) | set(installed)))
    if denied:
        ok = False
        lines.append(f"denied packages (AutoML, paid-service or API clients): {', '.join(denied)}")
    else:
        lines.append("denied packages (AutoML, paid-service or API clients): none")

    lines.append("licences stated by the installed packages:")
    named = [(d.metadata.get("Name"), d) for d in metadata.distributions()]
    for name, dist in sorted(((n, d) for n, d in named if n), key=lambda nd: normalise(nd[0])):
        lines.append(f"  {name} {dist.version}: {_licence(dist)}")
    return CheckResult("deps", ok, lines)

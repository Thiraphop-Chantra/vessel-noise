"""Checks registry and the dependency check (S0 criterion C1, SPEC AC8)."""

import vnoise.checks as checks
from vnoise.checks import CheckResult, deps


def _check(name: str, ok: bool, calls: list[str]):
    def run() -> CheckResult:
        calls.append(name)
        return CheckResult(name, ok, [f"{name} line"])

    return run


def test_find_denied_flags_automl_and_paid_clients():
    names = ["numpy", "AutoGluon.Tabular", "openai", "auto_sklearn", "google-cloud-storage"]
    assert deps.find_denied(names) == [
        "AutoGluon.Tabular",
        "openai",
        "auto_sklearn",
        "google-cloud-storage",
    ]


def test_find_denied_keeps_look_alike_names():
    # Open-source packages whose names merely resemble a denied entry stay allowed.
    assert deps.find_denied(["fsspec", "torch", "h2", "autogluonish", "openai-whisper"]) == []


def test_compare_installed_reports_version_mismatch_and_unlocked_package():
    locked = {"numpy": "2.5.5", "scipy": "1.18.1"}
    installed = {"numpy": "2.0.0", "scipy": "1.18.1", "stray_pkg": "0.1"}
    problems = deps.compare_installed(installed, locked)
    assert len(problems) == 2
    assert any("numpy" in p and "2.0.0" in p and "2.5.5" in p for p in problems)
    assert any("stray-pkg" in p for p in problems)


def test_locked_packages_parses_name_version_source(tmp_path):
    lock = tmp_path / "uv.lock"
    lock.write_text(
        "version = 1\n\n"
        '[[package]]\nname = "Foo_Bar"\nversion = "1.2.3"\n'
        'source = { registry = "https://pypi.org/simple" }\n\n'
        '[[package]]\nname = "proj"\nversion = "0.1.0"\nsource = { editable = "." }\n'
    )
    packages = deps.locked_packages(lock)
    assert packages["foo-bar"] == {
        "version": "1.2.3",
        "source": {"registry": "https://pypi.org/simple"},
    }
    assert packages["proj"]["source"] == {"editable": "."}


def test_source_problems_flags_non_pypi_sources():
    packages = {
        "numpy": {"version": "2.5.5", "source": {"registry": "https://pypi.org/simple"}},
        "vnoise": {"version": "0.1.0", "source": {"editable": "."}},
        "shady": {"version": "1.0", "source": {"git": "https://example.com/shady.git"}},
        "mirror": {"version": "1.0", "source": {"registry": "https://mirror.example/simple"}},
    }
    problems = deps.source_problems(packages, project="vnoise")
    assert len(problems) == 2
    assert any("shady" in p for p in problems)
    assert any("mirror" in p for p in problems)


def test_main_all_runs_every_registered_check_once(monkeypatch, capsys):
    calls: list[str] = []
    registry = {"b": _check("b", True, calls), "a": _check("a", True, calls)}
    monkeypatch.setattr(checks, "discover", lambda: registry)
    assert checks.main(["all"]) == 0
    assert calls == ["a", "b"]
    out = capsys.readouterr().out
    assert "a line" in out and "[PASS] a" in out and "[PASS] b" in out


def test_main_fails_when_any_check_fails(monkeypatch, capsys):
    calls: list[str] = []
    registry = {"a": _check("a", True, calls), "b": _check("b", False, calls)}
    monkeypatch.setattr(checks, "discover", lambda: registry)
    assert checks.main(["all"]) == 1
    assert calls == ["a", "b"]
    out = capsys.readouterr().out
    assert "[PASS] a" in out and "[FAIL] b" in out


def test_main_runs_only_the_named_checks(monkeypatch):
    calls: list[str] = []
    registry = {"a": _check("a", True, calls), "b": _check("b", False, calls)}
    monkeypatch.setattr(checks, "discover", lambda: registry)
    assert checks.main(["a"]) == 0
    assert calls == ["a"]


def test_main_reports_a_crashing_check_as_failed(monkeypatch, capsys):
    def boom() -> CheckResult:
        raise RuntimeError("boom")

    monkeypatch.setattr(checks, "discover", lambda: {"x": boom})
    assert checks.main(["x"]) == 1
    out = capsys.readouterr().out
    assert "boom" in out and "[FAIL] x" in out


def test_main_unknown_name_returns_2(monkeypatch, capsys):
    monkeypatch.setattr(checks, "discover", lambda: {"a": _check("a", True, [])})
    assert checks.main(["nope"]) == 2
    assert "nope" in capsys.readouterr().out


def test_main_without_arguments_returns_2(monkeypatch):
    monkeypatch.setattr(checks, "discover", lambda: {"a": _check("a", True, [])})
    assert checks.main([]) == 2


def test_discover_finds_modules_that_define_run():
    registry = checks.discover()
    assert "deps" in registry
    assert all(not name.startswith("_") for name in registry)
    assert list(registry) == sorted(registry)


def test_deps_passes_on_this_environment():
    result = deps.run()
    assert result.ok, "\n".join(result.lines)


def test_registry_has_s0_stage_checks():
    assert {"deps", "firewall", "s0"} <= set(checks.discover())

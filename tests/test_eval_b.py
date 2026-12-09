"""Set B in ``vnoise.eval`` and ``vnoise.baselines`` (stage S1b; SPEC I4; DECISIONS D-029).

Set-B variants (``configs/variants-b``) keep their frozen sets in ``data/processed/val-b``
with their own ``build.json`` and ``MANIFEST.sha256``. ``load_val`` and ``evaluate`` find
a set-B id there; without explicit sets, ``evaluate`` still scores the twelve set-A sets.
"""

import numpy as np
import pytest
import yaml
from conftest import require_path
from simconfig import config, fake_sources

from vnoise import baselines
from vnoise import eval as ev
from vnoise.io import checksums
from vnoise.sim import make_batch
from vnoise.sim import variants as registry

RELATIVE = {"alpha": [0.0, 1.0], "quantile": 0.05}


def _constant(X):
    return np.full(len(X), 0.25), np.full(len(X), 0.25)


@pytest.fixture()
def tiny(tmp_path, monkeypatch):
    """A tiny set A (v1-test) and set B (v7-test) built on fake sources in temp folders."""
    set_a, set_b = tmp_path / "variants", tmp_path / "variants-b"
    set_a.mkdir()
    set_b.mkdir()
    (set_a / "v1-test.yaml").write_text(yaml.safe_dump(config(id="v1-test"), sort_keys=False))
    b_data = config(
        id="v7-test", **{"channel.modes": {"relative": 1.0}, "channel.relative": dict(RELATIVE)}
    )
    (set_b / "v7-test.yaml").write_text(yaml.safe_dump(b_data, sort_keys=False))
    monkeypatch.setattr(registry, "VARIANTS_DIR", set_a)
    monkeypatch.setattr(registry, "VARIANTS_B_DIR", set_b)
    monkeypatch.setattr(ev, "VAL_B_ROOT", tmp_path / "val-b")
    sources = fake_sources()[0]

    def make(variant, n, split, seed, *, components=False):
        return make_batch(variant, n, split, seed, components=components, sources=sources)

    root_a = tmp_path / "val"
    ev.build_val_sets(["v1-test"], n=12, root=root_a, make=make, require_clean=False)
    record_b = ev.build_val_sets(
        ["v7-test"], n=12, root=ev.VAL_B_ROOT, make=make, require_clean=False
    )
    return root_a, ev.VAL_B_ROOT, record_b, make


def test_val_root_resolves_set_b(tiny):
    _, root_b, _, _ = tiny
    assert ev.val_root("v7-test") == root_b
    assert ev.val_root("v1-test") == ev.VAL_ROOT


def test_build_b_writes_manifest_and_build_record(tiny):
    _, root_b, record, _ = tiny
    files = sorted(p.relative_to(root_b).as_posix() for p in root_b.rglob("*") if p.is_file())
    assert files == ["MANIFEST.sha256", "build.json", "v7-test/period.npz", "v7-test/station.npz"]
    sums = checksums.parse_sums((root_b / "MANIFEST.sha256").read_text())
    assert all(status == "OK" for _, status in checksums.verify_sums(sums, root_b))
    assert {s["seed"] for s in record["sets"]} == {1_007_001, 1_007_002}
    assert record["variants"]["v7-test"]["config_sha256"] == registry.config_sha256("v7-test")


def test_load_val_reads_val_b_for_set_b_ids(tiny):
    _, _, _, make = tiny
    valset = ev.load_val("v7-test", "period")  # no root: the set-B folder
    fresh = make("v7-test", 12, "period", 1_007_001, components=True)
    assert np.array_equal(valset.X, fresh.X, equal_nan=True)
    assert np.array_equal(valset.y_share, fresh.y_share)
    assert valset.seed == 1_007_001


def test_evaluate_resolves_roots_per_set(tiny):
    table = ev.evaluate(_constant, sets=[("v7-test", "period"), ("v7-test", "station")], b=5)
    assert table[["variant", "split"]].values.tolist() == [
        ["v7-test", "period"], ["v7-test", "station"],
    ]  # fmt: skip
    assert bool((table["n"] == 12).all())
    by_station = ev.evaluate_by_station(_constant, sets=[("v7-test", "period")])
    assert int(by_station["n"].sum()) == 12


def test_default_evaluate_still_uses_set_a_only(tiny):
    require_path(ev.VAL_ROOT / "build.json")
    table = ev.evaluate(_constant, b=2)
    assert len(table) == 12
    assert "v7-test" not in set(table["variant"])


def test_set_b_report_title_and_rows(tiny, tmp_path):
    _, root_b, _, make = tiny
    table, details = baselines.run_baselines(
        root=root_b, make=make, b=5, fit_n=100, physics_variant="v7-test"
    )
    report = tmp_path / "s1b_baselines.md"
    baselines.write_report(
        report,
        table,
        details,
        root=root_b,
        title=baselines.REPORT_B_TITLE,
        command=baselines.REPORT_B_COMMAND,
        source=baselines.REPORT_B_SOURCE,
    )
    text = report.read_text()
    assert text.startswith("# S1b baselines on the set-B validation sets")
    assert "--report-b reports/s1b_baselines.md" in text and "`data/processed/val-b/`" in text
    assert text.count("| constant |") == 2 and text.count("| physics |") == 2


def test_baselines_command_prints_set_b_after_set_a(tiny, tmp_path, monkeypatch, capsys):
    root_a, _, _, make = tiny
    real_run = baselines.run_baselines

    def scaled_down(*, root=None):  # the real function on the tiny sets, few resamples
        return real_run(
            root=root_a if root is None else root,
            make=make,
            b=5,
            fit_n=100,
            physics_variant="v1-test",
        )

    monkeypatch.setattr(baselines, "run_baselines", scaled_down)
    report_b = tmp_path / "s1b_baselines.md"
    assert ev.main(["baselines", "--report-b", str(report_b)]) == 0
    out = capsys.readouterr().out
    assert out.index("v1-test") < out.index("set B") < out.index("v7-test")
    assert report_b.read_text().count("| constant |") == 2


def test_build_b_refuses_to_overwrite_frozen_sets(tiny, capsys):
    assert ev.main(["build-b"]) == 1
    assert "already frozen" in capsys.readouterr().out

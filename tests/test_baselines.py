"""Constant and excess-energy baselines (S1 task 5, criterion C8)."""

import numpy as np
import pytest
import yaml
from simconfig import MIXED, config, fake_sources

from vnoise import baselines
from vnoise import eval as ev
from vnoise.sim import Batch, make_batch
from vnoise.sim import variants as registry


def _db(energy):
    return 10.0 * np.log10(energy)


def test_flat_window_has_zero_excess():
    levels = np.tile(np.linspace(1e6, 1e8, 25), (2, 15, 1))
    for q in baselines.PHYSICS_Q_GRID:
        assert np.all(baselines.excess_energy_share(_db(levels), q) == 0.0)


def test_known_addition_is_recovered_with_minimum():
    background = np.tile(np.linspace(1e6, 1e8, 25), (15, 1))
    added = np.zeros((15, 25))
    added[4:7, 3:9] = 5e7
    mixture = background + added
    expected = added.sum() / mixture.sum()
    share = baselines.excess_energy_share(_db(mixture)[None], 0.0)
    assert share.shape == (1,)
    assert abs(share[0] - expected) <= 1e-12


def test_nan_cells_and_empty_bands_are_ignored():
    rng = np.random.default_rng(2)
    energy = 10.0 ** rng.uniform(6, 8, size=(3, 15, 25))
    levels = _db(energy)
    levels[:, :, 24] = np.nan  # a band missing in every minute
    levels[0, 5, :] = np.nan  # a missing minute
    levels[1, 2, 3] = np.nan
    share = baselines.excess_energy_share(levels, 0.2)
    assert np.all(np.isfinite(share))
    trimmed = baselines.excess_energy_share(levels[:, :, :24], 0.2)
    np.testing.assert_allclose(share, trimmed, rtol=1e-12)


def test_window_without_observed_cells_predicts_zero():
    share = baselines.excess_energy_share(np.full((1, 15, 25), np.nan), 0.1)
    assert share.tolist() == [0.0]


def test_output_in_unit_interval():
    rng = np.random.default_rng(5)
    share = baselines.excess_energy_share(rng.uniform(40, 120, size=(200, 15, 25)), 0.3)
    assert np.all((share >= 0.0) & (share <= 1.0))


def _stub_make(values):
    def make(variant, n, split, seed, components=False):
        y = np.resize(np.asarray(values, dtype=float), n)
        X = np.full((n, 15, 25), 60.0, dtype=np.float32)
        return Batch(X=X, y_share=y, y_added=(y > 0).astype(np.int8), meta=None)

    return make


def test_constant_is_train_mean():
    value = baselines.constant_share("v1-any", n=4, make=_stub_make([0.0, 0.2, 0.4, 0.6]))
    assert value == pytest.approx(0.3, abs=1e-15)


def test_fit_physics_q_returns_the_grid_minimum(monkeypatch):
    scores = {0.0: 0.4, 0.1: 0.2, 0.2: 0.25, 0.3: 0.3, 0.5: 0.6}
    monkeypatch.setattr(baselines, "excess_energy_share", lambda X, q: np.full(len(X), scores[q]))
    best, table = baselines.fit_physics_q("v1-any", n=6, make=_stub_make([0.2]))
    assert best == 0.1
    assert set(table) == set(baselines.PHYSICS_Q_GRID)
    assert table[0.1] == pytest.approx(0.0, abs=1e-15)


@pytest.fixture()
def tiny(tmp_path, monkeypatch):
    registry_dir = tmp_path / "variants"
    registry_dir.mkdir()
    for name, changes in (("v1-test", {}), ("v6-test", MIXED)):
        (registry_dir / f"{name}.yaml").write_text(
            yaml.safe_dump(config(id=name, **changes), sort_keys=False)
        )
    monkeypatch.setattr(registry, "VARIANTS_DIR", registry_dir)
    sources = fake_sources()[0]

    def make(variant, n, split, seed, *, components=False):
        return make_batch(variant, n, split, seed, components=components, sources=sources)

    root = tmp_path / "val"
    ev.build_val_sets(n=16, root=root, make=make, require_clean=False)
    return root, make


def test_run_baselines_scores_every_set(tiny, tmp_path):
    root, make = tiny
    table, details = baselines.run_baselines(
        root=root, make=make, b=20, fit_n=200, physics_variant="v6-test"
    )
    assert sorted(set(table["baseline"])) == ["constant", "physics"]
    assert len(table) == 8  # 2 baselines x 2 variants x 2 splits
    assert (table.loc[table["baseline"] == "constant", "auc"] == 0.5).all()
    assert set(details["constants"]) == {"v1-test", "v6-test"}
    assert details["physics_q"] in baselines.PHYSICS_Q_GRID
    report = tmp_path / "report.md"
    baselines.write_report(report, table, details, root=root)
    text = report.read_text()
    assert text.count("| constant |") == 4 and text.count("| physics |") == 4
    assert "./run python -m vnoise.eval baselines" in text


def test_report_has_per_station_rows(tiny, tmp_path):
    root, make = tiny
    table, details = baselines.run_baselines(
        root=root, make=make, b=10, fit_n=100, physics_variant="v6-test"
    )
    by_station = details["by_station"]
    assert set(by_station.columns) >= {"variant", "split", "site_id", "n", "constant", "physics"}
    report = tmp_path / "report.md"
    baselines.write_report(report, table, details, root=root)
    text = report.read_text()
    assert "## Per station" in text
    section = text.split("## Per station", 1)[1].split("\n## ", 1)[0]
    rows = [
        line for line in section.splitlines() if line.startswith("| v") and "variant" not in line
    ]
    assert len(rows) == len(by_station)

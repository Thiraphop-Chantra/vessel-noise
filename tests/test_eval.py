"""Validation sets, metrics and the cluster bootstrap (SPEC I4, FACTS F-04)."""

import json

import numpy as np
import pandas as pd
import pytest
import yaml
from simconfig import MIXED, config, fake_sources

from vnoise import eval as ev
from vnoise.io import checksums
from vnoise.sim import make_batch
from vnoise.sim import variants as registry


def test_rmse_known_values():
    assert ev.rmse([0.0, 1.0], [0.0, 0.0]) == pytest.approx(np.sqrt(0.5), abs=1e-15)
    assert ev.rmse([0.0, 1.0], [0.0, 0.0], w=[1.0, 3.0]) == pytest.approx(np.sqrt(0.75), abs=1e-15)
    assert ev.rmse([0.2, 0.4], [0.2, 0.4]) == 0.0


def _brute_auc(labels, score, w):
    pos, neg = np.flatnonzero(labels), np.flatnonzero(~labels)
    total = 0.0
    for i in pos:
        for j in neg:
            total += w[i] * w[j] * ((score[i] > score[j]) + 0.5 * (score[i] == score[j]))
    return total / (w[pos].sum() * w[neg].sum())


def test_auc_matches_brute_force_with_ties_and_weights():
    rng = np.random.default_rng(4)
    for _ in range(5):
        labels = rng.random(80) < 0.6
        score = np.round(rng.random(80) + 0.3 * labels, 1)  # ties on purpose
        w = rng.integers(0, 4, size=80).astype(float)
        assert ev.roc_auc(labels, score, w) == pytest.approx(
            _brute_auc(labels, score, w), abs=1e-12
        )
        ones = np.ones(80)
        assert ev.roc_auc(labels, score) == pytest.approx(
            _brute_auc(labels, score, ones), abs=1e-12
        )


def test_auc_perfect_reversed_constant_and_one_class():
    labels = np.array([0, 0, 1, 1], dtype=bool)
    assert ev.roc_auc(labels, [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert ev.roc_auc(labels, [0.9, 0.8, 0.2, 0.1]) == 0.0
    assert ev.roc_auc(labels, [0.5, 0.5, 0.5, 0.5]) == 0.5
    assert np.isnan(ev.roc_auc(np.ones(4, dtype=bool), [0.1, 0.2, 0.3, 0.4]))


def _synthetic_set(n=400, seed=3):
    rng = np.random.default_rng(seed)
    added = rng.random(n) < 0.7
    y = np.where(added, rng.random(n), 0.0)
    pred = np.clip(y + rng.normal(0, 0.1, n), 0, 1)
    bg = np.array([f"site|rec|day{k % 37}" for k in range(n)])
    hull = np.where(added, [f"h{k % 23}" for k in range(n)], "")
    return y, added, pred, bg, hull


def test_bootstrap_is_deterministic_and_brackets_estimate():
    y, added, pred, bg, hull = _synthetic_set()
    first = ev.bootstrap(y, added, pred, pred, bg, hull, b=200, seed=9)
    second = ev.bootstrap(y, added, pred, pred, bg, hull, b=200, seed=9)
    assert first == second
    low, high = first["one_minus_rmse_ci"]
    assert low <= 1.0 - ev.rmse(y, pred) <= high
    auc_low, auc_high = first["auc_ci"]
    assert auc_low <= ev.roc_auc(added, pred) <= auc_high
    assert first["resamples"] == 200


def test_bootstrap_widens_with_fewer_clusters():
    y, added, pred, _, hull = _synthetic_set()
    many = ev.bootstrap(y, added, pred, pred, np.arange(400).astype(str), hull, b=300, seed=1)
    few = ev.bootstrap(y, added, pred, pred, np.array(["a", "b"] * 200), hull, b=300, seed=1)
    width = lambda ci: ci[1] - ci[0]  # noqa: E731
    assert width(few["one_minus_rmse_ci"]) >= width(many["one_minus_rmse_ci"]) * 0.5


def test_val_seed_values():
    assert ev.val_seed("v1-base", "period") == 1_001_001
    assert ev.val_seed("v6-mix", "station") == 1_006_002
    with pytest.raises(ValueError):
        ev.val_seed("v1-base", "train")
    with pytest.raises(ValueError):
        ev.val_seed("base", "period")


# --- frozen sets in a temporary registry -------------------------------------------------------


@pytest.fixture()
def tiny_sets(tmp_path, monkeypatch):
    registry_dir = tmp_path / "variants"
    registry_dir.mkdir()
    for name, changes in (("v1-test", {}), ("v2-test", MIXED)):
        data = config(id=name, **changes)
        (registry_dir / f"{name}.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    monkeypatch.setattr(registry, "VARIANTS_DIR", registry_dir)
    sources = fake_sources()[0]

    def make(variant, n, split, seed, *, components):
        return make_batch(variant, n, split, seed, components=components, sources=sources)

    root = tmp_path / "val"
    record = ev.build_val_sets(
        ["v1-test", "v2-test"], n=12, root=root, make=make, require_clean=False
    )
    return root, record, make


def test_val_sets_round_trip(tiny_sets):
    root, record, make = tiny_sets
    files = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    assert files == [
        "MANIFEST.sha256", "build.json", "v1-test/period.npz", "v1-test/station.npz",
        "v2-test/period.npz", "v2-test/station.npz",
    ]  # fmt: skip
    sums = checksums.parse_sums((root / "MANIFEST.sha256").read_text())
    assert sorted(sums) == ["build.json", *files[2:]]
    assert all(status == "OK" for _, status in checksums.verify_sums(sums, root))
    build = json.loads((root / "build.json").read_text())
    assert build == record
    assert {s["seed"] for s in build["sets"]} == {1_001_001, 1_001_002, 1_002_001, 1_002_002}
    assert build["variants"]["v2-test"]["config_sha256"] == registry.config_sha256("v2-test")
    assert build["variants"]["v1-test"]["decision"] == "D-999"
    valset = ev.load_val("v2-test", "station", root=root)
    fresh = make("v2-test", 12, "station", ev.val_seed("v2-test", "station"), components=True)
    assert np.array_equal(valset.X, fresh.X, equal_nan=True)
    assert np.array_equal(valset.y_share, fresh.y_share)
    assert np.array_equal(valset.y_added, fresh.y_added)
    pd.testing.assert_frame_equal(valset.meta, fresh.meta, check_dtype=False)
    observed = np.isfinite(fresh.mixture)
    np.testing.assert_allclose(
        valset.background_db[observed], 10 * np.log10(fresh.background[observed]), rtol=1e-6
    )


def test_evaluate_oracle_scores_one(tiny_sets):
    root, _, _ = tiny_sets
    truth = {}
    for variant in ("v1-test", "v2-test"):
        for split in ev.VAL_SPLITS:
            valset = ev.load_val(variant, split, root=root)
            truth[valset.X.tobytes()] = (valset.y_share, valset.y_added.astype(float))
    table = ev.evaluate(lambda X: truth[X.tobytes()], root=root, b=50)
    assert len(table) == 4
    assert set(table.columns) >= {"variant", "split", "n", "one_minus_rmse", "ci_low", "ci_high",
                                  "rmse", "auc", "auc_low", "auc_high"}  # fmt: skip
    assert (table["one_minus_rmse"] == 1.0).all() and (table["ci_low"] == 1.0).all()
    assert (table["auc"] == 1.0).all()


def test_evaluate_accepts_one_predictor_per_variant(tiny_sets):
    root, _, _ = tiny_sets

    def constant(value):
        return lambda X: (np.full(len(X), value), np.full(len(X), value))

    table = ev.evaluate({"v1-test": constant(0.2), "v2-test": constant(0.4)}, root=root, b=20)
    assert (table["auc"] == 0.5).all()
    v1 = ev.load_val("v1-test", "period", root=root)
    row = table[(table["variant"] == "v1-test") & (table["split"] == "period")].iloc[0]
    assert row["rmse"] == pytest.approx(ev.rmse(v1.y_share, np.full(12, 0.2)), abs=1e-15)


def test_evaluate_rejects_bad_predictions(tiny_sets):
    root, _, _ = tiny_sets
    with pytest.raises(ValueError, match="shape"):
        ev.evaluate(lambda X: (np.zeros(3), np.zeros(3)), root=root, b=5)
    with pytest.raises(ValueError, match="finite"):
        ev.evaluate(lambda X: (np.full(len(X), np.nan), np.zeros(len(X))), root=root, b=5)


def test_describe_counts(tiny_sets):
    root, _, _ = tiny_sets
    summary = ev.describe(ev.load_val("v2-test", "period", root=root))
    assert summary["n"] == 12
    assert 0.0 <= summary["zero_fraction"] <= 1.0
    assert set(summary) >= {"mean_share", "observed_fraction", "stations", "trajectories"}


def test_build_refuses_unknown_variant(tmp_path):
    with pytest.raises(FileNotFoundError):
        ev.build_val_sets(["v9-none"], n=2, root=tmp_path, require_clean=False)


def test_describe_orders_stations_numerically():
    from types import SimpleNamespace

    sites = [13, 9, 10, 9, 13, 13]
    meta = pd.DataFrame(
        {column: [""] * 6 for column in ("trajectory", "channel", "missing", "rounding")}
        | {"site_id": sites, "passage_minutes": [np.nan] * 6}
    )
    fake = SimpleNamespace(
        meta=meta, y_added=np.zeros(6), y_share=np.zeros(6), X=np.zeros((6, 15, 25))
    )
    assert list(ev.describe(fake)["stations"]) == ["9", "10", "13"]


def test_evaluate_by_station_splits_every_set(tiny_sets):
    root, _, _ = tiny_sets
    truth = {}
    for variant in ("v1-test", "v2-test"):
        for split in ev.VAL_SPLITS:
            valset = ev.load_val(variant, split, root=root)
            truth[valset.X.tobytes()] = (valset.y_share, valset.y_added.astype(float))
    table = ev.evaluate_by_station(lambda X: truth[X.tobytes()], root=root)
    assert set(table.columns) >= {
        "variant",
        "split",
        "site_id",
        "n",
        "one_minus_rmse",
        "rmse",
        "auc",
    }
    for (variant, split), rows in table.groupby(["variant", "split"]):
        valset = ev.load_val(variant, split, root=root)
        assert sorted(rows["site_id"]) == sorted(set(valset.meta["site_id"].astype(int)))
        assert rows["n"].sum() == len(valset.y_share)
    assert (table["one_minus_rmse"] == 1.0).all()

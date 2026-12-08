"""Mixture simulator ``make_batch`` (S1 criterion C2, SPEC I3, FACTS F-02, F-11, F-12, F-28).

Exactness is checked on small in-memory sources (``simconfig.fake_sources``); the
integration with the real stores (I1, I2) and the split pools runs on real data.
"""

import hashlib
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT, require_path
from simconfig import MIXED, config, fake_sources

from vnoise import splits
from vnoise.io import paths, sa, vtuad
from vnoise.sim import Batch, make_batch
from vnoise.sim.variants import parse_variant

META_COLUMNS = {
    "window", "variant", "split", "seed", "index_row", "site_id", "recorder", "t0_ms",
    "bg_cluster", "min_valid", "weighting", "missing", "n_observed_cells", "added", "clip_id",
    "hull_id", "label", "trajectory", "stretch", "reversed", "start_minute", "passage_minutes",
    "cpa_offset_min", "tau_min", "channel", "prior", "share_target", "share", "rounding",
}  # fmt: skip


def _variant(**changes):
    return parse_variant(config(**changes), source="test")


@pytest.fixture(scope="module")
def fake():
    return fake_sources()


@pytest.fixture(scope="module")
def mixed():
    return _variant(**MIXED)


def _batch(variant, n, seed, fake, **kw):
    return make_batch(variant, n, "train", seed, sources=fake[0], **kw)


# --- C2 -----------------------------------------------------------------------------------------


def test_mixture_energy_is_background_plus_addition(mixed, fake):  # C2
    b = _batch(mixed, 64, 7, fake, components=True)
    observed = np.isfinite(b.mixture)
    assert observed.any()
    relative = np.abs(b.mixture - (b.background + b.added))[observed] / b.mixture[observed]
    assert relative.max() <= 1e-9
    # the background is the store's dB values in linear units, unchanged
    _, table = fake
    store = np.stack([table[int(row)] for row in b.meta["index_row"]]).astype(np.float64)
    np.testing.assert_allclose(b.background[observed], 10.0 ** (store[observed] / 10.0), rtol=1e-12)


def test_same_seed_same_arrays(mixed, fake):  # C2
    first, second = _batch(mixed, 50, 11, fake), _batch(mixed, 50, 11, fake)
    assert np.array_equal(first.X, second.X, equal_nan=True)
    assert np.array_equal(first.y_share, second.y_share)
    assert np.array_equal(first.y_added, second.y_added)
    pd.testing.assert_frame_equal(first.meta, second.meta)


def test_different_seed_gives_different_windows(mixed, fake):
    assert not np.array_equal(
        _batch(mixed, 20, 1, fake).X, _batch(mixed, 20, 2, fake).X, equal_nan=True
    )


def test_shape_and_share_range(mixed, fake):  # C2
    b = _batch(mixed, 80, 3, fake)
    assert b.X.shape == (80, 15, 25) and b.X.dtype == np.float32
    assert b.y_share.shape == (80,) and b.y_share.dtype == np.float64
    assert np.all((b.y_share >= 0.0) & (b.y_share <= 1.0))
    assert set(np.unique(b.y_added)) <= {0, 1} and b.y_added.dtype == np.int8
    assert np.array_equal(b.y_share > 0, b.y_added == 1)


def test_batch_unpacks_as_the_contract_tuple(mixed, fake):
    X, y_share, y_added, meta = _batch(mixed, 5, 3, fake)
    assert X.shape == (5, 15, 25) and len(y_share) == len(y_added) == len(meta) == 5
    assert isinstance(_batch(mixed, 1, 3, fake), Batch)


def test_meta_has_the_documented_columns(mixed, fake):
    meta = _batch(mixed, 30, 4, fake).meta
    assert set(meta.columns) == META_COLUMNS
    assert meta["window"].tolist() == list(range(30))


def test_empty_batch(mixed, fake):
    b = _batch(mixed, 0, 4, fake)
    assert b.X.shape == (0, 15, 25) and b.y_share.shape == (0,) and len(b.meta) == 0


# --- target and labels ---------------------------------------------------------------------------


def test_share_equals_target_before_rounding(mixed, fake):
    b = _batch(mixed, 120, 5, fake)
    added = b.meta["added"].to_numpy()
    assert added.any() and (~added).any()
    np.testing.assert_allclose(b.y_share[added], b.meta["share_target"][added], rtol=0, atol=1e-12)


def test_zero_windows_are_exactly_zero(mixed, fake):
    b = _batch(mixed, 120, 6, fake, components=True)
    empty = ~b.meta["added"].to_numpy()
    assert empty.any()
    assert np.all(b.y_share[empty] == 0.0)
    assert not np.nan_to_num(b.added[empty]).any()


def test_zero_probability_is_respected(fake):
    shares = _batch(_variant(**{"energy.zero_prob": 0.5}), 400, 8, fake).y_added
    assert 0.4 < 1.0 - shares.mean() < 0.6


def test_logit_snr_prior_maps_snr_to_share(fake):
    v = _variant(**{"energy.share_prior": {"logit_snr": 1.0}, "energy.logit_snr_db": [10.0, 10.0]})
    b = _batch(v, 40, 9, fake)
    added = b.y_added == 1
    np.testing.assert_allclose(b.y_share[added], 1.0 / (1.0 + 10.0**-1.0), atol=1e-12)


# --- determinism ---------------------------------------------------------------------------------


def test_prefix_stability(mixed, fake):
    short, long = _batch(mixed, 10, 12, fake), _batch(mixed, 40, 12, fake)
    assert np.array_equal(short.X, long.X[:10], equal_nan=True)
    assert np.array_equal(short.y_share, long.y_share[:10])
    pd.testing.assert_frame_equal(short.meta, long.meta.iloc[:10].reset_index(drop=True))


_DIGEST_SCRIPT = """
import hashlib, sys
sys.path.insert(0, {tests!r})
from simconfig import MIXED, config, fake_sources
from vnoise.sim import make_batch
from vnoise.sim.variants import parse_variant
spec = parse_variant(config(**MIXED), source="t")
b = make_batch(spec, 40, "train", 21, sources=fake_sources()[0])
print(hashlib.sha256(b.X.tobytes() + b.y_share.tobytes()).hexdigest())
"""


def test_same_seed_across_processes(mixed, fake):
    b = _batch(mixed, 40, 21, fake)
    here = hashlib.sha256(b.X.tobytes() + b.y_share.tobytes()).hexdigest()
    env = dict(os.environ, PYTHONHASHSEED="123")
    script = _DIGEST_SCRIPT.format(tests=str(ROOT / "tests"))
    out = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == here


# --- missing cells, grid, weighting --------------------------------------------------------------


def test_missing_cells_are_nan_and_excluded(fake):
    v = _variant(**{"missing.synthetic_prob": 1.0})
    b = _batch(v, 60, 13, fake, components=True)
    observed = np.isfinite(b.mixture)
    assert np.array_equal(np.isfinite(b.X), observed)
    assert (b.meta["missing"] != "natural").any()
    assert np.array_equal(b.meta["n_observed_cells"].to_numpy(), observed.sum(axis=(1, 2)))
    assert (observed.mean(axis=(1, 2)) >= 0.5).all()
    added = np.where(observed, b.added, 0.0).sum(axis=(1, 2))
    total = np.where(observed, b.mixture, 0.0).sum(axis=(1, 2))
    np.testing.assert_allclose(b.y_share, added / total, rtol=1e-12, atol=0)


def test_natural_missing_minutes_stay_missing(fake):
    b = _batch(_variant(**{"background.min_valid_minutes": {12: 1.0}}), 90, 14, fake)
    third = b.meta["site_id"].to_numpy() == 3
    assert third.any()
    assert np.isnan(b.X[third][:, [0, 7, 14], :]).all()


def test_added_window_always_has_observed_energy(fake):
    v = _variant(**{
        "missing.synthetic_prob": 1.0,
        "missing.patterns": {"minutes": 1.0},
        "missing.minutes_dropped": [7, 7],
        "trajectory.modes": {"native": 1.0},
        "energy.zero_prob": 0.0,
    })  # fmt: skip
    b = _batch(v, 100, 15, fake, components=True)
    observed = np.isfinite(b.mixture)
    assert np.all(np.where(observed, b.added, 0.0).sum(axis=(1, 2)) > 0.0)
    assert np.all(b.y_share > 0.0) and np.all(np.isfinite(b.X[observed]))


def test_value_grid_independent_of_label(fake):
    def on_grid(b):
        tenths = b.X.astype(np.float64) * 10.0
        close = np.abs(tenths - np.round(tenths)) < 1e-3
        observed = np.isfinite(b.X)
        added = b.y_added == 1
        return (close & observed)[added].sum() / observed[added].sum(), (close & observed)[
            ~added
        ].sum() / observed[~added].sum()

    grid = _batch(_variant(**{"energy.zero_prob": 0.5}), 120, 16, fake)
    assert on_grid(grid) == (1.0, 1.0)
    dither = _variant(**{"energy.zero_prob": 0.5, "rounding.modes": {"dither_0.1": 1.0}})
    with_added, without = on_grid(_batch(dither, 120, 16, fake))
    assert abs(with_added - without) < 0.05


def test_station_weighting_skips_empty_stations(fake):
    v = _variant(**{"background.min_valid_minutes": {15: 1.0}})
    b = _batch(v, 90, 17, fake)
    assert set(b.meta["site_id"]) == {1, 2}  # station 3 has no window with 15 valid minutes
    balanced = b.meta["site_id"].value_counts(normalize=True)
    assert balanced.min() > 0.3


def test_anchor_weighting_follows_the_pool(fake):
    v = _variant(**{"background.weighting": {"anchor": 1.0}})
    sites = _batch(v, 300, 18, fake).meta["site_id"].value_counts(normalize=True)
    assert set(sites.index) == {1, 2, 3} and sites.min() > 0.2


# --- real stores ---------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def real():
    require_path(paths.SA_BG / "windows_index.parquet")
    require_path(paths.VTUAD_BANK / "bank_index.parquet")
    return _variant(**MIXED)


def test_real_background_matches_store(real):
    b = make_batch(real, 32, "station", 5, components=True)
    index = sa.load_windows_index()
    store = sa.load_windows(index.iloc[b.meta["index_row"].to_numpy()], valid_only=True)
    observed = np.isfinite(b.mixture)
    expected = 10.0 ** (store.astype(np.float64)[observed] / 10.0)
    assert np.max(np.abs(b.background[observed] - expected) / expected) <= 1e-9
    relative = np.abs(b.mixture - (b.background + b.added))[observed] / b.mixture[observed]
    assert relative.max() <= 1e-9


def test_no_sentinel_values_reach_the_output(real):
    b = make_batch(real, 200, "train", 6)
    assert np.nanmin(b.X) > -100.0  # the archive's sentinel rows read -156.5 dB


def test_split_pools_respected(real):
    roles = splits.clip_roles(vtuad.load_bank_index())
    bank = vtuad.load_bank_index()
    train_hulls = set(bank["hull_id"][roles == "train"])
    val_hulls = set(bank["hull_id"][roles == "val"])
    batches = {
        split: make_batch(real, 120, split, 7).meta for split in ("train", "period", "station")
    }
    for split, meta in batches.items():
        pool = set(splits.background_anchors(split)["index_row"])
        assert set(meta["index_row"]) <= pool, split
        hulls = train_hulls if split == "train" else val_hulls
        assert set(meta.loc[meta["added"], "hull_id"]) <= hulls, split
    assert not set(batches["train"]["site_id"]) & set(splits.HELD_OUT_SITES)
    assert not set(batches["period"]["site_id"]) & set(splits.HELD_OUT_SITES)
    assert set(batches["station"]["site_id"]) <= set(splits.HELD_OUT_SITES)


def test_missing_label_names_a_pattern_only_when_it_removed_cells(fake):
    v = _variant(**{
        "missing.synthetic_prob": 1.0,
        "missing.patterns": {"minutes": 1.0},
        "missing.minutes_dropped": [1, 1],
        "background.min_valid_minutes": {12: 1.0},
    })  # fmt: skip
    b = _batch(v, 600, 19, fake)
    natural = np.where(
        b.meta["site_id"].to_numpy() == 3, 300, 375
    )  # station 3: minutes 0, 7, 14 absent
    cells = b.meta["n_observed_cells"].to_numpy()
    synthetic = (b.meta["missing"] != "natural").to_numpy()
    assert synthetic.any() and (~synthetic).any()
    assert np.all(cells[synthetic] < natural[synthetic])
    assert np.all(cells[~synthetic] == natural[~synthetic])


def test_output_levels_follow_the_mixture(fake):  # C2 on X itself
    v = _variant(**{
        "rounding.modes": {"grid_0.1": 1.0, "dither_0.1": 1.0},
        "missing.synthetic_prob": 0.5,
    })  # fmt: skip
    b = _batch(v, 200, 20, fake, components=True)
    _, table = fake
    store = np.stack([table[int(row)] for row in b.meta["index_row"]]).astype(np.float64)
    observed = np.isfinite(b.X)
    assert np.all(np.isfinite(store[observed]))  # X is observed only where the store has a value
    # the mixture rebuilt from the store's values and the added energy, independently of b.mixture
    expected = 10.0 * np.log10(10.0 ** (store / 10.0) + np.nan_to_num(b.added))
    grid = (b.meta["rounding"] == "grid_0.1").to_numpy()[:, None, None]
    assert grid.any() and (~grid).any()
    on_grid = observed & grid
    assert np.array_equal(b.X[on_grid], np.round(expected[on_grid], 1).astype(np.float32))
    dithered = observed & ~grid
    assert np.max(np.abs(b.X[dithered] - expected[dithered])) <= 0.05 + 1e-4
    removed = (np.isfinite(store) & ~observed).any(axis=(1, 2))
    assert np.all(b.meta["missing"].to_numpy()[removed] != "natural")


def test_window_layout_is_independent_of_the_label(fake):
    b = _batch(_variant(**{**MIXED, "energy.zero_prob": 0.5}), 2000, 21, fake)
    added = b.y_added == 1
    assert 0.4 < added.mean() < 0.6
    for column in ("missing", "site_id", "rounding", "min_valid", "weighting"):
        values = b.meta[column].to_numpy()
        for value in set(values):
            gap = abs((values[added] == value).mean() - (values[~added] == value).mean())
            assert gap < 0.08, (column, value, gap)
    cells = b.meta["n_observed_cells"].to_numpy()
    assert abs(cells[added].mean() / cells[~added].mean() - 1.0) < 0.02


def test_natural_gaps_are_exactly_the_store_gaps(real):
    v = _variant(
        **{"background.min_valid_minutes": {8: 1.0}, "background.weighting": {"anchor": 1.0}}
    )
    b = make_batch(v, 3000, "train", 8)
    index = sa.load_windows_index()
    valid = index["n_valid_minutes"].to_numpy()[b.meta["index_row"].to_numpy()]
    # a minute holds observed cells only when the store has a QC-passing row there
    assert np.array_equal(b.meta["n_observed_cells"].to_numpy(), 25 * valid.astype(np.int64))
    present = index["n_present_minutes"].to_numpy()[b.meta["index_row"].to_numpy()]
    assert (present > valid).any()  # the sample does contain rows that fail QC

"""Validation splits (S1 criterion C3, SPEC AC6, FACTS F-09).

Synthetic tests pin the role rules; tests on the real stores pin the three C3
guarantees: no hull in both train and validation, no held-out station in train,
and held-out periods that never overlap train.
"""

import numpy as np
import pandas as pd
import pytest
from conftest import require_path

from vnoise import splits
from vnoise.io import paths, sa, vtuad

HOUR_MS = 3_600_000
DAY_MS = 86_400_000
WINDOW_MS = 15 * 60_000
T_START = np.datetime64("2024-01-01T00:00:00", "ms")


def _index(site_id: int, days: int, *, recorder: str = "rec-a", step_hours: int = 1, start=T_START):
    t0 = start + np.arange(0, days * 24, step_hours) * np.timedelta64(HOUR_MS, "ms")
    return pd.DataFrame({"site_id": np.int16(site_id), "recorder": recorder, "t0": t0})


def _day_in_site(frame: pd.DataFrame) -> np.ndarray:
    t_ms = frame["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    return t_ms // DAY_MS - (t_ms // DAY_MS).min()


# --- synthetic: role rules ---------------------------------------------------------------------


def test_roles_follow_calendar_blocks():
    index = _index(1, 70)  # ten 7-day blocks
    roles = splits.window_roles(index)
    blocks = _day_in_site(index) // 7
    held_blocks = sorted(set(blocks[roles == "period"]))
    assert len(held_blocks) == 2  # max(1, round(0.2 * 10))
    for block in range(10):
        values = set(roles[blocks == block])
        assert values <= ({"period", "guard"} if block in held_blocks else {"train", "guard"})


def test_guard_days_surround_held_out_blocks():
    index = _index(1, 70)
    roles = splits.window_roles(index)
    day = _day_in_site(index)
    block, day_in_block = day // 7, day % 7
    held = set(block[roles == "period"])
    in_held = np.isin(block, list(held))
    assert set(roles[in_held & ((day_in_block == 0) | (day_in_block == 6))]) == {"guard"}
    middle = in_held & (day_in_block >= 1) & (day_in_block <= 5)
    hour = (index["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64) % DAY_MS) // HOUR_MS
    # anchors at 23:00 on day 5 reach into the guard day only if the window crosses midnight
    assert set(roles[middle & (hour < 23)]) == {"period"}


def test_window_crossing_into_held_out_block_is_guard():
    index = _index(1, 70, step_hours=1)
    late = index.copy()
    late["t0"] = late["t0"] + np.timedelta64(50 * 60_000, "ms")  # anchors at hh:50
    roles = splits.window_roles(late)
    day = _day_in_site(late)
    block, day_in_block = day // 7, day % 7
    held = set(block[roles == "period"])
    hour = (late["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64) % DAY_MS) // HOUR_MS
    before_held = np.isin(block + 1, list(held)) & (day_in_block == 6) & (hour == 23)
    assert before_held.any()
    assert set(roles[before_held]) == {"guard"}  # 23:50 + 14.5 min reaches day 0 of a held block


def test_held_out_sites_are_station_role():
    index = pd.concat([_index(9, 30), _index(10, 30), _index(13, 30), _index(2, 30)])
    roles = splits.window_roles(index)
    held = index["site_id"].isin(splits.HELD_OUT_SITES).to_numpy()
    assert set(roles[held]) == {"station"}
    assert "station" not in set(roles[~held])


def test_sites_with_fewer_than_three_blocks_keep_everything_in_train():
    roles = splits.window_roles(_index(3, 13))  # two blocks
    assert set(roles) == {"train"}


def test_roles_are_deterministic_and_independent_of_row_order():
    index = pd.concat([_index(1, 70), _index(2, 40, recorder="rec-b"), _index(9, 10)])
    index = index.reset_index(drop=True)
    first = splits.window_roles(index)
    shuffled = index.sample(frac=1.0, random_state=1)
    again = splits.window_roles(shuffled)
    assert np.array_equal(first, splits.window_roles(index))
    assert np.array_equal(first[shuffled.index.to_numpy()], again)


def test_held_out_weeks_cover_every_recorder_of_a_site():
    # two recorders at one site on alternating days share the site's calendar blocks
    a = _index(5, 70, recorder="rec-a", step_hours=48)
    b = _index(5, 70, recorder="rec-b", step_hours=48, start=T_START + np.timedelta64(DAY_MS, "ms"))
    index = pd.concat([a, b]).reset_index(drop=True)
    roles = splits.window_roles(index)
    block = _day_in_site(index) // 7
    for value in set(block[roles == "period"]):
        assert set(index["recorder"][(block == value) & (roles == "period")]) == {"rec-a", "rec-b"}


# --- synthetic: hull roles ---------------------------------------------------------------------


def _bank(rows):
    frame = pd.DataFrame(rows, columns=["clip_id", "label", "hull_id", "kind"])
    frame["hull_id"] = frame["hull_id"].astype("str")
    return frame


def test_hull_roles_never_split_a_hull_and_keep_a_train_hull_per_label():
    rows = [(f"c{i}", "tug", f"h{i % 8}", "vessel") for i in range(40)]
    rows += [("d0", "dredger", "hd", "vessel"), ("d1", "dredger", "hd", "vessel")]
    rows += [("b0", "background", None, "background")]
    bank = _bank(rows)
    roles = splits.clip_roles(bank)
    assert roles[bank["kind"] == "background"].tolist() == ["unused"]
    for _, group in bank[bank["kind"] == "vessel"].groupby("hull_id"):
        assert roles[group.index].nunique() == 1
    tug = bank["label"] == "tug"
    assert (roles[tug] == "val").any() and (roles[tug] == "train").any()
    assert set(roles[bank["label"] == "dredger"]) == {"train"}


def test_vessel_clip_without_hull_is_rejected():
    bank = _bank([("c0", "tug", None, "vessel"), ("c1", "tug", "h1", "vessel")])
    with pytest.raises(ValueError, match="hull"):
        splits.clip_roles(bank)


# --- real data: C3 -----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def bank():
    require_path(paths.VTUAD_BANK / "bank_index.parquet")
    return vtuad.load_bank_index()


@pytest.fixture(scope="module")
def pools():
    require_path(paths.SA_BG / "windows_index.parquet")
    return {name: splits.background_anchors(name) for name in splits.SPLITS}


def test_no_hull_in_both_train_and_validation(bank):  # C3
    roles = splits.clip_roles(bank)
    train_hulls = set(bank["hull_id"][roles == "train"])
    val_hulls = set(bank["hull_id"][roles == "val"])
    assert train_hulls and val_hulls
    assert train_hulls.isdisjoint(val_hulls)


def test_reference_clips_follow_their_split(bank):
    roles = splits.clip_roles(bank)
    assert set(splits.reference_clips("train")["clip_id"]) == set(bank["clip_id"][roles == "train"])
    for name in ("period", "station"):
        assert set(splits.reference_clips(name)["clip_id"]) == set(bank["clip_id"][roles == "val"])
    used = bank["clip_id"][roles != "unused"]
    assert set(splits.reference_clips("all")["clip_id"]) == set(used)


def test_every_vessel_clip_has_a_role_and_background_clips_are_unused(bank):
    roles = splits.clip_roles(bank)
    vessel = bank["kind"] == "vessel"
    assert set(roles[vessel]) == {"train", "val"}
    assert set(roles[~vessel]) == {"unused"}


def test_validation_holds_about_a_quarter_of_clips(bank):
    roles = splits.clip_roles(bank)
    fraction = float((roles == "val").sum() / (bank["kind"] == "vessel").sum())
    assert 0.18 <= fraction <= 0.32


def test_held_out_stations_absent_from_train(pools):  # C3
    train, station = pools["train"], pools["station"]
    assert not set(train["site_id"]) & set(splits.HELD_OUT_SITES)
    assert set(station["site_id"]) == set(splits.HELD_OUT_SITES)
    assert set(train["recorder"]).isdisjoint(set(station["recorder"]))
    assert not set(pools["period"]["site_id"]) & set(splits.HELD_OUT_SITES)


def test_held_out_periods_never_overlap_train(pools):  # C3
    train, period = pools["train"], pools["period"]
    gaps = []
    for site_id, held in period.groupby("site_id"):
        starts = np.sort(
            train.loc[train["site_id"] == site_id, "t0"]
            .to_numpy()
            .astype("datetime64[ms]")
            .astype(np.int64)
        )
        probe = held["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)
        position = np.searchsorted(starts, probe)
        before = starts[np.clip(position - 1, 0, len(starts) - 1)]
        after = starts[np.clip(position, 0, len(starts) - 1)]
        gap_before = np.where(position > 0, probe - (before + WINDOW_MS), np.inf)
        gap_after = np.where(position < len(starts), after - (probe + WINDOW_MS), np.inf)
        gaps.append(np.minimum(gap_before, gap_after).min())
    assert gaps
    assert min(gaps) >= 23.5 * HOUR_MS


def test_every_training_station_has_period_windows(pools):
    training_sites = set(sa.SITE_IDS) - set(splits.HELD_OUT_SITES)
    assert set(pools["period"]["site_id"]) == training_sites
    assert set(pools["train"]["site_id"]) == training_sites


def test_pools_exclude_error_rows_and_respect_min_valid(pools):
    for frame in pools.values():
        assert (frame["n_error_rows"] == 0).all()
        assert (frame["n_valid_minutes"] >= 8).all()
    strict = splits.background_anchors("train", min_valid=15)
    assert (strict["n_valid_minutes"] == 15).all()
    assert len(strict) < len(pools["train"])


def test_pool_rows_point_back_into_the_window_index(pools):
    index = sa.load_windows_index()
    sample = pools["station"].iloc[:: max(1, len(pools["station"]) // 50)]
    back = index.iloc[sample["index_row"].to_numpy()]
    assert (back["t0"].to_numpy() == sample["t0"].to_numpy()).all()
    assert (back["recorder"].to_numpy() == sample["recorder"].to_numpy()).all()


def test_all_split_uses_every_role(pools):
    assert set(pools["all"]["role"]) == {"train", "period", "station", "guard"}

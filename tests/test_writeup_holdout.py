"""Held-out design of the write-up evidence (stage W1 criterion C5, FACTS F-33, DECISIONS D-036).

Synthetic tests pin the role rules. Tests on the real stores pin what C5 asks for: no
held-out station, held-out week or held-out hull is among the backgrounds and references
the held-out model is trained on, and the windows it is actually trained on draw from
those pools only. Tests on ``artifacts/writeup/holdout`` (skipped until the model is
trained) tie the saved model to the declared design.
"""

import json
import zlib

import numpy as np
import pandas as pd
import pytest
import yaml
from conftest import require_path

from vnoise import splits
from vnoise.analysis import holdout
from vnoise.io import paths
from vnoise.sim import make_batch

HOUR_MS = 3_600_000
DAY_MS = 86_400_000
T_START = np.datetime64("2024-01-01T00:00:00", "ms")
ARTIFACTS = paths.ROOT / "artifacts" / "writeup" / "holdout"


def _index(site_id: int, days: int, *, recorder: str = "rec-a", step_hours: int = 1, start=T_START):
    t0 = start + np.arange(0, days * 24, step_hours) * np.timedelta64(HOUR_MS, "ms")
    return pd.DataFrame({"site_id": np.int16(site_id), "recorder": recorder, "t0": t0})


def _ms(frame: pd.DataFrame) -> np.ndarray:
    return frame["t0"].to_numpy().astype("datetime64[ms]").astype(np.int64)


def _block(frame: pd.DataFrame) -> np.ndarray:
    day = _ms(frame) // DAY_MS
    return (day - day.min()) // 7


def _smallest_gap_hours(a_ms: np.ndarray, b_ms: np.ndarray) -> float:
    b_ms = np.sort(b_ms)
    position = np.searchsorted(b_ms, a_ms)
    left = np.abs(a_ms - b_ms[np.maximum(position - 1, 0)])
    right = np.abs(b_ms[np.minimum(position, b_ms.size - 1)] - a_ms)
    return float(np.minimum(left, right).min()) / HOUR_MS


# --- synthetic: window roles -------------------------------------------------------------------


def test_held_out_stations_never_reach_the_fit_pool():
    index = pd.concat([_index(1, 70), _index(2, 70), _index(6, 70)]).reset_index(drop=True)
    roles = holdout.window_design_roles(index)
    held = index["site_id"].isin(holdout.HELD_OUT_STATIONS).to_numpy()
    assert "fit" not in set(roles[held])
    first_split = splits.window_roles(index)
    assert set(roles[held & (first_split == "train")]) == {"heldout_station"}
    assert "heldout_station" not in set(roles[~held])


def test_roles_of_the_first_split_become_selection_roles():
    index = pd.concat([_index(1, 70), _index(9, 20), _index(2, 70)]).reset_index(drop=True)
    roles = holdout.window_design_roles(index)
    first_split = splits.window_roles(index)
    for name in ("station", "period", "guard"):
        assert set(roles[first_split == name]) == {f"selection_{name}"}
    assert not any(role.startswith("selection_") for role in roles[first_split == "train"])


def test_held_out_weeks_are_drawn_only_from_remaining_training_weeks():
    index = _index(1, 140)  # twenty 7-day blocks: the first split holds out four
    roles = holdout.window_design_roles(index)
    first_split = splits.window_roles(index)
    block = _block(index)
    earlier = set(block[first_split == "period"])
    held = set(block[roles == "heldout_period"])
    assert len(earlier) == 4
    assert len(held) == 3  # max(1, round(0.2 * 16 remaining blocks))
    assert not held & earlier
    for value in held:
        assert set(roles[block == value]) <= {"heldout_period", "heldout_guard"}


def test_guard_days_surround_held_out_weeks():
    index = _index(1, 140)
    roles = holdout.window_design_roles(index)
    day = _ms(index) // DAY_MS
    day_in_block = (day - day.min()) % 7
    block = _block(index)
    held = np.isin(block, list(set(block[roles == "heldout_period"])))
    assert set(roles[held & ((day_in_block == 0) | (day_in_block == 6))]) == {"heldout_guard"}
    period_ms, fit_ms = _ms(index)[roles == "heldout_period"], _ms(index)[roles == "fit"]
    assert _smallest_gap_hours(period_ms, fit_ms) >= 24.0


def test_window_crossing_into_a_held_out_week_is_guard():
    index = _index(1, 140)
    index["t0"] = index["t0"] + np.timedelta64(50 * 60_000, "ms")  # anchors at hh:50
    roles = holdout.window_design_roles(index)
    block = _block(index)
    day = _ms(index) // DAY_MS
    day_in_block = (day - day.min()) % 7
    hour = (_ms(index) % DAY_MS) // HOUR_MS
    held = set(block[roles == "heldout_period"])
    before = np.isin(block + 1, list(held)) & (day_in_block == 6) & (hour == 23)
    before &= splits.window_roles(index) == "train"
    assert before.any()
    assert set(roles[before]) == {"heldout_guard"}  # 23:50 + 14.5 min reaches the held week


def test_station_with_fewer_than_three_remaining_weeks_holds_out_none():
    index = _index(3, 21)  # three blocks: the first split holds out one, two remain
    roles = holdout.window_design_roles(index)
    assert "heldout_period" not in set(roles) and "heldout_guard" not in set(roles)
    assert "fit" in set(roles)


def test_weeks_without_a_usable_window_are_not_eligible():
    index = _index(1, 140)
    index["n_valid_minutes"] = 15
    index["n_error_rows"] = 0
    block = _block(index)
    index.loc[block >= 10, "n_valid_minutes"] = 3  # the second half never reaches 8 minutes
    roles = holdout.window_design_roles(index)
    held = set(block[roles == "heldout_period"])
    assert held and max(held) < 10


def test_roles_do_not_depend_on_row_order():
    index = pd.concat([_index(1, 140), _index(2, 40), _index(5, 90, recorder="rec-b")])
    index = index.reset_index(drop=True)
    first = holdout.window_design_roles(index)
    shuffled = index.sample(frac=1.0, random_state=3)
    again = holdout.window_design_roles(shuffled)
    assert np.array_equal(first[shuffled.index.to_numpy()], again)


def test_period_blocks_take_a_fifth_and_are_seeded_per_station():
    blocks = np.arange(40)
    chosen = holdout.period_blocks(1, blocks)
    assert chosen.size == 8 and set(chosen) <= set(blocks)
    assert np.array_equal(chosen, holdout.period_blocks(1, blocks[::-1]))
    assert not np.array_equal(chosen, holdout.period_blocks(4, blocks))
    assert holdout.period_blocks(1, np.arange(2)).size == 0
    assert not np.array_equal(chosen, splits.held_out_blocks(1, blocks))  # its own seed


# --- synthetic: clip roles ---------------------------------------------------------------------


def _bank(rows):
    frame = pd.DataFrame(rows, columns=["clip_id", "label", "hull_id", "kind"])
    frame["hull_id"] = frame["hull_id"].astype("str")
    return frame


def _tug_bank():
    rows = [(f"c{i}", "tug", f"h{i % 16}", "vessel") for i in range(96)]
    rows += [("d0", "dredger", "hd", "vessel"), ("d1", "dredger", "hd", "vessel")]
    rows += [("b0", "background", None, "background")]
    return _bank(rows)


def test_clip_roles_never_split_a_hull_and_keep_every_label_in_the_fit_pool():
    bank = _tug_bank()
    roles = holdout.clip_design_roles(bank)
    assert set(roles) <= {"fit", "heldout", "selection", "unused"}
    for _, group in bank[bank["kind"] == "vessel"].groupby("hull_id"):
        assert roles[group.index].nunique() == 1
    tug = bank["label"] == "tug"
    assert {"fit", "heldout", "selection"} <= set(roles[tug])
    assert set(roles[bank["label"] == "dredger"]) == {"fit"}  # one hull: it stays in training
    assert roles[bank["kind"] == "background"].tolist() == ["unused"]


def test_held_out_hulls_come_from_the_training_hulls_of_the_first_split():
    bank = _tug_bank()
    roles = holdout.clip_design_roles(bank)
    first_split = splits.clip_roles(bank)
    assert set(first_split[roles == "heldout"]) == {"train"}
    assert set(first_split[roles == "fit"]) == {"train"}
    assert set(first_split[roles == "selection"]) == {"val"}
    tug_training = ((first_split == "train") & (bank["label"] == "tug")).to_numpy()
    held_share = float((roles.to_numpy()[tug_training] == "heldout").mean())
    assert 0.25 <= held_share < 0.45  # at least a quarter of the label's training clips


# --- real stores: criterion C5 -----------------------------------------------------------------

FIT_ANCHORS = {1: 618_307, 3: 1_728, 4: 34_027, 5: 171_260, 7: 16_608}
PERIOD_ANCHORS = {1: 128_303, 4: 6_436, 5: 26_830, 7: 2_712}
STATION_ANCHORS = {2: 37_433, 6: 1_242}
PERIOD_BLOCKS = {1: 22, 4: 2, 5: 8, 7: 4}


@pytest.fixture(scope="module")
def stores():
    require_path(paths.SA_BG / "windows_index.parquet")
    require_path(paths.VTUAD_BANK / "bank_index.parquet")
    return holdout


def _counts(frame: pd.DataFrame) -> dict[int, int]:
    sites, counts = np.unique(frame["site_id"].to_numpy(), return_counts=True)
    return dict(zip(sites.tolist(), counts.tolist(), strict=True))


def test_declared_sizes_of_the_design(stores):
    assert _counts(stores.anchors("fit")) == FIT_ANCHORS
    assert _counts(stores.anchors("heldout_period")) == PERIOD_ANCHORS
    assert _counts(stores.anchors("heldout_station")) == STATION_ANCHORS
    record = stores.design_record()
    assert {int(k): len(v) for k, v in record["period_blocks"].items() if v} == PERIOD_BLOCKS
    assert record["held_out_stations"] == [2, 6]


def test_fit_backgrounds_hold_no_held_out_station_or_week(stores):
    fit = stores.anchors("fit")
    assert not set(fit["site_id"]) & set(stores.HELD_OUT_STATIONS)
    assert not set(fit["site_id"]) & set(splits.HELD_OUT_SITES)
    assert set(fit["role"]) == {"train"}  # nothing the first split held out either
    period = stores.anchors("heldout_period")
    for site, group in period.groupby("site_id"):
        gap = _smallest_gap_hours(_ms(group), _ms(fit[fit["site_id"] == site]))
        assert gap >= 24.0, f"station {site}: {gap:.2f} h between held-out and fit windows"
    held_rows = set(period["index_row"]) | set(stores.anchors("heldout_station")["index_row"])
    assert not held_rows & set(fit["index_row"])


def test_held_out_and_fit_sides_share_no_recorder_at_the_held_out_stations(stores):
    fit = stores.anchors("fit")
    station = stores.anchors("heldout_station")
    assert not set(fit["recorder"]) & set(station["recorder"])


def test_fit_hulls_are_disjoint_from_held_out_and_selection_hulls(stores):
    fit = set(stores.reference_clips("fit")["hull_id"].astype(str))
    held = set(stores.reference_clips("heldout")["hull_id"].astype(str))
    selection = set(stores.reference_clips("selection")["hull_id"].astype(str))
    assert fit and held and selection
    assert not fit & held and not fit & selection and not held & selection
    labels = stores.reference_clips("fit")["label"]
    assert set(stores.reference_clips("heldout")["label"]) <= set(labels)


@pytest.mark.parametrize("config", ["gbdt-hgb", "nn-tfmixer-rel"])
def test_first_training_windows_draw_only_fit_backgrounds_and_hulls(stores, config):
    data = yaml.safe_load((paths.ROOT / "configs" / "models" / f"{config}.yaml").read_text())
    seed = int(data["data"]["seed_base"]) + int(data["data"]["seed_stride"]) * 1  # chunk 0, seed 1
    batch = make_batch("v6-mix", 3000, "train", seed, sources=stores.sources("fit"))
    fit_rows = set(stores.anchors("fit")["index_row"])
    fit_hulls = set(stores.reference_clips("fit")["hull_id"].astype(str))
    assert set(batch.meta["index_row"]) <= fit_rows
    assert not set(batch.meta["site_id"]) & set(stores.HELD_OUT_STATIONS)
    hulls = batch.meta["hull_id"].to_numpy().astype(str)
    assert (hulls != "").any()
    assert set(hulls[hulls != ""]) <= fit_hulls


def test_held_out_pools_draw_only_held_out_backgrounds_and_hulls(stores):
    held_hulls = set(stores.reference_clips("heldout")["hull_id"].astype(str))
    for kind, role in (("station", "heldout_station"), ("period", "heldout_period")):
        batch = make_batch("v6-mix", 500, kind, 7, sources=stores.sources(kind))
        assert set(batch.meta["index_row"]) <= set(stores.anchors(role)["index_row"])
        hulls = batch.meta["hull_id"].to_numpy().astype(str)
        assert set(hulls[hulls != ""]) <= held_hulls


def test_design_record_is_stable_and_names_its_seed(stores):
    record = stores.design_record()
    assert record == stores.design_record()
    assert record["seed"] == 20261211
    assert len(record["sha256"]) == 64
    assert zlib.crc32(json.dumps(record, sort_keys=True).encode()) > 0


# --- the trained held-out model (skipped until artifacts/writeup/holdout exists) ----------------


def test_saved_design_is_the_declared_design(stores):
    saved = json.loads(require_path(ARTIFACTS / "design.json").read_text())
    assert saved == json.loads(json.dumps(stores.design_record()))


def test_members_were_trained_under_the_saved_design(stores):
    saved = json.loads(require_path(ARTIFACTS / "design.json").read_text())
    record = json.loads(require_path(ARTIFACTS / "model" / "run.json").read_text())
    assert record["family"] == "ensemble" and len(record["members"]) == 2
    for member in record["members"]:
        own = json.loads((ARTIFACTS / "model" / member["dir"] / "run.json").read_text())
        assert own["holdout_design_sha256"] == saved["sha256"]
        assert own["split"] == "train" and own["variants"] == ["v6-mix"]

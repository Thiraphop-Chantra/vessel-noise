"""Set-B variant registry (stage S1b; DECISIONS D-101, D-102).

Set A stays where S1 froze it (``configs/variants``, at most six files, channel modes
none/mild/wide). Set B lives in ``configs/variants-b``; its files also carry a
``channel.relative`` block and may draw the ``relative`` channel mode.
"""

import hashlib

import pytest
import yaml
from simconfig import config

from vnoise.sim import list_variants_b, variants

RELATIVE = {"alpha": [0.0, 1.0], "quantile": 0.05}


def _b_config(**changes):
    return config(
        **{"channel.modes": {"relative": 1.0}, "channel.relative": dict(RELATIVE), **changes}
    )


def _write(directory, data):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{data['id']}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path


@pytest.fixture()
def dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(variants, "VARIANTS_DIR", tmp_path / "a")
    monkeypatch.setattr(variants, "VARIANTS_B_DIR", tmp_path / "b")
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    return tmp_path / "a", tmp_path / "b"


# --- parser --------------------------------------------------------------------------------------


def test_set_a_parser_rejects_relative_mode_and_key():
    with pytest.raises(ValueError, match="unknown option 'relative'"):
        variants.parse_variant(config(**{"channel.modes": {"relative": 1.0}}), source="t")
    with pytest.raises(ValueError, match=r"unknown key\(s\) \['relative'\]"):
        variants.parse_variant(config(**{"channel.relative": dict(RELATIVE)}), source="t")


def test_set_b_parser_requires_relative_block():
    data = config(**{"channel.modes": {"relative": 1.0}})
    with pytest.raises(ValueError, match=r"missing key\(s\) \['relative'\]"):
        variants.parse_variant(data, source="t", set_b=True)


def test_set_b_variant_parses_relative_values():
    four = {"none": 1.0, "mild": 1.0, "wide": 1.0, "relative": 1.0}
    parsed = variants.parse_variant(_b_config(**{"channel.modes": four}), source="t", set_b=True)
    assert parsed.channel.relative == variants.RelativeChannel(alpha=(0.0, 1.0), quantile=0.05)
    assert parsed.channel.modes == {"mild": 0.25, "none": 0.25, "relative": 0.25, "wide": 0.25}
    assert variants.parse_variant(config(), source="t").channel.relative is None


@pytest.mark.parametrize(
    ("key", "value"),
    [("alpha", [-0.1, 1.0]), ("alpha", [0.0, 1.5]), ("alpha", [0.8, 0.2]), ("quantile", 1.5),
     ("quantile", -0.1)],
)  # fmt: skip
def test_relative_bounds_are_checked(key, value):
    relative = dict(RELATIVE, **{key: value})
    with pytest.raises(ValueError, match=f"channel.relative.{key}"):
        variants.parse_variant(_b_config(**{"channel.relative": relative}), source="t", set_b=True)


# --- registry ------------------------------------------------------------------------------------


def test_registry_b_lists_loads_and_hashes(dirs):
    set_a, set_b = dirs
    _write(set_a, config(**{"id": "v1-test"}))
    path_b = _write(set_b, _b_config(**{"id": "v7-test"}))
    assert variants.list_variants() == ["v1-test"]
    assert variants.list_variants_b() == ["v7-test"] == list_variants_b()
    assert variants.load_variant("v7-test").channel.relative.quantile == 0.05
    assert variants.load_variant("v1-test").channel.relative is None
    assert variants.variant_path("v7-test") == path_b
    assert variants.config_sha256("v7-test") == hashlib.sha256(path_b.read_bytes()).hexdigest()


def test_each_folder_is_read_with_its_own_rules(dirs):
    set_a, set_b = dirs
    _write(set_a, config(**{"id": "v1-test", "channel.modes": {"relative": 1.0}}))
    _write(set_b, config(**{"id": "v7-test"}))  # no relative block
    with pytest.raises(ValueError, match="unknown option 'relative'"):
        variants.load_variant("v1-test")
    with pytest.raises(ValueError, match=r"missing key\(s\) \['relative'\]"):
        variants.load_variant("v7-test")


def test_id_in_both_sets_is_an_error(dirs):
    set_a, set_b = dirs
    _write(set_a, config(**{"id": "v1-test"}))
    _write(set_b, _b_config(**{"id": "v1-test"}))
    with pytest.raises(ValueError, match="both"):
        variants.load_variant("v1-test")


def test_unknown_id_is_still_reported(dirs):
    with pytest.raises(FileNotFoundError, match="no variant file"):
        variants.load_variant("v9-missing")


def test_set_a_registry_and_its_constants_are_unchanged():
    assert variants.list_variants() == [
        "v1-base", "v2-trajectory", "v3-channel", "v4-prior", "v5-data", "v6-mix",
    ]  # fmt: skip
    assert variants.MAX_VARIANTS == 6
    assert variants.CHANNEL_MODES == ("none", "mild", "wide")
    assert variants.CHANNEL_MODES_B == ("none", "mild", "wide", "relative")


# --- the real set B (configs/variants-b), declared by D-027 and D-028 ----------------------------


def _raw(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _require_stores():
    from conftest import require_path

    from vnoise.io import paths

    require_path(paths.SA_BG / "windows_index.parquet")
    require_path(paths.VTUAD_BANK / "bank_index.parquet")


SHARED = ("combined", "references", "trajectory", "energy", "background", "missing", "rounding")


def test_set_b_registry_has_v7_and_v8():
    assert variants.list_variants_b() == ["v7-relchan", "v8-mix-relchan"]


def test_v7_differs_from_v1_base_only_in_channel():
    v7 = _raw(variants.VARIANTS_B_DIR / "v7-relchan.yaml")
    v1 = _raw(variants.VARIANTS_DIR / "v1-base.yaml")
    assert all(v7[key] == v1[key] for key in SHARED)
    assert (v7["channel"]["mild"], v7["channel"]["wide"]) == (
        v1["channel"]["mild"],
        v1["channel"]["wide"],
    )
    assert v7["channel"]["modes"] == {"relative": 1.0}
    assert v7["channel"]["relative"] == {"alpha": [0.0, 1.0], "quantile": 0.05}
    spec = variants.load_variant("v7-relchan")
    assert (spec.id, spec.decision, spec.combined) == ("v7-relchan", "D-027", False)


def test_v8_differs_from_v6_mix_only_in_channel_modes():
    v8 = _raw(variants.VARIANTS_B_DIR / "v8-mix-relchan.yaml")
    v6 = _raw(variants.VARIANTS_DIR / "v6-mix.yaml")
    assert all(v8[key] == v6[key] for key in SHARED)
    assert (v8["channel"]["mild"], v8["channel"]["wide"]) == (
        v6["channel"]["mild"],
        v6["channel"]["wide"],
    )
    assert v8["channel"]["modes"] == {"none": 1.0, "mild": 1.0, "wide": 1.0, "relative": 1.0}
    assert v8["channel"]["relative"] == {"alpha": [0.0, 1.0], "quantile": 0.05}
    spec = variants.load_variant("v8-mix-relchan")
    assert (spec.id, spec.decision, spec.combined) == ("v8-mix-relchan", "D-028", True)


def test_set_b_decisions_name_their_files_and_cite_nothing_forbidden():
    from conftest import ROOT

    from vnoise.checks.s1 import decision_entries, forbidden_citations

    entries = decision_entries((ROOT / "chain" / "DECISIONS.md").read_text(encoding="utf-8"))
    assert "configs/variants-b/v7-relchan.yaml" in entries["D-027"]
    assert "configs/variants-b/v8-mix-relchan.yaml" in entries["D-028"]
    candidates = ("c01-nn-v6mix", "c02-nn-v4prior", "c03-nnrel-v6mix", "c04-gbdt-v6mix")
    for decision in ("D-026", "D-027", "D-028", "D-029"):
        assert forbidden_citations(entries[decision]) == [], decision
        # a candidate id in backquotes belongs to its own declaring entry only
        assert not any(f"`{cid}`" in entries[decision] for cid in candidates), decision


def test_set_b_variants_generate_on_real_data():
    _require_stores()
    import numpy as np

    from vnoise.sim import make_batch

    for variant_id in ("v7-relchan", "v8-mix-relchan"):
        batch = make_batch(variant_id, 40, "train", 5)
        assert batch.X.shape == (40, 15, 25)
        assert np.all((batch.y_share >= 0) & (batch.y_share <= 1))
    v7 = make_batch("v7-relchan", 40, "train", 5)
    assert set(v7.meta.loc[v7.meta["added"], "channel"]) == {"relative"}


def test_set_b_split_membership_on_real_data():  # C6 for the new sets
    _require_stores()
    from vnoise import splits
    from vnoise.io import vtuad
    from vnoise.sim import make_batch

    bank = vtuad.load_bank_index()
    roles = splits.clip_roles(bank)
    hulls = {role: set(bank["hull_id"][roles == role].astype(str)) for role in ("train", "val")}
    held_out = set(splits.HELD_OUT_SITES)
    for split, role in (("train", "train"), ("period", "val"), ("station", "val")):
        batch = make_batch("v8-mix-relchan", 120, split, 9)
        used = set(batch.meta["hull_id"].astype(str)) - {""}
        sites = set(batch.meta["site_id"].astype(int))
        assert used and used <= hulls[role], split
        assert (sites <= held_out) if split == "station" else not (sites & held_out), split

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

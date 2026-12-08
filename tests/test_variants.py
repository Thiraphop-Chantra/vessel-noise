"""Simulator variant schema and loader (S1 task 2; SPEC I3, AC5)."""

import numpy as np
import pytest
import yaml
from simconfig import BASE, config

from vnoise.sim import variants


def test_valid_mapping_parses_and_normalises_weights():
    data = config(**{"trajectory.modes": {"native": 1.0, "envelope": 3.0}})
    variant = variants.parse_variant(data, source="test")
    assert variant.id == "v1-test" and variant.decision == "D-999" and not variant.combined
    assert variant.trajectory.modes == {"envelope": 0.75, "native": 0.25}
    assert variant.trajectory.stretch_factor == (0.5, 3.0)
    assert variant.background.min_valid_minutes == {12: 1.0}
    assert variant.channel.wide.drift_fraction == 0.5
    assert variant.energy.zero_prob == 0.25


def test_unknown_key_is_rejected():
    data = config()
    data["energy"]["zero_fraction"] = 0.2
    with pytest.raises(ValueError, match=r"energy.*zero_fraction"):
        variants.parse_variant(data, source="test")


def test_missing_key_is_rejected():
    data = config()
    del data["missing"]["cell_fraction"]
    with pytest.raises(ValueError, match=r"missing.*cell_fraction"):
        variants.parse_variant(data, source="test")


def test_unknown_option_is_rejected():
    with pytest.raises(ValueError, match=r"channel\.modes.*loud"):
        variants.parse_variant(config(**{"channel.modes": {"loud": 1.0}}), source="test")
    with pytest.raises(ValueError, match=r"min_valid_minutes"):
        variants.parse_variant(config(**{"background.min_valid_minutes": {10: 1.0}}), source="t")


def test_negative_or_all_zero_weights_are_rejected():
    with pytest.raises(ValueError, match="weight"):
        variants.parse_variant(config(**{"rounding.modes": {"grid_0.1": -1.0}}), source="t")
    with pytest.raises(ValueError, match="weight"):
        variants.parse_variant(config(**{"rounding.modes": {"grid_0.1": 0.0}}), source="t")


def test_reversed_range_is_rejected():
    with pytest.raises(ValueError, match=r"stretch_factor"):
        variants.parse_variant(config(**{"trajectory.stretch_factor": [3.0, 0.5]}), source="t")


def test_out_of_bounds_values_are_rejected():
    bad = [
        {"energy.zero_prob": 1.0},
        {"energy.uniform_range": [0.0, 0.9]},
        {"trajectory.reverse_prob": 1.5},
        {"missing.minutes_dropped": [1, 15]},
        {"channel.wide.drift_fraction": 2.0},
    ]
    for change in bad:
        with pytest.raises(ValueError):
            variants.parse_variant(config(**change), source="test")


def test_identifiers_are_checked():
    with pytest.raises(ValueError, match="decision"):
        variants.parse_variant(config(decision="D-9"), source="test")
    with pytest.raises(ValueError, match="id"):
        variants.parse_variant(config(id="base"), source="test")


def test_choose_is_deterministic_for_a_seed():
    weights = {"b": 0.5, "a": 0.25, "c": 0.25}
    first = [variants.choose(weights, np.random.default_rng(7)) for _ in range(3)]
    assert len(set(first)) == 1
    picks = [variants.choose(weights, rng) for rng in [np.random.default_rng(1)] * 4000]
    assert abs(picks.count("b") / 4000 - 0.5) < 0.03
    assert variants.choose({"only": 1.0}, np.random.default_rng(0)) == "only"


def _write(directory, name, data):
    path = directory / f"{name}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path


def test_load_list_and_hash_from_a_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(variants, "VARIANTS_DIR", tmp_path)
    _write(tmp_path, "v2-other", config(id="v2-other"))
    _write(tmp_path, "v1-test", BASE)
    assert variants.list_variants() == ["v1-test", "v2-other"]
    assert variants.load_variant("v2-other").id == "v2-other"
    digest = variants.config_sha256("v1-test")
    assert len(digest) == 64 and digest != variants.config_sha256("v2-other")


def test_id_must_match_file_stem(tmp_path, monkeypatch):
    monkeypatch.setattr(variants, "VARIANTS_DIR", tmp_path)
    _write(tmp_path, "v3-renamed", BASE)
    with pytest.raises(ValueError, match="file name"):
        variants.load_variant("v3-renamed")


def test_unknown_variant_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(variants, "VARIANTS_DIR", tmp_path)
    with pytest.raises(FileNotFoundError):
        variants.load_variant("v9-missing")

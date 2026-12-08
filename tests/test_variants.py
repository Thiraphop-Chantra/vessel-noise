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


# --- the frozen registry in configs/variants (S1 task 2, criteria C4 and C5) -------------------

DECISIONS_PATH = variants.ROOT / "chain" / "DECISIONS.md"
FORBIDDEN_IN_RATIONALES = [
    r"(?i)leaderboard",
    r"(?i)public\s+score",
    r"(?i)participant",
    r"\bF-4[23]\b",
    r"(?i)\btest[^a-z0-9]?csv\b",
]


def _decision_entries():
    import re

    text = DECISIONS_PATH.read_text(encoding="utf-8")
    entries, current = {}, None
    for line in text.splitlines():
        match = re.match(r"^### (D-\d{3}) ", line)
        if match:
            current = match.group(1)
            entries[current] = [line]
        elif line.startswith("#"):
            current = None
        elif current is not None:
            entries[current].append(line)
    return {key: "\n".join(lines) for key, lines in entries.items()}


def test_registry_has_at_most_six_and_one_combined():
    ids = variants.list_variants()
    assert 1 <= len(ids) <= variants.MAX_VARIANTS
    combined = [v for v in ids if variants.load_variant(v).combined]
    assert combined == ["v6-mix"]


def test_each_config_names_a_decision_that_names_it():
    entries = _decision_entries()
    for variant_id in variants.list_variants():
        decision = variants.load_variant(variant_id).decision
        assert decision in entries, f"{variant_id}: {decision} is not in chain/DECISIONS.md"
        assert f"configs/variants/{variant_id}.yaml" in entries[decision]


def test_combined_variant_spans_every_option():
    mix = variants.load_variant("v6-mix")
    knobs = {
        "references.sampling": (mix.references.sampling, variants.SAMPLING_OPTIONS),
        "trajectory.modes": (mix.trajectory.modes, variants.TRAJECTORY_MODES),
        "channel.modes": (mix.channel.modes, variants.CHANNEL_MODES),
        "energy.share_prior": (mix.energy.share_prior, variants.SHARE_PRIORS),
        "background.weighting": (mix.background.weighting, variants.WEIGHTINGS),
        "background.min_valid_minutes": (
            mix.background.min_valid_minutes,
            variants.MIN_VALID_OPTIONS,
        ),
        "missing.patterns": (mix.missing.patterns, variants.MISSING_PATTERNS),
        "rounding.modes": (mix.rounding.modes, variants.ROUNDING_MODES),
    }
    for name, (weights, options) in knobs.items():
        assert set(weights) == set(options), name
        assert min(weights.values()) > 0, name
    assert mix.missing.synthetic_prob > 0 and mix.trajectory.reverse_prob > 0
    others = [variants.load_variant(v) for v in variants.list_variants() if v != "v6-mix"]
    assert mix.trajectory.stretch_factor[0] <= min(o.trajectory.stretch_factor[0] for o in others)
    assert mix.trajectory.stretch_factor[1] >= max(o.trajectory.stretch_factor[1] for o in others)


def test_every_variant_generates():
    from conftest import require_path

    from vnoise.io import paths
    from vnoise.sim import make_batch

    require_path(paths.SA_BG / "windows_index.parquet")
    for variant_id in variants.list_variants():
        batch = make_batch(variant_id, 16, "train", 1)
        assert batch.X.shape == (16, 15, 25)
        assert set(batch.meta["variant"]) == {variant_id}


def test_variant_rationales_cite_no_scores_or_participants():
    import re

    entries = _decision_entries()
    for variant_id in variants.list_variants():
        text = entries[variants.load_variant(variant_id).decision]
        for pattern in FORBIDDEN_IN_RATIONALES:
            assert not re.search(pattern, text), f"{variant_id}: {pattern}"

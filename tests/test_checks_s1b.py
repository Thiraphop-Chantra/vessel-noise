"""Stage S1b check (``vnoise.checks.s1b``) on small fixtures; the real run is
``./run python -m vnoise.checks s1b``.
"""

import hashlib
import json

import numpy as np

from vnoise.checks import s1b


def _save(path, **arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **arrays)
    return path


def _arrays():
    return {
        "X": np.array([[1.0, np.nan], [3.0, 4.0]], dtype=np.float32),
        "meta__clip_id": np.array(["c0", ""]),
    }


# --- C1: array digests -----------------------------------------------------------------------


def test_array_digests_equal_for_equal_arrays_and_nan(tmp_path):
    first = s1b.array_digests(_save(tmp_path / "a.npz", **_arrays()))
    second = s1b.array_digests(_save(tmp_path / "b.npz", **_arrays()))
    assert first == second
    assert sorted(first) == ["X", "meta__clip_id"]
    assert all(len(value) == 64 for value in first.values())


def test_array_digests_differ_on_dtype_or_one_value(tmp_path):
    base = s1b.array_digests(_save(tmp_path / "a.npz", **_arrays()))
    wider = _arrays()
    wider["X"] = wider["X"].astype(np.float64)
    changed = _arrays()
    changed["X"][1, 1] = 4.5
    assert s1b.array_digests(_save(tmp_path / "b.npz", **wider))["X"] != base["X"]
    assert s1b.array_digests(_save(tmp_path / "c.npz", **changed))["X"] != base["X"]


# --- C1: files against the snapshot taken at the start of the stage --------------------------


def _build(digests):
    return {"variants": {"v1-base": {"config_sha256": digests["configs/variants/v1-base.yaml"]}}}


SNAPSHOT = {
    "configs/variants/v1-base.yaml": "a" * 64,
    "data/processed/val/build.json": "b" * 64,
    "data/processed/val/v1-base/period.npz": "c" * 64,
}
MANIFEST = {"build.json": "b" * 64, "v1-base/period.npz": "c" * 64}


def test_before_problems_accept_an_unchanged_tree():
    assert s1b.before_problems(SNAPSHOT, dict(SNAPSHOT), MANIFEST, _build(SNAPSHOT)) == []


def test_before_problems_flags_new_or_changed_file():
    current = dict(SNAPSHOT)
    current["data/processed/val/v1-base/period.npz"] = "d" * 64
    current["configs/variants/v9-extra.yaml"] = "e" * 64
    del current["data/processed/val/build.json"]
    problems = "\n".join(s1b.before_problems(SNAPSHOT, current, MANIFEST, _build(SNAPSHOT)))
    assert "data/processed/val/v1-base/period.npz: SHA-256 changed" in problems
    assert "configs/variants/v9-extra.yaml: not in the snapshot" in problems
    assert "data/processed/val/build.json: missing" in problems


def test_before_problems_flags_snapshot_that_disagrees_with_the_committed_freeze():
    manifest = dict(MANIFEST, **{"v1-base/period.npz": "f" * 64})
    build = {"variants": {"v1-base": {"config_sha256": "0" * 64}}}
    problems = "\n".join(s1b.before_problems(SNAPSHOT, dict(SNAPSHOT), manifest, build))
    assert "v1-base/period.npz" in problems and "MANIFEST" in problems
    assert "v1-base.yaml" in problems and "build.json" in problems


# --- C1: rebuild in a temporary folder --------------------------------------------------------


def _stored(root, arrays_by_file):
    sets = []
    for name, arrays in arrays_by_file.items():
        _save(root / name, **arrays)
        variant, split = name.removesuffix(".npz").split("/")
        sets.append({"variant": variant, "split": split, "file": name})
    (root / "build.json").write_text(json.dumps({"sets": sets}))


def _builder(arrays_by_file):
    def build(variants, root, require_clean):
        assert list(variants) == ["v1-base"] and require_clean is False
        sets = []
        for name, arrays in arrays_by_file.items():
            _save(root / name, **arrays)
            variant, split = name.removesuffix(".npz").split("/")
            sets.append({"variant": variant, "split": split, "file": name})
        return {"sets": sets}

    return build


def test_rebuild_problems_accept_an_identical_rebuild(tmp_path):
    files = {"v1-base/period.npz": _arrays(), "v1-base/station.npz": _arrays()}
    _stored(tmp_path / "stored", files)
    problems, compared = s1b.rebuild_problems(
        ["v1-base"], tmp_path / "stored", tmp_path / "fresh", build=_builder(files)
    )
    assert problems == [] and compared == 2


def test_rebuild_problems_flag_a_changed_array_and_an_unchecked_set(tmp_path):
    stored = {"v1-base/period.npz": _arrays(), "v1-base/station.npz": _arrays()}
    _stored(tmp_path / "stored", stored)
    changed = _arrays()
    changed["meta__clip_id"] = np.array(["c0", "c1"])
    fresh = {"v1-base/period.npz": changed}
    problems, compared = s1b.rebuild_problems(
        ["v1-base"], tmp_path / "stored", tmp_path / "fresh", build=_builder(fresh)
    )
    text = "\n".join(problems)
    assert compared == 1
    assert "v1-base/period.npz: arrays differ after the rebuild: ['meta__clip_id']" in text
    assert "v1-base/station.npz" in text


def test_file_hashes_lists_every_file_under_the_folders(tmp_path):
    (tmp_path / "configs" / "variants").mkdir(parents=True)
    (tmp_path / "configs" / "variants" / "v1-base.yaml").write_bytes(b"id: v1-base\n")
    expected = hashlib.sha256(b"id: v1-base\n").hexdigest()
    found = s1b.file_hashes(tmp_path, ("configs/variants",))
    assert found == {"configs/variants/v1-base.yaml": expected}


# --- C8: the set-B registry and its structure ---------------------------------------------------

FOUR = {"none": 1.0, "mild": 1.0, "wide": 1.0, "relative": 1.0}
RELATIVE = {"alpha": [0.0, 1.0], "quantile": 0.05}


def _registry(tmp_path, *, v7_changes=None):
    import yaml
    from simconfig import MIXED, config

    set_a, set_b = tmp_path / "variants", tmp_path / "variants-b"
    set_a.mkdir()
    set_b.mkdir()
    files = {
        set_a / "v1-base.yaml": config(id="v1-base", decision="D-011"),
        set_a / "v6-mix.yaml": config(id="v6-mix", decision="D-018", combined=True, **MIXED),
        set_b / "v7-relchan.yaml": config(
            id="v7-relchan",
            decision="D-027",
            **{"channel.modes": {"relative": 1.0}, "channel.relative": dict(RELATIVE)},
            **(v7_changes or {}),
        ),
        set_b / "v8-mix-relchan.yaml": config(
            id="v8-mix-relchan",
            decision="D-028",
            combined=True,
            **{**MIXED, "channel.modes": FOUR, "channel.relative": dict(RELATIVE)},
        ),
    }
    for path, data in files.items():
        path.write_text(yaml.safe_dump(data, sort_keys=False))
    decisions = {
        "D-027": "### D-027 — v7\n- Affects: `configs/variants-b/v7-relchan.yaml`",
        "D-028": "### D-028 — v8\n- Affects: `configs/variants-b/v8-mix-relchan.yaml`",
    }
    return set_a, set_b, decisions


def test_differences_lists_dotted_keys():
    new = {"a": 1, "b": {"c": 2, "d": 3}}
    old = {"a": 1, "b": {"c": 5}, "e": 0}
    assert s1b.differences(new, old) == ["b.c", "b.d", "e"]


def test_variant_structure_accepts_the_declared_pair(tmp_path):
    set_a, set_b, decisions = _registry(tmp_path)
    assert s1b.variant_b_problems(set_a, set_b, decisions) == []


def test_variant_structure_flags_an_extra_change(tmp_path):
    set_a, set_b, decisions = _registry(tmp_path, v7_changes={"energy.zero_prob": 0.4})
    problems = s1b.variant_b_problems(set_a, set_b, decisions)
    assert problems == ["v7-relchan: differs from v1-base in ['energy.zero_prob']"]


def test_variant_structure_flags_extra_files_and_unnamed_decisions(tmp_path):
    set_a, set_b, decisions = _registry(tmp_path)
    (set_b / "v9-extra.yaml").write_text("id: v9-extra\n")
    decisions["D-028"] = "### D-028 — v8 without its path"
    text = "\n".join(s1b.variant_b_problems(set_a, set_b, decisions))
    assert "configs/variants-b holds" in text and "v9-extra.yaml" in text
    assert "D-028 does not name configs/variants-b/v8-mix-relchan.yaml" in text


def test_decision_problems_flag_forbidden_words_and_missing_entries():
    entries = {
        "D-026": "### D-026 — method\n- Why: tuned on the leaderboard",
        "D-027": "### D-027 — v7",
        "D-028": "### D-028 — v8",
    }
    text = "\n".join(s1b.decision_problems(entries))
    assert "D-026 cites 'leaderboard'" in text
    assert "D-029 is not in chain/DECISIONS.md" in text


# --- frozen state ------------------------------------------------------------------------------


def test_frozen_text_ignores_trailing_blank_lines():
    then = "### D-027 — v7\n- Decision: x\n- Affects: y"
    now_appended = then + "\n\n### D-030 — later entry\n- Decision: z\n"
    now_changed = "### D-027 — v7\n- Decision: x2\n- Affects: y\n"
    assert s1b.frozen_text_problems(then, now_appended, ["D-027"]) == []
    assert s1b.frozen_text_problems(then, now_changed, ["D-027"]) == [
        "D-027 changed after the set-B validation sets were frozen"
    ]


def test_val_b_problems_report_sets_that_are_not_frozen(tmp_path):
    problems = s1b.val_b_manifest_problems(tmp_path)
    assert problems == ["data/processed/val-b/MANIFEST.sha256 is missing (set B is not frozen)"]


# --- C9: twins report ----------------------------------------------------------------------------

PAIRS = [
    ("v7-relchan", "period"), ("v7-relchan", "station"),
    ("v8-mix-relchan", "period"), ("v8-mix-relchan", "station"),
]  # fmt: skip
TWINS = {"c01-nn-v6mix": "runs/a", "c04-gbdt-v6mix": "runs/b"}


def _twin_table():
    import pandas as pd

    rows = []
    for twin, run in TWINS.items():
        for variant, split in [*PAIRS, ("v1-base", "period")]:
            rows.append(
                {"twin": twin, "run": run, "variant": variant, "split": split, "n": 2000,
                 "one_minus_rmse": 0.8, "ci_low": 0.7, "ci_high": 0.9, "rmse": 0.2,
                 "auc": 0.6, "auc_low": 0.5, "auc_high": 0.7}
            )  # fmt: skip
    return pd.DataFrame(rows)


def test_twins_report_round_trips_through_the_parser():
    text = s1b.format_twins_report(_twin_table(), reference_problems=[])
    assert s1b.twins_report_problems(text, TWINS, PAIRS) == []


def test_twins_report_parser_flags_a_missing_row_and_a_nan():
    table = _twin_table()
    table = table.drop(index=table.index[(table["twin"] == "c04-gbdt-v6mix")
                                         & (table["variant"] == "v8-mix-relchan")
                                         & (table["split"] == "station")])  # fmt: skip
    table.loc[0, "auc"] = float("nan")
    text = "\n".join(s1b.twins_report_problems(s1b.format_twins_report(table, []), TWINS, PAIRS))
    assert "c04-gbdt-v6mix on v8-mix-relchan/station: no row" in text
    assert "c01-nn-v6mix on v7-relchan/period: a value is not finite" in text


def test_reference_problems_compare_with_the_recorded_scores(tmp_path):
    table = _twin_table()
    for twin, run in TWINS.items():
        (tmp_path / run).mkdir(parents=True)
        (tmp_path / run / "scores.csv").write_text(
            "variant,split,n,one_minus_rmse,ci_low,ci_high,rmse,auc,auc_low,auc_high\n"
            f"v1-base,period,2000,{0.8 if twin.startswith('c01') else 0.8001},"
            "0.7,0.9,0.2,0.6,0.5,0.7\n"
        )
    problems = s1b.reference_problems(table[table["variant"] == "v1-base"], TWINS, tmp_path)
    assert problems == [
        "c04-gbdt-v6mix on v1-base/period: one_minus_rmse 0.8 differs from the recorded 0.8001"
    ]


# --- review findings: hidden files and a missing snapshot -----------------------------------------


def test_file_hashes_skip_hidden_files(tmp_path):
    folder = tmp_path / "configs" / "variants"
    (folder / ".cache").mkdir(parents=True)
    (folder / "v1-base.yaml").write_bytes(b"id: v1-base\n")
    (folder / ".DS_Store").write_bytes(b"finder")
    (folder / ".cache" / "x.yaml").write_bytes(b"x")
    assert list(s1b.file_hashes(tmp_path, ("configs/variants",))) == [
        "configs/variants/v1-base.yaml"
    ]


def test_variant_structure_ignores_hidden_files(tmp_path):
    set_a, set_b, decisions = _registry(tmp_path)
    (set_b / ".DS_Store").write_bytes(b"finder")
    assert s1b.variant_b_problems(set_a, set_b, decisions) == []


def test_snapshot_check_names_the_remedy_when_the_snapshot_is_missing(tmp_path):
    lines, problems = [], []
    s1b.snapshot_check(lines, problems, tmp_path)
    assert problems == [
        "scratch/s1b_before.sha256 is missing; it is committed, restore it with "
        "`git checkout -- scratch/s1b_before.sha256`"
    ]

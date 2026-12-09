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

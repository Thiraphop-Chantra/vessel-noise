"""Stage S1 check (criterion C4; SPEC AC5): decisions before the frozen validation sets."""

import subprocess

import pytest

from vnoise.checks import s1

MANIFEST = "data/processed/val/MANIFEST.sha256"
CONFIG = "configs/variants/v1-base.yaml"


class FakeGit:
    """A linear history: commits listed oldest first."""

    def __init__(self, history, *, adds=None, texts=None, touches=None, files=None):
        self.history = list(history)
        self.adds = adds or {}
        self.texts = texts or {}
        self.touches = touches or {}
        self.files = files or {}

    def show(self, commit, path):
        return self.files.get((commit, path))

    def is_ancestor(self, older, newer):
        return self.history.index(older) <= self.history.index(newer)

    def first_add(self, path):
        return self.adds.get(path)

    def first_with_text(self, path, text):
        return self.texts.get((path, text))

    def touching(self, path):
        return list(self.touches.get(path, []))

    def is_strict_ancestor(self, older, newer):
        return self.history.index(older) < self.history.index(newer)


def _git(
    decision_commit: str | None = "c1",
    config_commits: tuple[str, ...] = ("c1",),
    manifest_commit: str | None = "c2",
):
    return FakeGit(
        ["c1", "c2", "c3"],
        adds={MANIFEST: manifest_commit} if manifest_commit else {},
        texts={(s1.DECISIONS_REL, "### D-011 "): decision_commit} if decision_commit else {},
        touches={CONFIG: list(config_commits)},
    )


def test_decision_before_manifest_passes():
    assert s1.commit_order_problems(_git(), [(CONFIG, "D-011")], MANIFEST) == []


def test_decision_after_manifest_fails():
    problems = s1.commit_order_problems(_git(decision_commit="c3"), [(CONFIG, "D-011")], MANIFEST)
    assert len(problems) == 1 and "D-011" in problems[0]


def test_decision_in_the_manifest_commit_fails():
    problems = s1.commit_order_problems(_git(decision_commit="c2"), [(CONFIG, "D-011")], MANIFEST)
    assert problems and "D-011" in problems[0]


def test_config_changed_after_manifest_fails():
    git = _git(config_commits=("c1", "c3"))
    problems = s1.commit_order_problems(git, [(CONFIG, "D-011")], MANIFEST)
    assert len(problems) == 1 and CONFIG in problems[0] and "c3" in problems[0]


def test_uncommitted_config_fails():
    problems = s1.commit_order_problems(_git(config_commits=()), [(CONFIG, "D-011")], MANIFEST)
    assert problems and "not committed" in problems[0]


def test_missing_decision_fails():
    problems = s1.commit_order_problems(_git(decision_commit=None), [(CONFIG, "D-011")], MANIFEST)
    assert problems and "D-011" in problems[0]


def test_manifest_not_committed_is_reported_once():
    problems = s1.commit_order_problems(_git(manifest_commit=None), [(CONFIG, "D-011")], MANIFEST)
    assert problems == [f"{MANIFEST} is not committed"]


def test_forbidden_citations_are_found():
    text = "Why: the leaderboard moved; the test csv values look like this; see F-43."
    assert len(s1.forbidden_citations(text)) == 3
    assert s1.forbidden_citations("Why: F-11, F-12 and BRIEF §1 (physics).") == []
    assert s1.forbidden_citations("Why: F-04 (metric) and F-24.") == []


def test_decision_entries_parse_headings():
    text = (
        "# DECISIONS\n\n### D-010 — Splits   (date)\n- Decision: x\n- Why: F-09\n\n"
        "### D-011 — Variant v1-base   (date)\n- Decision: `configs/variants/v1-base.yaml`\n"
    )
    entries = s1.decision_entries(text)
    assert sorted(entries) == ["D-010", "D-011"]
    assert "F-09" in entries["D-010"] and "configs/variants/v1-base.yaml" in entries["D-011"]
    assert "D-011" not in entries["D-010"]


# --- frozen content and the build record ---------------------------------------------------------

ENTRY_A = "### D-011 — Variant v1-base   (date)\n- Decision: `configs/variants/v1-base.yaml` A\n"
ENTRY_B = "### D-011 — Variant v1-base   (date)\n- Decision: `configs/variants/v1-base.yaml` B\n"


def _frozen_git(manifest_then="sums v1\n", decisions_then=ENTRY_A):
    return FakeGit(
        ["c1", "c2", "c3"],
        adds={MANIFEST: "c2"},
        files={("c2", MANIFEST): manifest_then, ("c2", s1.DECISIONS_REL): decisions_then},
    )


def test_frozen_content_unchanged_passes():
    assert s1.frozen_content_problems(_frozen_git(), ["D-011"], "sums v1\n", ENTRY_A) == []


def test_manifest_changed_after_first_commit_fails():
    problems = s1.frozen_content_problems(_frozen_git(), ["D-011"], "sums v2\n", ENTRY_A)
    assert len(problems) == 1 and "MANIFEST" in problems[0]


def test_decision_text_changed_after_freeze_fails():
    problems = s1.frozen_content_problems(_frozen_git(), ["D-011"], "sums v1\n", ENTRY_B)
    assert len(problems) == 1 and "D-011" in problems[0]


def _build(seed=1_001_001, n=2000):
    return {
        "git_commit": "c2",
        "n": n,
        "sets": [{"variant": "v1-base", "split": "period", "seed": seed, "n": n, "file": "f.npz"}],
    }


def _seed(variant, split):
    return 1_001_001


def test_build_record_with_declared_seeds_passes():
    git = FakeGit(["c1", "c2"], texts={(s1.DECISIONS_REL, "### D-011 "): "c1"})
    problems = s1.build_record_problems(_build(), git, ["D-011"], 2000, _seed, {"f.npz": 2000})
    assert problems == []


def test_build_record_must_use_declared_seeds_and_size():
    git = FakeGit(["c1", "c2"], texts={(s1.DECISIONS_REL, "### D-011 "): "c1"})
    wrong_seed = s1.build_record_problems(
        _build(seed=7), git, ["D-011"], 2000, _seed, {"f.npz": 2000}
    )
    assert len(wrong_seed) == 1 and "seed" in wrong_seed[0]
    small = s1.build_record_problems(_build(n=500), git, ["D-011"], 2000, _seed, {"f.npz": 500})
    assert small and all("500" in problem for problem in small)


def test_build_commit_must_contain_the_decisions():
    git = FakeGit(["c1", "c2", "c3"], texts={(s1.DECISIONS_REL, "### D-011 "): "c3"})
    problems = s1.build_record_problems(_build(), git, ["D-011"], 2000, _seed, {"f.npz": 2000})
    assert len(problems) == 1 and "D-011" in problems[0]


def test_subprocess_git_reads_the_real_history():
    try:
        root = subprocess.run(
            ["git", "rev-list", "--max-parents=0", "HEAD"],
            cwd=s1.paths.ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()[0]
    except (OSError, subprocess.CalledProcessError, IndexError):
        pytest.skip("not a git checkout")
    git = s1.SubprocessGit()
    assert git.first_add("SPEC.md") == root  # the oldest add, not the newest
    assert git.first_with_text(s1.DECISIONS_REL, "### D-001 ") == root
    later = git.first_with_text(s1.DECISIONS_REL, "### D-005 ")
    assert later and later != root
    assert git.is_strict_ancestor(root, later) and not git.is_strict_ancestor(later, root)
    assert not git.is_strict_ancestor(root, root) and git.is_ancestor(root, root)
    assert root in git.touching("SPEC.md")
    assert "# Spec" in git.show(root, "SPEC.md")
    # paths and text with several matching commits: the oldest must be returned
    first_code = git.first_add("src/vnoise")
    assert all(git.is_ancestor(first_code, commit) for commit in git.touching("src/vnoise"))
    assert git.first_with_text(s1.DECISIONS_REL, "### D-00") == root

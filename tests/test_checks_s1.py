"""Stage S1 check (criterion C4; SPEC AC5): decisions before the frozen validation sets."""

from vnoise.checks import s1

MANIFEST = "data/processed/val/MANIFEST.sha256"
CONFIG = "configs/variants/v1-base.yaml"


class FakeGit:
    """A linear history: commits listed oldest first."""

    def __init__(self, history, *, adds=None, texts=None, touches=None):
        self.history = list(history)
        self.adds = adds or {}
        self.texts = texts or {}
        self.touches = touches or {}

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

"""Candidate check of stage S2 (vnoise.checks.candidates): C4, C5 and the card contract."""

import yaml

from vnoise.checks import candidates as check
from vnoise.io.checksums import file_digest

CID = "c01-nn-v6mix"
CARD_REL = f"candidates/{CID}/card.yaml"
DECISIONS = (
    "# DECISIONS\n\n### D-020 — method   (x)\n- Decision: rules\n\n"
    f"### D-021 — Candidate `{CID}`   (x)\n- Decision: cid `{CID}`\n"
)


class FakeGit:
    """Commits named by integers in order: an older number is an ancestor of a newer one."""

    def __init__(self, heading=None, card=None):
        self.heading, self.card = heading, card

    def first_add(self, path):
        return self.card if path == CARD_REL else None

    def first_with_text(self, path, text):
        return self.heading if text.startswith("### D-021 ") else None

    def touching(self, path):
        return []

    def is_ancestor(self, older, newer):
        return int(older) <= int(newer)

    def is_strict_ancestor(self, older, newer):
        return int(older) < int(newer)

    def show(self, commit, path):
        return None


def _card(**changes):
    card = {
        "cid": CID, "created_utc": "x", "git_commit": "3", "variant_ids": ["v6-mix"],
        "family": "nn-tfmixer", "seeds": [1], "train_data": "x", "val_scores": {},
        "calibration_split": "data/processed/val (frozen sets)", "infer_cmd": "x",
        "submission_sha256": "0" * 64, "decision": "D-021", "train_commit": "2",
    }  # fmt: skip
    card.update(changes)
    return card


def test_card_problems_need_every_field_and_the_folder_name():
    assert check.card_problems(CID, _card()) == []
    card = _card()
    del card["seeds"]
    assert check.card_problems(CID, card) == ["missing field 'seeds'"]
    assert any("differs" in p for p in check.card_problems("c02-other", _card()))
    assert check.card_problems(CID, ["not", "a", "mapping"]) == ["card.yaml is not a mapping"]


def test_s0_constant_candidate_is_recognised_and_nothing_else():
    s0 = {"cid": "c00-constant", "family": "constant", "variant_ids": [],
          "calibration_split": "none"}  # fmt: skip
    assert check.is_s0_constant("c00-constant", s0)
    assert not check.is_s0_constant("c00-constant", {**s0, "variant_ids": ["v1-base"]})
    assert not check.is_s0_constant(CID, _card())


def test_decision_committed_before_card_and_inside_the_training_commit_passes():
    problems, entry = check.decision_problems(FakeGit(heading="1", card="3"), CID, _card(),
                                              DECISIONS, CARD_REL)  # fmt: skip
    assert problems == [] and entry == "D-021"


def test_decision_committed_with_or_after_the_card_fails():
    problems, _ = check.decision_problems(FakeGit(heading="3", card="3"), CID, _card(),
                                          DECISIONS, CARD_REL)  # fmt: skip
    assert any("not committed before the card" in p for p in problems)


def test_decision_missing_from_the_training_commit_fails():
    card = _card(train_commit="1")
    problems, _ = check.decision_problems(FakeGit(heading="2", card="3"), CID, card,
                                          DECISIONS, CARD_REL)  # fmt: skip
    assert any("not in train_commit" in p for p in problems)


def test_undeclared_or_twice_declared_candidates_fail():
    problems, entry = check.decision_problems(FakeGit("1", "3"), CID, _card(), "# none\n", CARD_REL)
    assert entry is None and "found []" in problems[0]
    twice = DECISIONS + f"\n### D-022 — again `{CID}`   (x)\n- Decision: x\n"
    problems, _ = check.decision_problems(FakeGit("1", "3"), CID, _card(), twice, CARD_REL)
    assert "D-021" in problems[0] and "D-022" in problems[0]


def test_card_decision_must_be_the_declaring_entry():
    problems, _ = check.decision_problems(FakeGit("1", "3"), CID, _card(decision="D-020"),
                                          DECISIONS, CARD_REL)  # fmt: skip
    assert any("is not D-021" in p for p in problems)


def test_calibration_split_must_point_at_our_validation_sets():
    assert check.calibration_problems(_card()) == []
    assert check.calibration_problems(_card(calibration_split="public scores")) != []


def test_variant_ids_must_be_frozen_variants():
    frozen = ["v1-base", "v6-mix"]
    assert check.variant_problems(_card(), frozen) == []
    assert check.variant_problems(_card(variant_ids=[]), frozen) == ["variant_ids is empty"]
    assert check.variant_problems(_card(variant_ids=["v7-new"]), frozen) != []


def test_weights_are_checked_against_their_digest(tmp_path):
    weights = tmp_path / "artifacts" / CID / "model.pt"
    weights.parent.mkdir(parents=True)
    weights.write_bytes(b"weights")
    entry = {"path": f"artifacts/{CID}/model.pt", "sha256": file_digest(weights)}
    assert check.weight_problems(_card(weights=[entry]), tmp_path) == []
    weights.write_bytes(b"changed")
    assert check.weight_problems(_card(weights=[entry]), tmp_path) != []
    assert check.weight_problems(_card(), tmp_path) == ["no weights listed"]


def test_ledger_reads_are_flagged_in_model_code_configs_and_cards(tmp_path):
    files = {
        "src/vnoise/train.py": "x = 1\n",
        "configs/models/a.yaml": "scale: 1.0\n",
        "candidates/c01-a/card.yaml": "cid: c01-a\n",
    }
    for relative, text in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    assert check.ledger_reads(tmp_path) == []
    (tmp_path / "configs/models/a.yaml").write_text("source: chain/LEDGER.md\n")
    (tmp_path / "src/vnoise/train.py").write_text("x = 1\nlines = read('Gate verdicts')\n")
    assert check.ledger_reads(tmp_path) == ["configs/models/a.yaml:1", "src/vnoise/train.py:2"]


def test_the_check_does_not_flag_its_own_patterns(tmp_path):
    own = tmp_path / "src/vnoise/checks/candidates.py"
    own.parent.mkdir(parents=True)
    own.write_text('PATTERN = "ledger"\n')
    other = tmp_path / "src/vnoise/calibrate.py"
    other.write_text("SOURCE = 'chain/LEDGER.md'\n")
    assert check.ledger_reads(tmp_path) == ["src/vnoise/calibrate.py:1"]


def test_check_passes_on_this_repository():
    result = check.run()
    assert result.ok, "\n".join(result.lines)
    assert any(line.startswith("PASS c00-constant") for line in result.lines)
    card = yaml.safe_load((check.CANDIDATES / "c00-constant" / "card.yaml").read_text())
    assert check.is_s0_constant("c00-constant", card)

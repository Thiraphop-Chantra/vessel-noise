"""Candidate check, round 4: Thai citations of scores and the members of ensemble cards."""

import pytest

from vnoise.checks import candidates as check
from vnoise.io.paths import ROOT


def test_thai_phrases_that_cite_scores_or_the_scored_file_are_flagged():
    text = (
        "### D-034 — Candidate `c07-x`   (x)\n"
        "- Why: ค่าเฉลี่ยของ twin บนชุด validation ที่ตรึงและตาราง leave-one-variant-out ของเรา\n\n"
        "### D-035 — Candidate `c08-y`   (x)\n"
        "- Why: คะแนน public ของตัวก่อน, คะแนนบน Public ล่าสุด, กระดานอันดับ, ลีดเดอร์บอร์ด, "
        "ผู้เข้าแข่งขันรายอื่น และไฟล์ test\n"
    )
    assert check.citation_problems(text, "D-034") == []
    problems = check.citation_problems(text, "D-035")
    assert len(problems) == 6 and all(p.startswith("D-035 cites") for p in problems)


def test_english_and_thai_citations_are_both_reported():
    text = "### D-036 — Candidate `c09-z`   (x)\n- Why: the leaderboard และคะแนนสาธารณะ\n"
    problems = check.citation_problems(text, "D-036")
    assert sorted(problems) == ["D-036 cites 'leaderboard'", "D-036 cites 'คะแนนสาธารณะ'"]


def test_declaring_entries_of_the_committed_candidates_pass_the_scan():
    text = (ROOT / "chain" / "DECISIONS.md").read_text(encoding="utf-8")
    for entry in ("D-031", "D-032"):
        assert check.citation_problems(text, entry) == []


def _ensemble_case():
    record = {
        "family": "ensemble",
        "members": [
            {"name": "01-a", "weight": 0.5, "model_sha256": "a" * 64},
            {"name": "02-b", "weight": 0.5, "model_sha256": "b" * 64},
        ],
    }
    card = {
        "weights": [{"path": "x", "sha256": "a" * 64}, {"path": "y", "sha256": "b" * 64}],
        "members": [{"name": "01-a", "weight": 0.5}, {"name": "02-b", "weight": 0.5}],
    }
    return card, record


def test_a_consistent_ensemble_card_passes_and_other_models_are_skipped():
    card, record = _ensemble_case()
    assert check.ensemble_problems(card, record) == []
    assert check.ensemble_problems(card, {"family": "gbdt"}) == []
    assert check.ensemble_problems(card, None) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda c, r: c["weights"].pop(), "02-b is missing"),
        (lambda c, r: c["weights"].append({"path": "z", "sha256": "c" * 64}), "3 weights files"),
        (lambda c, r: r["members"][0].update({"weight": 0.6}), "sum to 1"),
        (lambda c, r: c["members"][1].update({"weight": 0.4}), "differ between card"),
        (lambda c, r: c.pop("members"), "differ between card"),
        (lambda c, r: r.update({"members": []}), "lists no member"),
    ],
)
def test_inconsistent_ensemble_cards_fail(change, message):
    card, record = _ensemble_case()
    change(card, record)
    problems = check.ensemble_problems(card, record)
    assert any(message in p for p in problems), problems

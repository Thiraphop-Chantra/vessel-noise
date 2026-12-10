"""Candidate check after plan change PC1: set-B variant ids, the shrink and AC5 version 2."""

import numpy as np
import pandas as pd
import pytest

from vnoise import eval as ev
from vnoise import train_lovo as lovo
from vnoise.checks import candidates as check
from vnoise.io.checksums import file_digest

TABLE_REL = "scratch/s2r3/lovo-test.csv"


class FakeGit:
    """Commits named by integers; the table was first added at ``table``."""

    def __init__(self, table: str | None = "2"):
        self.table = table

    def first_add(self, path):
        return self.table if path == TABLE_REL else None

    def first_with_text(self, path, text):
        return None

    def touching(self, path):
        return []

    def is_ancestor(self, older, newer):
        return int(older) <= int(newer)

    def is_strict_ancestor(self, older, newer):
        return int(older) < int(newer)

    def show(self, commit, path):
        return None


def _write_table(root, best=0.8):
    rows = []
    for lam in lovo.LAMBDA_GRID:
        for h in lovo.HELD_OUT:
            for split in ev.VAL_SPLITS:
                rows.append({"held_out": h, "split": split, "lambda": lam,
                             "one_minus_rmse": 0.9 - (lam - best) ** 2, "ci_low": 0.0,
                             "ci_high": 1.0, "prior_mean": 0.37})  # fmt: skip
    path = root / TABLE_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def _case(root, lam=0.8):
    table = _write_table(root)
    calibration = {"lambda": lam, "prior_mean": 0.37, "table_path": TABLE_REL,
                   "table_sha256": file_digest(table)}  # fmt: skip
    card = {"cid": "c05-gbdt-v7relchan", "train_commit": "3", "calibration": dict(calibration)}
    record = {"calibration": {**calibration, "rule": "D-030"}, "train_mean_share": 0.37}
    return card, record


def test_set_b_variants_are_frozen_variants():
    frozen = check.frozen_variants()
    assert {"v7-relchan", "v8-mix-relchan", "v1-base", "v6-mix"} <= set(frozen)
    card = {"variant_ids": ["v7-relchan"]}
    assert check.variant_problems(card, frozen) == []
    assert check.variant_problems({"variant_ids": ["v9-new"]}, frozen) != []


def test_cid_number():
    assert check.cid_number("c05-gbdt-v7relchan") == 5
    assert check.cid_number("c00-constant") == 0
    assert check.cid_number("bad") == -1


def test_a_consistent_shrink_passes(tmp_path):
    card, record = _case(tmp_path)
    assert check.shrink_problems(card, record, FakeGit(), tmp_path) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda c, r, t: c["calibration"].update({"lambda": 0.7}), "lambda*"),
        (lambda c, r, t: c["calibration"].update({"lambda": 0.75}), "grid"),
        (lambda c, r, t: c["calibration"].update({"table_sha256": "0" * 64}), "SHA-256"),
        (lambda c, r, t: c.pop("calibration"), "missing"),
        (lambda c, r, t: r.pop("calibration"), "run.json"),
        (lambda c, r, t: r.update({"train_mean_share": 0.5}), "mean share"),
        (lambda c, r, t: c.update({"train_commit": "1"}), "train_commit"),
        (lambda c, r, t: t.write_text("changed"), "SHA-256"),
    ],
)
def test_inconsistent_shrinks_fail(tmp_path, change, message):
    card, record = _case(tmp_path)
    change(card, record, tmp_path / TABLE_REL)
    problems = check.shrink_problems(card, record, FakeGit(), tmp_path)
    assert any(message in p for p in problems), problems


def test_uncommitted_table_fails(tmp_path):
    card, record = _case(tmp_path)
    problems = check.shrink_problems(card, record, FakeGit(table=None), tmp_path)
    assert any("not committed" in p for p in problems)


def test_card_and_run_record_must_agree(tmp_path):
    card, record = _case(tmp_path)
    record["calibration"]["prior_mean"] = 0.38
    record["train_mean_share"] = 0.38
    problems = check.shrink_problems(card, record, FakeGit(), tmp_path)
    assert any("differs between card and run.json" in p for p in problems)


def test_declaring_entry_must_not_cite_scores_or_the_scored_file():
    text = (
        "### D-031 — Candidate `c05-x`   (x)\n- Why: lambda from our table\n\n"
        "### D-032 — Candidate `c06-y`   (x)\n- Why: its public score and the leaderboard\n"
    )
    assert check.citation_problems(text, "D-031") == []
    problems = check.citation_problems(text, "D-032")
    assert len(problems) == 2 and all("D-032 cites" in p for p in problems)
    assert check.citation_problems(text, None) == []


def test_lambda_grid_values_survive_a_round_trip_through_the_table(tmp_path):
    table = _write_table(tmp_path, best=0.3)
    assert lovo.lambda_from_table(table) == 0.3
    assert np.isclose(lovo.LAMBDA_GRID, np.round(np.linspace(0, 1, 11), 1)).all()

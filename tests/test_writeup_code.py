"""Scripts of the write-up folder (stage W1): upload records, the PC1 timeline, number checks."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "writeup" / "code"))

import evidence_sources as sources  # noqa: E402

LOG_FIRST = (
    "- 2026-12-08 H2 — the page was read at 15:39 UTC: one entry, c01-nn-v6mix "
    "(Zindi ID DDAUfY3R) public 0.650029874, details Share Added Vessel 0.349970125 (RMSE) "
    "and Score Added Vessel 0.506188888; c02 is not listed yet"
)
LOG_SECOND = (
    "- 2026-12-09 H2 — uploaded c03 then c04 about 04:20 UTC; page: c03 xeW7AxJY public "
    "0.664866347 (Share Added Vessel 0.335133652, Score Added Vessel 0.543266666), c04 2HfL53YD "
    "public 0.686611885 (0.313388114, 0.500533333); total 4/200; both above c01 (0.650) and "
    "c04 (0.686611885) leads"
)
RECORDS = f"""# heading

## Gate verdicts and approvals (one line each)
- H0 approved 2026-12-08 (user)
- H2 2026-12-08 uploaded c01-nn-v6mix → public 0.650029874 (Zindi ID DDAUfY3R)
- H2 2026-12-09 uploaded c03-nnrel-v6mix → public 0.664866347 (Zindi ID xeW7AxJY)
- H2 2026-12-09 uploaded c04-gbdt-v6mix → public 0.686611885 (Zindi ID 2HfL53YD)
- PC1 approved 2026-12-09 (user in the planner chat)
- U2 question posted 2026-12-09 13:00 UTC https://example.org/discussions/37302 (planner)
- S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)
- H2 2026-12-11 uploaded c00-constant → public 0.753867825 (Zindi ID AbCd1234)

## Log (newest last)
{LOG_FIRST}
{LOG_SECOND}
"""


def test_uploads_are_read_from_the_gate_lines_with_their_public_detail():
    table = sources.read_uploads(RECORDS)
    assert table["cid"].tolist() == [
        "c01-nn-v6mix", "c03-nnrel-v6mix", "c04-gbdt-v6mix", "c00-constant"]  # fmt: skip
    first = table.iloc[0]
    assert first["date_utc"] == "2026-12-08" and first["zindi_id"] == "DDAUfY3R"
    assert first["public_one_minus_rmse"] == pytest.approx(0.650029874)
    assert first["public_rmse"] == pytest.approx(0.349970125)
    assert first["public_auc"] == pytest.approx(0.506188888)
    assert first["reported_time_utc"] == "15:39"
    assert table["public_auc"].tolist()[1:3] == pytest.approx([0.543266666, 0.500533333])
    assert table["reported_time_utc"].tolist()[1:3] == ["04:20", "04:20"]


def test_an_upload_without_a_log_entry_has_no_auc():
    last = sources.read_uploads(RECORDS).iloc[-1]
    assert last["cid"] == "c00-constant" and np.isnan(last["public_auc"])
    assert np.isnan(last["public_rmse"]) and last["reported_time_utc"] == ""


def test_log_detail_can_come_from_the_log_archive():
    head, log = RECORDS.split("## Log")
    archived = "# archive\n" + log
    table = sources.read_uploads(head + "## Log (newest last)\n", archived)
    assert table["public_auc"].tolist()[:3] == pytest.approx(
        [0.506188888, 0.543266666, 0.500533333]
    )


def test_a_detail_that_does_not_add_up_to_one_is_not_taken():
    broken = RECORDS.replace("0.349970125 (RMSE)", "0.449970125 (RMSE)")
    first = sources.read_uploads(broken).iloc[0]
    assert np.isnan(first["public_auc"])


def test_gate_events_of_the_plan_change_are_read():
    events = sources.read_gate_events(RECORDS)
    assert events["pc1_approved"] == "2026-12-09"
    assert events["u2_posted"] == "2026-12-09 13:00"
    assert events["s1b_review_pass"] == "2026-12-10"


def test_commit_times_are_given_in_utc():
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    assert sources.commit_time_utc("61bb33c") == "2026-12-09T17:09:02Z"
    commit = sources.first_commit_with("### D-101", "chain/DECISIONS.md")
    assert commit.startswith("147bfa9")
    assert sources.first_commit_adding("configs/variants-b/v7-relchan.yaml").startswith("daa3684")


def test_no_variant_file_changed_after_the_freeze():
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    check = sources.variants_frozen_check()
    assert check["freeze_commit"].startswith("61bb33c")
    assert check["commits_after_freeze"] == 0 and check["files_changed_after_freeze"] == []
    assert check["set_a_commits_after_its_freeze"] == 0
    assert check["review_pass_commit"].startswith("985cc31")
    assert check["commits_after_review_pass"] == 0


def test_review_verdict_commit_is_the_one_that_recorded_the_verdict_line():
    """The plan table quotes the verdict text earlier, in the row that waits for it."""
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    commit = sources.review_pass_commit()
    assert commit.startswith("985cc31")
    assert sources.commit_time_utc(commit) == "2026-12-10T09:17:00Z"
    before = sources.git("show", f"{commit}~1:chain/LEDGER.md")
    assert "- S1b review: PASS 2026" not in before
    assert "- S1b review: PASS 2026" in sources.git("show", f"{commit}:chain/LEDGER.md")


def test_timeline_orders_the_events_of_the_plan_change():
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    uploads = sources.read_uploads(
        (ROOT / "chain" / "LEDGER.md").read_text(encoding="utf-8"),
        (ROOT / "chain" / "log-archive.md").read_text(encoding="utf-8"),
    )
    table = sources.timeline(uploads, sources.read_gate_events(
        (ROOT / "chain" / "LEDGER.md").read_text(encoding="utf-8")))  # fmt: skip
    events = table["event"].tolist()
    order = [
        "first_public_score",
        "pc1_approved",
        "set_b_hypothesis_declared",
        "set_b_variants_declared",
        "set_b_variant_files_added",
        "set_b_validation_frozen",
        "s1b_review_pass",
        "first_set_b_model_trained",
        "first_set_b_upload",
    ]
    positions = [events.index(name) for name in order]
    assert positions == sorted(positions)
    known = table[table["utc"].str.len() == 20]
    assert known["utc"].is_monotonic_increasing
    row = table.set_index("event").loc["set_b_validation_frozen"]
    assert row["commit"].startswith("61bb33c") and row["utc"] == "2026-12-09T17:09:02Z"
    first_b = table.set_index("event").loc["first_set_b_upload"]
    assert "c05-gbdt-v7relchan" in first_b["detail"] and "0.670460021" in first_b["detail"]


# --- check_numbers: every number of RESULTS.md is in the files its section cites ---------------

import check_numbers  # noqa: E402
import check_results  # noqa: E402


def _results(tmp_path):
    folder = tmp_path / "results"
    folder.mkdir()
    (folder / "alpha.csv").write_text(
        "name,score,count,note\nfirst,0.88349,42097,c05 public 0.670460021\nsecond,-0.0312,7,\n"
    )
    (folder / "beta.csv").write_text("name,value,when\nonly,0.5271,2026-12-09T17:09:02Z\n")
    (folder / "constants.json").write_text(
        '{"window_minutes": {"value": 15, "source": "F-01"}, "confidence_percent": {"value": 95}}\n'
    )
    return folder


def _problems(text, folder):
    return [problem.token for problem in check_numbers.check(text, folder)]


def test_numbers_rounded_from_the_cited_file_pass(tmp_path):
    folder = _results(tmp_path)
    text = (
        "## 1. First\n\nThe score is 0.8835 (0.883 to three places) over 42,097 windows of "
        "15 minutes; the change is −0.031 and -0.03, a 95% interval.\n\n"
        "Sources: `writeup/results/alpha.csv`\n"
    )
    assert _problems(text, folder) == []


def test_a_wrong_digit_or_a_number_from_another_section_fails(tmp_path):
    folder = _results(tmp_path)
    text = (
        "## 1. First\n\nThe score is 0.8834 and the other value is 0.5271.\n\n"
        "Sources: `writeup/results/alpha.csv`\n\n"
        "## 2. Second\n\nThe value is 0.5271.\n\nSources: `writeup/results/beta.csv`\n"
    )
    assert _problems(text, folder) == ["0.8834", "0.5271"]


def test_numbers_inside_text_cells_and_percentages_are_found(tmp_path):
    folder = _results(tmp_path)
    text = (
        "## 1. First\n\nPublic score 0.670460021; a share of 88.3% of something.\n\n"
        "Sources: `writeup/results/alpha.csv`\n"
    )
    assert _problems(text, folder) == []


def test_code_spans_identifiers_and_headings_are_not_numbers(tmp_path):
    folder = _results(tmp_path)
    text = (
        "## 3. Third heading 2026\n\nCandidate c07 on v6-mix (D-036, F-33, S2.4) uses "
        "`123.456` and the file `x9.csv`; station 1k is not a number either.\n\n"
        "1. a numbered item\n\nSources: `writeup/results/alpha.csv`\n"
    )
    assert _problems(text, folder) == []


def test_dates_and_times_must_appear_verbatim_in_the_cited_files(tmp_path):
    folder = _results(tmp_path)
    good = "## 1. A\n\nFrozen at 2026-12-09T17:09:02Z.\n\nSources: `writeup/results/beta.csv`\n"
    bad = "## 1. A\n\nFrozen at 2026-12-09T17:09:03Z.\n\nSources: `writeup/results/beta.csv`\n"
    assert _problems(good, folder) == []
    assert _problems(bad, folder) == ["2026-12-09T17:09:03Z"]


def test_a_section_with_numbers_needs_a_source_that_exists(tmp_path):
    folder = _results(tmp_path)
    missing = "## 1. A\n\nThe value is 0.5271.\n"
    gone = "## 1. A\n\nThe value is 0.5271.\n\nSources: `writeup/results/none.csv`\n"
    assert _problems(missing, folder) == ["0.5271"]
    assert [p.reason for p in check_numbers.check(gone, folder)][0].startswith("source file")


# --- check_results: the sections criterion C2 asks for -----------------------------------------


def _document(cases=6, kinds=("strong activity", "weak activity", "interference", "missing data",
                               "failure", "failure")):  # fmt: skip
    rows = "\n".join(f"| {i + 1} | {kinds[i % len(kinds)]} | rule |" for i in range(cases))
    return f"""# Results

## 1. Held-out design

| station | status |
|---|---|
| 2 | held out |

Sources: `writeup/results/holdout_design.csv`

## 2. Controlled evidence on held-out data

| variant | 1 - RMSE | 95% CI |
|---|---|---|
| v6-mix | 0.9 | [0.8, 0.95] |

Sources: `writeup/results/controlled_metrics.csv`

## 3. Real unaugmented data

| station | windows | mean share |
|---|---|---|
| 2 | 10 | 0.2 |

Sources: `writeup/results/real_by_station.csv`

## 4. Case studies

| case | kind | rule |
|---|---|---|
{rows}

Sources: `writeup/results/case_studies.csv`

## 5. Controls: baselines and ablations

| variant | model | excess energy | received level | constant |
|---|---|---|---|---|
| v6-mix | 0.9 | 0.6 | 0.65 | 0.6 |

Sources: `writeup/results/baseline_comparison.csv`, `writeup/results/ablations_mean.csv`

## 6. Site-level map of relative acoustic activity

Figure: `writeup/figures/fig_site_map.png`

| station | windows | first day | last day |
|---|---|---|---|
| 2 | 10 | 2025-10-28 | 2025-12-06 |

Sources: `writeup/results/site_map.csv`, `writeup/results/site_coverage.csv`

## 7. Uncertainty

Day-block bootstrap.

## 8. Interpretability

Figure: `writeup/figures/fig_interpretability.png`

Sources: `writeup/results/interpret_band_minute.csv`

## 9. Public score and our validation

| candidate | validation | public |
|---|---|---|
| c01-nn-v6mix | 0.9 | 0.65 |

Sources: `writeup/results/public_vs_validation.csv`

## 10. Timeline of plan change PC1

| event | time (UTC) | commit |
|---|---|---|
| first_public_score | 2026-12-08 | c92f298 |
| pc1_approved | 2026-12-09 | 147bfa9 |
| set_b_variants_declared | 2026-12-09 | 33c5c78 |
| set_b_validation_frozen | 2026-12-09 | 61bb33c |
| s1b_review_pass | 2026-12-10 | 985cc31 |
| first_set_b_upload | 2026-12-10 | e8bb2b1 |

Variant files changed after the freeze: 0.

Sources: `writeup/results/pc1_timeline.csv`, `writeup/results/variants_frozen_check.json`

## 11. Limitations

- No labels: no window has a ground-truth vessel label.
- Unlabelled observations are not confirmed negatives.
- AIS was not used.
- Levels are not calibrated.
- Our validation score is not an estimate of the score on the scored set.
- The cause of the gap is unknown.
"""


def _folders(tmp_path):
    results, figures = tmp_path / "results", tmp_path / "figures"
    results.mkdir()
    figures.mkdir()
    for name in ("fig_site_map.png", "fig_interpretability.png"):
        (figures / name).write_bytes(b"png")
    (results / "public_scores.csv").write_text("cid,public_one_minus_rmse\nc01-nn-v6mix,0.65\n")
    return results, figures


def test_a_complete_document_passes_the_section_check(tmp_path):
    results, figures = _folders(tmp_path)
    assert check_results.check(_document(), results, figures) == []


def test_a_missing_section_or_figure_is_reported(tmp_path):
    results, figures = _folders(tmp_path)
    text = _document().replace("## 7. Uncertainty", "## 7. Other")
    assert any(
        "uncertainty" in problem.lower() for problem in check_results.check(text, results, figures)
    )
    (figures / "fig_site_map.png").unlink()
    assert any(
        "fig_site_map" in problem for problem in check_results.check(_document(), results, figures)
    )


def test_case_studies_need_five_cases_and_the_four_kinds(tmp_path):
    results, figures = _folders(tmp_path)
    few = check_results.check(_document(cases=4), results, figures)
    assert any("at least 5" in problem for problem in few)
    kinds = ("strong activity", "weak activity", "interference", "failure", "failure", "failure")
    no_missing = check_results.check(_document(kinds=kinds), results, figures)
    assert any("missing data" in problem for problem in no_missing)


def test_every_uploaded_candidate_and_timeline_event_must_be_listed(tmp_path):
    results, figures = _folders(tmp_path)
    (results / "public_scores.csv").write_text(
        "cid,public_one_minus_rmse\nc01-nn-v6mix,0.65\nc02-nn-v4prior,0.65\n"
    )
    assert any("c02-nn-v4prior" in p for p in check_results.check(_document(), results, figures))
    text = _document().replace("| set_b_validation_frozen | 2026-12-09 | 61bb33c |\n", "")
    (results / "public_scores.csv").write_text("cid,public_one_minus_rmse\nc01-nn-v6mix,0.65\n")
    assert any("set_b_validation_frozen" in p for p in check_results.check(text, results, figures))


def test_limitations_and_the_scored_file_name_are_checked(tmp_path):
    results, figures = _folders(tmp_path)
    text = _document().replace("- AIS was not used.\n", "")
    assert any("AIS" in problem for problem in check_results.check(text, results, figures))
    named = _document() + "\nWe looked at " + "Test" + ".csv once.\n"
    assert any("scored file" in problem for problem in check_results.check(named, results, figures))


def test_share_of_a_constant_candidate_is_read_from_the_command_on_its_card():
    import evidence_tables as tables

    card = {
        "cid": "c00-constant",
        "infer_cmd": "./run python -m vnoise.submit constant --share 0.1 --score 0.5 --out x",
    }
    assert tables.constant_share(card) == 0.1
    with pytest.raises(ValueError, match="--share"):
        tables.constant_share({"cid": "c99-model", "infer_cmd": "./run python -m vnoise.infer"})


def test_table_builder_reads_no_submission_file():
    """Submission files list the scored windows; the evidence has no use for them."""
    text = (ROOT / "writeup" / "code" / "evidence_tables.py").read_text(encoding="utf-8")
    assert "submission.csv" not in text


RESULT_TABLES = ROOT / "writeup" / "results"


def _result(name: str):
    import pandas as pd

    path = RESULT_TABLES / name
    if not path.is_file():
        pytest.skip(f"needs the result table {name}")
    return pd.read_csv(path)


def test_unchanged_rows_of_the_control_tables_repeat_the_controlled_scores():
    """One quantity has one interval: the unchanged condition is the controlled result."""
    metrics = _result("controlled_metrics.csv")
    main = metrics[
        (metrics["variant"] == "v6-mix")
        & (metrics["tier"] == "mean")
        & (metrics["model"] == "held-out model")
    ].iloc[0]
    for name in ("ablations_mean.csv", "contrast_probe_heldout_mean.csv"):
        table = _result(name)
        row = table[(table["condition"] == "none") & (table["model"] == "held-out model")].iloc[0]
        for column in ("one_minus_rmse", "ci_low", "ci_high", "auc", "auc_low", "auc_high"):
            assert row[column] == pytest.approx(main[column], abs=1e-9), (name, column)


def test_an_explanation_is_ruled_out_by_twin_scores_only_when_every_twin_still_separates():
    table = _result("gap_explanations.csv")
    by_auc = table[table["value_name"] == "AUC of the twins"]
    ruled_out = by_auc[by_auc["status"] == "ruled out"]
    assert len(ruled_out) >= 1
    assert (ruled_out["value_low"] >= 0.75).all(), ruled_out[["explanation", "value_low"]]
    for text in by_auc["evidence"]:
        assert "no twin falls" not in text


def test_extremes_of_the_time_profiles_are_marked_apart_only_when_their_intervals_are():
    extremes = _result("real_time_extremes.csv")
    hours = _result("real_by_hour.csv")
    assert len(extremes) >= 1
    for row in extremes.to_dict("records"):
        own = hours[hours["site_id"] == row["site_id"]]
        low, high = own.loc[own["share"].idxmin()], own.loc[own["share"].idxmax()]
        assert row["hour_lowest"] == low["hour"] and row["hour_highest"] == high["hour"]
        assert bool(row["hour_extremes_apart"]) == bool(high["share_low"] > low["share_high"])


def test_jitter_explanation_quotes_single_family_twins_not_the_ensembles():
    table = _result("gap_explanations.csv")
    probe = _result("contrast_probe_mean.csv")
    jitter = probe[probe["condition"] == "bg_minute_jitter_6"]
    evidence = table.loc[
        table["explanation"].str.startswith("Background that fluctuates"), "evidence"
    ].iloc[0]
    for family in ("nn-", "gbdt-"):
        own = jitter[jitter["model"].str.match(rf"^twin of c\d\d \({family}")]
        assert len(own) == 3
        assert f"{own['auc'].min():.3f} to {own['auc'].max():.3f}" in evidence, family


def test_summary_of_public_scores_reports_the_constant_candidate_apart_from_the_models():
    import json

    table = _result("public_vs_validation.csv")
    constants = table[table["family"] == "constant"]
    if constants.empty:
        pytest.skip("no constant candidate has an upload line")
    summary = json.loads((RESULT_TABLES / "public_summary.json").read_text(encoding="utf-8"))
    row = constants.iloc[0]
    models = table[table["family"] != "constant"]
    above = int((models["public_one_minus_rmse"] > row["public_one_minus_rmse"]).sum())
    assert summary["constant_candidate"] == row["cid"]
    assert summary["constant_share"] == pytest.approx(0.1)
    assert summary["constant_public"] == pytest.approx(row["public_one_minus_rmse"])
    assert summary["constant_validation"] == pytest.approx(
        row["validation_v8-mix-relchan_one_minus_rmse"]
    )
    assert summary["models_above_constant"] == above


def test_results_document_does_not_call_the_benchmark_row_a_constant():
    """The constant candidate's public score differs from the leaderboard's benchmark row."""
    document = ROOT / "writeup" / "RESULTS.md"
    if not document.is_file():
        pytest.skip("needs the results document")
    text = document.read_text(encoding="utf-8")
    assert "starter notebook's constant" not in text
    assert "constant benchmark" not in text
    assert "benchmark row" in text


def test_timeline_lists_the_uploads_made_after_the_first_set_b_uploads():
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    ledger = (ROOT / "chain" / "LEDGER.md").read_text(encoding="utf-8")
    archive = (ROOT / "chain" / "log-archive.md").read_text(encoding="utf-8")
    table = sources.timeline(
        sources.read_uploads(ledger, archive), sources.read_gate_events(ledger)
    )
    events = table["event"].tolist()
    later = table[table["event"].str.startswith("later_uploads_")]
    assert len(later) >= 1
    first = later.iloc[0]
    assert first["event"] == "later_uploads_2026-12-11"
    assert first["utc"] == "2026-12-11 08:56"
    assert "c00-constant public 0.788895253" in first["detail"]
    assert "c07-ens-nnrel-gbdt-v6mix public 0.679822677" in first["detail"]
    assert events.index(first["event"]) > events.index("first_set_b_upload")


def test_timeline_places_the_declaration_of_the_evidence_design_among_the_uploads():
    """The held-out design of the write-up evidence was committed after the uploads of that
    morning and before their ledger lines were recorded."""
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    ledger = (ROOT / "chain" / "LEDGER.md").read_text(encoding="utf-8")
    archive = (ROOT / "chain" / "log-archive.md").read_text(encoding="utf-8")
    table = sources.timeline(
        sources.read_uploads(ledger, archive), sources.read_gate_events(ledger)
    )
    events = table["event"].tolist()
    design = table.set_index("event").loc["evidence_design_declared"]
    assert design["commit"].startswith("c6b234a")
    assert design["utc"] == "2026-12-11T10:12:21Z"
    assert events.index("evidence_design_declared") > events.index("later_uploads_2026-12-11")
    known = table[table["utc"].str.len() == 20]
    assert known["utc"].is_monotonic_increasing


def test_timeline_gives_each_upload_its_own_time_from_the_log():
    """Two uploads of one day are not both dated by the first reading of the page."""
    if not (ROOT / ".git").exists():
        pytest.skip("needs the git history")
    ledger = (ROOT / "chain" / "LEDGER.md").read_text(encoding="utf-8")
    archive = (ROOT / "chain" / "log-archive.md").read_text(encoding="utf-8")
    table = sources.timeline(
        sources.read_uploads(ledger, archive), sources.read_gate_events(ledger)
    )
    first = table.set_index("event").loc["first_public_score"]
    assert "c01-nn-v6mix public 0.650029874 (15:39 UTC in the log)" in first["detail"]
    assert "c02-nn-v4prior public 0.653424844 (no time in the log)" in first["detail"]
    assert first["utc"] == "2026-12-08 15:39"


def test_results_document_words_the_refreshed_parts_as_the_second_check_asked():
    document = ROOT / "writeup" / "RESULTS.md"
    if not document.is_file():
        pytest.skip("needs the results document")
    text = document.read_text(encoding="utf-8")
    # public scores belong to uploaded candidates, not to their retrained copies
    assert "twins that score high on every frozen validation set score below" not in text
    assert "candidates whose twins score high on every frozen validation set score below" in text
    # the refresh changed more than two tables
    assert "they change the tables of sections 9 and 10 only" not in text
    # the latest events are listed in the order of their times
    line = next(row for row in text.splitlines() if row.startswith("Order of the latest events"))
    assert line.index("08:56") < line.index("10:12:21Z") < line.index("12:04:04Z")

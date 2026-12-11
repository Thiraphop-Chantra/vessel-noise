"""Where every number and table of the paper comes from in ``writeup/RESULTS.md``.

``NUMBERS`` maps the key of a ``\\num{key}`` in ``main.tex`` to its source: ``T`` is a table
cell (section number, index of the table in that section, column header, cells that pick the
row), ``X`` a number in a sentence (section number, regular expression with one group) and
``Pct`` a fraction written as a percentage. ``TABLES`` maps a generated file to the function
that builds it from tables of the results document. ``make_macros.py`` resolves all of them
and refuses any value that is not in the results document verbatim.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping

from make_macros import Pct, Section, Source, SpecError, T, TableText, X, tex

V6_MEAN = {"variant": "v6-mix", "tier": "mean of both"}
ALL_REAL = {"windows from": "all evaluated windows"}
C07 = "c07-ens-nnrel-gbdt-v6mix"
PUBLIC = "public 1 − RMSE"
OMR = "1 − RMSE"
FLAT_BG = "addition constant over time, background-shaped"
JITTER = "background jitter 6 dB per minute"
RICHARDS_BAY, ST_CROIX = "1 Richards Bay", "5 St Croix"
HELD_WEEKS, SELECTION_WEEKS = "held-out weeks", "selection weeks"
SIDE = "windows from"
# Value cells of the table of explanations, told apart by the result file they cite.
TWIN_AUC = r"AUC of the twins: "
PROBE = r" \| contrast_probe_mean\.csv \("

NUMBERS: dict[str, Source] = {
    # Fixed quantities of the task and of the design
    "d.minutes": X("preamble", r"in a (\d+)-minute window"),
    "d.bands": X("6", r"summed over the (\d+) bands"),
    "d.band.lo": X("8", r"\| bands (31\.6)-79\.4 Hz"),
    "d.band.hi": X("8", r"\| bands 3\.2-(7\.9) kHz"),
    "d.minvalid": X("1", r"at least (\d+) valid minutes"),
    "d.lambda": X("0", r"with lambda ([\d.]+) \("),
    "d.blockpct": X("1", r"calendar: (\d+%) of the blocks"),
    "d.blockdays": X("1", r"are (\d+)-day blocks"),
    "d.guardhours": X("1", r"at least (\d+) hours away"),
    "d.nsets": X("1", r"held-out hulls, (\d+) sets of"),
    "d.setsize": X("1", r"sets of ([\d,]+) windows \("),
    "d.ci": X("preamble", r"is a (\d+%) bootstrap interval"),
    "d.boot": X("7", r"clusters: ([\d,]+) resamples"),
    "d.khz": X("5", r"\| bands up to (\d+) kHz only"),
    "d.thr10": X("6", r"with a share of ([\d.]+) or more"),
    "d.thr30": X("3", r"fraction ≥ (0\.3) \| fraction with"),
    # Held-out design
    "h.hulls.held": T("1", 1, "hulls", role="held out in this study"),
    "h.clips.held": T("1", 1, "clips", role="held out in this study"),
    "h.hulls.fit": T("1", 1, "hulls", role="fit (training of the held-out model)"),
    "h.clips.fit": T("1", 1, "clips", role="fit (training of the held-out model)"),
    "h.real.n": X("1", r"addition: ([\d,]+) non-overlapping"),
    "h.sel.durban": T("1", 0, "selection windows (days)", part=0, station="2 Durban"),
    "h.sel.riy": T("1", 0, "selection windows (days)", part=0, station="6 Riy Banks"),
    "m.train.nn": T("0", 0, "training windows", member="nn-tfmixer-rel"),
    "m.train.tree": T("0", 0, "training windows", member="gbdt-hgb"),
    "h.train.seconds": X("0", r"held-out model: ([\d.]+) s on CPU"),
    # Known additions on held-out data
    "c.v6.omr": T("2", 0, OMR, V6_MEAN),
    "c.v6.ci": T("2", 0, "95% CI", V6_MEAN),
    "c.v6.n": T("2", 0, "windows", V6_MEAN),
    "c.v6.st.omr": T("2", 0, OMR, variant="v6-mix", tier="held-out stations"),
    "c.v6.wk.omr": T("2", 0, OMR, variant="v6-mix", tier="held-out weeks"),
    "c.min.omr": T("2", 0, OMR, variant="v7-relchan", tier="mean of both"),
    "c.max.omr": T("2", 0, OMR, variant="v5-data", tier="mean of both"),
    "c.rmse.lo": T("2", 2, "RMSE", {"variant": "v6-mix", "true share": "0"}),
    "c.rmse.hi": T("2", 2, "RMSE", {"variant": "v6-mix", "true share": "(0.6, 1]"}),
    "c.slope": T("2", 5, "slope", variant="v6-mix", tier="both tiers"),
    "c.slope.ci": T("2", 5, "95% CI", variant="v6-mix", tier="both tiers"),
    "c.err.noadd": X("2", r"held-out stations: (\d+) of \d+\."),
    "c.err.top": X("2", r"held-out stations: \d+ of (\d+)\."),
    "b.excess": T("5", 0, "excess energy", V6_MEAN),
    "b.level": T("5", 0, "received level", V6_MEAN),
    "b.const": T("5", 0, "constant", V6_MEAN),
    "b.gain": T("5", 0, "gain over excess energy", V6_MEAN),
    "b.gain.ci": T("5", 0, "95% CI", V6_MEAN),
    # Real windows
    "r.days": T("3", 0, "station-days", ALL_REAL),
    "r.mean": T("3", 0, "mean share", ALL_REAL),
    "r.median": T("3", 0, "median share", ALL_REAL),
    "r.act10": Pct(T("3", 0, "fraction ≥ 0.1", ALL_REAL)),
    "r.act30": Pct(T("3", 0, "fraction ≥ 0.3", ALL_REAL)),
    "r.rank": T("3", 0, "rank correlation with excess energy", ALL_REAL),
    "r.min": T("3", 1, "mean share", station="3 Cape Recife"),
    "r.max": T("3", 1, "mean share", station="9 Fish Hoek"),
    "r.rb.held": T("3", 2, "mean share", {"station": RICHARDS_BAY, SIDE: HELD_WEEKS}),
    "r.rb.sel": T("3", 2, "mean share", {"station": RICHARDS_BAY, SIDE: SELECTION_WEEKS}),
    "r.sc.held": T("3", 2, "mean share", {"station": ST_CROIX, SIDE: HELD_WEEKS}),
    "r.sc.sel": T("3", 2, "mean share", {"station": ST_CROIX, SIDE: SELECTION_WEEKS}),
    # Cases
    "k.id.strong": T("4", 0, "case", {"rule id": "clear_event"}),
    "k.id.weak": T("4", 0, "case", {"rule id": "weak_activity"}),
    "k.id.interference": T("4", 0, "case", {"rule id": "interference_like"}),
    "k.id.missing": T("4", 0, "case", {"rule id": "missing_data"}),
    "k.id.disagree": T("4", 0, "case", {"rule id": "members_disagree"}),
    "k.id.miss": T("4", 0, "case", {"rule id": "controlled_miss"}),
    "k1.share": T("4", 0, "predicted share", {"rule id": "clear_event"}),
    "k1.rise": X("4", r"Case 1 \(`clear_event`\): .*?Loudest minute ([\d.]+) dB"),
    "k2.share": T("4", 0, "predicted share", {"rule id": "weak_activity"}),
    "k2.rule": X("4", r"predicted share is closest to ([\d.]+)\. "),
    "k.pct.lo": X("4", r"Case 2 \(`weak_activity`\): .*?share is at percentile ([\d.]+) "),
    "k.pct.hi": X("4", r"Case 1 \(`clear_event`\): .*?share is at percentile ([\d.]+) "),
    "k2.base": T("4", 0, "excess-energy baseline", {"rule id": "weak_activity"}),
    "k3.share": T("4", 0, "predicted share", {"rule id": "interference_like"}),
    "k3.khz": X("4", r"confined to the bands above (\d+) kHz"),
    "k4.valid": T("4", 0, "valid minutes", {"rule id": "missing_data"}),
    "k4.base": T("4", 0, "excess-energy baseline", {"rule id": "missing_data"}),
    "k4.share": T("4", 0, "predicted share", {"rule id": "missing_data"}),
    "k5.nn": T("4", 0, "network member", {"rule id": "members_disagree"}),
    "k5.tree": T("4", 0, "tree member", {"rule id": "members_disagree"}),
    "k6.true": T("4", 0, "true share", {"rule id": "controlled_miss"}),
    "k6.pred": T("4", 0, "predicted share", {"rule id": "controlled_miss"}),
    "k6.cpa": X("4", r"lies ([\d.]+) minutes before the window starts"),
    # Map
    "m.level.lo": T("6", 0, "total level, median (dB)", station="10 Sea Point"),
    "m.level.hi": T("6", 0, "total level, median (dB)", station="3 Cape Recife"),
    "m.days.lo": T("6", 0, "days", station="10 Sea Point"),
    "m.days.hi": T("6", 0, "days", station="1 Richards Bay"),
    "m.date.first": T("6", 0, "dates (export clock)", part=0, station="7 St Francis"),
    "m.date.last": T("6", 0, "dates (export clock)", part=1, station="2 Durban"),
    # Controls and ablations
    "a.shuffle": T("5", 2, OMR, condition="minutes shuffled"),
    "a.timeavg": T("5", 2, OMR, condition="every band averaged over time"),
    "a.bestconst": T("5", 2, "best constant", condition="every band averaged over time"),
    "a.timeavg.nn": T("5", 2, OMR + ", network", condition="every band averaged over time"),
    "a.timeavg.tree": T("5", 2, OMR + ", trees", condition="every band averaged over time"),
    "a.low": T("5", 2, OMR, condition="bands up to 1 kHz only"),
    "a.high": T("5", 2, OMR, condition="bands above 1 kHz only"),
    "p.jitdb": X("5", r"\| background jitter (6) dB per minute"),
    "p.jit6": T("5", 3, OMR, condition=JITTER),
    "p.jit6.auc": T("5", 3, "AUC", condition=JITTER),
    "p.flat": T("5", 3, OMR, condition="addition constant over time (clip spectrum)"),
    "p.flatbg": T("5", 3, OMR, condition=FLAT_BG),
    "p.flatbg.auc": T("5", 3, "AUC", condition=FLAT_BG),
    # What drives the predictions
    "i.n": X("8", r"Over the ([\d,]+) windows with an addition"),
    "i.corr": X("8", r"cell map of a window is ([\d.]+),"),
    "i.above": X("8", r"and ([\d.]+) of the windows have a correlation above"),
    "i.half": X("8", r"have a correlation above ([\d.]+)\."),
    "i.band.lowhi": X("8", r"\| bands 31\.6-(79\.4) Hz"),
    "i.occ.low": T("8", 2, "rise", blanked="bands 31.6-79.4 Hz"),
    "i.occ.low.ci": T("8", 2, "95% CI", blanked="bands 31.6-79.4 Hz"),
    "i.occ.minute": T("8", 2, "rise", blanked="minute 1"),
    "i.tree.shape": T("8", 3, "rise of the RMSE", {"feature group": "spectral shape"}),
    "i.tree.contrast": T(
        "8", 3, "rise of the RMSE", {"feature group": "time contrast, 3.2-7.9 kHz"}
    ),
    # Public score and validation
    "s.nmodels": X("9", r"Uploaded model candidates: (\d+);"),
    "s.pub.min": X("9", r"runs from ([\d.]+) to [\d.]+ and their public AUC"),
    "s.pub.max": X("9", r"runs from [\d.]+ to ([\d.]+) and their public AUC"),
    "s.auc.min": X("9", r"their public AUC from ([\d.]+) to"),
    "s.auc.max": X("9", r"their public AUC from [\d.]+ to ([\d.]+),"),
    "s.val.min": X("9", r"twins score ([\d.]+) to"),
    "s.val.max": X("9", r"twins score [\d.]+ to ([\d.]+) with"),
    "s.vauc.min": X("9", r"with an AUC of ([\d.]+) to [\d.]+ on `v8"),
    "s.vauc.max": X("9", r"with an AUC of [\d.]+ to ([\d.]+) on `v8"),
    "s.const.share": X("9", r"submits a share of ([\d.]+) for every window"),
    "s.const.pub": X("9", r"On the public board it scores ([\d.]+):"),
    "s.const.val": X("9", r"the constant scores ([\d.]+) on"),
    "s.bench": X("9", r"\(FACTS F-42\): ([\d.]+);"),
    "s.c07.val": X("0", r"validation sets of `v8-mix-relchan` \(([\d.]+)\)"),
    "s.pairs.same": T("9", 1, "same order", {"validation column": "v8-mix-relchan"}),
    "s.pairs.all": T("9", 1, "pairs", {"validation column": "v8-mix-relchan"}),
    # Explanations of the gap
    "e.shuffle.lo": X("9", TWIN_AUC + r"([\d.]+) to [\d.]+" + PROBE + r"minute_shuffle\)"),
    "e.shuffle.hi": X("9", TWIN_AUC + r"[\d.]+ to ([\d.]+)" + PROBE + r"minute_shuffle\)"),
    "e.setb.lo": X("9", r"best earlier candidate [\d.]+\): ([\d.]+) to [\d.]+ \|"),
    "e.setb.hi": X("9", r"best earlier candidate [\d.]+\): [\d.]+ to ([\d.]+) \|"),
    "e.jit.tree.lo": X("9", r"tree models to an AUC of ([\d.]+) to [\d.]+,"),
    "e.jit.tree.hi": X("9", r"tree models to an AUC of [\d.]+ to ([\d.]+),"),
    "e.jit.nn.lo": X("9", r"network models keep an AUC of ([\d.]+) to [\d.]+,"),
    "e.jit.nn.hi": X("9", r"network models keep an AUC of [\d.]+ to ([\d.]+),"),
    "e.pub.nn.lo": X("9", r"have a public AUC of ([\d.]+) to [\d.]+;"),
    "e.pub.nn.hi": X("9", r"have a public AUC of [\d.]+ to ([\d.]+);"),
    "e.flat.auc.lo": X("9", TWIN_AUC + r"([\d.]+) to [\d.]+" + PROBE + r"flat_matched"),
    "e.flat.auc.hi": X("9", TWIN_AUC + r"[\d.]+ to ([\d.]+)" + PROBE + r"flat_matched"),
    "e.flat.omr.lo": X("9", r"1 - RMSE between ([\d.]+) and [\d.]+,"),
    "e.flat.omr.hi": X("9", r"1 - RMSE between [\d.]+ and ([\d.]+),"),
    "e.flat.const": X("9", r"best constant of the perturbed sets \(([\d.]+)\)"),
    # Order of events
    "t.pc1.date": T("10", 0, "time (UTC)", event="pc1_approved"),
    "t.variants": T("10", 0, "time (UTC)", event="set_b_variants_declared"),
    "t.freeze": T("10", 0, "time (UTC)", event="set_b_validation_frozen"),
    "t.train": T("10", 0, "time (UTC)", event="first_set_b_model_trained"),
    "t.review": T("10", 0, "time (UTC)", event="s1b_review_pass"),
    "t.u2": T("10", 0, "time (UTC)", event="u2_question_posted"),
    "t.up.late": T("10", 0, "time (UTC)", event="later_uploads_2026-12-11"),
    "t.design": T("10", 0, "time (UTC)", event="evidence_design_declared"),
}  # fmt: skip


def _rule(name: str) -> str:
    return "\\" + name


def table_design(sections: Mapping[str, Section]) -> TableText:
    """Table 1: the held-out design by station (results document, section 1, first table)."""
    table = sections["1"].tables[0]
    columns = [
        "station",
        "role in this design",
        "training windows (days)",
        "held-out windows (days)",
        "held-out weeks",
        "selection windows (days)",
    ]
    picks = [table.headers.index(column) for column in columns]
    lines = [
        r"\begin{tabularx}{\linewidth}{@{}lLrrrr@{}}",
        _rule("toprule"),
        r" & & Training & Held-out & Held-out & Selection\\",
        r"Station & Role in the design & windows (days) & windows (days) & weeks "
        r"& windows (days)\\",
        _rule("midrule"),
    ]
    raw = []
    for row in table.rows:
        cells = [row[index] for index in picks]
        raw.extend(cells)
        lines.append(" & ".join(tex(cell) for cell in cells) + r"\\")
    lines += [_rule("bottomrule"), r"\end{tabularx}"]
    return TableText(" | ".join(raw), "\n".join(lines) + "\n")


def _candidate_label(cid: str, family: str, trained: str) -> str:
    short = cid.split("-", 1)[0]
    if family == "constant":
        return f"{short} (constant; nothing is trained)"
    if family.startswith("ensemble(") and family.endswith(")"):
        members = family[len("ensemble(") : -1].replace(" + ", " and ")
        return f"{short} (ensemble of {members}, {trained})"
    return f"{short} ({family}, {trained})"


def table_public(sections: Mapping[str, Section]) -> TableText:
    """Table 2: public score next to our validation (section 9, first table), every row."""
    table = sections["9"].tables[0]
    names = [
        "validation v6-mix",
        "validation v7-relchan",
        "validation v8-mix-relchan",
        PUBLIC,
        "public AUC",
        "public minus benchmark",
        "validation (v8-mix-relchan) minus public",
    ]
    picks = [table.headers.index(name) for name in names]
    who = [table.headers.index(name) for name in ("candidate", "family", "trained on")]
    lines = [
        r"\begin{tabularx}{\linewidth}{@{}Lcccrrrr@{}}",
        _rule("toprule"),
        r" & \multicolumn{3}{c}{Validation: \omr{} (AUC) on} & \multicolumn{2}{c}{Public board}"
        r" & Public & Validation\\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}",
        r"Candidate (family, trained on) & v6-mix & v7-relchan & v8-mix-relchan & \omr{} & AUC"
        r" & minus & minus\\",
        r" & & & & & & benchmark & public\\",
        _rule("midrule"),
    ]
    raw = []
    for row in table.rows:
        cid, family, trained = (row[index].replace("`", "") for index in who)
        cells = [row[index] for index in picks]
        raw.extend([cid, *cells])
        label = tex(_candidate_label(cid, family, trained))
        lines.append(" & ".join([label, *(tex(cell) for cell in cells)]) + r"\\")
    lines += [_rule("bottomrule"), r"\end{tabularx}"]
    return TableText(" | ".join(raw), "\n".join(lines) + "\n")


def table_results(sections: Mapping[str, Section]) -> TableText:
    """Table 2: recovery of known additions per variant (sections 2 and 5, first tables)."""
    scores, baselines = sections["2"].tables[0], sections["5"].tables[0]
    lines = [
        r"\begin{tabularx}{\linewidth}{@{}Lcccccc@{}}",
        _rule("toprule"),
        r" & \multicolumn{3}{c}{Held-out model} & \multicolumn{3}{c}{\omr{} of the baselines}\\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
        r"Simulator variant & \omr{} & 95\% interval & AUC & excess energy & received level"
        r" & constant\\",
        _rule("midrule"),
    ]
    raw = []
    variants = [row[0] for row in scores.rows if row[1] == "mean of both"]
    for variant in variants:
        where = {"variant": variant, "tier": "mean of both"}
        cells = [scores.cell(where, name) for name in (OMR, "95% CI", "AUC")]
        cells += [
            baselines.cell(where, name) for name in ("excess energy", "received level", "constant")
        ]
        raw.extend([variant, *cells])
        label = r"\code{" + variant + "}" + (" (trained on)" if variant == "v6-mix" else "")
        lines.append(" & ".join([label, *(tex(cell) for cell in cells)]) + r"\\")
    lines += [_rule("bottomrule"), r"\end{tabularx}"]
    return TableText(" | ".join(raw), "\n".join(lines) + "\n")


# The timeline is shown with every row of the results document: its times, commits and
# numbers are taken as they are, and the wording of the project log is replaced by wording
# for readers. A new event or source in the results document stops the build here.
EVENTS = {
    "first_public_score": ("First public scores of uploaded candidates are known", None),
    "public_scores_before_pc1": ("Further public scores before the change of plan", None),
    "pc1_approved": (
        "The author approves the change of plan (PC1): one second set of simulator variants "
        "for one declared hypothesis",
        "the commit holds the files of the approved change",
    ),
    "u2_question_posted": (
        "Question to the organisers, on the discussion board, about adding pre-declared "
        "variants after seeing public scores",
        "no answer was recorded in the project log when the results were frozen",
    ),
    "set_b_hypothesis_declared": (
        "Hypothesis of the second set (a channel relative to the background) committed with "
        "the files of the change",
        "the decision log gains the entries of the change",
    ),
    "set_b_variants_declared": (
        "Variants v7-relchan and v8-mix-relchan of the second set declared in the decision log",
        "the decision log gains their entries",
    ),
    "set_b_variant_files_added": ("Variant files of the second set added", None),
    "set_b_validation_frozen": ("Validation sets of the second set built and frozen", None),
    "s1b_review_pass": (
        "An independent review of the second set records a pass; all variants are frozen for good",
        "the commit holds the review and its line in the project log",
    ),
    "first_set_b_model_trained": ("First models trained on variants of the second set", None),
    "first_set_b_upload": ("First uploads of candidates trained on the second set", None),
    "later_uploads_2026-12-11": ("Later uploads, outside the change of plan", None),
    "evidence_design_declared": (
        "Held-out design of this study declared and committed, before its model was trained",
        "the decision log gains the design",
    ),
}
# Fingerprint of the wording that the results document gives a row and that the paper replaces:
# "what happened", and the detail where EVENTS rewords it (first 12 hex digits of the SHA-256).
# When the results document changes such a row, the build stops until EVENTS is reviewed.
EVENT_SOURCE = {
    "first_public_score": "44986537b1f7",
    "public_scores_before_pc1": "5f662bf2dd64",
    "pc1_approved": "f40cb97ad4c9",
    "u2_question_posted": "2d145efb3a9c",
    "set_b_hypothesis_declared": "935281e07617",
    "set_b_variants_declared": "d356c5431d15",
    "set_b_variant_files_added": "ca03095d0bd8",
    "set_b_validation_frozen": "c7dde4171f03",
    "s1b_review_pass": "778c2195daa1",
    "first_set_b_model_trained": "d142fad37bcc",
    "first_set_b_upload": "f287dc40fcfb",
    "later_uploads_2026-12-11": "b3b73f569e00",
    "evidence_design_declared": "c389aa1067d5",
}
TIME_SOURCES = {
    "log entry of the upload": "upload log",
    "date of the ledger line; the time of day was not recorded": "project log, date only",
    "ledger line": "project log",
    "commit time": "commit",
    "date of the ledger line": "project log, date only",
    "trained_utc of the candidate card": "candidate's card",
}


def table_timeline(sections: Mapping[str, Section]) -> TableText:
    """Table A1: every event of the timeline of the plan change (section 10, first table)."""
    table = sections["10"].tables[0]
    index = {name: table.headers.index(name) for name in table.headers}
    lines = [
        r"\begin{tabularx}{\linewidth}{@{}>{\raggedright\arraybackslash}p{24mm}"
        r">{\raggedright\arraybackslash}p{43mm}>{\raggedright\arraybackslash}p{24mm}L@{}}",
        _rule("toprule"),
        r"Time (UTC) and its source & What happened & Commit and its time (UTC) & Detail\\",
        _rule("midrule"),
    ]
    raw = []
    for row in table.rows:
        event = row[index["event"]].replace("`", "")
        time, source = row[index["time (UTC)"]], row[index["source of the time"]]
        commit, commit_time = row[index["commit"]], row[index["commit time (UTC)"]]
        if event not in EVENTS or source not in TIME_SOURCES:
            raise SpecError(f"timeline: no wording for the event {event!r} or source {source!r}")
        what, detail = EVENTS[event]
        own = row[index["what happened"]] + ("" if detail is None else " | " + row[index["detail"]])
        if hashlib.sha256(own.encode("utf-8")).hexdigest()[:12] != EVENT_SOURCE.get(event):
            raise SpecError(
                f"timeline: the results document changed the wording of the event {event!r}; "
                "review its entry in EVENTS and update EVENT_SOURCE"
            )
        detail = row[index["detail"]] if detail is None else detail
        raw.extend([time, commit, commit_time, row[index["detail"]]])
        when = tex(time) + r"\newline{\itshape " + tex(TIME_SOURCES[source]) + "}"
        where = tex(commit) + r"\newline " + tex(commit_time) if commit else "none"
        lines.append(" & ".join([when, tex(what), where, tex(detail)]) + r"\\")
        lines.append(r"\addlinespace[1pt]")
    lines[-1] = _rule("bottomrule")
    lines.append(r"\end{tabularx}")
    return TableText(" | ".join(raw), "\n".join(lines) + "\n")


TABLES: dict[str, Callable[[Mapping[str, Section]], TableText]] = {
    "tab_design.tex": table_design,
    "tab_results.tex": table_results,
    "tab_public.tex": table_public,
    "tab_timeline.tex": table_timeline,
}

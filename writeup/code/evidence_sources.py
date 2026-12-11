"""Records the write-up reports but did not compute: upload scores and the PC1 timeline.

This is the only code of the write-up that reads the project ledger (``chain/LEDGER.md``,
its log archive) and the git history. Public scores are reported, never used to choose or
tune anything (DECISIONS D-105 item 2).

``read_uploads``
    One row per upload line of the ledger (``H2 <UTC date> uploaded <cid> → public <score>
    (Zindi ID <id>)``, SPEC I6). The log entry of the same upload gives the two details the
    submissions page shows: the RMSE of the share and the ROC AUC of the score. A detail is
    taken only when its RMSE and the public score add up to 1.
``timeline``
    The events of plan change PC1 with their UTC times and commits (DECISIONS D-101 item
    7). Commit times are those recorded by git on the development machine.
``variants_frozen_check``
    Whether any file under ``configs/variants`` or ``configs/variants-b`` changed after the
    validation sets of its set were frozen.
``snapshot``
    Writes ``public_scores.csv``, ``pc1_timeline.csv``, ``variants_frozen_check.json`` and
    ``sources.json`` into ``writeup/results``. ``run_all.py`` builds its tables from these
    files, so a later upload line does not change published results until the snapshot is
    refreshed on purpose (``run_all.py --refresh-sources``).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import yaml
from evidence_paths import RESULTS, ROOT

LEDGER = ROOT / "chain" / "LEDGER.md"
LOG_ARCHIVE = ROOT / "chain" / "log-archive.md"
CANDIDATES = ROOT / "candidates"
VARIANT_DIRS = ("configs/variants", "configs/variants-b")
SET_B_MANIFEST = "data/processed/val-b/MANIFEST.sha256"
SET_A_MANIFEST = "data/processed/val/MANIFEST.sha256"
SET_B_VARIANT_FILE = "configs/variants-b/v7-relchan.yaml"

UPLOAD = re.compile(
    r"^- H2 (\d{4}-\d{2}-\d{2}) uploaded (c\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*) → public "
    r"([01](?:\.\d+)?) \(Zindi ID ([A-Za-z0-9]+)\)"
)
_DECIMAL = re.compile(r"(?<![\d.])([01]\.\d+)(?![\d])")
_CLOCK = re.compile(r"(\d{2}:\d{2}) UTC")
_DETAIL_SPAN = 160  # characters after "public <score>" that may hold the two details
_SUM_TOLERANCE = 5e-9
GATE_HEADING = "## Gate verdicts and approvals"
EVIDENCE_DESIGN_HEADING = "### D-036"
REVIEW_VERDICT_LINE = "- S1b review: PASS 2"  # the verdict line up to the first digit of its date
LOG_HEADING = "## Log"


# --- ledger -------------------------------------------------------------------------------------


def _section(text: str, heading: str) -> list[str]:
    """Lines of the section that starts with ``heading``, up to the next ``## `` heading."""
    lines, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.startswith(heading)
            continue
        if inside:
            lines.append(line)
    return lines


def _detail(score_text: str, log_lines: list[str]) -> tuple[float, float, str]:
    """``(RMSE of the share, AUC of the score, reported clock time)`` of an upload, read from
    the log entry that names its public score; NaN and '' when no entry adds up."""
    marker = f"public {score_text}"
    for line in log_lines:
        for found in re.finditer(re.escape(marker), line):
            after = line[found.end() : found.end() + _DETAIL_SPAN]
            numbers = [float(value) for value in _DECIMAL.findall(after)]
            if len(numbers) >= 2 and abs(numbers[0] + float(score_text) - 1.0) < _SUM_TOLERANCE:
                clocks = _CLOCK.findall(line[: found.start()])
                return numbers[0], numbers[1], (clocks[-1] if clocks else "")
    return float("nan"), float("nan"), ""


def read_uploads(ledger_text: str, archive_text: str = "") -> pd.DataFrame:
    """Uploads recorded in the ledger, in the order of their lines.

    Columns: ``cid, date_utc, public_one_minus_rmse, zindi_id, public_rmse, public_auc,
    reported_time_utc`` (the clock time the log entry gives for the upload or the reading
    of the page, '' when it gives none).
    """
    log_lines = _section(ledger_text, LOG_HEADING) + archive_text.splitlines()
    rows = []
    for line in _section(ledger_text, GATE_HEADING):
        match = UPLOAD.match(line)
        if match is None:
            continue
        date, cid, score, zindi_id = match.groups()
        rmse, auc, clock = _detail(score, log_lines)
        rows.append(
            {
                "cid": cid,
                "date_utc": date,
                "public_one_minus_rmse": float(score),
                "zindi_id": zindi_id,
                "public_rmse": rmse,
                "public_auc": auc,
                "reported_time_utc": clock,
            }
        )
    columns = [
        "cid",
        "date_utc",
        "public_one_minus_rmse",
        "zindi_id",
        "public_rmse",
        "public_auc",
        "reported_time_utc",
    ]
    return pd.DataFrame(rows, columns=columns)


def read_gate_events(ledger_text: str) -> dict[str, str]:
    """Dates of the plan-change events that the ledger records as gate lines."""
    events = {"pc1_approved": "", "u2_posted": "", "s1b_review_pass": ""}
    patterns = {
        "pc1_approved": re.compile(r"^- PC1 approved (\d{4}-\d{2}-\d{2})"),
        "u2_posted": re.compile(r"^- U2 question posted (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC"),
        "s1b_review_pass": re.compile(r"^- S1b review: PASS (\d{4}-\d{2}-\d{2})"),
    }
    for line in _section(ledger_text, GATE_HEADING):
        for name, pattern in patterns.items():
            match = pattern.match(line)
            if match and not events[name]:
                events[name] = match.group(1)
    return events


# --- git ----------------------------------------------------------------------------------------


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def commit_time_utc(ref: str) -> str:
    """Committer time of a commit as ``YYYY-MM-DDTHH:MM:SSZ``."""
    stamp = git("show", "-s", "--format=%cI", ref)
    return pd.Timestamp(stamp).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def first_commit_with(text: str, path: str) -> str:
    """The first commit whose version of ``path`` gained ``text`` ('' when none did)."""
    found = git("log", "--reverse", "--format=%H", f"-S{text}", "--", path).splitlines()
    return found[0] if found else ""


def review_pass_commit() -> str:
    """The commit that recorded the verdict line of the S1b reviewer in the ledger.

    The plan table quotes the verdict text from an earlier commit on (the row of the stage
    that waits for it), so the search is for the verdict line itself, which starts a list
    item and is followed by its date.
    """
    return first_commit_with(REVIEW_VERDICT_LINE, "chain/LEDGER.md")


def first_commit_adding(path: str) -> str:
    """The commit that added the file ``path`` ('' when it was never added)."""
    found = git("log", "--reverse", "--diff-filter=A", "--format=%H", "--", path).splitlines()
    return found[0] if found else ""


def variants_frozen_check() -> dict[str, Any]:
    """Changes to the variant files after their validation sets were frozen."""
    freeze_b = first_commit_adding(SET_B_MANIFEST)
    freeze_a = first_commit_adding(SET_A_MANIFEST)
    after_b = git("log", "--format=%H", f"{freeze_b}..HEAD", "--", *VARIANT_DIRS).splitlines()
    changed_b = git("diff", "--name-only", freeze_b, "HEAD", "--", *VARIANT_DIRS).splitlines()
    after_a = git("log", "--format=%H", f"{freeze_a}..HEAD", "--", VARIANT_DIRS[0]).splitlines()
    review = review_pass_commit()
    after_review = git("log", "--format=%H", f"{review}..HEAD", "--", *VARIANT_DIRS).splitlines()
    return {
        "freeze_commit": freeze_b,
        "freeze_utc": commit_time_utc(freeze_b),
        "commits_after_freeze": len(after_b),
        "files_changed_after_freeze": changed_b,
        "review_pass_commit": review,
        "commits_after_review_pass": len(after_review),
        "set_a_freeze_commit": freeze_a,
        "set_a_freeze_utc": commit_time_utc(freeze_a),
        "set_a_commits_after_its_freeze": len(after_a),
        "variant_files": sorted(git("ls-files", "--", *VARIANT_DIRS).splitlines()),
        "checked_at_commit": git("rev-parse", "HEAD"),
    }


# --- timeline -----------------------------------------------------------------------------------


def _set_b_variants() -> set[str]:
    return {path.stem for path in (ROOT / "configs" / "variants-b").glob("*.yaml")}


def _card(cid: str) -> dict[str, Any]:
    return yaml.safe_load((CANDIDATES / cid / "card.yaml").read_text(encoding="utf-8"))


def _rows(frame: pd.DataFrame, mask: Any) -> pd.DataFrame:
    """The rows of ``frame`` where ``mask`` holds, as a frame with a fresh index."""
    keep = np.asarray(mask, dtype=bool)
    return cast(pd.DataFrame, frame.loc[keep]).reset_index(drop=True)


def _logged(row: dict[str, Any]) -> str:
    """The clock time the log gives for an upload or for the reading of its score."""
    clock = str(row["reported_time_utc"])
    return f"{clock} UTC in the log" if clock else "no time in the log"


def _upload_row(event: str, what: str, rows: pd.DataFrame) -> dict[str, str]:
    """Timeline row of the uploads ``rows`` (same day): time from the log, commit of the
    ledger line."""
    first = rows.iloc[0]
    commit = first_commit_with(f"uploaded {first['cid']}", "chain/LEDGER.md")
    clock = str(first["reported_time_utc"])
    detail = "; ".join(
        f"{row['cid']} public {row['public_one_minus_rmse']:.9f} ({_logged(row)})"
        for row in rows.to_dict("records")
    )
    return {
        "event": event,
        "what": what,
        "utc": f"{first['date_utc']} {clock}" if clock else str(first["date_utc"]),
        "time_source": "log entry of the upload" if clock else "date of the ledger line",
        "commit": commit[:7],
        "commit_utc": commit_time_utc(commit) if commit else "",
        "detail": detail,
    }


def _commit_row(event: str, what: str, commit: str, detail: str) -> dict[str, str]:
    stamp = commit_time_utc(commit) if commit else ""
    return {
        "event": event,
        "what": what,
        "utc": stamp,
        "time_source": "commit time",
        "commit": commit[:7],
        "commit_utc": stamp,
        "detail": detail,
    }


def timeline(uploads: pd.DataFrame, gate_events: dict[str, str]) -> pd.DataFrame:
    """Events of plan change PC1 in order (DECISIONS D-101 item 7).

    Columns: ``event, what, utc, time_source, commit, commit_utc, detail``. ``utc`` is a
    full commit time, a clock time reported in the log, or a date only, as ``time_source``
    says; ``commit`` is the commit that recorded or made the event.
    """
    set_b = _set_b_variants()
    cards = {cid: _card(cid) for cid in uploads["cid"] if (CANDIDATES / cid).is_dir()}
    on_b = [cid for cid, card in cards.items() if set(card.get("variant_ids") or []) & set_b]
    dates = uploads["date_utc"].to_numpy().astype(str)
    first_date = min(dates.tolist())
    first_day = _rows(uploads, dates == first_date)
    later = _rows(uploads, (dates > first_date) & (dates <= gate_events["pc1_approved"]))
    uses_b = uploads["cid"].isin(on_b).to_numpy()
    first_b_date = min(dates[uses_b].tolist()) if uses_b.any() else ""
    first_b = _rows(uploads, uses_b & (dates == first_b_date))

    plan_commit = first_commit_with("### D-101", "chain/DECISIONS.md")
    declared = first_commit_with("### D-027", "chain/DECISIONS.md")
    files = first_commit_adding(SET_B_VARIANT_FILE)
    freeze = first_commit_adding(SET_B_MANIFEST)
    review = review_pass_commit()
    trained = sorted((str(cards[cid].get("trained_utc")), cid) for cid in on_b)
    train_commits = sorted({str(cards[cid].get("train_commit"))[:7] for cid in on_b})

    rows = [
        _upload_row(
            "first_public_score",
            "First public scores of uploaded candidates are known",
            first_day,
        )
    ]
    if len(later):
        rows.append(
            _upload_row(
                "public_scores_before_pc1",
                "Further public scores before the plan change",
                later,
            )
        )
    rows.append(
        {
            "event": "pc1_approved",
            "what": "The user approves plan change PC1: one second set of simulator variants "
            "for one declared hypothesis (D-101, D-102)",
            "utc": gate_events["pc1_approved"],
            "time_source": "date of the ledger line; the time of day was not recorded",
            "commit": plan_commit[:7],
            "commit_utc": commit_time_utc(plan_commit) if plan_commit else "",
            "detail": "the commit holds the approved plan-change files",
        }
    )
    if gate_events["u2_posted"]:
        rows.append(
            {
                "event": "u2_question_posted",
                "what": "Question to the organisers about adding pre-declared variants after "
                "seeing public scores is posted on the discussion board",
                "utc": gate_events["u2_posted"],
                "time_source": "ledger line",
                "commit": "",
                "commit_utc": "",
                "detail": "no answer was recorded in the ledger at the time of this snapshot",
            }
        )
    rows += [
        _commit_row(
            "set_b_hypothesis_declared",
            "Hypothesis of set B (a background-relative channel, D-102) committed with the "
            "plan-change files",
            plan_commit,
            "chain/DECISIONS.md gains D-101 to D-104",
        ),
        _commit_row(
            "set_b_variants_declared",
            "Set-B variants v7-relchan and v8-mix-relchan declared (D-026 to D-029)",
            declared,
            "chain/DECISIONS.md gains D-026 to D-029",
        ),
        _commit_row(
            "set_b_variant_files_added",
            "Variant files of set B added",
            files,
            "configs/variants-b/v7-relchan.yaml, configs/variants-b/v8-mix-relchan.yaml",
        ),
        _commit_row(
            "set_b_validation_frozen",
            "Validation sets of set B built and frozen",
            freeze,
            SET_B_MANIFEST,
        ),
        {
            "event": "s1b_review_pass",
            "what": "Independent reviewer of stage S1b records PASS; all variants are frozen "
            "for good",
            "utc": gate_events["s1b_review_pass"],
            "time_source": "date of the ledger line",
            "commit": review[:7],
            "commit_utc": commit_time_utc(review) if review else "",
            "detail": "the commit holds the review file and its ledger line",
        },
    ]
    if trained:
        rows.append(
            {
                "event": "first_set_b_model_trained",
                "what": "First candidate models trained on set-B variants",
                "utc": trained[0][0],
                "time_source": "trained_utc of the candidate card",
                "commit": train_commits[0],
                "commit_utc": commit_time_utc(train_commits[0]),
                "detail": "; ".join(f"{cid} trained {stamp}" for stamp, cid in trained),
            }
        )
    if len(first_b):
        rows.append(
            _upload_row(
                "first_set_b_upload",
                "First uploads of candidates trained on set B",
                first_b,
            )
        )
        for date in sorted({day for day in dates.tolist() if day > first_b_date}):
            rows.append(
                _upload_row(
                    f"later_uploads_{date}",
                    "Uploads after the first set-B uploads",
                    _rows(uploads, dates == date),
                )
            )
    design = first_commit_with(EVIDENCE_DESIGN_HEADING, "chain/DECISIONS.md")
    if design:
        row = _commit_row(
            "evidence_design_declared",
            "Held-out design of the write-up evidence declared and committed (D-036), before "
            "its model was trained",
            design,
            "chain/DECISIONS.md gains D-036",
        )
        # in time order among the upload rows that follow the set-B round
        when = row["utc"].replace("T", " ")[:16]
        place = len(rows)
        while place > 0 and rows[place - 1]["event"].startswith("later_uploads_"):
            if rows[place - 1]["utc"] <= when:
                break
            place -= 1
        rows.insert(place, row)
    columns = ["event", "what", "utc", "time_source", "commit", "commit_utc", "detail"]
    return pd.DataFrame(rows, columns=columns)


# --- snapshot -----------------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def snapshot(results: Path = RESULTS) -> dict[str, Any]:
    """Extract the upload table, the timeline and the frozen-variant check and write them."""
    ledger_text = LEDGER.read_text(encoding="utf-8")
    archive_text = LOG_ARCHIVE.read_text(encoding="utf-8") if LOG_ARCHIVE.is_file() else ""
    uploads = read_uploads(ledger_text, archive_text)
    gate_events = read_gate_events(ledger_text)
    results.mkdir(parents=True, exist_ok=True)
    uploads.to_csv(results / "public_scores.csv", index=False)
    timeline(uploads, gate_events).to_csv(results / "pc1_timeline.csv", index=False)
    frozen = variants_frozen_check()
    (results / "variants_frozen_check.json").write_text(json.dumps(frozen, indent=2) + "\n")
    cards = sorted(path.parent.name for path in CANDIDATES.glob("*/card.yaml"))
    record = {
        "ledger": "chain/LEDGER.md",
        "ledger_sha256": _sha256(LEDGER),
        "ledger_last_commit": git("log", "-1", "--format=%H", "--", "chain/LEDGER.md"),
        "ledger_uncommitted_changes": bool(git("status", "--porcelain", "--", "chain/LEDGER.md")),
        "log_archive_sha256": _sha256(LOG_ARCHIVE),
        "gate_events": gate_events,
        "uploads": uploads["cid"].tolist(),
        "candidates_without_upload_line": [cid for cid in cards if cid not in set(uploads["cid"])],
    }
    (results / "sources.json").write_text(json.dumps(record, indent=2) + "\n")
    return record

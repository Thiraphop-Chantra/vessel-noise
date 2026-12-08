"""Stage S0 check: external-data declaration (SPEC AC4, criterion C7) and data-store invariants.

1. ``compliance/DECLARATION.md`` states every field of every external source listed
   in ``compliance/sources.yaml``, names no other source, and carries the statement
   that the test inputs are used for inference only.
2. ``data/raw/`` holds only the declared sources.
3. Reference bank (SPEC I1): one index row and one segment file per WAV clip.
4. Background store (SPEC I2): rows per station equal ``stations.csv``.
5. The committed SHA-256 manifests of the processed stores still match
   (set ``VNOISE_CHECK_DEEP=1`` to verify the raw data as well).
6. The constant candidate is a valid submission with a complete card.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

import numpy as np
import pandas as pd
import yaml

from vnoise import submit
from vnoise.checks import CheckResult
from vnoise.io import paths, sa, vtuad
from vnoise.io.checksums import file_digest, parse_sums, verify_sums
from vnoise.io.fetch import VTUAD_FILES

# FACTS F-40 and DECISIONS D-003: VTUAD v1.3.2 is the only external source.
ALLOWED_EXTERNAL_SOURCES = ("vtuad-v1.3.2",)
EXPECTED_SA_ROWS = 1_715_779  # FACTS F-08
EXPECTED_CLIPS = 525  # FACTS F-40; reported for comparison, the real count is what is checked

REQUIRED_FIELDS = (
    "name", "authors", "doi", "url", "version", "licence", "licence_url", "upstream",
    "upstream_url", "files", "access", "preprocessing", "used_for", "local_path",
)  # fmt: skip
STATED_FIELDS = (
    "name", "authors", "doi", "url", "version", "licence", "licence_url", "upstream",
    "upstream_url", "files", "access", "preprocessing", "used_for",
)  # fmt: skip
URL_FIELDS = ("url", "licence_url", "upstream_url")

_URL = re.compile(r"https?://[^\s<>\"')\]]+")
_DOI = re.compile(r"\b10\.\d{4,9}/[^\s<>\"')\],;]+")

PROCESSED_MANIFESTS = (("sa_bg.sha256", paths.SA_BG), ("vtuad_bank.sha256", paths.VTUAD_BANK))
RAW_MANIFESTS = (
    ("sa_extracted.sha256", paths.SA_RAW),
    ("vtuad_raw.sha256", paths.VTUAD_RAW),
    ("vtuad_strict_wav.sha256", paths.VTUAD_RAW),
)


def _squash(text: str) -> str:
    return " ".join(str(text).split())


def _trim(token: str) -> str:
    return token.rstrip(".,;:")


def check_declaration(decl_text: str, sources: Mapping) -> list[str]:
    """Compare the declaration with the source list; return the problems found.

    Every value of every external source must appear in the declaration (whitespace
    is normalised, wording is not), the external sources must be exactly the allowed
    ones with files from FACTS F-40, and the declaration may contain only URLs and
    DOIs that the source list itself declares.
    """
    text = _squash(decl_text)
    problems = []
    statement = sources.get("test_inputs_statement") or ""
    if not statement:
        problems.append("sources.yaml: test_inputs_statement is empty")
    elif _squash(statement) not in text:
        problems.append("the declaration does not contain the test_inputs_statement")

    allowed_urls, allowed_dois = set(), set()
    for source in sources.get("sources", []):
        allowed_urls.update(_trim(source[key]) for key in URL_FIELDS if source.get(key))
        if source.get("doi"):
            allowed_dois.add(source["doi"])

    for source in sources.get("sources", []):
        if source.get("kind") != "external":
            continue
        name = source.get("id", "?")
        if name not in ALLOWED_EXTERNAL_SOURCES:
            problems.append(f"{name}: not an allowed external source (FACTS F-40, D-003)")
        for field in REQUIRED_FIELDS:
            if not source.get(field):
                problems.append(f"{name}: field {field!r} is empty or missing")
        for item in source.get("files") or []:
            if item not in VTUAD_FILES:
                problems.append(f"{name}: file {item!r} is not in the FACTS F-40 file list")
        for field in STATED_FIELDS:
            value = source.get(field)
            for item in value if isinstance(value, list) else [value] if value else []:
                if _squash(item) not in text:
                    problems.append(f"{name}: the declaration does not contain {field} {item!r}")

    for url in sorted({_trim(match) for match in _URL.findall(decl_text)}):
        if url not in allowed_urls:
            problems.append(
                f"the declaration contains a URL that sources.yaml does not declare: {url}"
            )
    declared_dois = allowed_dois | {_trim(d) for u in allowed_urls for d in _DOI.findall(u)}
    for doi in sorted({_trim(match) for match in _DOI.findall(decl_text)}):
        if doi not in declared_dois:
            problems.append(
                f"the declaration contains a DOI that sources.yaml does not declare: {doi}"
            )
    return problems


def _declaration(lines: list[str]) -> bool:
    decl_path = paths.COMPLIANCE / "DECLARATION.md"
    sources_path = paths.COMPLIANCE / "sources.yaml"
    if not decl_path.is_file() or not sources_path.is_file():
        lines.append("declaration: compliance/DECLARATION.md or compliance/sources.yaml is missing")
        return False
    sources = yaml.safe_load(sources_path.read_text())
    problems = check_declaration(decl_path.read_text(), sources)
    external = [s["id"] for s in sources["sources"] if s.get("kind") == "external"]
    declared = {s["local_path"] for s in sources["sources"] if s.get("local_path")}
    raw_root = paths.ROOT / "data" / "raw"
    on_disk = (
        {f"data/raw/{p.name}" for p in raw_root.iterdir() if p.is_dir()}
        if raw_root.is_dir()
        else set()
    )
    for stray in sorted(on_disk - declared):
        problems.append(f"{stray} exists but is not a declared source")
    lines.append(
        f"declaration: external sources {external}; every field of sources.yaml is stated: "
        f"{'yes' if not problems else 'NO'}; raw data directories {sorted(on_disk)}"
    )
    lines.extend(f"  {problem}" for problem in problems)
    return not problems


def _bank(lines: list[str]) -> bool:
    index_path = paths.VTUAD_BANK / "bank_index.parquet"
    sums_path = paths.VTUAD_RAW / vtuad.WAV_SUMS
    if not index_path.is_file() or not sums_path.is_file():
        lines.append("reference bank: missing (data/processed/vtuad_bank or the raw clips)")
        return False
    index = vtuad.load_bank_index()
    wavs = len(list(paths.VTUAD_WAV.rglob("*.wav")))
    listed = len(parse_sums(sums_path.read_text()))
    problems = []
    if not len(index) == wavs == listed:
        problems.append(f"index rows {len(index)}, WAV files {wavs}, checksum-list lines {listed}")
    missing = [c for c in vtuad.CONTRACT_COLUMNS if c not in index.columns]
    if missing:
        problems.append(f"index lacks contract columns {missing}")
    for row in index.itertuples():
        segment_file = paths.VTUAD_BANK / "seg" / f"{row.clip_id}.npy"
        if not segment_file.is_file():
            problems.append(f"missing segment file for clip {row.clip_id}")
            continue
        shape = np.load(segment_file, mmap_mode="r").shape
        if shape != (row.n_seg, 25) or row.n_minutes != row.n_seg // 30:
            problems.append(f"clip {row.clip_id}: shape {shape}, index says n_seg {row.n_seg}")
    note = "" if len(index) == EXPECTED_CLIPS else f" (FACTS F-40 states {EXPECTED_CLIPS})"
    lines.append(
        f"reference bank (I1): clips in index {len(index)}, WAV files {wavs}, "
        f"checksum-list lines {listed}{note}; segments {int(index['n_seg'].sum()):,}, "
        f"complete minutes {int(index['n_minutes'].sum()):,}"
    )
    lines.extend(f"  {problem}" for problem in problems[:10])
    return not problems


def _background(lines: list[str]) -> bool:
    stations_path = paths.SA_RAW / "stations.csv"
    if not stations_path.is_file() or not (paths.SA_BG / "windows_index.parquet").is_file():
        lines.append("background store: missing (data/processed/sa_bg or the unpacked archive)")
        return False
    stations = pd.read_csv(stations_path)
    expected = {
        sa.site_id_of(site): int(n)
        for site, n in zip(stations["site"], stations["minutes"], strict=True)
    }
    counted = {site_id: len(sa.load_site(site_id)) for site_id in sa.SITE_IDS}
    index_rows = len(sa.load_windows_index())
    total = sum(counted.values())
    problems = [
        f"site {site_id}: {counted.get(site_id)} rows, stations.csv says {n}"
        for site_id, n in sorted(expected.items())
        if counted.get(site_id) != n
    ]
    if total != EXPECTED_SA_ROWS:
        problems.append(f"total rows {total:,}, expected {EXPECTED_SA_ROWS:,}")
    if index_rows != total:
        problems.append(f"window index has {index_rows:,} rows, the stations have {total:,}")
    lines.append(
        "background store (I2): rows per site "
        + ", ".join(f"{site_id}: {n:,}" for site_id, n in counted.items())
        + f"; total {total:,}; window index rows {index_rows:,}; "
        f"matches stations.csv: {'yes' if not problems else 'NO'}"
    )
    lines.extend(f"  {problem}" for problem in problems)
    return not problems


def _manifests(lines: list[str]) -> bool:
    deep = os.environ.get("VNOISE_CHECK_DEEP") == "1"
    ok = True
    for name, base in PROCESSED_MANIFESTS + (RAW_MANIFESTS if deep else ()):
        manifest = paths.MANIFESTS / name
        if not manifest.is_file():
            lines.append(f"manifest {name}: missing")
            ok = False
            continue
        results = verify_sums(parse_sums(manifest.read_text()), base)
        good = sum(status == "OK" for _, status in results)
        lines.append(f"manifest {name}: {good}/{len(results)} files match")
        bad = [f"{path}: {status}" for path, status in results if status != "OK"]
        lines.extend(f"  {entry}" for entry in bad[:10])
        ok = ok and not bad
    if not deep:
        lines.append("  (raw-data manifests are verified when VNOISE_CHECK_DEEP=1)")
    return ok


def _candidate(lines: list[str]) -> bool:
    folder = paths.CANDIDATES / "c00-constant"
    submission, card_path = folder / "submission.csv", folder / "card.yaml"
    if not submission.is_file() or not card_path.is_file():
        lines.append("candidate c00-constant: missing")
        return False
    problems = submit.validate(submission)
    card = yaml.safe_load(card_path.read_text())
    problems += [f"card.yaml lacks {field}" for field in submit.CARD_FIELDS if field not in card]
    if card.get("submission_sha256") != file_digest(submission):
        problems.append("card.yaml submission_sha256 does not match submission.csv")
    lines.append(f"candidate c00-constant: {'valid' if not problems else 'INVALID'}")
    lines.extend(f"  {problem}" for problem in problems)
    return not problems


def run() -> CheckResult:
    lines: list[str] = []
    results = [part(lines) for part in (_declaration, _bank, _background, _manifests, _candidate)]
    return CheckResult("s0", all(results), lines)

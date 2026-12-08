"""VTUAD v1.3.2 strict-interval clips: verification, extraction and the reference bank (SPEC I1).

Bank layout, ``data/processed/vtuad_bank/``:

``seg/<clip_id>.npy``
    float64 array ``[n_seg, 25]``: linear band power of every complete 2-second
    segment of the clip, computed like the starter notebook's reference function
    (``vnoise.reference``). Samples are read as full-scale floats in [-1, 1), so
    the values are uncalibrated mean squares, not acoustic pressure. The mean of
    segments ``30 m .. 30 m + 29`` is minute ``m`` of the reference conversion.

``bank_index.parquet`` (one row per clip)
    Contract columns: ``clip_id`` (the record's ``clip_uid``), ``source_file``
    (path inside the record), ``label`` (12 classes, AIS-derived), ``hull_id``
    (pseudonymous hull, null for the clips of the background archive),
    ``n_seg``, ``n_minutes`` (= ``n_seg // 30``), ``sha256`` (of the WAV).
    Extra columns: ``kind`` (``vessel`` or ``background``: the archive folder,
    which is not the same as ``label``), ``sample_rate_hz``, ``n_samples``,
    ``utc_begin``, ``utc_end``, ``class_code``, ``length_m``, ``beam_m``.
    The registry's MMSI-bearing file ``metadata.csv`` is not used.

Command line (run in this order after the download)::

    ./run python -I -m vnoise.io.vtuad verify-raw
    ./run python -I -m vnoise.io.vtuad assemble
    ./run python -I -m vnoise.io.vtuad extract
    ./run python -I -m vnoise.io.vtuad build-bank
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf

from vnoise.io.archives import safe_extract
from vnoise.io.checksums import file_digest, parse_sums, verify_sums
from vnoise.io.fetch import VTUAD_FILES
from vnoise.io.paths import EVIDENCE, VTUAD_BANK, VTUAD_RAW
from vnoise.reference import SEGMENTS_PER_MINUTE, segment_band_power

VESSEL_PARTS = tuple(f"vtuad_strict_wav_vessel.zip.part0{i}" for i in (1, 2, 3))
VESSEL_ZIP = "vtuad_strict_wav_vessel.zip"
BACKGROUND_ZIP = "vtuad_strict_wav_background.zip"
PARTS_README = "README_vtuad_strict_wav_vessel_parts.txt"
RECORD_SUMS = "SHA256SUMS.txt"
WAV_SUMS = "strict_interval_wav_SHA256SUMS.txt"
REGISTRY = "registry_anonymized.csv"
WAV_ROOT = "strict_interval_wav/inclusion_4000_exclusion_6000"
RECORD_JSON = EVIDENCE / "zenodo_record_23037895.json"

# SHA-256 values published in the same Zenodo record but in a checksum list that is
# outside FACTS F-40 (v131_supplementary_SHA256SUMS.txt, read online on 2026-12-08 and
# not downloaded). They add a SHA-256 check for a file the main list does not cover.
EXTRA_SHA256 = {
    "clip_acoustic_stats.csv": "06393af926cab987b6e114d5916a3ae531fce6ad82552a8d3758d4adfb07da9c",
}

CONTRACT_COLUMNS = ("clip_id", "source_file", "label", "hull_id", "n_seg", "n_minutes", "sha256")
EXTRA_COLUMNS = (
    "kind",
    "sample_rate_hz",
    "n_samples",
    "utc_begin",
    "utc_end",
    "class_code",
    "length_m",
    "beam_m",
)

MD5_METHOD = "md5 (Zenodo record metadata)"
SHA_METHOD = "sha256 (record SHA256SUMS.txt)"
EXTRA_METHOD = "sha256 (record v131_supplementary_SHA256SUMS.txt)"


# --- downloaded files -------------------------------------------------------------------------


def _status(path: Path, expected: str, algo: str) -> str:
    if not path.is_file():
        return "MISSING"
    return "OK" if file_digest(path, algo) == expected.lower() else "FAILED"


def verify_raw(
    raw: Path = VTUAD_RAW,
    *,
    record_path: Path = RECORD_JSON,
    files: Sequence[str] = VTUAD_FILES,
) -> list[tuple[str, str, str]]:
    """Check the downloaded files against every checksum the record publishes for them.

    Returns ``(file, method, status)`` rows: the MD5 from the record's metadata for
    each expected file, then SHA-256 for each entry of the record's
    ``SHA256SUMS.txt`` (an entry for a file that is not part of the download is
    reported as ``NOT DOWNLOADED``), then the extra SHA-256 values.
    """
    raw = Path(raw)
    record = json.loads(Path(record_path).read_text())
    md5 = {entry["key"]: entry["checksum"].removeprefix("md5:") for entry in record["files"]}
    rows = []
    for name in files:
        if not (raw / name).is_file():
            status = "MISSING"
        elif name in md5:
            status = _status(raw / name, md5[name], "md5")
        else:
            status = "NO MD5 IN RECORD"
        rows.append((name, MD5_METHOD, status))
    sums_path = raw / RECORD_SUMS
    sums = parse_sums(sums_path.read_text()) if sums_path.is_file() else {}
    for name, digest in sums.items():
        status = _status(raw / name, digest, "sha256") if name in files else "NOT DOWNLOADED"
        rows.append((name, SHA_METHOD, status))
    for name, digest in EXTRA_SHA256.items():
        if name in files:
            rows.append((name, EXTRA_METHOD, _status(raw / name, digest, "sha256")))
    return rows


def assemble_vessel_zip(raw: Path = VTUAD_RAW) -> Path:
    """Concatenate the three parts of the vessel archive as the record's README says.

    The result must have the size and the SHA-256 that the README states;
    otherwise ``ValueError`` is raised and no archive is left behind.
    """
    raw = Path(raw)
    parts = [raw / name for name in VESSEL_PARTS]
    for part in parts:
        if not part.is_file():
            raise FileNotFoundError(part)
    readme = (raw / PARTS_README).read_text()
    sha_match = re.search(r"SHA-256:\s*([0-9a-fA-F]{64})", readme)
    size_match = re.search(r"Size:\s*([\d,]+)\s*bytes", readme)
    if sha_match is None or size_match is None:
        raise ValueError(f"{PARTS_README} does not state the SHA-256 and size of the archive")
    expected_sha = sha_match.group(1).lower()
    expected_size = int(size_match.group(1).replace(",", ""))

    target = raw / VESSEL_ZIP
    if target.is_file() and target.stat().st_size == expected_size:
        if file_digest(target) == expected_sha:
            return target
    total = sum(part.stat().st_size for part in parts)
    if total != expected_size:
        raise ValueError(
            f"size mismatch: the parts hold {total:,} bytes, the README states {expected_size:,}"
        )
    scratch = target.with_name(target.name + ".partial")
    digest = hashlib.sha256()
    with scratch.open("wb") as out:
        for part in parts:
            with part.open("rb") as source:
                while block := source.read(1 << 22):
                    out.write(block)
                    digest.update(block)
    if digest.hexdigest() != expected_sha:
        scratch.unlink()
        raise ValueError(
            f"SHA-256 mismatch for {VESSEL_ZIP}: got {digest.hexdigest()}, "
            f"the README states {expected_sha}"
        )
    os.replace(scratch, target)
    return target


def extract_wavs(raw: Path = VTUAD_RAW) -> int:
    """Unpack both archives under ``raw`` and verify every clip; return the clip count.

    Every archive member must be named in the record's per-clip SHA-256 list (this
    is checked before anything is written), every listed clip must be present
    afterwards, and every clip must match its checksum.
    """
    raw = Path(raw)
    sums = parse_sums((raw / WAV_SUMS).read_text())
    for name in (VESSEL_ZIP, BACKGROUND_ZIP):
        with zipfile.ZipFile(raw / name) as archive:
            members = [info.filename for info in archive.infolist() if not info.is_dir()]
        unlisted = sorted(set(members) - set(sums))
        if unlisted:
            raise ValueError(
                f"{name} holds {len(unlisted)} member(s) that {WAV_SUMS} does not list, "
                f"for example {unlisted[0]}"
            )
    for name in (VESSEL_ZIP, BACKGROUND_ZIP):
        safe_extract(raw / name, raw)
    results = verify_sums(sums, raw)
    bad = [f"{name}: {status}" for name, status in results if status != "OK"]
    if bad:
        raise ValueError(
            f"{len(bad)} clip(s) failed verification, for example " + "; ".join(bad[:3])
        )
    return len(results)


# --- audio and the bank -----------------------------------------------------------------------


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """Read a one-channel WAV as float64 full-scale samples; return ``(samples, sample_rate)``."""
    with sf.SoundFile(path) as audio:
        if audio.channels != 1:
            raise ValueError(f"{Path(path).name}: {audio.channels} channels, expected one channel")
        return audio.read(dtype="float64", always_2d=False), int(audio.samplerate)


def _wav_files(raw: Path) -> list[str]:
    return sorted(p.relative_to(raw).as_posix() for p in (raw / WAV_ROOT).rglob("*.wav"))


def build_bank(
    raw: Path = VTUAD_RAW,
    out: Path = VTUAD_BANK,
    *,
    log: Callable[[str], None] | None = None,
) -> pd.DataFrame:
    """Convert every clip to per-segment band power and write the bank; return the index.

    The WAV files on disk, the record's per-clip checksum list and the rows of
    ``registry_anonymized.csv`` must describe exactly the same clips, each WAV
    must still match its SHA-256, and its header sample rate must equal the
    registry's; any difference raises ``ValueError``.
    """
    raw, out = Path(raw), Path(out)
    registry = pd.read_csv(raw / REGISTRY, dtype={"clip_uid": str, "hull_id": str, "path": str})
    registry["source_file"] = [f"{WAV_ROOT}/{path.removeprefix('./')}" for path in registry["path"]]
    sums = parse_sums((raw / WAV_SUMS).read_text())
    on_disk = set(_wav_files(raw))
    in_registry = set(registry["source_file"])
    for left, right, text in (
        (on_disk, in_registry, "is on disk but not in the registry"),
        (in_registry, on_disk, "is in the registry but not on disk"),
        (on_disk, set(sums), f"is on disk but not in {WAV_SUMS}"),
        (set(sums), on_disk, f"is in {WAV_SUMS} but not on disk"),
    ):
        difference = sorted(left - right)
        if difference:
            raise ValueError(f"{difference[0]} {text} ({len(difference)} such clip(s))")
    if not registry["clip_uid"].is_unique or not registry["source_file"].is_unique:
        raise ValueError("the registry names a clip id or a file more than once")

    seg_dir = out / "seg"
    seg_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    started = time.monotonic()
    for number, row in enumerate(registry.itertuples(), start=1):
        wav = raw / row.source_file
        digest = file_digest(wav)
        if digest != sums[row.source_file]:
            raise ValueError(f"SHA-256 mismatch for {row.source_file}")
        samples, sample_rate = read_wav(wav)
        if sample_rate != int(row.sample_rate):
            raise ValueError(
                f"{row.source_file}: sample rate {sample_rate} in the file, "
                f"{int(row.sample_rate)} in the registry"
            )
        segments = segment_band_power(samples, sample_rate)
        np.save(seg_dir / f"{row.clip_uid}.npy", segments)
        rows.append(
            {
                "clip_id": row.clip_uid,
                "source_file": row.source_file,
                "label": row.label,
                "hull_id": row.hull_id if isinstance(row.hull_id, str) else None,
                "n_seg": segments.shape[0],
                "n_minutes": segments.shape[0] // SEGMENTS_PER_MINUTE,
                "sha256": digest,
                "kind": row.source_file.removeprefix(WAV_ROOT + "/").split("/")[0],
                "sample_rate_hz": sample_rate,
                "n_samples": samples.size,
                "utc_begin": row.utc_begin,
                "utc_end": row.utc_end,
                "class_code": row.class_code,
                "length_m": row.length,
                "beam_m": row.beam,
            }
        )
        if log is not None and (number % 50 == 0 or number == len(registry)):
            log(f"{number}/{len(registry)} clips, {time.monotonic() - started:.0f} s")
    index = pd.DataFrame(rows)[[*CONTRACT_COLUMNS, *EXTRA_COLUMNS]]
    index = index.astype({"n_seg": "int32", "n_minutes": "int32", "sample_rate_hz": "int32"})
    index["n_samples"] = index["n_samples"].astype("int64")
    index["hull_id"] = index["hull_id"].astype("str")
    for column in ("utc_begin", "utc_end"):
        index[column] = pd.to_datetime(index[column], utc=True)
    index.to_parquet(out / "bank_index.parquet", index=False, compression="zstd")
    keep = {f"{clip_id}.npy" for clip_id in index["clip_id"]}
    for stale in seg_dir.glob("*.npy"):
        if stale.name not in keep:
            stale.unlink()
    return index


def load_bank_index(bank: Path = VTUAD_BANK) -> pd.DataFrame:
    """The bank index: one row per clip (see the module docstring for the columns)."""
    return pd.read_parquet(Path(bank) / "bank_index.parquet")


def load_clip_segments(clip_id: str, bank: Path = VTUAD_BANK) -> np.ndarray:
    """Linear band power of one clip, shape ``[n_seg, 25]``, float64."""
    return np.load(Path(bank) / "seg" / f"{clip_id}.npy")


# --- command line -----------------------------------------------------------------------------


def _print_verify(rows: list[tuple[str, str, str]]) -> bool:
    for name, method, status in rows:
        print(f"{status:<15} {method:<52} {name}")
    relevant = [row for row in rows if row[2] != "NOT DOWNLOADED"]
    md5 = [row for row in relevant if row[1] == MD5_METHOD]
    sha = [row for row in relevant if row[1] != MD5_METHOD]
    with_sha = {name for name, _, _ in sha}
    without = [name for name, _, _ in md5 if name not in with_sha]
    print(f"{sum(s == 'OK' for *_, s in md5)}/{len(md5)} MD5 OK")
    print(f"{sum(s == 'OK' for *_, s in sha)}/{len(sha)} SHA-256 OK")
    print(
        f"files with no SHA-256 in the record's lists ({len(without)}), MD5 only: "
        + ", ".join(without)
    )
    return all(status == "OK" for _, _, status in relevant)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.io.vtuad")
    parser.add_argument("command", choices=["verify-raw", "assemble", "extract", "build-bank"])
    args = parser.parse_args(argv)
    started = time.monotonic()
    try:
        if args.command == "verify-raw":
            passed = _print_verify(verify_raw())
            print(f"verified in {time.monotonic() - started:.0f} s")
            return 0 if passed else 1
        if args.command == "assemble":
            archive = assemble_vessel_zip()
            print(
                f"{archive.name}: {archive.stat().st_size:,} bytes, size and SHA-256 match "
                f"{PARTS_README} ({time.monotonic() - started:.0f} s)"
            )
            return 0
        if args.command == "extract":
            count = extract_wavs()
            wavs = _wav_files(VTUAD_RAW)
            vessel = sum("/vessel/" in name for name in wavs)
            print(
                f"{count}/{count} OK: every clip matches {WAV_SUMS} "
                f"({vessel} vessel, {len(wavs) - vessel} background; "
                f"{time.monotonic() - started:.0f} s)"
            )
            return 0
        index = build_bank(log=lambda message: print(message, flush=True))
    except (ValueError, FileNotFoundError) as exc:
        print(f"FAILED: {exc}")
        return 1
    print(
        f"bank: {len(index)} clips, {int(index['n_seg'].sum()):,} segments, "
        f"{int(index['n_minutes'].sum()):,} complete minutes, "
        f"{index['hull_id'].nunique()} hulls ({time.monotonic() - started:.0f} s)"
    )
    print("clips by archive folder:", index["kind"].value_counts().to_dict())
    print("clips by label:", index["label"].value_counts().to_dict())
    return 0


if __name__ == "__main__":
    sys.exit(main())

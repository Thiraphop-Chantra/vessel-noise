"""VTUAD raw-data handling and the reference bank (SPEC I1; S0 criteria C2 and C3)."""

import hashlib
import json
import zipfile

import numpy as np
import pandas as pd
import pytest
import soundfile as sf
from conftest import require_path

from vnoise import reference
from vnoise.io import paths, vtuad

WAV_DIR = "strict_interval_wav/inclusion_4000_exclusion_6000"
PARTS = [f"vtuad_strict_wav_vessel.zip.part0{i}" for i in (1, 2, 3)]
README = "README_vtuad_strict_wav_vessel_parts.txt"

REGISTRY_HEADER = (
    "clip_uid,label,duration_sec,path,utc_begin,hull_id,utc_end,sample_rate,class_code,"
    "date,length,beam\n"
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _wav_bytes(tmp_path, seconds: float, fs: int = 8000, channels: int = 1, seed: int = 0) -> bytes:
    rng = np.random.default_rng(seed)
    shape = (int(seconds * fs), channels) if channels > 1 else int(seconds * fs)
    scratch = tmp_path / f"scratch_{seed}_{channels}.wav"
    sf.write(scratch, rng.uniform(-0.5, 0.5, shape), fs, subtype="PCM_16")
    data = scratch.read_bytes()
    scratch.unlink()
    return data


def _readme(sha: str, size: int) -> str:
    return (
        "README: byte-split parts\n\nIntegrity check of the restored archive (must match):\n\n"
        f"  SHA-256: {sha}\n  Size:    {size:,} bytes\n"
    )


def _split_raw(tmp_path, *, sha=None, size=None):
    raw = tmp_path / "raw"
    raw.mkdir()
    chunks = [bytes([i]) * 1000 for i in (1, 2, 3)]
    for name, chunk in zip(PARTS, chunks, strict=True):
        (raw / name).write_bytes(chunk)
    whole = b"".join(chunks)
    (raw / README).write_text(_readme(sha or _sha(whole), size or len(whole)))
    return raw, whole


def _bank_raw(tmp_path, *, registry_rate: int = 8000):
    """A two-clip stand-in for the extracted record: one vessel clip, one background clip."""
    raw = tmp_path / "raw"
    clips = {
        f"{WAV_DIR}/vessel/0.wav": _wav_bytes(tmp_path, 150, seed=1),
        f"{WAV_DIR}/background/0.wav": _wav_bytes(tmp_path, 61, seed=2),
    }
    for relative, data in clips.items():
        (raw / relative).parent.mkdir(parents=True, exist_ok=True)
        (raw / relative).write_bytes(data)
    (raw / "strict_interval_wav_SHA256SUMS.txt").write_text(
        "".join(f"{_sha(data)}  {relative}\n" for relative, data in clips.items())
    )
    (raw / "registry_anonymized.csv").write_text(
        REGISTRY_HEADER
        + f"aaaaaaaaaaaaaaaa,tug,150.0,./vessel/0.wav,2016-05-09 00:18:00+00:00,H001,"
        f"2016-05-09 00:20:30+00:00,{registry_rate},52.0,20160509,23.0,7.0\n"
        + f"bbbbbbbbbbbbbbbb,background,61.0,./background/0.wav,2016-05-09 08:28:00+00:00,,"
        f"2016-05-09 08:29:01+00:00,{registry_rate},,20160509,,\n"
    )
    return raw, clips


# --- assembling the split archive -------------------------------------------------------------


def test_assemble_accepts_matching_parts(tmp_path):
    raw, whole = _split_raw(tmp_path)
    archive = vtuad.assemble_vessel_zip(raw)
    assert archive == raw / "vtuad_strict_wav_vessel.zip"
    assert archive.read_bytes() == whole
    assert vtuad.assemble_vessel_zip(raw) == archive  # a second call keeps the verified file


def test_assemble_rejects_wrong_sha256(tmp_path):
    raw, _ = _split_raw(tmp_path, sha="0" * 64)
    with pytest.raises(ValueError, match="SHA-256"):
        vtuad.assemble_vessel_zip(raw)
    assert sorted(p.name for p in raw.iterdir()) == sorted([*PARTS, README])  # no archive left


def test_assemble_rejects_wrong_size(tmp_path):
    raw, _ = _split_raw(tmp_path, size=2999)
    with pytest.raises(ValueError, match="size"):
        vtuad.assemble_vessel_zip(raw)
    assert not (raw / "vtuad_strict_wav_vessel.zip").exists()


def test_assemble_needs_all_three_parts(tmp_path):
    raw, _ = _split_raw(tmp_path)
    (raw / PARTS[1]).unlink()
    with pytest.raises(FileNotFoundError):
        vtuad.assemble_vessel_zip(raw)


# --- extraction -------------------------------------------------------------------------------


def _zipped_raw(tmp_path, *, extra_member=False, break_sum=False):
    raw = tmp_path / "raw"
    raw.mkdir()
    vessel = {f"{WAV_DIR}/vessel/0.wav": b"vessel-0", f"{WAV_DIR}/vessel/7.wav": b"vessel-7"}
    background = {f"{WAV_DIR}/background/0.wav": b"background-0"}
    listed = {**vessel, **background}
    if extra_member:
        vessel = {**vessel, f"{WAV_DIR}/vessel/99.wav": b"not in the list"}
    for name, members in (
        ("vtuad_strict_wav_vessel.zip", vessel),
        ("vtuad_strict_wav_background.zip", background),
    ):
        with zipfile.ZipFile(raw / name, "w") as archive:
            for member, data in members.items():
                archive.writestr(member, data)
    sums = {member: _sha(data) for member, data in listed.items()}
    if break_sum:
        sums[f"{WAV_DIR}/vessel/7.wav"] = "0" * 64
    (raw / "strict_interval_wav_SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {member}\n" for member, digest in sums.items())
    )
    return raw


def test_extract_wavs_verifies_every_clip(tmp_path):
    raw = _zipped_raw(tmp_path)
    assert vtuad.extract_wavs(raw) == 3
    assert (raw / WAV_DIR / "vessel" / "7.wav").read_bytes() == b"vessel-7"


def test_extract_wavs_rejects_a_clip_that_fails_its_checksum(tmp_path):
    with pytest.raises(ValueError, match="vessel/7.wav"):
        vtuad.extract_wavs(_zipped_raw(tmp_path, break_sum=True))


def test_extract_wavs_rejects_a_clip_missing_from_the_list(tmp_path):
    with pytest.raises(ValueError, match="vessel/99.wav"):
        vtuad.extract_wavs(_zipped_raw(tmp_path, extra_member=True))


# --- verification of the downloaded files -----------------------------------------------------


def test_verify_raw_reports_md5_and_sha256_per_file(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    files = {"a.csv": b"alpha", "b.zip": b"beta", "c.md": b"gamma"}
    for name, data in files.items():
        (raw / name).write_bytes(data)
    (raw / "c.md").write_bytes(b"tampered")
    (raw / "SHA256SUMS.txt").write_text(
        f"{_sha(files['a.csv'])}  a.csv\n{_sha(files['c.md'])}  c.md\n{'1' * 64}  elsewhere.bin\n"
    )
    record = {
        "files": [
            {"key": name, "checksum": "md5:" + hashlib.md5(data).hexdigest()}
            for name, data in files.items()
        ]
    }
    record_path = tmp_path / "record.json"
    record_path.write_text(json.dumps(record))

    rows = vtuad.verify_raw(raw, record_path=record_path, files=("a.csv", "b.zip", "c.md", "d.txt"))
    status = {(name, method.split()[0]): result for name, method, result in rows}
    assert status[("a.csv", "md5")] == "OK" and status[("a.csv", "sha256")] == "OK"
    assert status[("b.zip", "md5")] == "OK" and ("b.zip", "sha256") not in status
    assert status[("c.md", "md5")] == "FAILED" and status[("c.md", "sha256")] == "FAILED"
    assert status[("d.txt", "md5")] == "MISSING"
    assert status[("elsewhere.bin", "sha256")] == "NOT DOWNLOADED"


# --- reading audio and building the bank ------------------------------------------------------


def test_read_wav_returns_full_scale_floats(tmp_path):
    path = tmp_path / "tone.wav"
    sf.write(path, np.array([16384, -32768, 0], dtype=np.int16), 8000, subtype="PCM_16")
    samples, fs = vtuad.read_wav(path)
    assert fs == 8000 and samples.dtype == np.float64 and samples.shape == (3,)
    assert samples.tolist() == [0.5, -1.0, 0.0]


def test_read_wav_rejects_stereo(tmp_path):
    path = tmp_path / "stereo.wav"
    path.write_bytes(_wav_bytes(tmp_path, 1, channels=2))
    with pytest.raises(ValueError, match="channel"):
        vtuad.read_wav(path)


def test_build_bank_on_tiny_fixture(tmp_path):
    raw, clips = _bank_raw(tmp_path)
    out = tmp_path / "bank"
    index = vtuad.build_bank(raw, out)

    assert list(index.columns[:7]) == [
        "clip_id", "source_file", "label", "hull_id", "n_seg", "n_minutes", "sha256",
    ]  # fmt: skip
    assert {"kind", "sample_rate_hz", "n_samples", "utc_begin", "utc_end", "class_code",
            "length_m", "beam_m"} <= set(index.columns)  # fmt: skip
    by_id = index.set_index("clip_id")
    tug, quiet = by_id.loc["aaaaaaaaaaaaaaaa"], by_id.loc["bbbbbbbbbbbbbbbb"]
    assert (tug["n_seg"], tug["n_minutes"]) == (75, 2)
    assert (quiet["n_seg"], quiet["n_minutes"]) == (30, 1)
    assert tug["kind"] == "vessel" and quiet["kind"] == "background"
    assert tug["hull_id"] == "H001" and pd.isna(quiet["hull_id"])
    assert tug["source_file"] == f"{WAV_DIR}/vessel/0.wav"
    assert tug["sha256"] == _sha(clips[f"{WAV_DIR}/vessel/0.wav"])
    assert tug["sample_rate_hz"] == 8000 and tug["n_samples"] == 150 * 8000
    assert tug["length_m"] == 23.0 and pd.isna(quiet["length_m"])

    stored = pd.read_parquet(out / "bank_index.parquet")
    assert stored["clip_id"].tolist() == index["clip_id"].tolist()
    segments = vtuad.load_clip_segments("aaaaaaaaaaaaaaaa", out)
    assert segments.shape == (75, 25) and segments.dtype == np.float64
    samples, fs = vtuad.read_wav(raw / WAV_DIR / "vessel" / "0.wav")
    np.testing.assert_allclose(
        reference.minutes_from_segments(segments)[:, :21],
        reference.minute_band_power(samples, fs)[:, :21],
        rtol=1e-9,
        atol=0,
    )
    assert sorted(p.name for p in (out / "seg").iterdir()) == [
        "aaaaaaaaaaaaaaaa.npy",
        "bbbbbbbbbbbbbbbb.npy",
    ]


def test_build_bank_requires_a_one_to_one_match(tmp_path):
    raw, _ = _bank_raw(tmp_path)
    stray = raw / WAV_DIR / "vessel" / "5.wav"
    stray.write_bytes(_wav_bytes(tmp_path, 61, seed=3))
    with pytest.raises(ValueError, match="vessel/5.wav"):
        vtuad.build_bank(raw, tmp_path / "bank")
    stray.unlink()
    (raw / WAV_DIR / "background" / "0.wav").unlink()
    with pytest.raises(ValueError, match="background/0.wav"):
        vtuad.build_bank(raw, tmp_path / "bank")


def test_build_bank_rejects_a_clip_changed_after_extraction(tmp_path):
    raw, _ = _bank_raw(tmp_path)
    (raw / WAV_DIR / "vessel" / "0.wav").write_bytes(_wav_bytes(tmp_path, 150, seed=9))
    with pytest.raises(ValueError, match="SHA-256"):
        vtuad.build_bank(raw, tmp_path / "bank")


def test_build_bank_rejects_a_sample_rate_that_differs_from_the_registry(tmp_path):
    raw, _ = _bank_raw(tmp_path, registry_rate=32000)
    with pytest.raises(ValueError, match="sample rate"):
        vtuad.build_bank(raw, tmp_path / "bank")


# --- the real bank (after the download) -------------------------------------------------------


@pytest.fixture(scope="module")
def bank():
    require_path(paths.VTUAD_BANK / "bank_index.parquet")
    return vtuad.load_bank_index()


def test_index_matches_wav_files(bank):
    wavs = sorted(p.relative_to(paths.VTUAD_RAW).as_posix() for p in paths.VTUAD_WAV.rglob("*.wav"))
    listed = {}
    for line in (paths.VTUAD_RAW / "strict_interval_wav_SHA256SUMS.txt").read_text().splitlines():
        digest, relative = line.split(maxsplit=1)
        listed[relative.strip()] = digest
    assert len(bank) == len(wavs) == len(listed)
    assert sorted(bank["source_file"]) == wavs == sorted(listed)
    assert bank["clip_id"].is_unique
    assert all(listed[row.source_file] == row.sha256 for row in bank.itertuples())


def test_index_fields(bank):
    assert (bank["sample_rate_hz"] == 32000).all()
    assert (bank["n_seg"] == bank["n_samples"] // 64000).all()
    assert (bank["n_minutes"] == bank["n_seg"] // 30).all()
    assert (bank["n_minutes"] >= 1).all()
    assert bank["kind"].value_counts().to_dict() == {"vessel": 509, "background": 16}
    assert bank["hull_id"].nunique() == 178
    assert (bank["hull_id"].isna() == (bank["kind"] == "background")).all()
    assert bank["label"].nunique() == 12


def test_segment_files_match_index(bank):
    names = sorted(p.stem for p in (paths.VTUAD_BANK / "seg").glob("*.npy"))
    assert names == sorted(bank["clip_id"])
    rng = np.random.default_rng(5)
    for row in bank.iloc[rng.choice(len(bank), size=40, replace=False)].itertuples():
        segments = vtuad.load_clip_segments(row.clip_id)
        assert segments.shape == (row.n_seg, 25) and segments.dtype == np.float64
        assert np.isfinite(segments).all() and (segments >= 0).all()

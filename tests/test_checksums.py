"""Hashing, checksum-list verification and manifests (S0 criterion C2)."""

import hashlib

import pytest

from vnoise.io import checksums


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_file_digest_matches_hashlib(tmp_path):
    data = bytes(range(256)) * 5000  # 1.28 MB, more than one read block
    path = tmp_path / "a.bin"
    path.write_bytes(data)
    assert checksums.file_digest(path) == hashlib.sha256(data).hexdigest()
    assert checksums.file_digest(path, "md5") == hashlib.md5(data).hexdigest()


def test_parse_sums_two_space_format():
    text = "aa11  one.txt\n\nbb22 *dir/two.bin\n# comment\nCC33  name with spaces.wav\n"
    assert checksums.parse_sums(text) == {
        "one.txt": "aa11",
        "dir/two.bin": "bb22",
        "name with spaces.wav": "cc33",
    }


@pytest.mark.parametrize("line", ["not-a-checksum-line", "zz11  file.txt", "aa11"])
def test_parse_sums_rejects_malformed_line(line):
    with pytest.raises(ValueError):
        checksums.parse_sums(line + "\n")


def test_verify_sums_reports_ok_failed_missing(tmp_path):
    (tmp_path / "good.txt").write_text("good")
    (tmp_path / "bad.txt").write_text("bad")
    sums = {"good.txt": _sha("good"), "bad.txt": _sha("something else"), "absent.txt": _sha("x")}
    assert checksums.verify_sums(sums, tmp_path) == [
        ("good.txt", "OK"),
        ("bad.txt", "FAILED"),
        ("absent.txt", "MISSING"),
    ]


def test_verify_sums_rejects_paths_outside_base(tmp_path):
    (tmp_path / "secret.txt").write_text("s")
    base = tmp_path / "base"
    base.mkdir()
    with pytest.raises(ValueError, match="outside"):
        checksums.verify_sums({"../secret.txt": _sha("s")}, base)


def test_manifest_roundtrip(tmp_path):
    base = tmp_path / "store"
    (base / "sub").mkdir(parents=True)
    (base / "b.txt").write_text("b")
    (base / "sub" / "a.txt").write_text("a")
    out = tmp_path / "store.sha256"
    assert checksums.write_manifest(base.rglob("*"), base, out) == 2  # the directory is skipped
    sums = checksums.parse_sums(out.read_text())
    assert list(sums) == ["b.txt", "sub/a.txt"]
    assert [status for _, status in checksums.verify_sums(sums, base)] == ["OK", "OK"]


def test_cli_verify_exit_codes(tmp_path, capsys):
    base = tmp_path / "store"
    base.mkdir()
    (base / "a.txt").write_text("a")
    (base / "b.txt").write_text("b")
    sums_file = tmp_path / "SHA256SUMS.txt"
    sums_file.write_text(f"{_sha('a')}  a.txt\n{_sha('b')}  b.txt\n")

    assert checksums.main(["verify", str(sums_file), "--base", str(base)]) == 0
    assert capsys.readouterr().out.strip().endswith("2/2 OK")

    (base / "b.txt").write_text("tampered")
    assert checksums.main(["verify", str(sums_file), "--base", str(base)]) == 1
    out = capsys.readouterr().out
    assert "b.txt: FAILED" in out and "1/2 OK" in out

    (base / "b.txt").unlink()
    assert checksums.main(["verify", str(sums_file), "--base", str(base)]) == 1
    assert "b.txt: MISSING" in capsys.readouterr().out
    assert checksums.main(["verify", str(sums_file), "--base", str(base), "--missing-ok"]) == 0
    assert "1/1 OK, 1 not present" in capsys.readouterr().out

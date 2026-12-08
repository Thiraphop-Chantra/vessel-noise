"""Safe archive extraction and the South African archive check (S0 criterion C2)."""

import hashlib
import zipfile

import pytest

from vnoise.io import archives, sa


def _zip(path, members: dict[str, bytes]):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return path


def _sums(members: dict[str, bytes]) -> bytes:
    return "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in members.items()
    ).encode()


def _files(root) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_safe_extract_writes_members(tmp_path):
    source = _zip(tmp_path / "a.zip", {"x.txt": b"x", "d/y.txt": b"y"})
    names = archives.safe_extract(source, tmp_path / "out")
    assert sorted(names) == ["d/y.txt", "x.txt"]
    assert (tmp_path / "out" / "d" / "y.txt").read_bytes() == b"y"
    assert (tmp_path / "out" / "x.txt").stat().st_mode & 0o111 == 0


@pytest.mark.parametrize("name", ["../evil.txt", "ok/../../evil.txt", "/abs/evil.txt"])
def test_safe_extract_rejects_traversal(tmp_path, name):
    source = _zip(tmp_path / "bad.zip", {"good.txt": b"g", name: b"e"})
    out = tmp_path / "nested" / "out"
    with pytest.raises(ValueError, match="unsafe"):
        archives.safe_extract(source, out)
    assert not out.exists() or _files(out) == []  # nothing is written, not even good.txt
    assert not (tmp_path / "evil.txt").exists()
    assert not (tmp_path / "nested" / "evil.txt").exists()


def test_safe_extract_checks_member_count(tmp_path):
    source = _zip(tmp_path / "a.zip", {"x.txt": b"x", "y.txt": b"y"})
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="2 file members, expected 3"):
        archives.safe_extract(source, out, expect_members=3)
    assert not out.exists() or _files(out) == []
    assert len(archives.safe_extract(source, out, expect_members=2)) == 2


def test_extract_then_verify_roundtrip(tmp_path):
    members = {"a.txt": b"a", "sub/b.txt": b"b"}
    source = _zip(tmp_path / "a.zip", {**members, "SHA256SUMS.txt": _sums(members)})
    results = sa.extract_archive(source, tmp_path / "out")
    assert results == [("a.txt", "OK"), ("sub/b.txt", "OK")]


def test_extract_archive_fails_on_checksum_mismatch(tmp_path):
    members = {"a.txt": b"a", "b.txt": b"b"}
    listed = _sums({"a.txt": b"a", "b.txt": b"not what is in the archive"})
    source = _zip(tmp_path / "a.zip", {**members, "SHA256SUMS.txt": listed})
    with pytest.raises(ValueError, match="b.txt: FAILED"):
        sa.extract_archive(source, tmp_path / "out")


def test_extract_archive_fails_on_unlisted_member(tmp_path):
    members = {"a.txt": b"a"}
    source = _zip(
        tmp_path / "a.zip", {**members, "extra.bin": b"?", "SHA256SUMS.txt": _sums(members)}
    )
    with pytest.raises(ValueError, match="extra.bin"):
        sa.extract_archive(source, tmp_path / "out")

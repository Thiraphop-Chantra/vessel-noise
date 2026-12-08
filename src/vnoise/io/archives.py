"""Safe extraction of downloaded ZIP archives.

Archives are untrusted input. Every member name is checked before anything is
written, so an archive with an absolute path or a ``..`` component is refused as
a whole and leaves no file behind.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path, PurePosixPath


def _is_unsafe(name: str) -> bool:
    pure = PurePosixPath(name)
    return (
        not name
        or name.startswith("/")
        or "\\" in name
        or pure.is_absolute()
        or ".." in pure.parts
        or (len(name) > 1 and name[1] == ":")  # Windows drive letter
    )


def safe_extract(zip_path: Path, dest: Path, *, expect_members: int | None = None) -> list[str]:
    """Extract every file member of ``zip_path`` under ``dest``; return the member names.

    Raises ``ValueError`` before writing anything when a member name is unsafe,
    when two members share a name, or when the number of file members differs
    from ``expect_members``. Extracted files are plain non-executable files.
    """
    zip_path = Path(zip_path)
    dest = Path(dest)
    with zipfile.ZipFile(zip_path) as archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        names = [info.filename for info in members]
        unsafe = [name for name in names if _is_unsafe(name)]
        if unsafe:
            raise ValueError(f"unsafe member name in {zip_path.name}: {unsafe[0]!r}")
        if len(set(names)) != len(names):
            raise ValueError(f"{zip_path.name} holds two members with the same name")
        if expect_members is not None and len(names) != expect_members:
            raise ValueError(
                f"{zip_path.name} has {len(names)} file members, expected {expect_members}"
            )
        dest.mkdir(parents=True, exist_ok=True)
        root = dest.resolve()
        for info in members:
            target = (root / info.filename).resolve()
            if not target.is_relative_to(root):
                raise ValueError(f"unsafe member name in {zip_path.name}: {info.filename!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as out:
                shutil.copyfileobj(source, out, 1 << 20)
    return names

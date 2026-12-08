"""Download the declared VTUAD v1.3.2 files from Zenodo record 23037895.

Only the files named in FACTS F-40 are fetched. Each file is downloaded in
byte ranges over several connections, resumes after an interruption, and is
accepted only when its size and the MD5 published by Zenodo match. SHA-256
verification against the record's own checksum lists is done afterwards by
``vnoise.io.vtuad``.

Command line::

    ./run python -I -m vnoise.io.fetch vtuad [--workers 6]

Exit codes: 0 all files present and verified, 1 download failure, 3 the
record's licence or version differs from FACTS F-40 (a stop condition).
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import http.client
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

from vnoise.io.checksums import file_digest
from vnoise.io.paths import EVIDENCE, VTUAD_RAW

ZENODO_RECORD_API = "https://zenodo.org/api/records/{record}"
VTUAD_RECORD = 23037895
VTUAD_VERSION = "1.3.2"
VTUAD_LICENCE = "cc-by-4.0"
# A generic client name: no personal or project details go to the server.
USER_AGENT = "vnoise-fetch/0.1"

# FACTS F-40: the strict-interval archives and the metadata files, nothing else.
VTUAD_FILES = (
    "CITATION.cff",
    "README_vtuad_strict_wav_vessel_parts.txt",
    "SHA256SUMS.txt",
    "strict_interval_wav_SHA256SUMS.txt",
    "dataset_card.md",
    "metadata.csv",
    "registry_anonymized.csv",
    "clip_acoustic_stats.csv",
    "vtuad_wraparound_splice_clips_v1.csv",
    "vtuad_wraparound_splice_clips_v1_README.md",
    "vtuad_strict_wav_background.zip",
    "vtuad_strict_wav_vessel.zip.part01",
    "vtuad_strict_wav_vessel.zip.part02",
    "vtuad_strict_wav_vessel.zip.part03",
)

RangeFetcher = Callable[[str, int, int], bytes]


class FetchError(RuntimeError):
    """A download could not be completed or verified."""


class LicenceMismatch(FetchError):
    """The record's licence or version is not the one cleared in FACTS F-40."""


class HttpStatusError(FetchError):
    """The server answered with a status other than 200 or 206."""

    def __init__(self, code: int, url: str, retry_after: str | None = None):
        super().__init__(f"HTTP {code} for {url}")
        self.code = code
        self.retry_after = retry_after


# Errors worth another attempt: socket errors are OSError subclasses;
# http.client.IncompleteRead (a connection cut mid-body) is an HTTPException.
_TRANSIENT = (OSError, http.client.HTTPException, FetchError)
_REDIRECTS = (301, 302, 303, 307, 308)


def plan_chunks(size: int, chunk: int) -> list[tuple[int, int]]:
    """Split ``[0, size)`` into inclusive byte ranges of at most ``chunk`` bytes."""
    return [(start, min(start + chunk, size) - 1) for start in range(0, size, chunk)]


def _connect(url: str, timeout: float) -> tuple[http.client.HTTPConnection, str, dict[str, str]]:
    """Open a connection for ``url``; return it with the request target and extra headers.

    Proxies named in the environment (``HTTPS_PROXY`` and friends, ``NO_PROXY``)
    are honoured: HTTPS goes through a CONNECT tunnel, plain HTTP is sent to the
    proxy with an absolute request target.
    """
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    secure = parts.scheme == "https"
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    proxy_url = None
    if not urllib.request.proxy_bypass(host):
        proxy_url = urllib.request.getproxies().get(parts.scheme)
    if not proxy_url:
        direct = http.client.HTTPSConnection if secure else http.client.HTTPConnection
        return direct(host, parts.port, timeout=timeout), target, {}

    proxy = urllib.parse.urlsplit(proxy_url)
    if proxy.scheme != "http" or not proxy.hostname:
        raise FetchError(f"unsupported proxy scheme {proxy.scheme!r}")
    auth: dict[str, str] = {}
    if proxy.username is not None:
        user = urllib.parse.unquote(proxy.username)
        password = urllib.parse.unquote(proxy.password or "")
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        auth = {"Proxy-Authorization": f"Basic {token}"}
    if secure:
        tunnel = http.client.HTTPSConnection(proxy.hostname, proxy.port or 8080, timeout=timeout)
        tunnel.set_tunnel(host, parts.port or 443, headers=auth)
        return tunnel, target, {}
    return (
        http.client.HTTPConnection(proxy.hostname, proxy.port or 8080, timeout=timeout),
        url,
        auth,
    )


def _http_get(url: str, headers: dict[str, str], *, timeout: float = 120.0) -> bytes:
    """GET ``url`` and return the body, following up to five redirects.

    The request is a plain HTTP/1.1 keep-alive request and this side closes the
    connection after reading the announced body. ``urllib`` is not used because
    it always sends ``Connection: close``, and a proxy that tears the connection
    down when the server closes it can then cut the end of the body (observed in
    this project's sandbox).
    """
    request_headers = {"User-Agent": USER_AGENT, "Accept": "*/*", **headers}
    for _ in range(6):
        connection, target, extra = _connect(url, timeout)
        try:
            connection.request("GET", target, headers={**request_headers, **extra})
            response = connection.getresponse()
            if response.status in _REDIRECTS:
                location = response.getheader("Location")
                response.read()
                if not location:
                    raise HttpStatusError(response.status, url)
                url = urllib.parse.urljoin(url, location)
                continue
            if response.status not in (200, 206):
                raise HttpStatusError(response.status, url, response.getheader("Retry-After"))
            return response.read()
        finally:
            connection.close()
    raise FetchError(f"too many redirects for {url}")


def http_range(url: str, start: int, end: int, *, timeout: float = 120.0) -> bytes:
    """Fetch the inclusive byte range ``start..end`` of ``url``."""
    return _http_get(url, {"Range": f"bytes={start}-{end}"}, timeout=timeout)


def _retry_delay(exc: BaseException, attempt: int, backoff: float) -> float:
    if isinstance(exc, HttpStatusError) and exc.code == 429:
        try:
            return float(exc.retry_after or "60")
        except ValueError:
            return 60.0
    return min(backoff * 2**attempt, 60.0)


def _fetch_chunk(
    fetch_range: RangeFetcher, url: str, start: int, end: int, retries: int, backoff: float
) -> bytes:
    expected = end - start + 1
    last: BaseException | None = None
    for attempt in range(retries):
        try:
            data = fetch_range(url, start, end)
            if len(data) != expected:
                raise FetchError(f"range {start}-{end}: got {len(data)} bytes, expected {expected}")
            return data
        except _TRANSIENT as exc:
            last = exc
            if attempt + 1 < retries:
                time.sleep(_retry_delay(exc, attempt, backoff))
    raise FetchError(f"range {start}-{end} failed after {retries} attempts: {last}")


def download(
    url: str,
    dest: Path,
    size: int,
    md5: str,
    *,
    workers: int = 6,
    chunk: int = 32 << 20,
    fetch_range: RangeFetcher = http_range,
    retries: int = 5,
    backoff: float = 1.0,
    log: Callable[[str], None] | None = None,
) -> str:
    """Download ``url`` to ``dest`` and verify its size and MD5.

    Returns ``"present"`` when a valid file was already there, else
    ``"downloaded"``. Work in progress lives in ``<dest>.partial`` with the list
    of finished ranges in ``<dest>.state.json``, so a later call resumes. The
    final name appears only after the MD5 matches; on an MD5 mismatch the
    partial file is removed and ``FetchError`` is raised.
    """
    dest = Path(dest)
    md5 = md5.lower()
    if dest.is_file() and dest.stat().st_size == size and file_digest(dest, "md5") == md5:
        return "present"

    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".partial")
    state_path = dest.with_name(dest.name + ".state.json")
    ranges = plan_chunks(size, chunk)
    identity = {"size": size, "chunk": chunk, "md5": md5}

    done: set[int] = set()
    if partial.is_file() and state_path.is_file() and partial.stat().st_size == size:
        try:
            state = json.loads(state_path.read_text())
        except ValueError:
            state = {}
        if {key: state.get(key) for key in identity} == identity:
            done = {int(i) for i in state.get("done", []) if 0 <= int(i) < len(ranges)}

    def save_state() -> None:
        scratch = state_path.with_name(state_path.name + ".tmp")
        scratch.write_text(json.dumps({**identity, "done": sorted(done)}))
        os.replace(scratch, state_path)

    fd = os.open(partial, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        os.fchmod(fd, 0o644)  # downloaded data is never executable, also when resuming
        os.ftruncate(fd, size)
        save_state()
        pending = [i for i in range(len(ranges)) if i not in done]
        fetched = 0
        started = time.monotonic()
        last_report = started
        failure: BaseException | None = None

        def work(index: int) -> int:
            start, end = ranges[index]
            os.pwrite(fd, _fetch_chunk(fetch_range, url, start, end, retries, backoff), start)
            return index

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = {pool.submit(work, index) for index in pending}
            while futures:
                finished, futures = concurrent.futures.wait(
                    futures, timeout=10, return_when=concurrent.futures.FIRST_COMPLETED
                )
                for future in finished:
                    try:
                        index = future.result()
                    except BaseException as exc:
                        failure = failure or exc
                        continue
                    done.add(index)
                    fetched += ranges[index][1] - ranges[index][0] + 1
                if finished:
                    save_state()
                if failure is not None:
                    for future in futures:
                        future.cancel()
                    break
                now = time.monotonic()
                if log is not None and now - last_report >= 10:
                    last_report = now
                    have = sum(ranges[i][1] - ranges[i][0] + 1 for i in done)
                    rate = fetched / max(now - started, 1e-9)
                    left = (
                        f"about {(size - have) / rate / 60:.0f} min left" if rate > 0 else "waiting"
                    )
                    log(
                        f"  {dest.name}: {have / 1e6:,.1f}/{size / 1e6:,.1f} MB "
                        f"({100 * have / max(size, 1):.1f}%), {rate / 1e6:.2f} MB/s, {left}"
                    )
        if failure is not None:
            if isinstance(failure, FetchError):
                raise failure
            raise FetchError(f"{dest.name}: {failure!r}")
        os.fsync(fd)
    finally:
        os.close(fd)

    actual = file_digest(partial, "md5")
    if actual != md5:
        partial.unlink()
        state_path.unlink(missing_ok=True)
        raise FetchError(f"{dest.name}: MD5 mismatch, expected {md5}, got {actual}")
    os.replace(partial, dest)
    state_path.unlink(missing_ok=True)
    return "downloaded"


def _read_json_url(url: str) -> bytes:
    return _http_get(url, {"Accept": "application/json"}, timeout=60)


def fetch_record(
    record_id: int,
    *,
    read: Callable[[str], bytes] = _read_json_url,
    retries: int = 5,
    backoff: float = 1.0,
) -> dict:
    """Return the Zenodo record's metadata (files, sizes, MD5 checksums, licence)."""
    url = ZENODO_RECORD_API.format(record=record_id)
    last: BaseException | None = None
    for attempt in range(retries):
        try:
            return json.loads(read(url))
        except (*_TRANSIENT, ValueError) as exc:  # ValueError: truncated or invalid JSON
            last = exc
            if attempt + 1 < retries:
                time.sleep(_retry_delay(exc, attempt, backoff))
    raise FetchError(
        f"record {record_id}: metadata request failed after {retries} attempts: {last}"
    )


def fetch_vtuad(
    dest: Path = VTUAD_RAW,
    *,
    workers: int = 6,
    evidence_dir: Path = EVIDENCE,
    get_record: Callable[[int], dict] = fetch_record,
    downloader: Callable[..., str] = download,
    log: Callable[[str], None] | None = None,
) -> list[dict]:
    """Download the F-40 files into ``dest``; return one row per file.

    The record's metadata is saved as evidence first. If its licence or version
    is not the one in FACTS F-40, ``LicenceMismatch`` is raised before any data
    file is requested.
    """
    record = get_record(VTUAD_RECORD)
    evidence_dir = Path(evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / f"zenodo_record_{VTUAD_RECORD}.json").write_text(
        json.dumps(record, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    )

    metadata = record.get("metadata", {})
    licence = (metadata.get("license") or {}).get("id")
    version = metadata.get("version")
    if licence != VTUAD_LICENCE or version != VTUAD_VERSION:
        raise LicenceMismatch(
            f"record {VTUAD_RECORD} states licence {licence!r}, version {version!r}; "
            f"FACTS F-40 expects {VTUAD_LICENCE!r}, {VTUAD_VERSION!r}"
        )

    listed = {entry["key"]: entry for entry in record.get("files", [])}
    absent = [name for name in VTUAD_FILES if name not in listed]
    if absent:
        raise FetchError(f"record {VTUAD_RECORD} does not list: {', '.join(absent)}")

    Path(dest).mkdir(parents=True, exist_ok=True)
    rows = []
    for name in VTUAD_FILES:
        entry = listed[name]
        size = int(entry["size"])
        md5 = entry["checksum"].removeprefix("md5:")
        started = time.monotonic()
        status = downloader(
            entry["links"]["self"], Path(dest) / name, size, md5, workers=workers, log=log
        )
        seconds = time.monotonic() - started
        rows.append(
            {"name": name, "size": size, "md5": md5, "status": status, "seconds": round(seconds, 1)}
        )
        if log is not None:
            log(f"{name}: {status}, {size:,} bytes, MD5 OK, {seconds:.0f} s")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m vnoise.io.fetch")
    sub = parser.add_subparsers(dest="command", required=True)
    vtuad = sub.add_parser("vtuad", help="download the FACTS F-40 files of VTUAD v1.3.2")
    vtuad.add_argument("--dest", type=Path, default=VTUAD_RAW)
    vtuad.add_argument("--workers", type=int, default=6)
    args = parser.parse_args(argv)

    lock = threading.Lock()

    def log(message: str) -> None:
        with lock:
            print(f"{time.strftime('%H:%M:%S')} {message}", flush=True)

    started = time.monotonic()
    log(f"fetching {len(VTUAD_FILES)} files of Zenodo record {VTUAD_RECORD} into {args.dest}")
    try:
        rows = fetch_vtuad(args.dest, workers=args.workers, log=log)
    except LicenceMismatch as exc:
        log(f"STOP: {exc}")
        return 3
    except (FetchError, OSError) as exc:
        log(f"FAILED: {exc}")
        return 1
    seconds = time.monotonic() - started
    total = sum(row["size"] for row in rows)
    new = sum(row["size"] for row in rows if row["status"] == "downloaded")
    log(
        f"done: {len(rows)}/{len(VTUAD_FILES)} files verified by size and MD5, "
        f"{total:,} bytes in total, {new:,} bytes downloaded in this run, "
        f"{seconds / 60:.1f} min ({new / max(seconds, 1e-9) / 1e6:.2f} MB/s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

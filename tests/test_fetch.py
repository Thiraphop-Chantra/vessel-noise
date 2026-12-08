"""Ranged, resumable, verified download of the VTUAD file list (no network in these tests)."""

import hashlib
import random
import threading

import pytest

from vnoise.io import fetch

BLOB = random.Random(20261208).randbytes(1 << 20)
MD5 = hashlib.md5(BLOB).hexdigest()
CHUNK = 100 * 1024

F40_FILES = {
    "vtuad_strict_wav_vessel.zip.part01",
    "vtuad_strict_wav_vessel.zip.part02",
    "vtuad_strict_wav_vessel.zip.part03",
    "vtuad_strict_wav_background.zip",
    "metadata.csv",
    "registry_anonymized.csv",
    "clip_acoustic_stats.csv",
    "vtuad_wraparound_splice_clips_v1.csv",
    "vtuad_wraparound_splice_clips_v1_README.md",
    "dataset_card.md",
    "SHA256SUMS.txt",
    "strict_interval_wav_SHA256SUMS.txt",
    "README_vtuad_strict_wav_vessel_parts.txt",
    "CITATION.cff",
}


def _server(blob: bytes, log: list | None = None):
    lock = threading.Lock()

    def fetch_range(url: str, start: int, end: int) -> bytes:
        if log is not None:
            with lock:
                log.append((start, end))
        return blob[start : end + 1]

    return fetch_range


def _download(dest, **kwargs):
    options = {"workers": 4, "chunk": CHUNK, "fetch_range": _server(BLOB), "backoff": 0}
    options.update(kwargs)
    md5 = options.pop("md5", MD5)
    return fetch.download("https://example.invalid/f.bin", dest, len(BLOB), md5, **options)


def test_plan_chunks_cover_exactly():
    assert fetch.plan_chunks(10, 4) == [(0, 3), (4, 7), (8, 9)]
    assert fetch.plan_chunks(8, 4) == [(0, 3), (4, 7)]
    assert fetch.plan_chunks(0, 4) == []


def test_download_assembles_and_verifies_md5(tmp_path):
    dest = tmp_path / "f.bin"
    _download(dest)
    assert dest.read_bytes() == BLOB
    assert [p.name for p in tmp_path.iterdir()] == ["f.bin"]  # no .partial or state left


def test_download_retries_transient_errors(tmp_path):
    seen: set[tuple[int, int]] = set()
    lock = threading.Lock()

    def flaky(url: str, start: int, end: int) -> bytes:
        with lock:
            first_try = (start, end) not in seen
            seen.add((start, end))
        if first_try:
            raise OSError("connection reset")
        return BLOB[start : end + 1]

    dest = tmp_path / "f.bin"
    _download(dest, fetch_range=flaky, retries=3)
    assert dest.read_bytes() == BLOB


def test_download_gives_up_after_retries(tmp_path):
    def dead(url: str, start: int, end: int) -> bytes:
        raise OSError("network down")

    dest = tmp_path / "f.bin"
    with pytest.raises(fetch.FetchError, match="network down"):
        _download(dest, fetch_range=dead, retries=2)
    assert not dest.exists()


def test_download_rejects_short_chunk(tmp_path):
    def truncated(url: str, start: int, end: int) -> bytes:
        return BLOB[start:end]  # always one byte short

    dest = tmp_path / "f.bin"
    with pytest.raises(fetch.FetchError, match="bytes"):
        _download(dest, fetch_range=truncated, retries=2)
    assert not dest.exists()


def test_download_md5_mismatch_raises_and_leaves_no_final_file(tmp_path):
    dest = tmp_path / "f.bin"
    with pytest.raises(fetch.FetchError, match="MD5"):
        _download(dest, md5="0" * 32)
    assert list(tmp_path.iterdir()) == []  # neither the file nor a corrupt partial remains


def test_download_resumes_completed_chunks(tmp_path):
    ranges = fetch.plan_chunks(len(BLOB), CHUNK)
    reachable = set(ranges[:3])

    def partial_server(url: str, start: int, end: int) -> bytes:
        if (start, end) not in reachable:
            raise OSError("network down")
        return BLOB[start : end + 1]

    dest = tmp_path / "f.bin"
    with pytest.raises(fetch.FetchError):
        _download(dest, workers=1, fetch_range=partial_server, retries=1)
    assert not dest.exists()

    log: list[tuple[int, int]] = []
    _download(dest, fetch_range=_server(BLOB, log))
    assert dest.read_bytes() == BLOB
    assert set(log) == set(ranges[3:])  # only the missing ranges were fetched again


def test_download_skips_existing_valid_file(tmp_path):
    dest = tmp_path / "f.bin"
    dest.write_bytes(BLOB)
    log: list[tuple[int, int]] = []
    assert _download(dest, fetch_range=_server(BLOB, log)) == "present"
    assert log == []


def test_download_replaces_existing_wrong_file(tmp_path):
    dest = tmp_path / "f.bin"
    dest.write_bytes(b"junk from an interrupted browser download")
    assert _download(dest) == "downloaded"
    assert dest.read_bytes() == BLOB


def test_vtuad_file_list_is_f40():
    assert len(fetch.VTUAD_FILES) == 14
    assert set(fetch.VTUAD_FILES) == F40_FILES


def _record(licence: str = "cc-by-4.0", version: str = "1.3.2", drop: str | None = None) -> dict:
    files = [
        {
            "key": name,
            "size": 10 + i,
            "checksum": f"md5:{i:032x}",
            "links": {"self": f"https://zenodo.org/api/records/23037895/files/{name}/content"},
        }
        for i, name in enumerate(fetch.VTUAD_FILES)
        if name != drop
    ]
    files.append(
        {
            "key": "vtuad_wav_tug.zip",
            "size": 999,
            "checksum": "md5:" + "f" * 32,
            "links": {"self": "https://zenodo.org/api/records/23037895/files/x/content"},
        }
    )
    return {
        "id": 23037895,
        "metadata": {"version": version, "license": {"id": licence}},
        "files": files,
    }


def _recording_downloader(calls: list):
    def downloader(url, dest, size, md5, **kwargs):
        calls.append((dest.name, url, size, md5))
        dest.write_bytes(b"x")
        return "downloaded"

    return downloader


def test_fetch_vtuad_downloads_only_the_f40_files(tmp_path):
    calls: list = []
    result = fetch.fetch_vtuad(
        tmp_path / "raw",
        evidence_dir=tmp_path / "evidence",
        get_record=lambda record_id: _record(),
        downloader=_recording_downloader(calls),
    )
    assert {name for name, *_ in calls} == F40_FILES
    by_name = {name: (url, size, md5) for name, url, size, md5 in calls}
    first = fetch.VTUAD_FILES[0]
    assert by_name[first] == (
        f"https://zenodo.org/api/records/23037895/files/{first}/content",
        10,
        f"{0:032x}",
    )
    assert (tmp_path / "evidence" / "zenodo_record_23037895.json").is_file()
    assert len(result) == 14 and all(row["status"] == "downloaded" for row in result)


@pytest.mark.parametrize(
    "record",
    [_record(licence="cc-by-nc-4.0"), _record(version="1.4.0")],
    ids=["licence", "version"],
)
def test_fetch_vtuad_stops_when_record_differs_from_f40(tmp_path, record):
    calls: list = []
    with pytest.raises(fetch.LicenceMismatch):
        fetch.fetch_vtuad(
            tmp_path / "raw",
            evidence_dir=tmp_path / "evidence",
            get_record=lambda record_id: record,
            downloader=_recording_downloader(calls),
        )
    assert calls == []  # nothing is downloaded once the record disagrees with FACTS F-40


def test_fetch_vtuad_reports_a_file_missing_from_the_record(tmp_path):
    with pytest.raises(fetch.FetchError, match="metadata.csv"):
        fetch.fetch_vtuad(
            tmp_path / "raw",
            evidence_dir=tmp_path / "evidence",
            get_record=lambda record_id: _record(drop="metadata.csv"),
            downloader=_recording_downloader([]),
        )


def test_download_retries_a_connection_cut_mid_body(tmp_path):
    # http.client.IncompleteRead is not an OSError; seen in practice on the Zenodo API.
    import http.client

    seen: set[tuple[int, int]] = set()
    lock = threading.Lock()

    def cut_once(url: str, start: int, end: int) -> bytes:
        with lock:
            first_try = (start, end) not in seen
            seen.add((start, end))
        if first_try:
            raise http.client.IncompleteRead(b"partial", 10)
        return BLOB[start : end + 1]

    dest = tmp_path / "f.bin"
    _download(dest, fetch_range=cut_once, retries=3)
    assert dest.read_bytes() == BLOB


def test_fetch_record_retries_then_returns_the_record():
    import http.client

    attempts: list[str] = []

    def read(url: str) -> bytes:
        attempts.append(url)
        if len(attempts) < 3:
            raise http.client.IncompleteRead(b"{", 10)
        return b'{"id": 23037895, "files": []}'

    record = fetch.fetch_record(23037895, read=read, backoff=0)
    assert record == {"id": 23037895, "files": []}
    assert attempts == ["https://zenodo.org/api/records/23037895"] * 3


def test_fetch_record_gives_up_after_retries():
    def read(url: str) -> bytes:
        raise OSError("network down")

    with pytest.raises(fetch.FetchError, match="network down"):
        fetch.fetch_record(23037895, read=read, retries=2, backoff=0)


# --- transport: real HTTP requests against a local server -------------------------------
#
# Regression: a request that carries "Connection: close" (urllib always adds it) gets its
# body truncated by some proxies, so the transport must use a keep-alive request and close
# the connection itself after reading exactly the announced number of bytes.

import http.server  # noqa: E402


class _RangeHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    seen: list[dict] = []

    def do_GET(self):
        type(self).seen.append({key.lower(): value for key, value in self.headers.items()})
        if self.path == "/redirect":
            self._reply(302, b"", {"Location": f"http://{self.headers['Host']}/f.bin"})
        elif self.path == "/busy":
            self._reply(429, b"slow down", {"Retry-After": "7"})
        elif self.path == "/f.bin":
            first, last = self.headers["Range"].removeprefix("bytes=").split("-")
            self._reply(206, BLOB[int(first) : int(last) + 1], {})
        else:
            self._reply(404, b"no such file", {})

    def _reply(self, status: int, body: bytes, headers: dict):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_server():
    _RangeHandler.seen = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
    # The client closes each connection itself; the handler thread then sees a reset.
    server.handle_error = lambda request, client_address: None
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_http_range_fetches_exact_bytes_on_a_keep_alive_request(local_server):
    assert fetch.http_range(f"{local_server}/f.bin", 100, 4999) == BLOB[100:5000]
    request = _RangeHandler.seen[-1]
    assert request["range"] == "bytes=100-4999"
    assert request.get("connection", "").lower() != "close"
    assert request["user-agent"] == fetch.USER_AGENT


def test_http_range_follows_a_redirect(local_server):
    assert fetch.http_range(f"{local_server}/redirect", 0, 9) == BLOB[:10]
    assert _RangeHandler.seen[-1]["range"] == "bytes=0-9"  # the range survives the redirect


def test_http_range_raises_on_an_error_status(local_server):
    with pytest.raises(fetch.HttpStatusError, match="404") as caught:
        fetch.http_range(f"{local_server}/missing", 0, 9)
    assert caught.value.code == 404


def test_rate_limit_reply_sets_the_retry_delay(local_server):
    with pytest.raises(fetch.HttpStatusError) as caught:
        fetch.http_range(f"{local_server}/busy", 0, 9)
    assert caught.value.code == 429
    assert fetch._retry_delay(caught.value, attempt=0, backoff=1.0) == 7.0


def test_download_creates_a_non_executable_file(tmp_path):
    dest = tmp_path / "f.bin"
    _download(dest)
    assert dest.stat().st_mode & 0o111 == 0  # downloaded data must never be executable

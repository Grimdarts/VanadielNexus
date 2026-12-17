"""The update download: resumes after a dropped connection, reports progress, can be cancelled,
and never leaves a half-downloaded exe behind (2026-12-17: a 59 MB download dropped at 52 MB and
the window froze while it ran)."""
import pytest

from vanadiel_nexus.core import updater

PAYLOAD = bytes(range(256)) * 8_000          # 2,048,000 bytes, above MIN_EXE_BYTES


class FakeResponse:
    def __init__(self, body: bytes, status: int, headers: dict, drop_after=None):
        self.body, self.status, self.headers = body, status, headers
        self.pos, self.drop_after = 0, drop_after

    def read(self, n):
        if self.drop_after is not None and self.pos >= self.drop_after:
            raise ConnectionResetError("connection dropped")
        end = len(self.body) if self.drop_after is None else min(len(self.body), self.drop_after)
        chunk = self.body[self.pos:min(self.pos + n, end)]
        self.pos += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeServer:
    """Serves PAYLOAD; `drops` lists byte counts at which each successive response drops."""

    def __init__(self, drops=(), ranges=True, fail_connects=0):
        self.drops, self.ranges, self.fail_connects = list(drops), ranges, fail_connects
        self.requests = []

    def urlopen(self, req, timeout=None):
        rng = req.get_header("Range")
        self.requests.append(rng)
        if self.fail_connects:
            self.fail_connects -= 1
            raise TimeoutError("timed out")
        drop = self.drops.pop(0) if self.drops else None
        if rng and self.ranges:
            start = int(rng.split("=")[1].rstrip("-"))
            body = PAYLOAD[start:]
            return FakeResponse(body, 206, {"Content-Range": f"bytes {start}-{len(PAYLOAD) - 1}/{len(PAYLOAD)}"}, drop)
        return FakeResponse(PAYLOAD, 200, {"Content-Length": str(len(PAYLOAD))}, drop)


@pytest.fixture
def exe(tmp_path):
    path = tmp_path / "VanadielNexus.exe"
    path.write_bytes(b"old")
    return str(path)


def _serve(monkeypatch, server):
    monkeypatch.setattr(updater.urllib.request, "urlopen", server.urlopen)


def test_dropped_connection_resumes_where_it_stopped(monkeypatch, exe):
    server = FakeServer(drops=[700_000, 800_000])   # drops count from each response's start
    _serve(monkeypatch, server)
    seen = []
    script = updater.download_and_stage("https://example.test/u", exe, progress=lambda d, t: seen.append((d, t)), wait=lambda s: None)
    with open(exe + ".new", "rb") as f:
        assert f.read() == PAYLOAD
    assert server.requests == [None, "bytes=700000-", "bytes=1500000-"]
    assert seen[-1] == (len(PAYLOAD), len(PAYLOAD)) and all(t == len(PAYLOAD) for _, t in seen)
    assert script.endswith("_vn_update.cmd")


def test_server_that_ignores_range_starts_the_file_over(monkeypatch, exe):
    _serve(monkeypatch, FakeServer(drops=[700_000], ranges=False))
    updater.download_and_stage("https://example.test/u", exe, wait=lambda s: None)
    with open(exe + ".new", "rb") as f:
        assert f.read() == PAYLOAD


def test_gives_up_after_repeated_failures_and_cleans_up(monkeypatch, exe):
    server = FakeServer(fail_connects=99)
    _serve(monkeypatch, server)
    with pytest.raises(TimeoutError):
        updater.download_and_stage("https://example.test/u", exe, attempts=3, wait=lambda s: None)
    assert len(server.requests) == 3
    assert not (updater.os.path.exists(exe + ".new"))


def test_a_short_body_without_an_error_is_retried(monkeypatch, exe):
    class Short(FakeServer):
        def urlopen(self, req, timeout=None):
            resp = super().urlopen(req, timeout)
            if len(self.requests) == 1:
                resp.body = resp.body[:500_000]   # server closed early but cleanly
            return resp
    server = Short()
    _serve(monkeypatch, server)
    updater.download_and_stage("https://example.test/u", exe, wait=lambda s: None)
    assert server.requests == [None, "bytes=500000-"]
    with open(exe + ".new", "rb") as f:
        assert f.read() == PAYLOAD


def test_cancel_stops_and_removes_the_partial_file(monkeypatch, exe):
    _serve(monkeypatch, FakeServer())
    calls = []

    def cancelled():
        calls.append(1)
        return len(calls) > 3

    with pytest.raises(updater.UpdateCancelled):
        updater.download_and_stage("https://example.test/u", exe, cancelled=cancelled)
    assert not updater.os.path.exists(exe + ".new")


def test_cancel_during_the_retry_wait_is_a_cancel_not_an_error(monkeypatch, exe):
    _serve(monkeypatch, FakeServer(fail_connects=99))
    flag = []
    with pytest.raises(updater.UpdateCancelled):
        updater.download_and_stage("https://example.test/u", exe, cancelled=lambda: bool(flag), wait=lambda s: flag.append(1))


def test_an_old_leftover_new_file_is_never_resumed(monkeypatch, exe):
    with open(exe + ".new", "wb") as f:
        f.write(b"x" * 900_000)
    server = FakeServer()
    _serve(monkeypatch, server)
    updater.download_and_stage("https://example.test/u", exe)
    assert server.requests == [None]
    with open(exe + ".new", "rb") as f:
        assert f.read() == PAYLOAD

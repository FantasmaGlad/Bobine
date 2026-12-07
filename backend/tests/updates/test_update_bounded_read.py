import http.server
import io
import threading
from collections import namedtuple

import pytest

from app.updates import github
from app.updates import orchestrator as orch
from app.updates.bounded_read import ResponseTooLarge, read_bounded


def test_a_response_at_the_limit_is_returned_whole():
    assert read_bounded(io.BytesIO(b"x" * 10), 10) == b"x" * 10


def test_a_response_over_the_limit_is_refused_without_reading_the_rest():
    source = io.BytesIO(b"x" * 100)
    with pytest.raises(ResponseTooLarge):
        read_bounded(source, 10)
    assert source.tell() == 11


class _Reply(io.BytesIO):
    status = 200
    headers = {"ETag": "abc"}


def test_an_oversized_github_response_is_reported_as_unavailable(monkeypatch):
    monkeypatch.setattr(github, "GITHUB_RESPONSE_MAX_BYTES", 64)
    monkeypatch.setattr(github.urllib.request, "urlopen", lambda *args, **kwargs: _Reply(b'{"tag_name": "' + b"x" * 100 + b'"}'))
    monkeypatch.setattr(github, "RELEASE_CACHE", {})
    with pytest.raises(ResponseTooLarge):
        github.github_get(github.RELEASES_LATEST_URL)
    assert github.lookup_release_blocking("stable", True) == (None, "offline")


class _Unsized(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"x" * 300_000)

    def log_message(self, *args):
        pass


def test_a_download_of_unknown_length_stops_at_the_free_space(tmp_path, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(orch.shutil, "disk_usage", lambda path: usage(400_000, 280_000, 120_000))
    httpd = http.server.HTTPServer(("127.0.0.1", 0), _Unsized)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with pytest.raises(ResponseTooLarge):
            orch.download_with_progress(f"http://127.0.0.1:{httpd.server_port}/f.bin", tmp_path / "f.bin", "sha256:" + "0" * 64)
    finally:
        httpd.shutdown()
    assert list(tmp_path.iterdir()) == []

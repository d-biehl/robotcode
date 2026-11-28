"""Tests for the session token of the documentation server."""

import http.client
import threading
from pathlib import Path
from typing import Iterator, NamedTuple
from urllib.parse import urlencode

import pytest

from robotcode.language_server.robotframework.parts.http_server import DualStackServer

TOKEN = "the-session-token"

MARKER_LIBRARY = """\
from pathlib import Path

Path(__file__).with_name("imported.marker").write_text("imported")


def do_nothing():
    pass
"""

RAISING_LIBRARY = """\
raise RuntimeError("<b>x</b>")
"""


class Response(NamedTuple):
    status: int
    headers: http.client.HTTPMessage
    body: str


class Server(NamedTuple):
    port: int

    def request(self, path: str, method: str = "GET") -> Response:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return Response(response.status, response.headers, response.read().decode("utf-8"))
        finally:
            connection.close()


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Server]:
    monkeypatch.chdir(tmp_path)
    with DualStackServer(("127.0.0.1", 0), TOKEN) as http_server:
        thread = threading.Thread(target=http_server.serve_forever, daemon=True)
        thread.start()
        try:
            yield Server(http_server.server_port)
        finally:
            http_server.shutdown()
            thread.join()


@pytest.fixture
def marker_library(tmp_path: Path) -> Path:
    library = tmp_path / "MarkerLibrary.py"
    library.write_text(MARKER_LIBRARY, encoding="utf-8")
    return library


@pytest.fixture
def log_file(tmp_path: Path) -> Path:
    log = tmp_path / "results" / "log.html"
    log.parent.mkdir()
    log.write_text("<html>the log</html>", encoding="utf-8")
    return log


def library_query(library: Path) -> str:
    return "?" + urlencode({"name": str(library)})


def test_library_request_without_the_token_is_refused(server: Server, marker_library: Path) -> None:
    response = server.request("/" + library_query(marker_library))

    assert response.status == 403
    assert not marker_library.with_name("imported.marker").exists()


def test_library_request_with_a_wrong_token_is_refused(server: Server, marker_library: Path) -> None:
    response = server.request("/another-token/" + library_query(marker_library))

    assert response.status == 403
    assert not marker_library.with_name("imported.marker").exists()


def test_file_request_without_the_token_is_refused(server: Server, log_file: Path) -> None:
    response = server.request("/results/log.html")

    assert response.status == 403
    assert "the log" not in response.body


def test_head_request_without_the_token_is_refused(server: Server, log_file: Path) -> None:
    response = server.request("/results/log.html", method="HEAD")

    assert response.status == 403


def test_library_request_with_the_token_shows_the_documentation(server: Server, marker_library: Path) -> None:
    response = server.request(f"/{TOKEN}/" + library_query(marker_library))

    assert response.status == 200
    assert "Do Nothing" in response.body
    assert marker_library.with_name("imported.marker").exists()


def test_file_request_with_the_token_serves_the_file(server: Server, log_file: Path) -> None:
    response = server.request(f"/{TOKEN}/results/log.html")

    assert response.status == 200
    assert response.body == "<html>the log</html>"


def test_redirect_to_a_directory_keeps_the_token(server: Server, log_file: Path) -> None:
    response = server.request(f"/{TOKEN}/results")

    assert response.status == 301
    assert response.headers["Location"] == f"/{TOKEN}/results/"


def test_error_page_shows_markup_in_the_library_name_as_text(server: Server) -> None:
    response = server.request(f"/{TOKEN}/?" + urlencode({"name": "</title><b>x</b>"}))

    assert "&lt;/title&gt;&lt;b&gt;x&lt;/b&gt;" in response.body
    assert "<b>x</b>" not in response.body


def test_error_page_shows_markup_in_an_error_message_as_text(server: Server, tmp_path: Path) -> None:
    library = tmp_path / "RaisingLibrary.py"
    library.write_text(RAISING_LIBRARY, encoding="utf-8")

    response = server.request(f"/{TOKEN}/" + library_query(library))

    assert "&lt;b&gt;x&lt;/b&gt;" in response.body
    assert "<b>x</b>" not in response.body


def test_documentation_page_sends_no_referrer(server: Server, marker_library: Path) -> None:
    response = server.request(f"/{TOKEN}/" + library_query(marker_library))

    assert response.status == 200
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_file_sends_no_referrer(server: Server, log_file: Path) -> None:
    response = server.request(f"/{TOKEN}/results/log.html")

    assert response.status == 200
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_refused_request_sends_no_referrer(server: Server) -> None:
    response = server.request("/results/log.html")

    assert response.status == 403
    assert response.headers["Referrer-Policy"] == "no-referrer"

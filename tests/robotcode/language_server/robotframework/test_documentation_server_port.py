"""Each language server's documentation server listens on a port of its own (spec `documentation-server`).

The language servers of these tests run in one process, so their documentation servers all serve files from the
current folder. A URL that reached the documentation server of another language server would get `403 Forbidden`
there, because it carries the token of the language server that handed it out.
"""

import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, List

import pytest

from robotcode.language_server.robotframework.configuration import DocumentationServerConfig
from robotcode.language_server.robotframework.parts.http_server import HttpServerProtocolPart
from robotcode.language_server.robotframework.protocol import RobotLanguageServerProtocol
from tests.robotcode.language_server.robotframework.tools import language_server, start_language_server

PAGE = "page.txt"

# outside 3100 to 3199, which the language servers of the other tests use
SHARED_START_PORT = 43100
SHARED_END_PORT = 43199


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current folder, from which the documentation servers serve `page.txt`."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / PAGE).write_text("the page", encoding="utf-8")
    return tmp_path


def _workspace(folder: Path, name: str) -> Path:
    workspace = folder / name
    workspace.mkdir()
    (workspace / PAGE).write_text("the page", encoding="utf-8")
    return workspace


def _use_ports(monkeypatch: pytest.MonkeyPatch, start_port: int, end_port: int) -> None:
    config = DocumentationServerConfig(start_port=start_port, end_port=end_port)
    monkeypatch.setattr(HttpServerProtocolPart, "config", property(lambda self: config))


def _url(protocol: RobotLanguageServerProtocol, workspace: Path) -> str:
    url = protocol.robot_code_action_documentation._convert_uri((workspace / PAGE).as_uri())
    assert url is not None
    return url


def _port(url: str) -> int:
    port = urllib.parse.urlparse(url).port
    assert port is not None
    return port


def _status(url: str) -> int:
    # By address, where the server listens: `localhost` may be tried as `::1` first, and a connection to a free port of
    # the ephemeral range there can connect to itself and read back its own request.
    parts = urllib.parse.urlsplit(url)
    url = parts._replace(netloc=f"127.0.0.1:{parts.port}").geturl()
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return int(response.status)
    except urllib.error.HTTPError as e:
        return e.code


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _is_free(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", port))
            return True
    except (OSError, OverflowError):
        return False


def _listening(port: int) -> socket.socket:
    """A socket of another program that listens on `port`."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", port))
    s.listen()
    return s


def test_language_servers_that_start_at_the_same_time(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _use_ports(monkeypatch, SHARED_START_PORT, SHARED_END_PORT)
    workspaces = [_workspace(folder, f"workspace{i}") for i in range(4)]
    barrier = threading.Barrier(len(workspaces))
    protocols: List[RobotLanguageServerProtocol] = []
    lock = threading.Lock()

    def start(workspace: Path) -> None:
        barrier.wait()
        protocol = start_language_server(workspace)
        with lock:
            protocols.append(protocol)

    threads = [threading.Thread(target=start, args=(workspace,)) for workspace in workspaces]
    for thread in threads:
        thread.start()
    try:
        for thread in threads:
            thread.join(120)
        assert len(protocols) == len(workspaces)

        urls = [_url(protocol, Path(protocol.workspace.workspace_folders[0].uri.to_path())) for protocol in protocols]

        assert len({_port(url) for url in urls}) == len(urls), urls
        assert [_status(url) for url in urls] == [200] * len(urls)
    finally:
        for protocol in protocols:
            protocol._shutdown()


def test_start_port_used_by_another_program(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    start_port = _free_port()
    while not _is_free(start_port + 1):
        start_port = _free_port()
    workspace = _workspace(folder, "workspace")

    with _listening(start_port):
        _use_ports(monkeypatch, start_port, start_port + 1)
        with language_server(workspace) as protocol:
            url = _url(protocol, workspace)

            assert _port(url) == start_port + 1
            assert _status(url) == 200


def test_every_port_of_the_range_in_use(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    start_port = _free_port()
    workspace = _workspace(folder, "workspace")

    with _listening(start_port):
        _use_ports(monkeypatch, start_port, start_port)
        with language_server(workspace) as protocol:
            url = _url(protocol, workspace)

            assert _port(url) != start_port
            assert _status(url) == 200


def test_a_documentation_server_that_cannot_start_names_the_reason(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_server(*args: Any, **kwargs: Any) -> None:
        raise OSError("no port for this test")

    monkeypatch.setattr("robotcode.language_server.robotframework.parts.http_server.DualStackServer", no_server)
    workspace = _workspace(folder, "workspace")

    with language_server(workspace) as protocol:
        with pytest.raises(RuntimeError, match="no port for this test"):
            protocol.http_server.port


def test_a_slow_host_name_lookup_does_not_delay_the_documentation_server(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def slow_lookup(*args: Any, **kwargs: Any) -> str:
        time.sleep(30)
        return "localhost"

    monkeypatch.setattr("http.server.socket.getfqdn", slow_lookup)
    workspace = _workspace(folder, "workspace")

    with language_server(workspace) as protocol:
        start = time.monotonic()
        url = _url(protocol, workspace)

        assert time.monotonic() - start < 5
        assert _status(url) == 200


def test_a_single_language_server(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    start_port = _free_port()
    workspace = _workspace(folder, "workspace")
    _use_ports(monkeypatch, start_port, start_port)

    with language_server(workspace) as protocol:
        url = _url(protocol, workspace)

        assert _port(url) == start_port
        assert _status(url) == 200

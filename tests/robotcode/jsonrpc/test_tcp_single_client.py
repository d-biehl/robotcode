"""In TCP mode with the internal option `--single-client`, the language server serves only the first client and ends
with its connection; without it, it keeps accepting clients."""

import json
import socket
import subprocess
import sys
import time
from typing import Iterator, List

import pytest


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _connect(port: int, timeout: float = 30) -> socket.socket:
    end = time.monotonic() + timeout
    while True:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=10)
        except OSError:
            if time.monotonic() > end:
                raise
            time.sleep(0.2)


def _request(client: socket.socket, request_id: int) -> object:
    """Sends a request for a method that does not exist and returns the id of the answer."""
    body = json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "robotcode/doesNotExist"}).encode("utf-8")
    client.sendall(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
    data = b""
    while b"\r\n\r\n" not in data:
        data += client.recv(4096)
    header, _, rest = data.partition(b"\r\n\r\n")
    length = next(
        int(line.split(b":")[1]) for line in header.split(b"\r\n") if line.lower().startswith(b"content-length")
    )
    while len(rest) < length:
        rest += client.recv(4096)
    return json.loads(rest[:length])["id"]


def _start(port: int, *options: str) -> "subprocess.Popen[bytes]":
    return subprocess.Popen(
        [sys.executable, "-m", "robotcode.cli", "language-server", "--tcp", str(port), *options],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


@pytest.fixture
def processes() -> Iterator[List["subprocess.Popen[bytes]"]]:
    started: List["subprocess.Popen[bytes]"] = []
    yield started
    for process in started:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)


def test_single_client_refuses_a_second_client_and_ends_with_the_first(
    processes: List["subprocess.Popen[bytes]"],
) -> None:
    port = _free_port()
    processes.append(process := _start(port, "--single-client"))

    with _connect(port) as first:
        assert _request(first, 1) == 1

        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("127.0.0.1", port), timeout=10).close()

    process.wait(timeout=10)


def test_without_the_option_a_client_can_connect_again(processes: List["subprocess.Popen[bytes]"]) -> None:
    port = _free_port()
    processes.append(process := _start(port))

    with _connect(port) as first:
        assert _request(first, 1) == 1

    with _connect(port, timeout=10) as second:
        assert _request(second, 2) == 2

    time.sleep(1)
    assert process.poll() is None

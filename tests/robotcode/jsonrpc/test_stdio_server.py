"""A server on standard input and output keeps its standard output for protocol messages and ends with its input."""

import json
import subprocess
import sys
import textwrap
import threading
from pathlib import Path
from typing import IO, List

SERVER_SCRIPT = textwrap.dedent(
    """
    import os
    import sys
    from typing import Any

    from robotcode.jsonrpc2.protocol import JsonRPCProtocol, rpc_method
    from robotcode.jsonrpc2.server import JsonRPCServer


    class Protocol(JsonRPCProtocol):
        @rpc_method(name="hello")
        def _hello(self, *args: Any, **kwargs: Any) -> str:
            print("printed by python")
            sys.stdout.flush()
            os.write(1, b"written to file descriptor 1\\n")
            return "world"


    class Server(JsonRPCServer[Protocol]):
        _ends_with_input = True

        def create_protocol(self) -> Protocol:
            return Protocol()


    with Server() as server:
        server.run()
    """
)


def _frame(message: object) -> bytes:
    body = json.dumps(message).encode("utf-8")
    return f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body


def _read_frames(stream: IO[bytes], count: int) -> List[bytes]:
    """Reads `count` protocol frames, and fails on anything that is not a frame."""
    frames = []
    for _ in range(count):
        length = None
        while True:
            line = stream.readline()
            assert line.endswith(b"\r\n"), f"not a protocol header: {line!r}"
            if line == b"\r\n":
                break
            name, _, value = line.decode("ascii").partition(":")
            if name.strip().lower() == "content-length":
                length = int(value)
        assert length is not None
        frames.append(stream.read(length))
    return frames


def test_language_server_ends_when_its_input_is_closed() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "robotcode.cli", "language-server", "--stdio"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=10,
    )

    assert result.stdout == b""


def test_output_of_the_server_goes_to_stderr(tmp_path: Path) -> None:
    script = tmp_path / "server.py"
    script.write_text(SERVER_SCRIPT, encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    stdin, stdout, stderr_stream = process.stdin, process.stdout, process.stderr
    assert stdin is not None
    assert stdout is not None
    assert stderr_stream is not None
    stderr: List[bytes] = []
    reader = threading.Thread(target=lambda: stderr.append(stderr_stream.read()), daemon=True)
    reader.start()
    try:
        stdin.write(_frame({"jsonrpc": "2.0", "id": 1, "method": "hello"}))
        stdin.flush()

        (response,) = _read_frames(stdout, 1)
        assert json.loads(response)["result"] == "world"

        stdin.close()
        process.wait(timeout=10)
        assert stdout.read() == b""
    finally:
        if process.poll() is None:
            process.kill()
    reader.join(timeout=10)

    assert b"printed by python" in stderr[0]
    assert b"written to file descriptor 1" in stderr[0]

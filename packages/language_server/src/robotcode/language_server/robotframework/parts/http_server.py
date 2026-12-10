import contextlib
import html
import io
import multiprocessing as mp
import secrets
import socket
import socketserver
import sys
import threading
import traceback
from concurrent.futures import ProcessPoolExecutor
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from os import PathLike
from string import Template
from threading import Thread
from typing import TYPE_CHECKING, Any, Optional, Union, cast
from urllib.parse import parse_qs, urlparse

from robotcode.core.utils.logging import LoggingDescriptor
from robotcode.robot.diagnostics.library_doc import get_robot_library_html_doc_str

from ..configuration import DocumentationServerConfig
from .protocol_part import RobotLanguageServerProtocolPart

if TYPE_CHECKING:
    from ..protocol import RobotLanguageServerProtocol

HTML_ERROR_TEMPLATE = Template(
    """\n
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>${type}: ${message}</title>
</head>
<body>
  <div id="content">
    <h3>
        ${type}: ${message}
    </h3>
    <pre>
${stacktrace}
    </pre>
  </div>

</body>
</html>
"""
)


class LibDocRequestHandler(SimpleHTTPRequestHandler):
    _logger = LoggingDescriptor()

    def log_message(self, format: str, *args: Any) -> None:
        self._logger.info(lambda: f"{self.address_string()} - {format % args}")

    def log_error(self, format: str, *args: Any) -> None:
        self._logger.error(lambda: f"{self.address_string()} - {format % args}")

    def list_directory(self, _path: Union[str, "PathLike[str]"]) -> Optional[io.BytesIO]:
        self.send_error(
            HTTPStatus.FORBIDDEN,
            "You don't have permission to access this resource.",
            "Directory browsing is not allowed.",
        )
        return None

    def end_headers(self) -> None:
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def _has_token(self) -> bool:
        segments = urlparse(self.path).path.split("/", 2)
        token = cast("DualStackServer", self.server).token
        return len(segments) > 1 and secrets.compare_digest(segments[1].encode(), token.encode())

    def translate_path(self, path: str) -> str:
        # drops the token, the first segment, which do_GET and do_HEAD have checked
        return super().translate_path("/" + path.lstrip("/").partition("/")[2])

    def do_HEAD(self) -> None:
        if not self._has_token():
            self.send_error(HTTPStatus.FORBIDDEN)
            return

        super().do_HEAD()

    def do_GET(self) -> None:
        if not self._has_token():
            self.send_error(HTTPStatus.FORBIDDEN)
            return

        query = parse_qs(urlparse(self.path).query)
        name = n[0] if (n := query.get("name", [])) else None
        args = n[0] if (n := query.get("args", [])) else None
        basedir = n[0] if (n := query.get("basedir", [])) else None
        theme = n[0] if (n := query.get("theme", [])) else None

        if name:
            try:
                with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as executor:
                    result = executor.submit(
                        get_robot_library_html_doc_str,
                        name,
                        args,
                        base_dir=basedir if basedir else ".",
                        theme=theme,
                    ).result(600)

                    self.send_response(200)
                    self.send_header("Content-type", "text/html")
                    self.end_headers()

                    self.wfile.write(bytes(result, "utf-8"))
            except (SystemExit, KeyboardInterrupt):
                raise
            except BaseException as e:
                self.send_response(404)
                self.send_header("Content-type", "text/html")
                self.end_headers()

                self.wfile.write(
                    bytes(
                        HTML_ERROR_TEMPLATE.substitute(
                            type=html.escape(type(e).__qualname__),
                            message=html.escape(str(e)),
                            stacktrace=html.escape(traceback.format_exc()),
                        ),
                        "utf-8",
                    )
                )

        else:
            super().do_GET()


class DualStackServer(ThreadingHTTPServer):
    # on Windows, SO_REUSEADDR lets a second server bind a port another one already listens on
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, server_address: tuple[str, int], token: str) -> None:
        self.token = token
        super().__init__(server_address, LibDocRequestHandler)

    def server_bind(self) -> None:
        # suppress exception when protocol is IPv4
        with contextlib.suppress(Exception):
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        # as HTTPServer does, but without its reverse lookup of the host name, which can take many seconds on some
        # systems; the server doesn't use the name
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host)
        self.server_port = port


class HttpServerProtocolPart(RobotLanguageServerProtocolPart):
    _logger = LoggingDescriptor()

    def __init__(self, parent: "RobotLanguageServerProtocol") -> None:
        super().__init__(parent)

        parent.on_robot_initialized.add(self._server_initialized)
        parent.on_shutdown.add(self._server_shutdown)

        self._documentation_server: Optional[ThreadingHTTPServer] = None
        self._documentation_server_lock = threading.RLock()
        self._documentation_server_started = threading.Event()
        self._port: Optional[int] = None
        self._server_thread: Optional[Thread] = None
        self._start_error: Optional[Exception] = None
        self._token = secrets.token_urlsafe(32)
        self._config: Optional[DocumentationServerConfig] = None

    @property
    def config(self) -> DocumentationServerConfig:
        if self._config is None:
            self._config = self.parent.workspace.get_configuration(DocumentationServerConfig)
        return self._config

    @property
    def port(self) -> int:
        if self._port is None:
            self._ensure_server_started()
            if self._port is None:
                if self._start_error is not None:
                    reason = str(self._start_error)
                elif self._server_thread is not None and self._server_thread.is_alive():
                    reason = "it is still starting"
                else:
                    reason = "its start ended without a server"
                raise RuntimeError(f"Documentation server not started: {reason}")

        return self._port

    @property
    def base_url(self) -> str:
        return f"http://localhost:{self.port}/{self._token}"

    def _server_initialized(self, sender: Any) -> None:
        if not self.config.start_on_demand:
            self._ensure_server_started()

    def _ensure_server_started(self) -> None:
        with self._documentation_server_lock:
            if self._documentation_server is None:
                self._documentation_server_started.clear()
                self._start_error = None
                self._server_thread = Thread(
                    name="http_server",
                    target=self._run_server,
                    daemon=True,
                )
                self._server_thread.start()
            self._documentation_server_started.wait(10)

    def _create_server(self) -> Optional[DualStackServer]:
        # Taking the port by listening on it, instead of looking for a free one first, leaves no moment in which a
        # language server that starts at the same time can take it.
        error: Optional[Exception] = None
        for port in [*range(self.config.start_port, self.config.end_port + 1), 0]:
            try:
                return DualStackServer(("127.0.0.1", port), self._token)
            except (OSError, OverflowError) as e:  # OverflowError: a port above 65535 in the settings
                error = e

        self._logger.error(lambda: f"Cannot start the documentation server: {error}")
        self._start_error = error
        return None

    def _run_server(self) -> None:
        server = self._create_server()
        if server is None:
            # nobody needs to wait any longer
            self._documentation_server_started.set()
            return

        with server:
            self._port = server.server_address[1]
            self._logger.debug(lambda: f"Start documentation server on port {self._port}")
            self._documentation_server = server
            try:
                self._documentation_server_started.set()
                server.serve_forever()
            except BaseException:
                self._documentation_server = None
                raise

    def _server_shutdown(self, sender: Any) -> None:
        with self._documentation_server_lock:
            if self._documentation_server is not None:
                self._documentation_server.shutdown()
                self._documentation_server = None
                self._port = 0
                self._documentation_server_started.clear()

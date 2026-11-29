import abc
import asyncio
import logging
import os
import sys
import threading
import weakref
from concurrent.futures import Future
from types import TracebackType
from typing import (
    Any,
    BinaryIO,
    Callable,
    Coroutine,
    Generic,
    Optional,
    Sequence,
    Type,
    TypeVar,
    Union,
    cast,
)

from typing_extensions import Self

from robotcode.core.types import ServerMode, TcpParams
from robotcode.core.utils.logging import LoggingDescriptor

from .protocol import JsonRPCException, JsonRPCProtocolBase

__all__ = ["JsonRPCServer"]

TProtocol = TypeVar("TProtocol", bound=asyncio.Protocol)


class NotSupportedError(Exception):
    pass


class _RejectingProtocol(asyncio.Protocol):
    """Closes a connection of a server that serves one client only and already has it."""

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        transport.close()


class StdOutTransportAdapter(asyncio.Transport):
    def __init__(self, rfile: BinaryIO, wfile: BinaryIO) -> None:
        super().__init__()
        self.rfile = rfile
        self.wfile = wfile

    def close(self) -> None:
        self.rfile.close()
        self.wfile.close()

    def write(self, data: "bytes | bytearray | memoryview[Any]") -> None:
        self.wfile.write(data)
        self.wfile.flush()


class _JsonRPCServerState:
    __slots__ = ("closed", "in_closing", "logger", "loop", "server", "stdio_stop_event")

    def __init__(self, loop: asyncio.AbstractEventLoop, logger: logging.Logger) -> None:
        self.logger = logger
        self.loop = loop
        self.server: Optional[asyncio.AbstractServer] = None
        self.stdio_stop_event: Optional[threading.Event] = None
        self.in_closing = False
        self.closed = False


class JsonRPCServer(Generic[TProtocol], abc.ABC):
    _logger = LoggingDescriptor()

    # whether a server on standard input and output ends when its input ends, also without being told to end
    _ends_with_input = False

    def __init__(
        self,
        mode: ServerMode = ServerMode.STDIO,
        tcp_params: TcpParams = TcpParams(None, 0),
        pipe_name: Optional[str] = None,
        single_client: bool = False,
    ):
        self.mode = mode
        self.tcp_params = tcp_params
        self.pipe_name = pipe_name
        # in TCP mode, the server stops listening at the first connection and ends when that connection is lost
        self.single_client = single_client
        self._has_client = False

        self._run_func: Optional[Callable[[], None]] = None
        self._serve_func: Optional[Callable[[], Coroutine[None, None, None]]] = None

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        self._state = _JsonRPCServerState(
            loop,
            logging.getLogger(f"{type(self).__module__}.{type(self).__qualname__}"),
        )
        self._finalizer = weakref.finalize(self, JsonRPCServer._finalize_resources, self._state)

        if self.loop is not None:
            self.loop.slow_callback_duration = 10

    @staticmethod
    def _finalize_resources(state: _JsonRPCServerState) -> None:
        if state.closed:
            return

        if state.stdio_stop_event is not None:
            state.stdio_stop_event.set()

        if state.server is not None:
            try:
                if not state.loop.is_closed() and state.loop.is_running():
                    state.loop.call_soon_threadsafe(state.server.close)
                else:
                    state.server.close()
            except BaseException:
                pass

        state.logger.debug(
            "JsonRPCServer was garbage collected without calling close(); resources were cleaned up best-effort only.",
        )

    @property
    def loop(self) -> asyncio.AbstractEventLoop:
        return self._state.loop

    @property
    def _server(self) -> Optional[asyncio.AbstractServer]:
        return self._state.server

    @_server.setter
    def _server(self, value: Optional[asyncio.AbstractServer]) -> None:
        self._state.server = value

    @property
    def _stdio_stop_event(self) -> Optional[threading.Event]:
        return self._state.stdio_stop_event

    @_stdio_stop_event.setter
    def _stdio_stop_event(self, value: Optional[threading.Event]) -> None:
        self._state.stdio_stop_event = value

    @property
    def _in_closing(self) -> bool:
        return self._state.in_closing

    @_in_closing.setter
    def _in_closing(self, value: bool) -> None:
        self._state.in_closing = value

    @property
    def _closed(self) -> bool:
        return self._state.closed

    @_closed.setter
    def _closed(self, value: bool) -> None:
        self._state.closed = value

    @_logger.call
    def start(self) -> None:
        if self.mode == ServerMode.STDIO:
            self.start_stdio()
        elif self.mode == ServerMode.TCP:
            self.loop.run_until_complete(self.start_tcp(self.tcp_params.host, self.tcp_params.port))
        elif self.mode == ServerMode.PIPE:
            self.loop.run_until_complete(self.start_pipe(self.pipe_name))
        elif self.mode == ServerMode.PIPE_SERVER:
            self.loop.run_until_complete(self.start_pipe_server(self.pipe_name))
        elif self.mode == ServerMode.SOCKET:
            self.start_socket(
                self.tcp_params.port,
                (
                    self.tcp_params.host
                    if isinstance(self.tcp_params.host, str)
                    else self.tcp_params.host[0]
                    if self.tcp_params.host
                    else None
                ),
            )
        else:
            raise JsonRPCException(f"Unknown server mode {self.mode}")

    @_logger.call
    async def start_async(self) -> None:
        if self.mode == ServerMode.TCP:
            await self.start_tcp(self.tcp_params.host, self.tcp_params.port)
        else:
            raise JsonRPCException(f"Unsupported server mode {self.mode}")

    def _close(self) -> None:
        if self._stdio_stop_event is not None:
            self._stdio_stop_event.set()

        if self._server and self._server.is_serving():
            self._server.close()

    def _close_on_loop_thread(self) -> None:
        if self.loop.is_running() and getattr(self.loop, "_thread_id", None) != threading.get_ident():
            closed_event = threading.Event()

            def close_on_loop() -> None:
                try:
                    self._close()
                finally:
                    closed_event.set()

            self.loop.call_soon_threadsafe(close_on_loop)
            closed_event.wait()
            return

        self._close()

    def _wait_closed_sync(self) -> None:
        if self._server is None or self.loop.is_closed():
            return

        if self.loop.is_running():
            if getattr(self.loop, "_thread_id", None) == threading.get_ident():
                asyncio.create_task(self._server.wait_closed(), name=f"{type(self).__name__}.wait_closed")
                return

            asyncio.run_coroutine_threadsafe(self._server.wait_closed(), self.loop).result()
            return

        self.loop.run_until_complete(self._server.wait_closed())

    @_logger.call
    def close(self) -> None:
        if self._in_closing or self._closed:
            return

        self._in_closing = True
        try:
            self._close_on_loop_thread()
            self._wait_closed_sync()
        finally:
            self._in_closing = False
            self._closed = True
            self._finalizer.detach()

    @_logger.call
    async def close_async(self) -> None:
        if self._in_closing or self._closed:
            return

        self._in_closing = True
        try:
            self._close()
            if self._server is not None:
                await self._server.wait_closed()
        finally:
            self._in_closing = False
            self._closed = True
            self._finalizer.detach()

    async def __aenter__(self) -> Self:
        await self.start_async()
        return self

    async def __aexit__(
        self,
        exception_type: Optional[Type[BaseException]],
        exception_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> bool:
        await self.close_async()
        return False

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(
        self,
        exception_type: Optional[Type[BaseException]],
        exception_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close()

    @abc.abstractmethod
    def create_protocol(self) -> TProtocol: ...

    @_logger.call
    def start_stdio(self) -> None:
        self.mode = ServerMode.STDIO

        # The protocol gets a duplicate of file descriptor 1, and descriptor 1 goes to stderr, so that `print`, native
        # writes and child processes cannot write into the protocol stream.
        stdout = cast(Any, sys.__stdout__)
        stdout.flush()
        protocol_fd = os.dup(stdout.fileno())
        os.dup2(cast(Any, sys.__stderr__).fileno(), stdout.fileno())

        transport = StdOutTransportAdapter(cast(Any, sys.__stdin__).buffer, os.fdopen(protocol_fd, "wb"))

        protocol = self.create_protocol()

        def run_io_nonblocking() -> None:
            stop_event = self._stdio_stop_event = threading.Event()

            async def aio_readline(rfile: BinaryIO, protocol: asyncio.Protocol) -> None:
                protocol.connection_made(transport)

                done: "Future[None]" = Future()

                def run() -> None:
                    # Reads the file descriptor itself: a read that blocks in the buffered
                    # reader holds its lock, which the interpreter needs when it shuts down.
                    fd = rfile.fileno()
                    try:
                        while not stop_event.is_set() and not rfile.closed:
                            data = os.read(fd, 10000)
                            if data:
                                self.loop.call_soon_threadsafe(protocol.data_received, data)
                            elif self._ends_with_input:
                                # the client is gone, also when it did not tell the server to end
                                break
                            else:
                                # end of input, wait a bit if we are not closing
                                stop_event.wait(0.01)
                    except BaseException as e:
                        done.set_exception(e)
                    else:
                        done.set_result(None)

                # A daemon thread: a read that blocks on a pipe the client keeps open
                # must not keep the process alive once everything else has ended.
                threading.Thread(target=run, name="aio_readline", daemon=True).start()
                await asyncio.wrap_future(done)

            self.loop.run_until_complete(aio_readline(transport.rfile, protocol))

        self._run_func = run_io_nonblocking

    @_logger.call
    async def start_tcp(self, host: Union[str, Sequence[str], None] = None, port: int = 0) -> None:
        self.mode = ServerMode.TCP

        factory: Callable[[], asyncio.BaseProtocol] = (
            self._create_single_client_protocol if self.single_client else self.create_protocol
        )
        self._server = await self.loop.create_server(factory, host, port, reuse_address=True)

        self._serve_func = self._server.serve_forever
        self._run_func = self.loop.run_forever

    def _create_single_client_protocol(self) -> asyncio.BaseProtocol:
        if self._has_client:
            return _RejectingProtocol()
        self._has_client = True

        protocol = self.create_protocol()
        if isinstance(protocol, JsonRPCProtocolBase):
            protocol.on_connection_made.add(self._single_client_made)
            protocol.on_connection_lost.add(self._single_client_lost)
        return protocol

    # closing the server before the connection is made would keep asyncio from attaching it to the server
    def _single_client_made(self, sender: Any, transport: asyncio.BaseTransport) -> None:
        if self._server is not None:
            self._server.close()

    def _single_client_lost(self, sender: Any, exc: Optional[BaseException]) -> None:
        self.loop.stop()

    @_logger.call
    async def start_pipe(self, pipe_name: Optional[str]) -> None:
        from typing import TYPE_CHECKING

        if pipe_name is None:
            raise ValueError("pipe name missing.")

        self.mode = ServerMode.PIPE

        try:
            #  check if we are on windows and using the ProactorEventLoop, to use the undocumented
            #  create_pipe_connection method
            if sys.platform == "win32" and hasattr(self.loop, "create_pipe_connection"):
                if TYPE_CHECKING:
                    from asyncio.windows_events import ProactorEventLoop

                await cast("ProactorEventLoop", self.loop).create_pipe_connection(
                    lambda: cast(
                        "asyncio.StreamReaderProtocol",
                        self.create_protocol(),
                    ),
                    pipe_name,
                )

            else:
                await self.loop.create_unix_connection(self.create_protocol, pipe_name)
        except NotImplementedError as e:
            raise NotSupportedError("Pipe transport is not supported on this platform.") from e

        self._run_func = self.loop.run_forever

    @_logger.call
    async def start_pipe_server(self, pipe_name: Optional[str]) -> None:
        from typing import TYPE_CHECKING

        if pipe_name is None:
            raise ValueError("pipe name missing.")

        self.mode = ServerMode.PIPE_SERVER

        try:
            #  check if we are on windows and using the ProactorEventLoop, to use the undocumented
            #  create_pipe_connection method
            if sys.platform == "win32" and hasattr(self.loop, "start_serving_pipe"):
                if TYPE_CHECKING:
                    from asyncio.windows_events import ProactorEventLoop

                await cast("ProactorEventLoop", self.loop).start_serving_pipe(
                    lambda: cast("asyncio.StreamReaderProtocol", self.create_protocol()),
                    pipe_name,
                )

            else:
                self._server = await self.loop.create_unix_server(self.create_protocol, pipe_name)
        except NotImplementedError as e:
            raise NotSupportedError("Pipe transport is not supported on this platform.") from e
        if self._server is not None:
            self._serve_func = self._server.serve_forever
        self._run_func = self.loop.run_forever

    @_logger.call
    def start_socket(self, port: int, host: Optional[str] = None) -> None:
        self.mode = ServerMode.SOCKET

        self.loop.run_until_complete(
            self.loop.create_connection(self.create_protocol, port=port)
            if host is None
            else self.loop.create_connection(self.create_protocol, host=host, port=port)
        )

        self._run_func = self.loop.run_forever

    @_logger.call
    def run(self) -> None:
        if self._run_func is None:
            self._logger.warning("server is not started.")
            return
        self._run_func()

    @_logger.call
    async def serve(self) -> None:
        if self._serve_func is None:
            self._logger.warning("server is not started.")
            return
        await self._serve_func()

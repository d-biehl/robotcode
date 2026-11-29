import abc
from typing import Optional, TypeVar

from robotcode.core.types import ServerMode, TcpParams
from robotcode.jsonrpc2.server import JsonRPCServer

from .protocol import LanguageServerProtocol

__all__ = ["TCP_DEFAULT_PORT", "LanguageServerBase"]

TCP_DEFAULT_PORT = 6610

TProtocol = TypeVar("TProtocol", bound=LanguageServerProtocol)


class LanguageServerBase(JsonRPCServer[TProtocol], abc.ABC):
    # an editor that ends without stopping the server only closes its input
    _ends_with_input = True

    def __init__(
        self,
        mode: ServerMode = ServerMode.STDIO,
        tcp_params: TcpParams = TcpParams(None, TCP_DEFAULT_PORT),
        pipe_name: Optional[str] = None,
        single_client: bool = False,
    ):
        super().__init__(mode=mode, tcp_params=tcp_params, pipe_name=pipe_name, single_client=single_client)

    @abc.abstractmethod
    def create_protocol(self) -> TProtocol:  # pragma: no cover
        ...

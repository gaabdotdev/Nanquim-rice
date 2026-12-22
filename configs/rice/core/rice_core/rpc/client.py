"""Cliente JSON-RPC para o socket Unix do RICE."""

from __future__ import annotations

import itertools
import json
import os
import select
import socket
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator

from rice_core import paths
from rice_core.application.errors import PlatformError
from rice_core.rpc import API_VERSION, MAX_MESSAGE_BYTES, PROTOCOL_VERSION
from rice_core.rpc.framing import encode


def default_socket_path(mock: bool | None = None) -> Path:
    override = os.environ.get("RICE_API_SOCKET")
    if override and mock is None:
        return Path(override)
    if mock is None:
        mock = os.environ.get("RICE_MOCK") == "1"
    if mock:
        return paths.rice_runtime() / "mock" / "rice.sock"
    return paths.rice_runtime() / "rice.sock"


class RpcClientError(PlatformError):
    pass


class RpcClient:
    def __init__(self, socket_path: Path | str | None = None, *, timeout: float = 30.0, mock: bool | None = None) -> None:
        self.path = Path(socket_path) if socket_path else default_socket_path(mock)
        self.timeout = timeout
        self._socket: socket.socket | None = None
        self._file = None
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self._pending_notifications: list[dict[str, Any]] = []
        self._buffer = b""

    @property
    def connected(self) -> bool:
        return self._socket is not None

    def connect(self) -> "RpcClient":
        if self._socket is not None:
            return self
        if not self.path.exists():
            raise RpcClientError("NOT_AVAILABLE", f"O socket da API não existe: {self.path}.", context={"socket": str(self.path)})
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(self.timeout)
        try:
            client.connect(str(self.path))
        except OSError as exc:
            client.close()
            raise RpcClientError("NOT_AVAILABLE", f"Não foi possível conectar a {self.path}: {exc}.", context={"socket": str(self.path)}) from exc
        self._socket = client
        self._file = client.makefile("rb")
        return self

    def close(self) -> None:
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
        if self._socket is not None:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._socket.close()
        self._socket = None
        self._file = None
        self._buffer = b""

    def __enter__(self) -> "RpcClient":
        return self.connect()

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def reconnect(self, attempts: int = 5, delay: float = 0.2) -> "RpcClient":
        self.close()
        last: Exception | None = None
        for attempt in range(attempts):
            try:
                return self.connect()
            except RpcClientError as exc:
                last = exc
                time.sleep(delay * (attempt + 1))
        raise last or RpcClientError("NOT_AVAILABLE", "Reconexão falhou.")

    def _readline(self, timeout: float | None) -> bytes:
        assert self._socket is not None
        # A espera usa select. Depois de um timeout, o leitor em buffer do
        # socket fica inutilizável e a próxima leitura falha.
        self._socket.settimeout(None)
        deadline = time.monotonic() + timeout if timeout is not None else None
        buffered = self._buffer
        while True:
            if b"\n" in buffered:
                line, self._buffer = buffered.split(b"\n", 1)
                return line + b"\n"
            if len(buffered) > MAX_MESSAGE_BYTES:
                self._buffer = b""
                raise RpcClientError("INVALID_REQUEST", "Resposta maior que o limite de mensagem.")
            wait = None if deadline is None else deadline - time.monotonic()
            if wait is not None and wait <= 0:
                self._buffer = buffered
                raise socket.timeout("tempo limite")
            readable, _, _ = select.select([self._socket], [], [], wait)
            if not readable:
                self._buffer = buffered
                raise socket.timeout("tempo limite")
            chunk = self._socket.recv(65536)
            if not chunk:
                self._buffer = b""
                if buffered:
                    return buffered
                raise RpcClientError("NOT_AVAILABLE", "A conexão com o daemon foi encerrada.", recoverable=True)
            buffered += chunk

    def call(self, method: str, params: dict[str, Any] | list[Any] | None = None, *, timeout: float | None = None,
             request_id: int | str | None = None) -> Any:
        with self._lock:
            self.connect()
            assert self._socket is not None
            identifier = request_id if request_id is not None else next(self._ids)
            request: dict[str, Any] = {"jsonrpc": PROTOCOL_VERSION, "id": identifier, "method": method}
            if params is not None:
                request["params"] = params
            try:
                self._socket.sendall(encode(request))
            except OSError as exc:
                self.close()
                raise RpcClientError("NOT_AVAILABLE", f"Falha ao enviar a requisição: {exc}.") from exc
            deadline = time.monotonic() + (timeout or self.timeout)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RpcClientError("TIMEOUT", f"Tempo limite aguardando resposta de {method}.")
                try:
                    line = self._readline(remaining)
                except socket.timeout as exc:
                    raise RpcClientError("TIMEOUT", f"Tempo limite aguardando resposta de {method}.") from exc
                message = json.loads(line.decode("utf-8"))
                if isinstance(message, dict) and "id" not in message and "method" in message:
                    self._pending_notifications.append(message)
                    continue
                if isinstance(message, dict) and message.get("id") != identifier:
                    continue
                if "error" in message:
                    error = message["error"]
                    data = error.get("data") or {}
                    raise RpcClientError(
                        data.get("code", "INTERNAL_ERROR"),
                        data.get("message") or error.get("message", "Erro"),
                        context={**(data.get("context") or {}), "jsonrpc_code": error.get("code"), "request_id": identifier},
                        recoverable=data.get("recoverable"),
                    )
                return message.get("result")

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        self.connect()
        assert self._socket is not None
        message: dict[str, Any] = {"jsonrpc": PROTOCOL_VERSION, "method": method}
        if params is not None:
            message["params"] = params
        self._socket.sendall(encode(message))

    def hello(self) -> dict[str, Any]:
        return self.call("rpc.hello", {"protocol_version": PROTOCOL_VERSION, "api_version": API_VERSION})

    def notifications(self, *, timeout: float | None = None, stop: Callable[[], bool] | None = None) -> Iterator[dict[str, Any]]:
        self.connect()
        while self._pending_notifications:
            yield self._pending_notifications.pop(0)
        while stop is None or not stop():
            try:
                line = self._readline(timeout if timeout is not None else 1.0)
            except socket.timeout:
                if timeout is not None:
                    return
                continue
            message = json.loads(line.decode("utf-8"))
            if isinstance(message, dict) and "method" in message and "id" not in message:
                yield message

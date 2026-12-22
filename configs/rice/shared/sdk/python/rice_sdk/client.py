"""Cliente Python da API local do RICE."""

from __future__ import annotations

import itertools
import json
import os
import select
import socket
import time
from pathlib import Path
from typing import Any, Callable, Iterator

PROTOCOL_VERSION = "2.0"
API_VERSION = "1"
MAX_MESSAGE_BYTES = 1024 * 1024


class RiceError(Exception):
    """Erro devolvido pela API ou falha de comunicação."""

    def __init__(self, code: str, message: str, *, context: dict[str, Any] | None = None,
                 recoverable: bool = False, jsonrpc_code: int | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.context = context or {}
        self.recoverable = recoverable
        self.jsonrpc_code = jsonrpc_code


def default_socket_path(mock: bool = False) -> Path:
    if not mock and os.environ.get("RICE_API_SOCKET"):
        return Path(os.environ["RICE_API_SOCKET"])
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    base = Path(runtime) / "rice"
    return base / "mock" / "rice.sock" if mock else base / "rice.sock"


class RiceClient:
    def __init__(self, socket_path: str | Path | None = None, *, mock: bool = False, timeout: float = 30.0,
                 capabilities: list[str] | None = None) -> None:
        self.path = Path(socket_path) if socket_path else default_socket_path(mock)
        self.mock = mock
        self.timeout = timeout
        self.capabilities = capabilities
        self._socket: socket.socket | None = None
        self._reader = None
        self._ids = itertools.count(1)
        self._notifications: list[dict[str, Any]] = []
        self._buffer = b""
        self.server_info: dict[str, Any] | None = None

    # -------------------------------------------------------------- conexão
    def connect(self) -> "RiceClient":
        if self._socket is not None:
            return self
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect(str(self.path))
        except OSError as exc:
            sock.close()
            raise RiceError("NOT_AVAILABLE", f"Não foi possível conectar a {self.path}: {exc}",
                            context={"socket": str(self.path)}, recoverable=True) from exc
        self._socket = sock
        self._reader = sock.makefile("rb")
        return self

    def disconnect(self) -> None:
        if self._reader is not None:
            try:
                self._reader.close()
            except OSError:
                pass
        if self._socket is not None:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._socket.close()
        self._socket = None
        self._reader = None
        self._buffer = b""

    close = disconnect

    def __enter__(self) -> "RiceClient":
        return self.connect()

    def __exit__(self, *exc: Any) -> None:
        self.disconnect()

    @property
    def connected(self) -> bool:
        return self._socket is not None

    def reconnect(self, attempts: int = 5, delay: float = 0.2) -> "RiceClient":
        self.disconnect()
        error: RiceError | None = None
        for attempt in range(max(1, attempts)):
            try:
                return self.connect()
            except RiceError as exc:
                error = exc
                time.sleep(delay * (attempt + 1))
        raise error or RiceError("NOT_AVAILABLE", "Reconexão falhou.", recoverable=True)

    def hello(self, api_version: str = API_VERSION) -> dict[str, Any]:
        self.server_info = self.call("rpc.hello", {"protocol_version": PROTOCOL_VERSION, "api_version": api_version})
        return self.server_info

    # -------------------------------------------------------------- transporte
    def _readline(self, timeout: float | None) -> bytes:
        assert self._socket is not None and self._reader is not None
        # O socket permanece bloqueante. A espera usa select, porque um timeout
        # do próprio socket inutiliza o leitor em buffer do Python.
        self._socket.settimeout(None)
        deadline = time.monotonic() + timeout if timeout is not None else None
        chunks: list[bytes] = []
        size = 0
        buffered = self._buffer
        while True:
            if b"\n" in buffered:
                line, self._buffer = buffered.split(b"\n", 1)
                return line + b"\n"
            if len(buffered) > MAX_MESSAGE_BYTES:
                raise RiceError("INVALID_REQUEST", "Resposta maior que o limite de mensagem.")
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
                buffered = buffered or b""
                if buffered:
                    self._buffer = b""
                    return buffered
                self.disconnect()
                raise RiceError("NOT_AVAILABLE", "A conexão com o daemon foi encerrada.", recoverable=True)
            buffered += chunk

    def call(self, method: str, params: dict[str, Any] | None = None, *, timeout: float | None = None,
             correlation_id: str | None = None) -> Any:
        self.connect()
        assert self._socket is not None
        identifier = next(self._ids)
        body = dict(params or {})
        meta: dict[str, Any] = {}
        if correlation_id:
            meta["correlation_id"] = correlation_id
        if self.capabilities is not None:
            meta["capabilities"] = list(self.capabilities)
        if meta:
            body["_meta"] = meta
        request = {"jsonrpc": PROTOCOL_VERSION, "id": identifier, "method": method, "params": body}
        data = json.dumps(request, ensure_ascii=False).encode("utf-8") + b"\n"
        if len(data) > MAX_MESSAGE_BYTES + 1:
            raise RiceError("INVALID_REQUEST", "Requisição maior que o limite de mensagem.")
        try:
            self._socket.sendall(data)
        except OSError as exc:
            self.disconnect()
            raise RiceError("NOT_AVAILABLE", f"Falha ao enviar a requisição: {exc}", recoverable=True) from exc
        deadline = time.monotonic() + (timeout if timeout is not None else self.timeout)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RiceError("TIMEOUT", f"Tempo limite aguardando resposta de {method}.", recoverable=True)
            try:
                line = self._readline(remaining)
            except socket.timeout as exc:
                raise RiceError("TIMEOUT", f"Tempo limite aguardando resposta de {method}.", recoverable=True) from exc
            try:
                message = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RiceError("INVALID_REQUEST", "Resposta inválida do daemon.") from exc
            if isinstance(message, dict) and "id" not in message and "method" in message:
                self._notifications.append(message)
                continue
            if isinstance(message, dict) and message.get("id") != identifier:
                continue
            if isinstance(message, dict) and "error" in message:
                error = message["error"]
                details = error.get("data") or {}
                raise RiceError(
                    details.get("code", "INTERNAL_ERROR"),
                    details.get("message") or error.get("message", "Erro"),
                    context=details.get("context") or {},
                    recoverable=bool(details.get("recoverable")),
                    jsonrpc_code=error.get("code"),
                )
            return message.get("result")

    # -------------------------------------------------------------- operações
    def execute(self, operation: str, arguments: dict[str, Any] | None = None, *, confirmed: bool = False,
                options: dict[str, Any] | None = None, timeout: float | None = None) -> dict[str, Any]:
        return self.call("operation.execute", {
            "operation": operation,
            "arguments": arguments or {},
            "options": options or {"json": True},
            "confirmed": confirmed,
        }, timeout=timeout)

    def query(self, operation: str, arguments: dict[str, Any] | None = None, **kwargs: Any) -> Any:
        return self.execute(operation, arguments, **kwargs).get("data")

    def invoke(self, argv: list[str], *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("cli.invoke", {"argv": list(argv)}, timeout=timeout)

    # -------------------------------------------------------------- estado
    def state(self, category: str | None = None, *, refresh: bool = False) -> dict[str, Any]:
        params: dict[str, Any] = {"refresh": True if refresh else None}
        if category:
            params["category"] = category
        return self.call("state.get", params)

    def network_status(self) -> dict[str, Any]:
        return self.call("network.status", {})

    def media_status(self) -> dict[str, Any]:
        return self.call("media.status", {})

    def system_status(self) -> dict[str, Any]:
        return self.call("system.status", {})

    # -------------------------------------------------------------- jobs
    def jobs(self, state: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        return self.call("jobs.list", {"state": state, "limit": limit})["jobs"]

    def job(self, job_id: str) -> dict[str, Any]:
        return self.call("jobs.get", {"id": job_id})

    def job_logs(self, job_id: str) -> list[dict[str, Any]]:
        return self.call("jobs.logs", {"id": job_id})["logs"]

    def submit_job(self, job_type: str, params: dict[str, Any] | None = None, *, idempotency_key: str | None = None,
                   timeout: float | None = None) -> dict[str, Any]:
        return self.call("jobs.submit", {"type": job_type, "params": params or {}, "idempotency_key": idempotency_key,
                                         "timeout": timeout})

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        return self.call("jobs.cancel", {"id": job_id})

    def wait_job(self, job_id: str, *, timeout: float = 600.0, interval: float = 0.2) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while True:
            job = self.job(job_id)
            if job["state"] in {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}:
                return job
            if time.monotonic() > deadline:
                raise RiceError("TIMEOUT", f"O job {job_id} não terminou em {timeout:g} s.", recoverable=True)
            time.sleep(interval)

    # -------------------------------------------------------------- workflows
    def workflows(self) -> list[dict[str, Any]]:
        return self.call("workflows.list", {})["workflows"]

    def execute_workflow(self, name: str, *, wait: bool = False, idempotency_key: str | None = None) -> dict[str, Any]:
        result = self.call("workflows.execute", {"name": name, "async": True, "idempotency_key": idempotency_key})
        if wait and isinstance(result, dict) and str(result.get("id", "")).startswith("job_"):
            return self.wait_job(result["id"])
        return result

    # -------------------------------------------------------------- eventos
    def events(self, limit: int = 50, name: str | None = None) -> list[dict[str, Any]]:
        return self.call("events.list", {"limit": limit, "name": name})["events"]

    def subscribe(self, names: list[str] | None = None, *, since: int | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"names": names or []}
        if since is not None:
            params["since"] = since
        return self.call("events.subscribe", params)

    def unsubscribe(self, subscription_id: str) -> dict[str, Any]:
        return self.call("events.unsubscribe", {"subscription_id": subscription_id})

    def notifications(self, *, timeout: float | None = None, duration: float | None = None) -> Iterator[dict[str, Any]]:
        """Produz notificações recebidas: events.event e events.gap."""
        self.connect()
        while self._notifications:
            yield self._notifications.pop(0)
        deadline = time.monotonic() + duration if duration is not None else None
        while deadline is None or time.monotonic() < deadline:
            wait = timeout if timeout is not None else 1.0
            if deadline is not None:
                wait = min(wait, max(0.01, deadline - time.monotonic()))
            try:
                line = self._readline(wait)
            except socket.timeout:
                if timeout is not None and duration is None:
                    return
                continue
            message = json.loads(line.decode("utf-8"))
            if isinstance(message, dict) and "method" in message and "id" not in message:
                yield message

    def stream_events(self, names: list[str] | None = None, *, since: int | None = None,
                      duration: float | None = None, on_gap: Callable[[dict[str, Any]], None] | None = None) -> Iterator[dict[str, Any]]:
        self.subscribe(names, since=since)
        for message in self.notifications(duration=duration):
            if message.get("method") == "events.event":
                yield message["params"]["event"]
            elif message.get("method") == "events.gap" and on_gap is not None:
                on_gap(message.get("params") or {})

    # -------------------------------------------------------------- modo simulado
    def mock_emit(self, name: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.call("mock.emit", {"name": name, "payload": payload})

    def mock_scenario(self, domain: str, scenario: str) -> dict[str, Any]:
        return self.call("mock.scenario", {"domain": domain, "scenario": scenario})

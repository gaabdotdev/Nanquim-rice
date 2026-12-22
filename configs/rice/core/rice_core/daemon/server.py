"""Servidor JSON-RPC 2.0 do rice-daemon sobre socket Unix.

- Socket em $XDG_RUNTIME_DIR/rice/rice.sock, permissão 0600, diretório 0700.
- O modo simulado usa $XDG_RUNTIME_DIR/rice/mock/rice.sock.
- Conexões de outros UIDs são recusadas pela verificação de SO_PEERCRED.
- Não há escuta TCP.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import stat
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Any

from rice_core import paths
from rice_core.application.errors import PlatformError
from rice_core.observability.engine import METRICS, TRACER, correlation, log, new_id
from rice_core.platform import Platform
from rice_core.rpc import MAX_MESSAGE_BYTES, PROTOCOL_VERSION
from rice_core.rpc.client import default_socket_path
from rice_core.rpc.framing import MessageTooLarge, encode
from rice_core.security.redaction import redact

MAX_CONNECTIONS = 32
RATE_LIMIT_PER_SECOND = 100
RATE_BURST = 200
IDLE_READ_TIMEOUT = 3600.0


class TokenBucket:
    def __init__(self, rate: float, burst: int) -> None:
        self.rate = rate
        self.burst = burst
        self.tokens = float(burst)
        self.updated = time.monotonic()

    def allow(self) -> bool:
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.updated) * self.rate)
        self.updated = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


def error_response(identifier: Any, code: int, message: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": redact(message)}
    error["data"] = data or {"code": "INVALID_REQUEST", "message": redact(message), "context": {}, "recoverable": False}
    return {"jsonrpc": PROTOCOL_VERSION, "id": identifier, "error": error}


def platform_error_response(identifier: Any, exc: PlatformError) -> dict[str, Any]:
    return {"jsonrpc": PROTOCOL_VERSION, "id": identifier, "error": exc.to_jsonrpc()}


def peer_credentials(connection: socket.socket) -> dict[str, int] | None:
    if not hasattr(socket, "SO_PEERCRED"):
        return None
    try:
        raw = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    except OSError:
        return None
    pid, uid, gid = struct.unpack("3i", raw)
    return {"pid": pid, "uid": uid, "gid": gid}


class Connection:
    def __init__(self, server: "DaemonServer", sock: socket.socket, peer: dict[str, int] | None) -> None:
        self.server = server
        self.sock = sock
        self.peer = peer
        self.id = new_id("conn")
        self.send_lock = threading.Lock()
        self.subscriptions: dict[str, Any] = {}
        self.bucket = TokenBucket(RATE_LIMIT_PER_SECOND, RATE_BURST)
        self.closed = threading.Event()
        self.capabilities: list[str] | None = None
        self.pump: threading.Thread | None = None

    def send(self, message: Any) -> bool:
        data = encode(message)
        with self.send_lock:
            if self.closed.is_set():
                return False
            try:
                self.sock.sendall(data)
                return True
            except OSError:
                self.closed.set()
                return False

    def subscribe(self, prefixes: list[str], since: int | None) -> dict[str, Any]:
        result = self.server.platform.events.subscribe(prefixes, since=since)
        subscription = self.server.platform.events.subscription(result["subscription_id"])
        self.subscriptions[result["subscription_id"]] = subscription
        if self.pump is None or not self.pump.is_alive():
            self.pump = threading.Thread(target=self._pump, name=f"rice-events-{self.id}", daemon=True)
            self.pump.start()
        return result

    def unsubscribe(self, subscription_id: str) -> bool:
        if subscription_id not in self.subscriptions:
            return False
        self.subscriptions.pop(subscription_id, None)
        return self.server.platform.events.unsubscribe(subscription_id)

    def _pump(self) -> None:
        import queue

        while not self.closed.is_set():
            if not self.subscriptions:
                time.sleep(0.1)
                continue
            for subscription_id, subscription in list(self.subscriptions.items()):
                try:
                    message = subscription.queue.get(timeout=0.2)
                except queue.Empty:
                    continue
                if message.get("type") == "gap":
                    notification = {"jsonrpc": PROTOCOL_VERSION, "method": "events.gap", "params": message}
                else:
                    notification = {"jsonrpc": PROTOCOL_VERSION, "method": "events.event",
                                    "params": {"subscription_id": subscription_id, "event": message["event"],
                                               "replay": bool(message.get("replay"))}}
                if not self.send(notification):
                    return

    def close(self) -> None:
        self.closed.set()
        for subscription_id in list(self.subscriptions):
            self.server.platform.events.unsubscribe(subscription_id)
        self.subscriptions.clear()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class DaemonServer:
    def __init__(self, platform: Platform, socket_path: Path | None = None, *, idle_timeout: float | None = None,
                 inherited_socket: socket.socket | None = None) -> None:
        self.platform = platform
        self.path = Path(socket_path) if socket_path else default_socket_path(platform.mock)
        self.idle_timeout = idle_timeout
        self.inherited = inherited_socket
        self.listener: socket.socket | None = None
        self.connections: dict[str, Connection] = {}
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.last_activity = time.monotonic()
        self.owns_path = inherited_socket is None
        self.socket_identity: tuple[int, int] | None = None
        if inherited_socket is not None:
            try:
                info = self.path.stat()
                self.socket_identity = (info.st_dev, info.st_ino)
            except OSError:
                self.socket_identity = None

    # ------------------------------------------------------------------ socket
    def _prepare_path(self) -> None:
        directory = self.path.parent
        if directory.is_symlink():
            raise RuntimeError(f"O diretório do socket é um link simbólico: {directory}")
        paths.ensure_private_dir(directory)
        os.chmod(directory, 0o700)
        if self.path.is_symlink():
            raise RuntimeError(f"O caminho do socket é um link simbólico e não será removido: {self.path}")
        if self.path.exists():
            mode = self.path.stat().st_mode
            if not stat.S_ISSOCK(mode):
                raise RuntimeError(f"{self.path} existe e não é um socket; não será removido")
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                probe.settimeout(0.5)
                probe.connect(str(self.path))
            except OSError:
                self.path.unlink()
            else:
                probe.close()
                raise RuntimeError(f"Já existe um daemon ativo em {self.path}")
            finally:
                if probe.fileno() != -1:
                    probe.close()

    def bind(self) -> None:
        if self.inherited is not None:
            self.listener = self.inherited
            self.listener.settimeout(0.5)
            return
        self._prepare_path()
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        previous = os.umask(0o077)
        try:
            listener.bind(str(self.path))
        finally:
            os.umask(previous)
        os.chmod(self.path, 0o600)
        listener.listen(MAX_CONNECTIONS)
        listener.settimeout(0.5)
        self.listener = listener
        info = self.path.stat()
        self.socket_identity = (info.st_dev, info.st_ino)

    def serve(self) -> None:
        started = time.perf_counter()
        self.bind()
        self.platform.startup_ms = round((time.perf_counter() - started) * 1000 + self._boot_ms(), 3)
        self._write_pid()
        log("info", "rice-daemon iniciado", module="daemon", operation="start", socket=str(self.path),
            mode="mock" if self.platform.mock else "system")
        try:
            self.platform.events.publish("daemon.started", "daemon", {"pid": os.getpid(), "mock": self.platform.mock})
        except Exception:
            pass
        while not self.stopping.is_set() and not self.platform.shutdown_requested.is_set():
            assert self.listener is not None
            try:
                client, _ = self.listener.accept()
            except socket.timeout:
                if self._socket_removed():
                    log("info", "rice-daemon encerrado: o socket foi removido", module="daemon", operation="stop")
                    self.stopping.set()
                    continue
                self._check_idle()
                continue
            except OSError:
                break
            self.last_activity = time.monotonic()
            peer = peer_credentials(client)
            if peer is not None and peer["uid"] != os.getuid():
                METRICS.increment("rpc_rejected_total", reason="peer_uid")
                log("warning", "conexão recusada: UID diferente", module="daemon", peer_uid=peer["uid"])
                client.close()
                continue
            with self.lock:
                if len(self.connections) >= MAX_CONNECTIONS:
                    METRICS.increment("rpc_rejected_total", reason="connection_limit")
                    try:
                        client.sendall(encode(error_response(None, -32000, "Limite de conexões atingido.",
                                                             {"code": "RATE_LIMITED", "message": "Limite de conexões atingido.",
                                                              "context": {"limit": MAX_CONNECTIONS}, "recoverable": True})))
                    except OSError:
                        pass
                    client.close()
                    continue
                connection = Connection(self, client, peer)
                self.connections[connection.id] = connection
                self.platform.connections = len(self.connections)
            threading.Thread(target=self._handle, args=(connection,), name=f"rice-conn-{connection.id}", daemon=True).start()
        self.shutdown()

    def _boot_ms(self) -> float:
        boot = os.environ.get("RICE_DAEMON_SPAWNED_AT")
        if boot:
            try:
                return max(0.0, (time.time() - float(boot)) * 1000)
            except ValueError:
                return 0.0
        return 0.0

    def _owns_current_socket(self) -> bool:
        """Confere se o arquivo atual ainda é o socket criado por este processo.

        Outro processo, como a ativação por socket do systemd, pode substituir
        o arquivo. Nesse caso, o encerramento não remove o socket substituto.
        """
        if self.socket_identity is None:
            return True
        try:
            info = self.path.stat()
        except OSError:
            return False
        return (info.st_dev, info.st_ino) == self.socket_identity

    def _socket_removed(self) -> bool:
        """Detecta a remoção do socket ou do diretório de runtime, por exemplo ao fim de um teste isolado."""
        if self.socket_identity is None:
            return False
        try:
            info = self.path.stat()
        except OSError:
            return True
        return (info.st_dev, info.st_ino) != self.socket_identity

    def _check_idle(self) -> None:
        if not self.idle_timeout:
            return
        with self.lock:
            busy = bool(self.connections)
        if busy or self.platform.jobs.active():
            self.last_activity = time.monotonic()
            return
        if time.monotonic() - self.last_activity > self.idle_timeout:
            log("info", "rice-daemon encerrado por inatividade", module="daemon", operation="idle")
            self.stopping.set()

    def _write_pid(self) -> None:
        pid_path = self.path.with_suffix(".pid")
        fd = os.open(pid_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(str(os.getpid()))

    # ------------------------------------------------------------------ requests
    def _handle(self, connection: Connection) -> None:
        connection.sock.settimeout(IDLE_READ_TIMEOUT)
        buffer = b""
        try:
            while not self.stopping.is_set() and not connection.closed.is_set():
                try:
                    chunk = connection.sock.recv(65536)
                except socket.timeout:
                    break
                except OSError:
                    break
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if len(line) > MAX_MESSAGE_BYTES:
                        raise MessageTooLarge("mensagem maior que o limite")
                    if line.strip():
                        self._process_line(connection, line)
                if len(buffer) > MAX_MESSAGE_BYTES:
                    raise MessageTooLarge("mensagem maior que o limite")
        except MessageTooLarge:
            METRICS.increment("rpc_errors_total", code="INVALID_REQUEST")
            connection.send(error_response(None, -32600, f"Mensagem maior que {MAX_MESSAGE_BYTES} bytes.",
                                           {"code": "INVALID_REQUEST", "message": f"Mensagem maior que {MAX_MESSAGE_BYTES} bytes.",
                                            "context": {"limit": MAX_MESSAGE_BYTES}, "recoverable": False}))
        finally:
            connection.close()
            with self.lock:
                self.connections.pop(connection.id, None)
                self.platform.connections = len(self.connections)
            self.last_activity = time.monotonic()

    def _process_line(self, connection: Connection, line: bytes) -> None:
        self.last_activity = time.monotonic()
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            METRICS.increment("rpc_errors_total", code="INVALID_REQUEST")
            connection.send(error_response(None, -32700, "JSON inválido.",
                                           {"code": "INVALID_REQUEST", "message": "JSON inválido.", "context": {}, "recoverable": False}))
            return
        if isinstance(message, list):
            if not message:
                connection.send(error_response(None, -32600, "Lote vazio."))
                return
            if len(message) > 50:
                connection.send(error_response(None, -32600, "Lote com mais de 50 requisições."))
                return
            responses = [response for response in (self._process_request(connection, item) for item in message) if response is not None]
            if responses:
                connection.send(responses)
            return
        response = self._process_request(connection, message)
        if response is not None:
            connection.send(response)

    def _process_request(self, connection: Connection, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return error_response(None, -32600, "A requisição precisa ser um objeto JSON.")
        identifier = message.get("id")
        is_notification = "id" not in message
        if identifier is not None and (isinstance(identifier, bool) or not isinstance(identifier, (str, int))):
            return error_response(None, -32600, "id precisa ser texto, número ou null.")
        if message.get("jsonrpc") != PROTOCOL_VERSION or not isinstance(message.get("method"), str):
            response = error_response(identifier, -32600, "Requisição JSON-RPC inválida: jsonrpc deve ser \"2.0\" e method deve ser texto.")
            return None if is_notification else response
        method = message["method"]
        params = message.get("params", {})
        if not connection.bucket.allow():
            METRICS.increment("rpc_errors_total", code="RATE_LIMITED")
            response = platform_error_response(identifier, PlatformError("RATE_LIMITED", "Limite de requisições excedido."))
            return None if is_notification else response
        if method == "rpc.cancel":
            # Requisições síncronas são atendidas em sequência por conexão; o cancelamento
            # de operações longas é feito por jobs.cancel.
            response = {"jsonrpc": PROTOCOL_VERSION, "id": identifier,
                        "result": {"cancelled": False, "reason": "use jobs.cancel para operações assíncronas"}}
            return None if is_notification else response

        request_id = f"req_{identifier}" if identifier is not None else new_id("req")
        correlation_id = None
        capabilities = connection.capabilities
        if isinstance(params, dict):
            meta = params.get("_meta")
            if isinstance(meta, dict):
                correlation_id = meta.get("correlation_id") if isinstance(meta.get("correlation_id"), str) else None
                if isinstance(meta.get("capabilities"), list):
                    capabilities = [str(item) for item in meta["capabilities"]]
                params = {key: value for key, value in params.items() if key != "_meta"}
        correlation_id = correlation_id or new_id("cor")
        started = time.perf_counter()
        ctx = {
            "connection": connection,
            "client": f"uid:{connection.peer['uid']} pid:{connection.peer['pid']}" if connection.peer else connection.id,
            "request_id": request_id,
            "correlation_id": correlation_id,
            "capabilities": capabilities,
        }
        with correlation(correlation_id, request_id):
            try:
                with TRACER.span("api.gateway", trace_id=correlation_id, method=method):
                    result = self.platform.dispatch(method, params, ctx)
                if isinstance(result, dict) and "correlation_id" not in result:
                    result = {**result, "correlation_id": correlation_id}
                response = {"jsonrpc": PROTOCOL_VERSION, "id": identifier, "result": result}
                status = "ok"
            except PlatformError as exc:
                response = platform_error_response(identifier, exc)
                status = exc.code
                METRICS.increment("rpc_errors_total", code=exc.code)
            except Exception as exc:
                log("error", "erro interno no processamento da requisição", module="daemon", operation=method,
                    error_code="INTERNAL_ERROR", error=str(exc), error_type=type(exc).__name__)
                response = platform_error_response(identifier, PlatformError("INTERNAL_ERROR", "Erro interno ao processar a requisição."))
                status = "INTERNAL_ERROR"
                METRICS.increment("rpc_errors_total", code="INTERNAL_ERROR")
        duration = (time.perf_counter() - started) * 1000
        METRICS.observe("rpc_latency_ms", duration, method=method if len(method) < 64 else "other")
        METRICS.increment("rpc_requests_total", status=status)
        return None if is_notification else response

    def shutdown(self) -> None:
        self.stopping.set()
        with self.lock:
            connections = list(self.connections.values())
        for connection in connections:
            connection.close()
        if self.listener is not None:
            try:
                self.listener.close()
            except OSError:
                pass
        try:
            self.platform.close()
        except Exception as exc:
            log("warning", "falha ao encerrar o backend", module="daemon", error=str(exc))
        if self.owns_path and self.path.is_socket() and self._owns_current_socket():
            try:
                self.path.unlink()
            except OSError:
                pass
        pid_path = self.path.with_suffix(".pid")
        try:
            if pid_path.exists() and pid_path.read_text().strip() == str(os.getpid()):
                pid_path.unlink()
        except OSError:
            pass
        log("info", "rice-daemon encerrado", module="daemon", operation="stop")


def systemd_socket() -> socket.socket | None:
    if os.environ.get("LISTEN_PID") != str(os.getpid()):
        return None
    try:
        count = int(os.environ.get("LISTEN_FDS", "0"))
    except ValueError:
        return None
    if count < 1:
        return None
    return socket.socket(fileno=3, family=socket.AF_UNIX, type=socket.SOCK_STREAM)


def run(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="rice-daemon", description="Daemon local do RICE.")
    parser.add_argument("--mock", action="store_true", help="executa em modo simulado, com socket e banco separados")
    parser.add_argument("--socket", help="caminho alternativo do socket Unix")
    parser.add_argument("--idle-timeout", type=float, default=None, help="encerra após este número de segundos sem atividade")
    parser.add_argument("--foreground", action="store_true", help="mantido por compatibilidade; o daemon sempre executa em primeiro plano")
    args = parser.parse_args(argv)

    if os.getuid() == 0:
        print("rice-daemon: recusado; o daemon não deve ser executado como root.", file=sys.stderr)
        return 1
    if args.mock:
        os.environ["RICE_MOCK"] = "1"
        _isolate_mock_environment()
    boot = time.perf_counter()
    platform = Platform(mock=args.mock)
    platform.startup_ms = round((time.perf_counter() - boot) * 1000, 3)
    idle = args.idle_timeout
    if idle is None and os.environ.get("RICE_DAEMON_IDLE_TIMEOUT"):
        idle = float(os.environ["RICE_DAEMON_IDLE_TIMEOUT"])
    server = DaemonServer(platform, Path(args.socket) if args.socket else None, idle_timeout=idle,
                          inherited_socket=systemd_socket())

    def stop(_signum, _frame):
        server.stopping.set()
        if server.listener is not None:
            try:
                # Interrompe o accept.
                server.listener.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        server.serve()
    except RuntimeError as exc:
        print(f"rice-daemon: {exc}", file=sys.stderr)
        return 1
    return 0


def _isolate_mock_environment() -> None:
    """Direciona estado, cache, configuração e runtime do modo simulado para diretórios próprios."""
    base_state = paths.rice_state() / "mock"
    base_runtime = paths.rice_runtime() / "mock"
    root = base_state / "xdg"
    for name in ("state", "cache", "config", "data"):
        (root / name).mkdir(parents=True, exist_ok=True, mode=0o700)
    base_runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.environ["RICE_MOCK_RUNTIME"] = str(base_runtime)
    os.environ["XDG_STATE_HOME"] = str(root / "state")
    os.environ["XDG_CACHE_HOME"] = str(root / "cache")
    os.environ["XDG_CONFIG_HOME"] = str(root / "config")
    os.environ["XDG_DATA_HOME"] = str(root / "data")
    os.environ["RICE_DATABASE"] = str(base_state / "rice-mock.db")
    os.environ["RICE_API_SOCKET"] = str(base_runtime / "rice.sock")
    # Impede acesso acidental ao barramento da sessão e ao Hyprland.
    os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent/rice-mock-dbus"
    os.environ.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
    os.environ["PATH"] = str(base_state / "empty-path")
    (base_state / "empty-path").mkdir(parents=True, exist_ok=True)

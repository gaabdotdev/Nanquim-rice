"""Distribuição local de eventos por arquivo JSON Lines e socket Unix.

Não há API TCP. O socket fica em $XDG_RUNTIME_DIR/rice/events.sock, com
permissão 0600, dentro de um diretório 0700.
"""

from __future__ import annotations

import json
import os
import socket
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from rice_core import paths
from rice_core.events.schema import make_event, validate
from rice_core.logging.logger import write as log
from rice_core.state.store import append_jsonl, read_jsonl

MAX_STORED = 5000
QUEUE_LIMIT = 1000
DUPLICATE_WINDOW = 0.25


def events_file() -> Path:
    return paths.rice_state() / "events" / "events.jsonl"


def socket_file() -> Path:
    return paths.rice_runtime() / "events.sock"


def pid_file() -> Path:
    return paths.rice_runtime() / "events.pid"


class EventBus:
    def __init__(self) -> None:
        self._clients: list[socket.socket] = []
        self._lock = threading.Lock()
        self._recent: deque[tuple[str, float]] = deque(maxlen=256)
        self._pending: deque[dict[str, Any]] = deque(maxlen=QUEUE_LIMIT)
        self.dropped = 0
        self.duplicates = 0
        self.published = 0
        self._server: socket.socket | None = None

    def is_duplicate(self, event: dict[str, Any]) -> bool:
        key = json.dumps([event["name"], event["source"], event["payload"]], sort_keys=True, default=str)
        now = time.monotonic()
        for previous, stamp in self._recent:
            if previous == key and now - stamp < DUPLICATE_WINDOW:
                return True
        self._recent.append((key, now))
        return False

    def publish(self, name: str, source: str, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
        event = make_event(name, source, payload)
        return self.publish_event(event)

    def publish_event(self, event: dict[str, Any]) -> dict[str, Any] | None:
        validate(event)
        if self.is_duplicate(event):
            self.duplicates += 1
            return None
        if len(self._pending) == self._pending.maxlen:
            self.dropped += 1
        self._pending.append(event)
        append_jsonl(events_file(), event, max_lines=MAX_STORED)
        encoded = (json.dumps(event, ensure_ascii=False, default=str) + "\n").encode()
        with self._lock:
            alive = []
            for client in self._clients:
                try:
                    client.sendall(encoded)
                    alive.append(client)
                except OSError:
                    try:
                        client.close()
                    except OSError:
                        pass
            self._clients = alive
        self.published += 1
        self._pending.popleft()
        return event

    def start_server(self) -> None:
        directory = paths.ensure_private_dir(paths.rice_runtime())
        path = socket_file()
        if path.exists() or path.is_symlink():
            if path.is_socket():
                probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    probe.settimeout(0.5)
                    probe.connect(str(path))
                except OSError:
                    path.unlink()
                else:
                    probe.close()
                    raise RuntimeError(f"Já existe um servidor de eventos ativo em {path}")
            else:
                raise RuntimeError(f"{path} existe e não é um socket; não será removido")
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(path))
        os.chmod(path, 0o600)
        server.listen(16)
        server.settimeout(0.5)
        self._server = server
        thread = threading.Thread(target=self._accept, name="rice-events-socket", daemon=True)
        thread.start()
        log("info", "servidor de eventos iniciado", socket=str(path), directory=str(directory))

    def _accept(self) -> None:
        assert self._server is not None
        while True:
            try:
                client, _ = self._server.accept()
            except socket.timeout:
                if self._server.fileno() == -1:
                    return
                continue
            except OSError:
                return
            with self._lock:
                if len(self._clients) >= 32:
                    client.close()
                    continue
                self._clients.append(client)

    def close(self) -> None:
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
        with self._lock:
            for client in self._clients:
                try:
                    client.close()
                except OSError:
                    pass
            self._clients.clear()
        path = socket_file()
        if path.is_socket():
            try:
                path.unlink()
            except OSError:
                pass


def recent(limit: int = 50, name: str | None = None) -> list[dict[str, Any]]:
    records = read_jsonl(events_file())
    if name:
        records = [record for record in records if str(record.get("name", "")).startswith(name)]
    return records[-limit:]


def watcher_running() -> dict[str, Any]:
    pid_path = pid_file()
    pid = None
    running = False
    if pid_path.exists():
        try:
            pid = int(pid_path.read_text().strip())
            os.kill(pid, 0)
            running = True
        except (ValueError, ProcessLookupError, PermissionError, OSError):
            running = False
    sock = socket_file()
    return {
        "running": running,
        "pid": pid if running else None,
        "socket": str(sock),
        "socket_present": sock.is_socket(),
        "socket_mode": oct(sock.stat().st_mode & 0o777) if sock.exists() else None,
        "events_file": str(events_file()),
    }

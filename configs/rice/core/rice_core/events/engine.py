"""Event Engine da plataforma: sequência, assinaturas, replay e backpressure.

Reutiliza a validação de nomes e o arquivo JSONL do sistema de eventos da v0.1.
Os campos da v0.1 (`id`, `name`, `source`, `timestamp`, `payload`) permanecem.
"""

from __future__ import annotations

import json
import os
import queue
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable

from rice_core.events import bus
from rice_core.events.schema import EVENT_NAME, InvalidEvent, validate
from rice_core.observability.engine import METRICS
from rice_core.persistence.database import DatabaseUnavailable, get_database
from rice_core.security.redaction import redact_data

SCHEMA_VERSION = "1"
MEMORY_LIMIT = 2000
SUBSCRIBER_QUEUE = 256
DUPLICATE_WINDOW = 0.25

PERSISTED_PREFIXES = (
    "network.connected",
    "network.disconnected",
    "battery.low",
    "system.service.failed",
    "session.locked",
    "session.unlocked",
    "context.changed",
    "power.profile.changed",
    "job.",
    "workflow.",
    "provider.",
    "daemon.",
)


def should_persist(name: str) -> bool:
    return any(name == prefix or (prefix.endswith(".") and name.startswith(prefix)) for prefix in PERSISTED_PREFIXES)


def normalize(event: dict[str, Any], *, sequence: int | None = None, correlation_id: str | None = None) -> dict[str, Any]:
    validate(event)
    occurred = event.get("occurred_at") or event.get("timestamp")
    normalized = {
        "id": str(event.get("id") or f"evt_{uuid.uuid4().hex}"),
        "sequence": sequence,
        "name": event["name"],
        "schema_version": str(event.get("schema_version") or SCHEMA_VERSION),
        "occurred_at": occurred,
        "timestamp": event.get("timestamp") or occurred,
        "source": event["source"],
        "correlation_id": event.get("correlation_id") or correlation_id,
        "payload": redact_data(event.get("payload") or {}),
    }
    return normalized


class Subscription:
    def __init__(self, subscription_id: str, prefixes: list[str], callback: Callable[[dict[str, Any]], None] | None = None,
                 limit: int = SUBSCRIBER_QUEUE) -> None:
        self.id = subscription_id
        self.prefixes = prefixes
        self.callback = callback
        self.queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=limit)
        self.dropped = 0
        self.delivered = 0
        self.last_sequence = 0
        self.created = time.time()

    def matches(self, event: dict[str, Any]) -> bool:
        if not self.prefixes:
            return True
        return any(event["name"] == prefix or event["name"].startswith(prefix) for prefix in self.prefixes)

    def offer(self, message: dict[str, Any]) -> None:
        if self.callback is not None:
            try:
                self.callback(message)
                self.delivered += 1
            except Exception:
                self.dropped += 1
            return
        try:
            self.queue.put_nowait(message)
            self.delivered += 1
        except queue.Full:
            # Assinante lento: descarta a mensagem mais antiga e registra a lacuna.
            try:
                self.queue.get_nowait()
            except queue.Empty:
                pass
            self.dropped += 1
            gap = {
                "type": "gap",
                "subscription_id": self.id,
                "dropped": self.dropped,
                "reason": "assinante lento; mensagens antigas foram descartadas",
            }
            try:
                self.queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self.queue.put_nowait(gap)
                self.queue.put_nowait(message)
            except queue.Full:
                self.dropped += 1


class EventEngine:
    def __init__(self, *, persist: bool = True) -> None:
        self._lock = threading.RLock()
        self._memory: deque[dict[str, Any]] = deque(maxlen=MEMORY_LIMIT)
        self._subscriptions: dict[str, Subscription] = {}
        self._recent: deque[tuple[str, float]] = deque(maxlen=512)
        self._seen_ids: deque[str] = deque(maxlen=5000)
        self._seen_set: set[str] = set()
        self._sequence = 0
        self._persist = persist
        self._listeners: list[Callable[[dict[str, Any]], None]] = []
        self.published = 0
        self.duplicates = 0
        self.rejected = 0
        self._loaded = False

    def _load_sequence(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self._persist:
            return
        try:
            stored = get_database().get_preference("event_sequence", 0)
            self._sequence = max(self._sequence, int(stored or 0))
        except (DatabaseUnavailable, ValueError, TypeError):
            pass

    def _next_sequence(self) -> int:
        self._load_sequence()
        self._sequence += 1
        if self._persist and self._sequence % 1 == 0:
            try:
                get_database().set_preference("event_sequence", self._sequence)
            except DatabaseUnavailable:
                pass
        return self._sequence

    @property
    def sequence(self) -> int:
        with self._lock:
            self._load_sequence()
            return self._sequence

    def _duplicate(self, event: dict[str, Any]) -> bool:
        event_id = str(event.get("id") or "")
        if event_id and event_id in self._seen_set:
            return True
        key = json.dumps([event["name"], event["source"], event.get("payload") or {}], sort_keys=True, default=str)
        now = time.monotonic()
        for previous, stamp in self._recent:
            if previous == key and now - stamp < DUPLICATE_WINDOW:
                return True
        self._recent.append((key, now))
        if event_id:
            if len(self._seen_ids) == self._seen_ids.maxlen:
                self._seen_set.discard(self._seen_ids[0])
            self._seen_ids.append(event_id)
            self._seen_set.add(event_id)
        return False

    def publish(self, name: str, source: str, payload: dict[str, Any] | None = None, *, correlation_id: str | None = None,
                event_id: str | None = None, timestamp: str | None = None) -> dict[str, Any] | None:
        event = {
            "id": event_id or f"evt_{uuid.uuid4().hex}",
            "name": name,
            "source": source,
            "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
            "payload": payload or {},
            "correlation_id": correlation_id,
        }
        return self.publish_event(event)

    def publish_event(self, event: dict[str, Any], *, correlation_id: str | None = None) -> dict[str, Any] | None:
        try:
            validate(event)
        except InvalidEvent:
            with self._lock:
                self.rejected += 1
            METRICS.increment("events_rejected_total")
            raise
        with self._lock:
            if self._duplicate(event):
                self.duplicates += 1
                METRICS.increment("events_duplicate_total")
                return None
            sequence = self._next_sequence()
            normalized = normalize(event, sequence=sequence, correlation_id=correlation_id)
            self._memory.append(normalized)
            self.published += 1
            if self._persist and should_persist(normalized["name"]):
                try:
                    get_database().execute(
                        """INSERT OR IGNORE INTO events(sequence, id, name, schema_version, occurred_at, source, correlation_id, payload)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            sequence, normalized["id"], normalized["name"], normalized["schema_version"],
                            normalized["occurred_at"], normalized["source"], normalized["correlation_id"],
                            json.dumps(normalized["payload"], ensure_ascii=False, default=str),
                        ),
                    )
                except DatabaseUnavailable:
                    pass
            subscriptions = list(self._subscriptions.values())
            listeners = list(self._listeners)
        for subscription in subscriptions:
            if subscription.matches(normalized):
                subscription.offer({"type": "event", "subscription_id": subscription.id, "event": normalized})
                subscription.last_sequence = sequence
        for listener in listeners:
            try:
                listener(normalized)
            except Exception:
                pass
        METRICS.increment("events_published_total")
        return normalized

    def add_listener(self, listener: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            self._listeners.append(listener)

    def subscribe(self, prefixes: list[str] | None = None, *, since: int | None = None,
                  callback: Callable[[dict[str, Any]], None] | None = None, limit: int = SUBSCRIBER_QUEUE) -> dict[str, Any]:
        prefixes = [str(prefix) for prefix in (prefixes or [])]
        for prefix in prefixes:
            candidate = prefix.rstrip(".")
            if candidate and not EVENT_NAME.fullmatch(candidate) and not candidate.replace("_", "").isalnum():
                raise InvalidEvent(f"Filtro de evento inválido: {prefix!r}")
        subscription = Subscription(f"sub_{uuid.uuid4().hex[:12]}", prefixes, callback, limit)
        replay: list[dict[str, Any]] = []
        gap = None
        with self._lock:
            self._load_sequence()
            if since is not None:
                replay, gap = self._replay_locked(int(since), prefixes)
            self._subscriptions[subscription.id] = subscription
            subscription.last_sequence = self._sequence
            current = self._sequence
        for event in replay:
            subscription.offer({"type": "event", "subscription_id": subscription.id, "event": event, "replay": True})
        if gap:
            subscription.offer({"type": "gap", "subscription_id": subscription.id, **gap})
        METRICS.gauge("event_subscriptions", len(self._subscriptions))
        return {
            "subscription_id": subscription.id,
            "prefixes": prefixes,
            "sequence": current,
            "replayed": len(replay),
            "gap": gap,
        }

    def _replay_locked(self, since: int, prefixes: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        memory = [event for event in self._memory if event["sequence"] > since]
        persisted: list[dict[str, Any]] = []
        if self._persist:
            try:
                rows = get_database().query("SELECT * FROM events WHERE sequence > ? ORDER BY sequence", (since,))
                for row in rows:
                    persisted.append({
                        "id": row["id"],
                        "sequence": row["sequence"],
                        "name": row["name"],
                        "schema_version": row["schema_version"],
                        "occurred_at": row["occurred_at"],
                        "timestamp": row["occurred_at"],
                        "source": row["source"],
                        "correlation_id": row["correlation_id"],
                        "payload": json.loads(row["payload"]),
                    })
            except (DatabaseUnavailable, json.JSONDecodeError):
                pass
        merged = {event["sequence"]: event for event in persisted}
        for event in memory:
            merged[event["sequence"]] = event
        events = [merged[key] for key in sorted(merged)]
        if prefixes:
            events = [event for event in events if any(event["name"] == p or event["name"].startswith(p) for p in prefixes)]
        gap = None
        available = [event["sequence"] for event in self._memory]
        oldest_memory = min(available) if available else None
        oldest_persisted = min((event["sequence"] for event in persisted), default=None)
        oldest = min([value for value in (oldest_memory, oldest_persisted) if value is not None], default=None)
        if since < self._sequence and oldest is not None and since + 1 < oldest:
            gap = {"from_sequence": since + 1, "to_sequence": oldest - 1, "reason": "eventos anteriores não estão mais retidos"}
        elif since < self._sequence and oldest is None:
            gap = {"from_sequence": since + 1, "to_sequence": self._sequence, "reason": "eventos anteriores não estão mais retidos"}
        if since > self._sequence:
            gap = {"from_sequence": self._sequence, "to_sequence": since, "reason": "o cursor informado é maior que a sequência atual; o daemon pode ter sido reiniciado com outro estado"}
        return events, gap

    def unsubscribe(self, subscription_id: str) -> bool:
        with self._lock:
            removed = self._subscriptions.pop(subscription_id, None) is not None
            METRICS.gauge("event_subscriptions", len(self._subscriptions))
        return removed

    def subscription(self, subscription_id: str) -> Subscription | None:
        with self._lock:
            return self._subscriptions.get(subscription_id)

    def list(self, limit: int = 50, prefix: str | None = None, since: int | None = None) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 1000))
        with self._lock:
            events = list(self._memory)
        if since is not None:
            events = [event for event in events if event["sequence"] > int(since)]
        if prefix:
            events = [event for event in events if event["name"].startswith(prefix)]
        return events[-limit:]

    def persisted(self, limit: int = 50, prefix: str | None = None) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 1000))
        if prefix:
            rows = get_database().query(
                "SELECT * FROM events WHERE name LIKE ? ORDER BY sequence DESC LIMIT ?", (prefix.replace("%", "") + "%", limit)
            )
        else:
            rows = get_database().query("SELECT * FROM events ORDER BY sequence DESC LIMIT ?", (limit,))
        result = []
        for row in reversed(rows):
            row["payload"] = json.loads(row["payload"])
            result.append(row)
        return result

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "sequence": self.sequence,
                "published": self.published,
                "duplicates": self.duplicates,
                "rejected": self.rejected,
                "in_memory": len(self._memory),
                "subscriptions": len(self._subscriptions),
                "subscriber_dropped": sum(item.dropped for item in self._subscriptions.values()),
                "persisted_prefixes": list(PERSISTED_PREFIXES),
            }


class LegacyEventBridge:
    """Importa eventos publicados pelo observador da v0.1.

    Lê o socket `events.sock` quando o observador está ativo e acompanha o
    arquivo JSONL para recuperar eventos gravados enquanto o socket não estava
    conectado. A deduplicação por identificador evita importar duas vezes.
    """

    def __init__(self, engine: EventEngine, *, interval: float = 0.5) -> None:
        self.engine = engine
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._offset = 0
        self._inode: int | None = None
        self.imported = 0
        self.socket_connected = False
        self.last_error: str | None = None

    def start(self, *, from_end: bool = True) -> None:
        path = bus.events_file()
        if from_end and path.exists():
            self._offset = path.stat().st_size
            self._inode = path.stat().st_ino
        self._thread = threading.Thread(target=self._run, name="rice-event-bridge", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def poll_file(self) -> int:
        path = bus.events_file()
        if not path.exists():
            return 0
        stat = path.stat()
        if self._inode is not None and stat.st_ino != self._inode:
            self._offset = 0
        if stat.st_size < self._offset:
            self._offset = 0
        self._inode = stat.st_ino
        count = 0
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(self._offset)
            while True:
                position = handle.tell()
                line = handle.readline()
                if not line:
                    break
                if not line.endswith("\n"):
                    handle.seek(position)
                    break
                self._offset = handle.tell()
                if self._import(line):
                    count += 1
        return count

    def _import(self, line: str) -> bool:
        try:
            event = json.loads(line)
            published = self.engine.publish_event(event)
        except (json.JSONDecodeError, InvalidEvent, TypeError, KeyError):
            return False
        if published is not None:
            self.imported += 1
            return True
        return False

    def _socket_loop(self) -> None:
        import socket

        path = bus.socket_file()
        if not path.is_socket():
            self.socket_connected = False
            return
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            client.settimeout(1)
            client.connect(str(path))
            self.socket_connected = True
            buffer = b""
            while not self._stop.is_set():
                try:
                    chunk = client.recv(65536)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    self._import(line.decode("utf-8", errors="replace"))
        except OSError as exc:
            self.last_error = str(exc)
        finally:
            self.socket_connected = False
            client.close()

    def _run(self) -> None:
        socket_thread: threading.Thread | None = None
        while not self._stop.is_set():
            try:
                self.poll_file()
            except OSError as exc:
                self.last_error = str(exc)
            if (socket_thread is None or not socket_thread.is_alive()) and bus.socket_file().is_socket():
                socket_thread = threading.Thread(target=self._socket_loop, name="rice-event-bridge-socket", daemon=True)
                socket_thread.start()
            self._stop.wait(self.interval)

    def status(self) -> dict[str, Any]:
        return {
            "imported": self.imported,
            "socket_connected": self.socket_connected,
            "events_file": str(bus.events_file()),
            "events_socket": str(bus.socket_file()),
            "watcher": bus.watcher_running(),
            "last_error": self.last_error,
            "mock": os.environ.get("RICE_MOCK") == "1",
        }

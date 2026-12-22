"""Observabilidade local: logs JSON, métricas em memória e traces com correlação."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from rice_core.logging.logger import log_path, read as read_log, write as write_log
from rice_core.persistence.database import get_database, utc_now
from rice_core.security.redaction import redact, redact_data

_CONTEXT = threading.local()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def current_correlation() -> str | None:
    return getattr(_CONTEXT, "correlation_id", None)


def current_request() -> str | None:
    return getattr(_CONTEXT, "request_id", None)


@contextmanager
def correlation(correlation_id: str | None = None, request_id: str | None = None) -> Iterator[str]:
    previous = (getattr(_CONTEXT, "correlation_id", None), getattr(_CONTEXT, "request_id", None))
    _CONTEXT.correlation_id = correlation_id or previous[0] or new_id("cor")
    _CONTEXT.request_id = request_id or previous[1]
    try:
        yield _CONTEXT.correlation_id
    finally:
        _CONTEXT.correlation_id, _CONTEXT.request_id = previous


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.counters: dict[str, float] = defaultdict(float)
        self.histograms: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=500))
        self.gauges: dict[str, float] = {}
        self.started = time.time()

    def increment(self, name: str, value: float = 1, **labels: str) -> None:
        key = _key(name, labels)
        with self._lock:
            self.counters[key] += value

    def observe(self, name: str, value: float, **labels: str) -> None:
        key = _key(name, labels)
        with self._lock:
            self.histograms[key].append(float(value))

    def gauge(self, name: str, value: float, **labels: str) -> None:
        key = _key(name, labels)
        with self._lock:
            self.gauges[key] = float(value)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            histograms = {}
            for key, values in self.histograms.items():
                ordered = sorted(values)
                if not ordered:
                    continue
                histograms[key] = {
                    "count": len(ordered),
                    "min": round(ordered[0], 3),
                    "avg": round(sum(ordered) / len(ordered), 3),
                    "p50": round(ordered[len(ordered) // 2], 3),
                    "p95": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))], 3),
                    "max": round(ordered[-1], 3),
                }
            return {
                "uptime_seconds": round(time.time() - self.started, 3),
                "counters": dict(self.counters),
                "gauges": dict(self.gauges),
                "latency_ms": histograms,
            }


def _key(name: str, labels: dict[str, str]) -> str:
    if not labels:
        return name
    rendered = ",".join(f"{key}={value}" for key, value in sorted(labels.items()))
    return f"{name}{{{rendered}}}"


METRICS = Metrics()


def process_resources() -> dict[str, Any]:
    rss_kb = None
    try:
        with open(f"/proc/{os.getpid()}/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    rss_kb = int(line.split()[1])
                    break
    except OSError:
        pass
    cpu_seconds = None
    try:
        ticks = os.sysconf("SC_CLK_TCK")
        with open(f"/proc/{os.getpid()}/stat", encoding="utf-8") as handle:
            fields = handle.read().rsplit(")", 1)[1].split()
        cpu_seconds = (int(fields[11]) + int(fields[12])) / ticks
    except (OSError, IndexError, ValueError):
        pass
    return {
        "pid": os.getpid(),
        "memory_rss_kib": rss_kb,
        "cpu_seconds": round(cpu_seconds, 3) if cpu_seconds is not None else None,
        "threads": threading.active_count(),
    }


def log(level: str, message: str, *, module: str = "platform", operation: str | None = None,
        duration_ms: float | None = None, status: str | None = None, error_code: str | None = None, **fields: Any) -> None:
    payload = {
        "module": module,
        "operation": operation,
        "request_id": current_request(),
        "correlation_id": current_correlation(),
        "duration_ms": duration_ms,
        "status": status,
        "error_code": error_code,
    }
    payload.update({key: redact_data(value) for key, value in fields.items()})
    write_log(level, message, **{key: value for key, value in payload.items() if value is not None})


class Tracer:
    def __init__(self) -> None:
        self._recent: deque[dict[str, Any]] = deque(maxlen=500)
        self._lock = threading.Lock()

    @contextmanager
    def span(self, name: str, *, trace_id: str | None = None, parent_span_id: str | None = None, **attributes: Any) -> Iterator[dict[str, Any]]:
        span = {
            "trace_id": trace_id or current_correlation() or new_id("cor"),
            "span_id": new_id("span"),
            "parent_span_id": parent_span_id or getattr(_CONTEXT, "span_id", None),
            "name": name,
            "started_at": utc_now(),
            "duration_ms": None,
            "status": "OK",
            "attributes": redact_data(attributes),
        }
        previous = getattr(_CONTEXT, "span_id", None)
        _CONTEXT.span_id = span["span_id"]
        started = time.perf_counter()
        try:
            yield span
        except Exception as exc:
            span["status"] = "ERROR"
            span["attributes"]["error"] = redact(str(exc))[:300]
            raise
        finally:
            span["duration_ms"] = round((time.perf_counter() - started) * 1000, 3)
            _CONTEXT.span_id = previous
            self.record(span)

    def record(self, span: dict[str, Any]) -> None:
        with self._lock:
            self._recent.append(span)
        try:
            get_database().execute(
                """INSERT OR REPLACE INTO traces(trace_id, span_id, parent_span_id, name, started_at, duration_ms, status, attributes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    span["trace_id"], span["span_id"], span.get("parent_span_id"), span["name"], span["started_at"],
                    span.get("duration_ms"), span.get("status"),
                    json.dumps(span.get("attributes") or {}, ensure_ascii=False, default=str),
                ),
            )
        except Exception:
            return

    def trace(self, trace_id: str) -> list[dict[str, Any]]:
        rows = get_database().query("SELECT * FROM traces WHERE trace_id = ? ORDER BY started_at, span_id", (trace_id,))
        for row in rows:
            try:
                row["attributes"] = json.loads(row["attributes"] or "{}")
            except json.JSONDecodeError:
                row["attributes"] = {}
        if rows:
            return rows
        with self._lock:
            return [span for span in self._recent if span["trace_id"] == trace_id]


TRACER = Tracer()


def logs(lines: int = 50, *, module: str | None = None) -> list[dict[str, Any]]:
    records = []
    for line in read_log(max(1, min(int(lines), 2000)) * (5 if module else 1)):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            record = {"message": redact(line)}
        if module and record.get("module") != module:
            continue
        records.append(record)
    return records[-max(1, min(int(lines), 2000)):]


def status() -> dict[str, Any]:
    path = log_path()
    return {
        "log_file": str(path),
        "log_present": path.exists(),
        "log_format": "JSON Lines",
        "metrics": METRICS.snapshot(),
        "process": process_resources(),
        "tracing": "identificadores de correlação locais; nenhum coletor externo é necessário",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

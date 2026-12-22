"""Atividade: histórico de notificações, jobs da RICE, benchmarks e diagnósticos."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Callable

from core_queries import query, text

HISTORY_HEADER = re.compile(r"^Notification\s+(\d+):\s*(.*)$")
JOB_STATES = {
    "QUEUED": "active",
    "RUNNING": "active",
    "CANCEL_REQUESTED": "active",
    "SUCCEEDED": "completed",
    "COMPLETED": "completed",
    "FAILED": "failed",
    "CANCELLED": "cancelled",
    "TIMED_OUT": "failed",
}


def parse_history(lines: list[Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw in lines:
        line = str(raw)
        header = HISTORY_HEADER.match(line.strip()) if not line.startswith(" ") else None
        if header:
            current = {"id": int(header.group(1)), "title": text(header.group(2), 160), "source": "", "urgency": "normal"}
            items.append(current)
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("App name:"):
            current["source"] = text(stripped.split(":", 1)[1], 80)
        elif stripped.startswith("Urgency:"):
            current["urgency"] = text(stripped.split(":", 1)[1], 20)
        elif stripped.startswith("Body:"):
            current["body"] = text(stripped.split(":", 1)[1], 240)
    return items[:40]


def read_notifications(call: Callable, private: bool) -> dict[str, Any]:
    status = query(call, "notifications.status")
    history = query(call, "notifications.history")
    status_data = status.get("data") if isinstance(status.get("data"), dict) else {}
    lines = []
    if isinstance(history.get("data"), dict) and isinstance(history["data"].get("history"), list):
        lines = history["data"]["history"]
    items = [] if private else parse_history(lines)
    return {
        "available": status["available"] and bool(status_data.get("daemon_registered", True)),
        "server": text((status_data.get("daemon") or {}).get("comm") if isinstance(status_data.get("daemon"), dict) else "", 40),
        "doNotDisturb": bool(status_data.get("do_not_disturb")),
        "history": items,
        "historyAvailable": history["available"] and history["ok"],
        "hidden": private,
        "message": "Conteúdo oculto enquanto a sessão está bloqueada ou o modo não perturbe está ativo" if private else (
            "" if history["available"] else "Histórico de notificações indisponível"),
        "updatedAt": history["updatedAt"],
    }


def read_jobs(call: Callable) -> dict[str, Any]:
    response = query(call, "jobs.list", {"limit": 30})
    data = response.get("data")
    jobs = None
    if isinstance(data, dict) and isinstance(data.get("jobs"), list):
        jobs = data["jobs"]
    elif isinstance(data, list):
        jobs = data
    elif isinstance(response.get("jobs"), list):
        jobs = response["jobs"]
    # A resposta de jobs.list traz a lista diretamente no resultado.
    if jobs is None and isinstance(response.get("raw"), dict) and isinstance(response["raw"].get("jobs"), list):
        jobs = response["raw"]["jobs"]
    if jobs is None:
        jobs = []
    items = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        state = str(job.get("state") or "")
        items.append({
            "id": text(job.get("id"), 64),
            "type": text(job.get("type"), 80),
            "state": state,
            "status": JOB_STATES.get(state, "unknown"),
            "progress": job.get("progress"),
            "createdAt": text(job.get("created_at"), 40),
            "error": text(job.get("error"), 160),
        })
    return {
        "available": response["available"],
        "message": "" if response["available"] else (text(response.get("message")) or "Jobs da RICE indisponíveis"),
        "items": items,
        "updatedAt": response["updatedAt"],
    }


def benchmark_directory() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state"))
    return base / "rice" / "terminal" / "benchmarks"


def read_benchmarks(directory: Path | None = None) -> dict[str, Any]:
    import time

    folder = directory or benchmark_directory()
    if not folder.is_dir():
        return {"available": False, "message": "Nenhum resultado de benchmark encontrado", "items": [], "updatedAt": time.time()}
    items = []
    files = sorted((path for path in folder.glob("*.json") if not path.name.endswith(".hyperfine.json")),
                   key=lambda path: path.stat().st_mtime, reverse=True)
    for path in files[:8]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            items.append({"name": path.stem, "status": "failed", "detail": "Arquivo de resultado ilegível"})
            continue
        results = data.get("results") if isinstance(data, dict) and isinstance(data.get("results"), list) else []
        items.append({
            "name": text(path.stem, 80),
            "status": "completed",
            "timestamp": text(data.get("timestamp") if isinstance(data, dict) else "", 40),
            "detail": f"{len(results)} medição(ões)" if results else text(data.get("mode") if isinstance(data, dict) else "", 40),
        })
    return {"available": True, "message": "" if items else "Nenhum benchmark registrado", "items": items, "updatedAt": time.time()}


def read_network_activity(call: Callable) -> dict[str, Any]:
    history = query(call, "network.history", {"limit": 5})
    data = history.get("data") if isinstance(history.get("data"), dict) else {}
    items = []
    for kind, label in (("internet", "Benchmark de internet"), ("lan", "Benchmark de rede local"), ("diagnostics", "Diagnóstico de conectividade")):
        entries = data.get(kind) if isinstance(data.get(kind), list) else []
        for entry in entries[:3]:
            if isinstance(entry, dict):
                items.append({
                    "name": label,
                    "status": "failed" if entry.get("ok") is False or entry.get("error") else "completed",
                    "timestamp": text(entry.get("timestamp") or entry.get("time"), 40),
                })
    return {"available": history["available"], "items": items, "message": "" if history["available"] else "Histórico de rede indisponível"}


def read(call: Callable, private: bool) -> dict[str, Any]:
    return {
        "notifications": read_notifications(call, private),
        "jobs": read_jobs(call),
        "benchmarks": read_benchmarks(),
        "network": read_network_activity(call),
        "downloads": {
            "available": False,
            "items": [],
            "message": "Nenhum provider de downloads está disponível",
        },
        "agents": {
            "available": False,
            "items": [],
            "message": "Nenhum provider de agentes externos está integrado",
        },
    }

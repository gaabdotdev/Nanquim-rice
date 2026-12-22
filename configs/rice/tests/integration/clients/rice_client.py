#!/usr/bin/env python3
"""Clientes de teste sem interface gráfica para os contratos do RICE Core.

Consulta o estado por JSON, lê eventos armazenados e conecta ao socket Unix
de eventos. Não abre servidor TCP e não altera configurações.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RICE = REPO / "rice"

ENVELOPE = {"ok", "command", "exit_code", "message", "data"}
EVENT_FIELDS = {"id", "name", "source", "timestamp", "payload"}

QUERIES = {
    "system": (["health"], {"cpu": dict, "gpu": list, "memory": dict, "storage": dict, "battery": dict, "temperatures": list}),
    "network": (["network", "status"], {"state": str, "connectivity": str, "devices": list, "default_route": (dict, type(None)), "dns": list}),
    "media": (["media", "status"], {}),
    "workspaces": (["workspace", "list"], {"active": (str, int), "workspaces": list}),
    "monitors": (["workspace", "monitors"], {}),
    "windows": (["hyprland", "windows"], {}),
    "notifications": (["notifications", "status"], {"daemon_registered": bool}),
    "services": (["services", "status"], {"user_services": dict, "polkit_agents": list, "lock": dict}),
    "modules": (["modules", "status"], {}),
    "terminal": (["terminal", "status"], {"command": list, "exit_code": int, "stdout": str}),
    "audio": (["audio", "status"], {"services": dict, "sinks": list, "sources": list}),
    "events": (["events", "status"], {"running": bool, "socket": str, "events_file": str}),
}


def call(args: list[str], timeout: float) -> dict:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            [sys.executable, str(RICE), *args, "--json"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "command": args, "elapsed_s": round(time.monotonic() - started, 3)}
    elapsed = round(time.monotonic() - started, 3)
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {
            "status": "FAIL",
            "command": args,
            "exit_code": completed.returncode,
            "error": "a saída não é JSON",
            "stderr": completed.stderr[-300:],
            "elapsed_s": elapsed,
        }
    missing = sorted(ENVELOPE - set(payload))
    return {
        "status": "PASS" if not missing else "FAIL",
        "command": args,
        "process_exit_code": completed.returncode,
        "exit_code": payload.get("exit_code"),
        "ok": payload.get("ok"),
        "message": payload.get("message"),
        "missing_envelope_fields": missing,
        "data": payload.get("data"),
        "elapsed_s": elapsed,
    }


def check_types(data, expected: dict) -> list[str]:
    problems = []
    if not expected:
        return problems
    if not isinstance(data, dict):
        return [f"dados deveriam ser objeto, recebido {type(data).__name__}"]
    for key, kind in expected.items():
        if key not in data:
            problems.append(f"campo ausente: {key}")
        elif not isinstance(data[key], kind):
            problems.append(f"campo {key}: tipo {type(data[key]).__name__}")
    return problems


def query(name: str, timeout: float) -> dict:
    args, expected = QUERIES[name]
    result = call(args, timeout)
    problems = list(result.get("missing_envelope_fields") or [])
    if result["status"] == "PASS":
        if result.get("exit_code") == 0:
            problems.extend(check_types(result.get("data"), expected))
            if name in {"monitors", "windows", "modules"} and not isinstance(result.get("data"), list):
                problems.append("dados deveriam ser uma lista")
        elif result.get("exit_code") == 3:
            result["availability"] = "NOT_AVAILABLE"
        else:
            problems.append(f"código de saída {result.get('exit_code')}")
    if name == "media" and result.get("exit_code") == 0 and isinstance(result.get("data"), dict):
        data = result["data"]
        for key in ("status", "track", "artist", "album", "duration_ms", "position_ms", "artwork"):
            if key not in data:
                problems.append(f"campo de mídia ausente: {key}")
    result["query"] = name
    result["type_problems"] = problems
    if problems:
        result["status"] = "FAIL"
    return result


def latency(target: str, timeout: float) -> dict:
    result = call(["network", "ping", target, "--count", "2"], timeout)
    data = result.get("data")
    result["query"] = "latency"
    if result.get("exit_code") == 0 and isinstance(data, dict) and "rtt_avg_ms" in data:
        result["latency_ms"] = data["rtt_avg_ms"]
    elif result.get("exit_code") in (0, 3):
        result["availability"] = "NOT_AVAILABLE" if result.get("exit_code") == 3 else "FIELD_ABSENT"
    return result


def stored_events(limit: int = 50) -> dict:
    result = call(["events", "--limit", str(limit)], 15)
    records = result.get("data") if isinstance(result.get("data"), list) else []
    invalid = []
    for record in records:
        if not isinstance(record, dict) or not EVENT_FIELDS <= set(record):
            invalid.append(record)
        elif not isinstance(record.get("payload"), dict):
            invalid.append(record)
    return {
        "query": "stored-events",
        "status": "PASS" if result.get("exit_code") == 0 and not invalid else "FAIL",
        "count": len(records),
        "names": sorted({record.get("name") for record in records if isinstance(record, dict)}),
        "invalid": len(invalid),
        "events_file_mode": None,
    }


def socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(runtime) / "rice" / "events.sock"


def consume_socket(timeout: float, duration: float, reconnects: int = 1) -> dict:
    path = socket_path()
    attempts = []
    received = []
    for attempt in range(reconnects + 1):
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(timeout)
        try:
            client.connect(str(path))
        except (FileNotFoundError, ConnectionRefusedError, PermissionError, OSError) as exc:
            attempts.append({"attempt": attempt + 1, "status": "NOT_AVAILABLE", "error": type(exc).__name__})
            client.close()
            time.sleep(0.2)
            continue
        mode = oct(path.stat().st_mode & 0o777)
        deadline = time.monotonic() + duration
        buffer = b""
        timed_out = False
        try:
            while time.monotonic() < deadline:
                client.settimeout(max(0.05, deadline - time.monotonic()))
                try:
                    chunk = client.recv(65536)
                except socket.timeout:
                    timed_out = True
                    break
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if line.strip():
                        received.append(json.loads(line))
        finally:
            client.close()
        attempts.append({"attempt": attempt + 1, "status": "CONNECTED", "socket_mode": mode, "read_timeout": timed_out})
    invalid = [event for event in received if not isinstance(event, dict) or not EVENT_FIELDS <= set(event)]
    connected = any(item["status"] == "CONNECTED" for item in attempts)
    return {
        "query": "event-socket",
        "socket": str(path),
        "status": "PASS" if connected and not invalid else ("NOT_AVAILABLE" if not connected else "FAIL"),
        "attempts": attempts,
        "received": len(received),
        "names": sorted({event.get("name") for event in received if isinstance(event, dict)}),
        "invalid": len(invalid),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Cliente de teste dos contratos do RICE Core")
    parser.add_argument("client", choices=[*QUERIES, "latency", "stored-events", "event-socket", "all"])
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--duration", type=float, default=2.0)
    parser.add_argument("--target", default="192.168.1.1")
    parser.add_argument("--reconnects", type=int, default=1)
    args = parser.parse_args()

    if args.client == "all":
        results = [query(name, args.timeout) for name in QUERIES]
        results.append(latency(args.target, args.timeout))
        results.append(stored_events())
        results.append(consume_socket(args.timeout, args.duration, args.reconnects))
    elif args.client == "latency":
        results = [latency(args.target, args.timeout)]
    elif args.client == "stored-events":
        results = [stored_events()]
    elif args.client == "event-socket":
        results = [consume_socket(args.timeout, args.duration, args.reconnects)]
    else:
        results = [query(args.client, args.timeout)]

    summary = []
    for result in results:
        item = {key: value for key, value in result.items() if key != "data"}
        data = result.get("data")
        if isinstance(data, dict):
            item["fields"] = sorted(data)
        elif isinstance(data, list):
            item["items"] = len(data)
        summary.append(item)
    print(json.dumps(summary if args.client == "all" else summary[0], ensure_ascii=False, indent=2, default=str))
    return 1 if any(item.get("status") == "FAIL" for item in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())

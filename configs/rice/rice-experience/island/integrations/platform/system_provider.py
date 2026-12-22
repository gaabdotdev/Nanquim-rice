"""Áudio, brilho e energia para a tab Sistema, a partir dos providers existentes."""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Any, Callable

from core_queries import query, text

VCP = re.compile(r"VCP\s+10\s+\w\s+(\d+)\s+(\d+)")


def read_audio(call: Callable) -> dict[str, Any]:
    status = query(call, "audio.status")
    data = status.get("data") if isinstance(status.get("data"), dict) else {}
    if not status["available"] or not data:
        return {"available": False, "message": text(status.get("message")) or "Serviço de áudio indisponível",
                "sinks": [], "sources": [], "updatedAt": status["updatedAt"]}
    services = data.get("services") if isinstance(data.get("services"), dict) else {}
    pipewire_ok = services.get("pipewire", "active") == "active" if services else True

    def devices(items: Any, default_name: str) -> list[dict[str, Any]]:
        result = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            name = text(item.get("name"), 100)
            result.append({
                "id": item.get("id"),
                "name": name,
                "default": bool(item.get("default")) or (default_name != "" and item.get("node") == default_name),
                "volume": round(float(item.get("volume", 0)) * 100) if isinstance(item.get("volume"), (int, float)) else None,
                "muted": bool(item.get("muted")),
                "monitor": name.endswith(".monitor") or str(item.get("node_name") or "").endswith(".monitor"),
            })
        return result

    sinks = devices(data.get("sinks"), str(data.get("default_sink") or ""))
    sources = devices(data.get("sources"), str(data.get("default_source") or ""))
    default_source = str(data.get("default_source") or "")
    return {
        "available": pipewire_ok and bool(sinks or sources),
        "message": "" if pipewire_ok else "PipeWire indisponível",
        "services": {key: text(value, 20) for key, value in services.items()},
        "sinks": sinks,
        "sources": sources,
        "defaultSink": text(default_source and data.get("default_sink"), 120),
        "defaultSource": text(default_source, 120),
        "defaultSourceIsMonitor": default_source.endswith(".monitor"),
        "updatedAt": status["updatedAt"],
    }


def read_brightness(runner: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> dict[str, Any]:
    import time

    now = time.time()
    if shutil.which("ddcutil") is None:
        return {"available": False, "message": "ddcutil não está instalado", "displays": [], "updatedAt": now}
    try:
        result = runner(["ddcutil", "getvcp", "10", "--brief"], capture_output=True, text=True, timeout=6, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "message": f"Não foi possível ler o brilho: {type(exc).__name__}", "displays": [], "updatedAt": now}
    match = VCP.search(result.stdout or "")
    if result.returncode != 0 or not match:
        detail = text((result.stderr or result.stdout or "").strip().splitlines()[-1] if (result.stderr or result.stdout).strip() else "", 140)
        return {"available": False, "message": detail or "Brilho indisponível para este monitor", "displays": [], "updatedAt": now}
    current, maximum = int(match.group(1)), int(match.group(2))
    percent = round(current * 100 / maximum) if maximum > 0 else 0
    return {
        "available": True,
        "message": "",
        "percent": max(0, min(100, percent)),
        "current": current,
        "maximum": maximum,
        "displays": [{"name": "Monitor principal", "percent": max(0, min(100, percent))}],
        "provider": "ddcutil",
        "updatedAt": now,
    }


def set_brightness(percent: int, runner: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> dict[str, Any]:
    if isinstance(percent, bool) or not isinstance(percent, int) or percent < 0 or percent > 100:
        return {"ok": False, "message": "O brilho precisa estar entre 0 e 100."}
    if shutil.which("ddcutil") is None:
        return {"ok": False, "message": "ddcutil não está instalado"}
    try:
        result = runner(["ddcutil", "setvcp", "10", str(percent)], capture_output=True, text=True, timeout=8, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "message": f"Não foi possível alterar o brilho: {type(exc).__name__}"}
    if result.returncode != 0:
        return {"ok": False, "message": "O monitor não aceitou a alteração de brilho."}
    return {"ok": True, "message": f"Brilho definido em {percent}%"}


def read_power(call: Callable) -> dict[str, Any]:
    battery = query(call, "power.battery")
    profiles = query(call, "power.profiles")
    battery_data = battery.get("data") if isinstance(battery.get("data"), dict) else {}
    present = bool(battery_data.get("battery_present"))
    devices = battery_data.get("devices") if isinstance(battery_data.get("devices"), list) else []
    percentage = None
    state = ""
    if present:
        for item in devices:
            if isinstance(item, dict) and item.get("percentage") is not None:
                raw = str(item.get("percentage")).replace("%", "").strip()
                try:
                    percentage = round(float(raw))
                except ValueError:
                    percentage = None
                state = text(item.get("state"), 30)
                break
    profile_data = profiles.get("data") if isinstance(profiles.get("data"), dict) else {}
    available_profiles = []
    for item in profile_data.get("power_profiles_daemon") or []:
        if isinstance(item, dict) and item.get("name"):
            available_profiles.append({"name": text(item.get("name"), 40), "active": bool(item.get("active"))})
    return {
        "available": battery["available"] or profiles["available"],
        "battery": {
            "available": battery["available"],
            "present": present,
            "percentage": percentage,
            "state": state,
            "message": "" if present else ("Nenhuma bateria presente neste computador" if battery["available"] else "Provider de bateria indisponível"),
        },
        "profiles": {
            "available": profiles["available"] and bool(available_profiles),
            "active": text(profile_data.get("active"), 40),
            "items": available_profiles,
            "message": "" if available_profiles else "Perfil de energia indisponível",
            "requiresConfirmation": True,
        },
        "updatedAt": max(battery["updatedAt"], profiles["updatedAt"]),
    }

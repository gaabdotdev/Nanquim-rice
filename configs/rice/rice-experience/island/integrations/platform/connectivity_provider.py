"""Estado de conectividade: Wi-Fi, Ethernet e Bluetooth, pela API do RICE Core."""

from __future__ import annotations

import re
from typing import Any, Callable

from core_queries import query, text

ADDRESS = re.compile(r"^(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")


def _wifi(call: Callable) -> dict[str, Any]:
    status = query(call, "network.wifi.status")
    data = status.get("data") if isinstance(status.get("data"), dict) else {}
    hardware = str(data.get("hardware") or "")
    interfaces = data.get("interfaces") if isinstance(data.get("interfaces"), list) else []
    present = status["available"] and hardware != "missing" and (bool(interfaces) or hardware not in {"", "missing"})
    if hardware == "missing":
        present = False
    result: dict[str, Any] = {
        "available": status["available"],
        "hardwarePresent": present,
        "radio": text(data.get("radio"), 20),
        "enabled": str(data.get("radio") or "") == "enabled",
        "message": "" if present else (text(status.get("message")) or "Nenhuma interface Wi-Fi disponível"),
        "connected": None,
        "networks": [],
        "savedProfiles": [],
        "canToggle": present,
        "canScan": present,
        "updatedAt": status["updatedAt"],
    }
    if not present:
        return result
    for item in interfaces:
        if isinstance(item, dict) and str(item.get("state", "")).startswith("connected"):
            result["connected"] = {
                "interface": text(item.get("device"), 40),
                "network": text(item.get("connection"), 80),
            }
    signal = query(call, "network.wifi.signal")
    signal_data = signal.get("data")
    if isinstance(signal_data, dict):
        value = signal_data.get("signal")
        if value is not None:
            result["signal"] = value
        if result["connected"] is not None and signal_data.get("ssid"):
            result["connected"]["network"] = text(signal_data.get("ssid"), 80)
    scan = query(call, "network.wifi.scan", timeout=15)
    scan_data = scan.get("data") if isinstance(scan.get("data"), dict) else {}
    networks = scan_data.get("networks") if isinstance(scan_data.get("networks"), list) else []
    profiles = query(call, "network.wifi.profiles")
    profile_data = profiles.get("data") if isinstance(profiles.get("data"), list) else []
    saved = {text(item.get("name"), 80) for item in profile_data if isinstance(item, dict)}
    result["savedProfiles"] = sorted(name for name in saved if name)
    seen = set()
    for item in networks:
        if not isinstance(item, dict):
            continue
        ssid = text(item.get("ssid"), 80)
        if not ssid or ssid in seen:
            continue
        seen.add(ssid)
        security = text(item.get("security"), 40)
        result["networks"].append({
            "ssid": ssid,
            "signal": item.get("signal"),
            "security": security,
            "active": bool(item.get("active") or item.get("in_use")),
            "saved": ssid in saved,
            # Redes protegidas sem perfil salvo exigem senha, que a ilha não solicita.
            "canConnect": ssid in saved or security in {"", "--"},
        })
        if len(result["networks"]) >= 20:
            break
    return result


def _ethernet(call: Callable) -> dict[str, Any]:
    status = query(call, "network.ethernet.status")
    data = status.get("data") if isinstance(status.get("data"), list) else []
    interfaces = []
    for item in data:
        if not isinstance(item, dict):
            continue
        ipv4 = item.get("ipv4") if isinstance(item.get("ipv4"), list) else []
        interfaces.append({
            "device": text(item.get("device"), 40),
            "state": text(item.get("state"), 40),
            "connection": text(item.get("connection"), 80),
            "connected": str(item.get("state", "")) == "connected",
            "speedMbps": item.get("speed_mbps"),
            "ipv4": text(ipv4[0], 40) if ipv4 else "",
            "method": text(item.get("ipv4_method"), 20),
        })
    return {
        "available": status["available"],
        "message": "" if interfaces else (text(status.get("message")) or "Nenhuma interface Ethernet encontrada"),
        "interfaces": interfaces,
        "updatedAt": status["updatedAt"],
    }


def _bluetooth(call: Callable) -> dict[str, Any]:
    status = query(call, "devices.bluetooth.status")
    data = status.get("data") if isinstance(status.get("data"), dict) else {}
    adapters = data.get("adapters") if isinstance(data.get("adapters"), list) else []
    available = bool(status["available"] and data.get("available") and adapters)
    result: dict[str, Any] = {
        "available": status["available"],
        "adapterPresent": available,
        "service": text(data.get("service"), 20),
        "powered": None,
        "devices": [],
        "message": "" if available else (text(status.get("message")) or "Bluetooth indisponível"),
        "canDiscover": False,
        "canPair": False,
        "updatedAt": status["updatedAt"],
    }
    if not available:
        return result
    powered = [bool(item.get("powered")) for item in adapters if isinstance(item, dict) and "powered" in item]
    if powered:
        result["powered"] = any(powered)
    devices = query(call, "devices.bluetooth.devices")
    device_data = devices.get("data")
    items = device_data.get("devices") if isinstance(device_data, dict) and isinstance(device_data.get("devices"), list) else (
        device_data if isinstance(device_data, list) else [])
    for item in items:
        if not isinstance(item, dict):
            continue
        address = str(item.get("address") or "")
        if not ADDRESS.match(address):
            continue
        result["devices"].append({
            "address": address,
            "name": text(item.get("name") or item.get("alias") or address, 80),
            "connected": bool(item.get("connected")),
            "paired": bool(item.get("paired")),
        })
    return result


def read(call: Callable, include_wifi_scan: bool = True) -> dict[str, Any]:
    general = query(call, "network.status")
    data = general.get("data") if isinstance(general.get("data"), dict) else {}
    return {
        "available": general["available"],
        "state": text(data.get("state"), 40),
        "connectivity": text(data.get("connectivity"), 40),
        "message": "" if general["available"] else text(general.get("message")),
        "wifi": _wifi(call),
        "ethernet": _ethernet(call),
        "bluetooth": _bluetooth(call),
        "updatedAt": general["updatedAt"],
    }


def summary(state: dict[str, Any]) -> str:
    if not state.get("available"):
        return "Conectividade indisponível"
    ethernet = [item for item in (state.get("ethernet") or {}).get("interfaces", []) if item.get("connected")]
    wifi = (state.get("wifi") or {}).get("connected")
    if wifi:
        return "Wi-Fi · " + str(wifi.get("network") or "conectado")
    if ethernet:
        return "Ethernet · " + str(ethernet[0].get("connection") or ethernet[0].get("device"))
    if state.get("state") == "connected":
        return "Conectado"
    return "Desconectado"

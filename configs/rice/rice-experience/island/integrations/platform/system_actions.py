"""Ações permitidas pela interface da ilha.

A interface envia apenas o nome de uma ação desta lista e parâmetros
validados. Nenhuma ação executa comandos recebidos em eventos ou mensagens
de providers. Operações que o RICE Core marca como dependentes de confirmação
só são enviadas quando a interface informa a confirmação do usuário.
"""

from __future__ import annotations

import re
from typing import Any, Callable

import system_provider

ADDRESS = re.compile(r"^(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")
SSID = re.compile(r"^[^\x00-\x1f]{1,32}$")
PROFILES = {"performance", "balanced", "power-saver", "battery-saver"}

# ação: (operação do Core, exige confirmação)
ACTIONS: dict[str, tuple[str, bool]] = {
    "audio.volume": ("audio.volume", False),
    "audio.mute": ("audio.mute", False),
    "audio.microphone-mute": ("audio.mute", False),
    "audio.output": ("audio.set-default", False),
    "audio.input": ("audio.set-default", False),
    "wifi.enable": ("network.wifi.enable", False),
    "wifi.disable": ("network.wifi.disable", True),
    "wifi.connect": ("network.wifi.connect", False),
    "wifi.disconnect": ("network.wifi.disconnect", True),
    "bluetooth.connect": ("devices.bluetooth.connect", False),
    "bluetooth.disconnect": ("devices.bluetooth.disconnect", False),
    "power.profile": ("power.set", True),
    "brightness.set": ("", False),
}


def _percent(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= 100 else None


def build(action: str, params: dict[str, Any], confirmed: bool) -> tuple[str, dict[str, Any], dict[str, Any]] | dict[str, str]:
    """Devolve (operação, parâmetros, opções) ou um erro."""
    if action not in ACTIONS:
        return {"error": "Ação não permitida."}
    operation, needs_confirmation = ACTIONS[action]
    if needs_confirmation and not confirmed:
        return {"error": "Esta ação exige confirmação.", "confirmationRequired": "true"}
    params = params if isinstance(params, dict) else {}
    options: dict[str, Any] = {"yes": True} if needs_confirmation and confirmed else {}

    if action == "audio.volume":
        value = _percent(params.get("value"))
        if value is None:
            return {"error": "Volume inválido."}
        body: dict[str, Any] = {"value": f"{value}%"}
        if params.get("source") is True:
            body["source"] = True
        return operation, body, options
    if action in {"audio.mute", "audio.microphone-mute"}:
        state = str(params.get("state") or "toggle")
        if state not in {"on", "off", "toggle"}:
            return {"error": "Estado de mute inválido."}
        body = {"state": state}
        if action == "audio.microphone-mute":
            body["source"] = True
        return operation, body, options
    if action in {"audio.output", "audio.input"}:
        identifier = str(params.get("id") or "")
        if not identifier.isdigit():
            return {"error": "Dispositivo inválido."}
        return operation, {"id": identifier}, options
    if action in {"wifi.enable", "wifi.disable", "wifi.disconnect"}:
        return operation, {}, options
    if action == "wifi.connect":
        ssid = str(params.get("ssid") or "")
        if not SSID.match(ssid):
            return {"error": "Nome de rede inválido."}
        if params.get("saved") is not True:
            return {"error": "A conexão com redes protegidas sem perfil salvo precisa ser feita pelas configurações do sistema."}
        return operation, {"ssid": ssid}, options
    if action in {"bluetooth.connect", "bluetooth.disconnect"}:
        address = str(params.get("address") or "")
        if not ADDRESS.match(address):
            return {"error": "Endereço Bluetooth inválido."}
        return operation, {"address": address}, options
    if action == "power.profile":
        profile = str(params.get("profile") or "")
        if profile not in PROFILES:
            return {"error": "Perfil de energia inválido."}
        return operation, {"profile": profile}, options
    return {"error": "Ação não permitida."}


def execute(call: Callable, action: str, params: dict[str, Any], confirmed: bool, simulation: bool) -> dict[str, Any]:
    if action not in ACTIONS:
        return {"ok": False, "message": "Ação não permitida."}
    if simulation:
        return {"ok": False, "simulated": True, "message": "Modo de simulação: a ação não foi enviada ao sistema."}
    if action == "brightness.set":
        value = _percent((params or {}).get("value"))
        if value is None:
            return {"ok": False, "message": "Brilho inválido."}
        return system_provider.set_brightness(value)
    built = build(action, params, confirmed)
    if "error" in built:
        return {"ok": False, "message": built["error"], "confirmationRequired": built.get("confirmationRequired") == "true"}
    operation, body, options = built
    request_params = dict(body)
    if options:
        request_params["options"] = options
    try:
        response = call(operation, request_params, timeout=20)
    except Exception as exc:
        return {"ok": False, "message": f"Falha ao executar a ação: {type(exc).__name__}"}
    if response is None:
        return {"ok": False, "message": "RICE Core indisponível. A ação não foi executada."}
    if "error" in response and isinstance(response["error"], dict):
        return {"ok": False, "message": str(response["error"].get("message") or "Ação recusada pelo RICE Core.")}
    ok = response.get("ok", True) is not False
    return {"ok": ok, "message": str(response.get("message") or ("Ação concluída" if ok else "A ação falhou"))}

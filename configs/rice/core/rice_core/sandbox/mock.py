"""Backend simulado.

Todas as operações são atendidas por fixtures e estado em memória. Nenhuma
operação chama os módulos reais, ferramentas externas ou serviços do sistema.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from rice_core import __version__, paths
from rice_core.application.errors import PlatformError, code_for_exit
from rice_core.application.operations import arguments_to_argv, operation_for_argv, resolve
from rice_core.application.service import parse_envelope
from rice_core.observability.engine import new_id
from rice_core.output import format_data
from rice_core.providers.registry import MockState

FIXTURES = paths.REPO_ROOT / "shared" / "fixtures" / "mock" / "scenarios.json"


def load_fixtures() -> dict[str, Any]:
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


class MockBackend:
    def __init__(self, events=None) -> None:
        self.fixtures = load_fixtures()
        self.state = MockState(self.fixtures)
        self.events = events
        self.calls: list[str] = []

    # ------------------------------------------------------------------ cenários
    def scenarios(self) -> dict[str, Any]:
        return {
            domain: {"current": self.state.scenario(domain), "available": sorted(definition["scenarios"])}
            for domain, definition in self.fixtures["domains"].items()
        }

    def set_scenario(self, domain: str, scenario: str) -> dict[str, Any]:
        data = self.state.set_scenario(domain, scenario)
        return {"domain": domain, "scenario": scenario, "data": data}

    def emit(self, name: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        definition = self.fixtures.get("events", {}).get(name)
        if definition is None:
            raise PlatformError("NOT_FOUND", f"Evento simulado desconhecido: {name}.",
                                context={"available": sorted(self.fixtures.get("events", {}))})
        self.state.set_scenario(definition["domain"], definition["scenario"])
        body = {**definition.get("payload", {}), **(payload or {}), "mock": True}
        event = None
        if self.events is not None:
            event = self.events.publish(name, f"mock:{definition['source']}", body)
        return {"event": event, "domain": definition["domain"], "scenario": definition["scenario"], "duplicate": event is None}

    def reset(self) -> dict[str, Any]:
        self.state.reset()
        return self.scenarios()

    # ------------------------------------------------------------------ operações
    def _result(self, operation: str | None, data: Any, *, exit_code: int = 0, message: str | None = None,
                as_json: bool = True, command: str = "") -> dict[str, Any]:
        envelope = {"ok": exit_code == 0, "command": command or (operation or "").replace(".", " "), "exit_code": exit_code,
                    "message": message, "data": data}
        if as_json:
            stdout, stderr = json.dumps(envelope, ensure_ascii=False, indent=2) + "\n", ""
        else:
            text = ""
            if message:
                text += message + "\n"
            if data is not None:
                text += format_data(data) + "\n"
            stdout, stderr = (text, "") if exit_code in (0, 3) or data is not None else ("", text)
        return {
            "operation": operation,
            "ok": exit_code == 0,
            "exit_code": exit_code,
            "error_code": code_for_exit(exit_code),
            "message": message,
            "data": data,
            "stdout": stdout,
            "stderr": stderr,
            "duration_ms": 0.0,
            "correlation_id": new_id("cor"),
            "request_id": new_id("req"),
            "backend_version": __version__,
            "mock": True,
        }

    def invoke_argv(self, argv: list[str], **_: Any) -> dict[str, Any]:
        operation = operation_for_argv(argv)
        as_json = "--json" in argv
        if operation is None:
            return self._result(None, None, exit_code=2, message="Comando não reconhecido no modo simulado.", as_json=as_json)
        arguments: dict[str, Any] = {"argv": list(argv)}
        return self.execute(operation.id, arguments, options={"json": as_json, "yes": "--yes" in argv or "-y" in argv})

    def execute(self, name: str, arguments: dict[str, Any] | None = None, *, options: dict[str, Any] | None = None, **_: Any) -> dict[str, Any]:
        operation = resolve(name)
        if operation is None:
            raise PlatformError("NOT_FOUND", f"Operação desconhecida: {name}.")
        arguments = dict(arguments or {})
        options = dict(options or {})
        try:
            arguments_to_argv(operation, {key: value for key, value in arguments.items()})
        except ValueError as exc:
            raise PlatformError("INVALID_ARGUMENT", str(exc), context={"operation": operation.id}) from exc
        started = time.perf_counter()
        self.calls.append(operation.id)
        exit_code, data, message = self._dispatch(operation.id, arguments, options)
        result = self._result(operation.id, data, exit_code=exit_code, message=message, as_json=bool(options.get("json", True)))
        result["duration_ms"] = round((time.perf_counter() - started) * 1000, 3)
        return result

    def _argv(self, arguments: dict[str, Any]) -> list[str]:
        return list(arguments.get("argv") or [])

    def _dispatch(self, op: str, arguments: dict[str, Any], options: dict[str, Any]) -> tuple[int, Any, str | None]:
        network = self.state.get("network") or {}
        media = self.state.get("media") or {}
        system = self.state.get("system") or {}
        desktop = self.state.get("desktop") or {}
        services = self.state.get("services") or {}
        power = self.state.get("power") or {}
        argv = self._argv(arguments)

        if operation_needs_confirmation(op) and not (options.get("yes") or options.get("confirmed")) and not options.get("dry_run"):
            return 4, None, f"A operação {op} exige confirmação no modo simulado."

        # Rede
        if op in {"network", "network.status"}:
            return 0, {key: network.get(key) for key in ("state", "connectivity", "wifi_hw", "wifi", "wwan_hw", "wwan",
                                                          "networkmanager_service", "devices", "default_route", "dns")}, None
        if op == "network.wifi.status":
            return 0, network.get("wifi_status"), None
        if op == "network.wifi.signal":
            return 0, {"ssid": (network.get("wifi_status") or {}).get("ssid"), "signal": (network.get("wifi_status") or {}).get("signal")}, None
        if op == "network.wifi.scan":
            return 0, [{"ssid": "Casa", "signal": 78, "security": "WPA2"}, {"ssid": "Vizinho", "signal": 42, "security": "WPA2"}], None
        if op == "network.dns":
            result = network.get("dns_result") or {}
            return (0 if result.get("resolved") else 1), result, None
        if op == "network.ping":
            latency = network.get("latency_ms")
            return (0 if latency is not None else 1), {"target": arguments.get("target", "192.168.1.1"), "reachable": latency is not None, "avg_ms": latency}, None
        if op == "network.diagnose":
            ok = network.get("connectivity") == "full"
            return (0 if ok else 1), {"classification": "ok" if ok else "problem", "connectivity": network.get("connectivity"),
                                      "dns": network.get("dns_result"), "latency_ms": network.get("latency_ms")}, None
        if op == "network.benchmark":
            if "--server" in argv or arguments.get("server"):
                return 3, None, "O servidor iPerf3 não é iniciado no modo simulado."
            return 0, network.get("benchmark"), None
        if op in {"network.history", "network.compare", "network.report"}:
            return 0, {"internet": [network.get("benchmark")], "lan": [], "mock": True}, None
        if op == "network.routes":
            route = network.get("default_route")
            return 0, [{"destination": "default", **route}] if route else [], None
        if op in {"network.wifi.connect", "network.wifi.reconnect", "network.wifi.enable"}:
            self.state.set_scenario("network", "wifi-connected")
            self._publish("network.connected", {"mock": True})
            return 0, {"state": "connected", "mock": True}, "Conexão simulada estabelecida."
        if op in {"network.wifi.disconnect", "network.wifi.disable"}:
            self.state.set_scenario("network", "wifi-disconnected")
            self._publish("network.disconnected", {"mock": True})
            return 0, {"state": "disconnected", "mock": True}, "Desconexão simulada."
        if op.startswith("network."):
            return 0, {"operation": op, "mock": True, "network": network.get("state")}, "Operação simulada."

        # Mídia
        if op in {"media", "media.status"}:
            if media.get("available") is False:
                return 3, {"players": [], "status": "stopped"}, "Nenhum player MPRIS está em execução."
            public = {key: value for key, value in media.items() if key not in {"lyrics", "playlist"}}
            return 0, public, None
        if op == "media.players":
            if media.get("available") is False:
                return 0, [], "0 player(s) MPRIS."
            return 0, [{"player": media.get("player"), "identity": media.get("identity"), "status": media.get("status"), "track": media.get("track")}], None
        if op == "media.artwork":
            if media.get("available") is False:
                return 3, None, "Nenhum player MPRIS está em execução."
            art = dict(media.get("artwork") or {})
            if art.get("local_path"):
                art["local_path"] = str(paths.REPO_ROOT / art["local_path"])
            return 0, {"player": media.get("player"), "track": media.get("track"), "artwork": art}, None
        if op == "media.lyrics":
            if media.get("available") is False:
                return 3, None, "Nenhum player MPRIS está em execução."
            return 0, media.get("lyrics"), None
        if op in {"media.play", "media.pause", "media.play-pause", "media.next", "media.previous", "media.stop"}:
            if media.get("available") is False:
                return 3, None, "Nenhum player MPRIS está em execução."
            if op == "media.next":
                self.state.set_scenario("media", "track-changed")
                self._publish("media.track.changed", {"mock": True})
            elif op in {"media.pause", "media.stop"} or (op == "media.play-pause" and media.get("status") == "Playing"):
                self.state.set_scenario("media", "paused")
                self._publish("media.playback.paused", {"mock": True})
            else:
                self.state.set_scenario("media", "playing")
                self._publish("media.playback.started", {"mock": True})
            return 0, {"player": media.get("player"), "action": op.split(".", 1)[1], "mock": True}, f"{op}: simulado"
        if op.startswith("media."):
            return 0, {"operation": op, "mock": True}, "Operação simulada."

        # Sistema
        if op in {"health", "system-health", "health.report"}:
            return 0, system, None
        if op.startswith("health."):
            key = op.split(".", 1)[1]
            return 0, system.get(key), None
        if op == "status":
            return 0, {"rice_version": __version__, "repository": str(paths.REPO_ROOT), "modules": 14, "mock": True,
                       "active_workspace": (desktop.get("workspaces") or {}).get("active")}, "Estado do RICE."
        if op == "doctor":
            return 0, {"summary": {"OK": 5, "WARNING": 0, "ERROR": 0}, "checks": [
                {"module": "mock", "check": domain, "status": "OK", "detail": f"cenário {self.state.scenario(domain)}"}
                for domain in self.fixtures["domains"]]}, "Diagnóstico do RICE."
        if op == "modules":
            return 0, [{"name": name, "state": "AVAILABLE", "mock": True} for name in (
                "terminal", "hyprland", "system-services", "network", "media", "system-health", "power", "security",
                "clipboard", "screenshots", "devices", "notifications", "context-manager", "application-defaults")], None

        # Desktop
        if op in {"workspace", "workspace.list"}:
            return 0, desktop.get("workspaces"), None
        if op == "workspace.monitors":
            return 0, desktop.get("monitors"), None
        if op == "hyprland.windows":
            return 0, desktop.get("windows"), None
        if op == "hyprland.status":
            return 0, {"active_workspace": (desktop.get("workspaces") or {}).get("active"), "monitors": desktop.get("monitors"), "mock": True}, None
        if op == "workspace.switch":
            target = arguments.get("target") or next((item for item in argv if item.isdigit()), "1")
            workspaces = dict(desktop.get("workspaces") or {})
            workspaces["active"] = str(target)
            self.state.update("desktop", {"workspaces": workspaces})
            self._publish("workspace.changed", {"name": str(target), "mock": True})
            return 0, {"workspace": str(target), "mock": True}, "Área de trabalho simulada alterada."
        if op.startswith(("workspace.", "hyprland.")):
            return 0, {"operation": op, "mock": True}, "Operação simulada."

        # Serviços e energia
        if op in {"services", "services.status"}:
            return 0, services, None
        if op in {"power", "power.status"}:
            return 0, power, None
        if op == "power.battery":
            return 0, system.get("battery"), None
        if op == "power.set":
            profile = arguments.get("profile") or next((item for item in argv if item in {"balanced", "battery-saver", "performance"}), "balanced")
            self.state.update("power", {"active_profile": "power-saver" if profile == "battery-saver" else profile})
            self._publish("power.profile.changed", {"profile": profile, "mock": True})
            return 0, {"active_profile": profile, "mock": True}, "Perfil de energia simulado alterado."
        if op == "power.profiles":
            return 0, power.get("available_profiles"), None

        if op == "terminal":
            return 0, {"command": ["rice-terminal", *(arguments.get("argv") or ["status"])], "exit_code": 0,
                       "stdout": "Sessões simuladas:\n  development\n  general\n  homelab", "stderr": ""}, None
        if op == "context.status":
            return 0, {"current": "development", "previous": "general", "mock": True}, None
        if op == "context.list":
            return 0, [{"name": name} for name in ("general", "development", "ai-lab", "homelab", "media", "presentation", "battery-saver")], None
        if op == "context.show":
            return 0, {"name": arguments.get("name", "development"), "mock": True}, None

        # Demais operações registradas: resposta simulada sem efeito externo.
        if operation_is_read(op):
            return 0, {"operation": op, "mock": True, "available": True}, None
        return 0, {"operation": op, "mock": True, "applied": True}, "Operação simulada; nenhuma alteração real foi feita."

    def _publish(self, name: str, payload: dict[str, Any]) -> None:
        if self.events is not None:
            self.events.publish(name, "mock", payload)


def operation_needs_confirmation(op: str) -> bool:
    operation = resolve(op)
    return bool(operation and operation.confirmation)


def operation_is_read(op: str) -> bool:
    operation = resolve(op)
    return bool(operation and operation.kind == "query")


__all__ = ["MockBackend", "load_fixtures", "parse_envelope", "Path"]

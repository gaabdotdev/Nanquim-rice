"""Coordena a leitura dos providers de sistema e publica o estado para a interface.

As leituras acontecem quando a interface solicita, quando um sinal do sistema
indica mudança e, somente enquanto o painel expandido está aberto, em um
intervalo espaçado para jobs. Em IDLE não há consulta periódica.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable

import activity_provider
import connectivity_provider
import system_actions
import system_provider

SECTIONS = ("connectivity", "audio", "brightness", "power", "activity")


class SystemState:
    def __init__(self, call: Callable, send: Callable[[dict[str, Any]], None], emit_event: Callable, simulation: bool = False) -> None:
        self.call = call
        self.send = send
        self.emit_event = emit_event
        self.simulation = simulation
        self.lock = threading.Lock()
        self.pending: set[str] = set()
        self.private = False
        self.expanded = False
        self.last: dict[str, dict[str, Any]] = {}
        self.network_connected: bool | None = None
        self.wake = threading.Event()
        self.worker = threading.Thread(target=self._run, name="island-system-state", daemon=True)
        self.worker.start()

    def request(self, sections: list[str] | None = None) -> None:
        wanted = [item for item in (sections or SECTIONS) if item in SECTIONS]
        with self.lock:
            self.pending.update(wanted)
        self.wake.set()

    def set_view(self, expanded: bool) -> None:
        changed = expanded != self.expanded
        self.expanded = expanded
        if expanded and changed:
            self.request()

    def set_private(self, private: bool) -> None:
        if private != self.private:
            self.private = private
            self.request(["activity"])

    def _read(self, section: str) -> dict[str, Any]:
        try:
            if section == "connectivity":
                return connectivity_provider.read(self.call)
            if section == "audio":
                return system_provider.read_audio(self.call)
            if section == "brightness":
                return system_provider.read_brightness()
            if section == "power":
                return system_provider.read_power(self.call)
            if section == "activity":
                return activity_provider.read(self.call, self.private)
        except Exception as exc:
            return {"available": False, "message": f"Falha no provider {section}: {type(exc).__name__}"}
        return {"available": False, "message": "Seção desconhecida"}

    def _publish(self, section: str) -> None:
        try:
            state = self._read(section)
        except Exception as exc:
            state = {"available": False, "message": f"Falha no provider {section}: {type(exc).__name__}"}
        previous = self.last.get(section)
        self.last[section] = state
        self.send({"kind": "system-state", "section": section, "state": state, "updatedAt": time.time()})
        if section == "connectivity":
            self._connectivity_events(previous, state)
        if section == "power":
            self._power_events(previous, state)

    def _connectivity_events(self, previous: dict[str, Any] | None, state: dict[str, Any]) -> None:
        if not state.get("available"):
            return
        connected = state.get("state") == "connected"
        if self.network_connected is not None and connected != self.network_connected:
            self.emit_event(
                "network.connected" if connected else "network.disconnected",
                "networkmanager",
                {"title": "Rede conectada" if connected else "Conexão de rede perdida",
                 "body": connectivity_provider.summary(state),
                 "state": state.get("state")},
            )
        self.network_connected = connected

    def _power_events(self, previous: dict[str, Any] | None, state: dict[str, Any]) -> None:
        battery = state.get("battery") or {}
        if not battery.get("present") or battery.get("percentage") is None:
            return
        before = ((previous or {}).get("battery") or {}).get("percentage")
        percentage = battery["percentage"]
        if percentage <= 5 and (before is None or before > 5):
            self.emit_event("battery.critical", "upower", {"title": "Bateria crítica", "body": f"{percentage}%", "percentage": percentage})
        elif percentage <= 15 and (before is None or before > 15):
            self.emit_event("battery.low", "upower", {"title": "Bateria fraca", "body": f"{percentage}%", "percentage": percentage})

    def _run(self) -> None:
        while True:
            self.wake.wait(timeout=15 if self.expanded else None)
            self.wake.clear()
            with self.lock:
                sections = [item for item in SECTIONS if item in self.pending]
                self.pending.clear()
            if not sections and self.expanded:
                # Atualização espaçada de jobs e atividade enquanto o painel está aberto.
                sections = ["activity"]
            for section in sections:
                try:
                    self._publish(section)
                except Exception as exc:
                    self.send({"kind": "system-state", "section": section,
                               "state": {"available": False, "message": f"Falha no provider {section}: {type(exc).__name__}"},
                               "updatedAt": time.time()})

    def action(self, message: dict[str, Any]) -> None:
        action = str(message.get("action") or "")
        request = str(message.get("request") or "")
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        result = system_actions.execute(self.call, action, params, message.get("confirmed") is True, self.simulation)
        self.send({"kind": "command-result", "request": request, "command": action, "action": action, **result})
        if not result.get("ok") and not result.get("simulated"):
            self.emit_event("operation.failed", "island", {"title": "A operação não foi concluída", "body": result.get("message", ""), "action": action})
        section = "connectivity" if action.startswith(("wifi.", "bluetooth.")) else (
            "brightness" if action.startswith("brightness.") else ("power" if action.startswith("power.") else "audio"))
        self.request([section])


def watch_system_bus(state: SystemState, service: Callable[[str, bool, str], None]) -> None:
    """Observa sinais do NetworkManager, do UPower e dos perfis de energia."""
    delay = 1.0
    while True:
        try:
            import dbus
            from dbus.mainloop.glib import DBusGMainLoop
            from gi.repository import GLib

            DBusGMainLoop(set_as_default=True)
            bus = dbus.SystemBus()
        except Exception as exc:
            service("system-bus", False, type(exc).__name__)
            time.sleep(min(30, delay))
            delay = min(30, delay * 2)
            continue

        pending = {"timer": None}

        def schedule(sections: list[str]) -> None:
            def fire() -> None:
                pending["timer"] = None
                state.request(sections)
                return False

            if pending["timer"] is not None:
                GLib.source_remove(pending["timer"])
            pending["timer"] = GLib.timeout_add(400, fire)

        def on_network(*_args, **_kwargs) -> None:
            schedule(["connectivity"])

        def on_power(interface=None, *_args, **_kwargs) -> None:
            name = str(interface or "")
            if "UPower" in name or "PowerProfiles" in name:
                schedule(["power"])

        def on_bluetooth(*_args, **_kwargs) -> None:
            schedule(["connectivity"])

        try:
            bus.add_signal_receiver(on_network, dbus_interface="org.freedesktop.NetworkManager", signal_name="StateChanged")
            bus.add_signal_receiver(on_network, dbus_interface="org.freedesktop.NetworkManager.Device", signal_name="StateChanged")
            bus.add_signal_receiver(on_network, dbus_interface="org.freedesktop.NetworkManager", signal_name="PropertiesChanged")
            bus.add_signal_receiver(on_power, dbus_interface="org.freedesktop.DBus.Properties", signal_name="PropertiesChanged")
            bus.add_signal_receiver(on_bluetooth, dbus_interface="org.freedesktop.DBus.Properties", signal_name="PropertiesChanged",
                                    path_keyword="path", arg0="org.bluez.Device1")
            service("system-bus", True, "")
        except Exception as exc:
            service("system-bus", False, type(exc).__name__)

        loop = GLib.MainLoop()
        try:
            loop.run()
        except Exception:
            pass
        time.sleep(min(30, delay))
        delay = min(30, delay * 2)

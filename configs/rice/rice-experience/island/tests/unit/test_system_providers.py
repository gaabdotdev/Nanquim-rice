#!/usr/bin/env python3
"""Providers e ações de sistema da Fase 03, com respostas simuladas do Core.

Nenhuma ação real é enviada ao sistema nestes testes.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PLATFORM = Path(__file__).resolve().parents[2] / "integrations" / "platform"
sys.path.insert(0, str(PLATFORM))

import activity_provider  # noqa: E402
import connectivity_provider  # noqa: E402
import core_queries  # noqa: E402
import system_actions  # noqa: E402
import system_provider  # noqa: E402
import system_state  # noqa: E402


def responder(responses):
    def call(method, params=None, timeout=5):
        if method not in responses:
            return None
        value = responses[method]
        if isinstance(value, Exception):
            raise value
        return value
    return call


class QueryTests(unittest.TestCase):
    def test_core_unavailable(self):
        result = core_queries.query(lambda *a, **k: None, "network.status")
        self.assertFalse(result["available"])

    def test_core_error(self):
        result = core_queries.query(lambda *a, **k: {"error": {"code": -1, "message": "falhou"}}, "network.status")
        self.assertFalse(result["ok"])

    def test_core_exception(self):
        def call(*args, **kwargs):
            raise OSError("socket")
        result = core_queries.query(call, "network.status")
        self.assertFalse(result["available"])


class ConnectivityTests(unittest.TestCase):
    def test_missing_wifi_and_bluetooth(self):
        call = responder({
            "network.status": {"ok": True, "data": {"state": "connected", "connectivity": "full"}},
            "network.wifi.status": {"ok": True, "data": {"hardware": "missing", "interfaces": []}},
            "network.ethernet.status": {"ok": True, "data": [{"device": "enp8s0", "state": "connected", "connection": "Wired connection 1", "speed_mbps": 1000, "ipv4": ["192.168.1.91/24"], "ipv4_method": "dhcp"}]},
            "devices.bluetooth.status": {"ok": True, "data": {"available": False, "adapters": []}},
        })
        state = connectivity_provider.read(call)
        self.assertFalse(state["wifi"]["hardwarePresent"])
        self.assertFalse(state["wifi"]["canToggle"])
        self.assertEqual(state["ethernet"]["interfaces"][0]["device"], "enp8s0")
        self.assertFalse(state["bluetooth"]["adapterPresent"])
        self.assertEqual(connectivity_provider.summary(state), "Ethernet · Wired connection 1")

    def test_core_down_marks_unavailable(self):
        state = connectivity_provider.read(lambda *a, **k: None)
        self.assertFalse(state["available"])

    def test_protected_network_without_profile_cannot_connect(self):
        call = responder({
            "network.status": {"ok": True, "data": {"state": "connected"}},
            "network.wifi.status": {"ok": True, "data": {"hardware": "present", "radio": "enabled", "interfaces": [{"device": "wlan0", "state": "disconnected"}]}},
            "network.wifi.signal": {"ok": True, "data": {}},
            "network.wifi.scan": {"ok": True, "data": {"networks": [
                {"ssid": "Salva", "security": "WPA2", "signal": 70},
                {"ssid": "Protegida", "security": "WPA2", "signal": 50},
                {"ssid": "Aberta", "security": "--", "signal": 40},
            ]}},
            "network.wifi.profiles": {"ok": True, "data": [{"name": "Salva"}]},
            "network.ethernet.status": {"ok": True, "data": []},
            "devices.bluetooth.status": {"ok": True, "data": {"available": False, "adapters": []}},
        })
        networks = {item["ssid"]: item for item in connectivity_provider.read(call)["wifi"]["networks"]}
        self.assertTrue(networks["Salva"]["canConnect"])
        self.assertFalse(networks["Protegida"]["canConnect"])
        self.assertTrue(networks["Aberta"]["canConnect"])
        self.assertNotIn("password", json.dumps(networks))

    def test_bluetooth_discovery_and_pairing_not_offered(self):
        call = responder({
            "network.status": {"ok": True, "data": {"state": "connected"}},
            "network.wifi.status": {"ok": True, "data": {"hardware": "missing"}},
            "network.ethernet.status": {"ok": True, "data": []},
            "devices.bluetooth.status": {"ok": True, "data": {"available": True, "adapters": [{"powered": True}]}},
            "devices.bluetooth.devices": {"ok": True, "data": {"devices": [
                {"address": "AA:BB:CC:DD:EE:FF", "name": "Fone", "connected": True, "paired": True},
                {"address": "inválido", "name": "Ignorado"},
            ]}},
        })
        bluetooth = connectivity_provider.read(call)["bluetooth"]
        self.assertTrue(bluetooth["adapterPresent"])
        self.assertFalse(bluetooth["canDiscover"])
        self.assertFalse(bluetooth["canPair"])
        self.assertEqual(len(bluetooth["devices"]), 1)


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def call(self, method, params=None, timeout=5):
        self.calls.append((method, params))
        return {"ok": True, "message": "ok"}

    def test_unknown_action_rejected(self):
        result = system_actions.execute(self.call, "shell.exec", {"command": "rm"}, True, False)
        self.assertFalse(result["ok"])
        self.assertEqual(self.calls, [])

    def test_confirmation_required(self):
        result = system_actions.execute(self.call, "power.profile", {"profile": "balanced"}, False, False)
        self.assertFalse(result["ok"])
        self.assertTrue(result.get("confirmationRequired"))
        self.assertEqual(self.calls, [])

    def test_confirmed_profile(self):
        result = system_actions.execute(self.call, "power.profile", {"profile": "balanced"}, True, False)
        self.assertTrue(result["ok"])
        self.assertEqual(self.calls[0][0], "power.set")
        self.assertEqual(self.calls[0][1]["options"], {"yes": True})

    def test_simulation_refuses(self):
        result = system_actions.execute(self.call, "audio.volume", {"value": 10}, False, True)
        self.assertFalse(result["ok"])
        self.assertEqual(self.calls, [])

    def test_invalid_volume(self):
        for value in (150, -1, "abc", True):
            result = system_actions.execute(self.call, "audio.volume", {"value": value}, False, False)
            self.assertFalse(result["ok"], value)
        self.assertEqual(self.calls, [])

    def test_volume(self):
        system_actions.execute(self.call, "audio.volume", {"value": 30}, False, False)
        self.assertEqual(self.calls, [("audio.volume", {"value": "30%"})])

    def test_microphone_mute(self):
        system_actions.execute(self.call, "audio.microphone-mute", {"state": "toggle"}, False, False)
        self.assertEqual(self.calls, [("audio.mute", {"state": "toggle", "source": True})])

    def test_unsaved_wifi_rejected(self):
        result = system_actions.execute(self.call, "wifi.connect", {"ssid": "Protegida", "saved": False}, False, False)
        self.assertFalse(result["ok"])
        self.assertEqual(self.calls, [])

    def test_invalid_bluetooth_address(self):
        result = system_actions.execute(self.call, "bluetooth.connect", {"address": "; rm -rf /"}, False, False)
        self.assertFalse(result["ok"])
        self.assertEqual(self.calls, [])

    def test_invalid_device_id(self):
        result = system_actions.execute(self.call, "audio.output", {"id": "54; reboot"}, False, False)
        self.assertFalse(result["ok"])

    def test_core_unavailable(self):
        result = system_actions.execute(lambda *a, **k: None, "audio.mute", {"state": "toggle"}, False, False)
        self.assertFalse(result["ok"])
        self.assertIn("indisponível", result["message"])

    def test_invalid_brightness(self):
        result = system_actions.execute(self.call, "brightness.set", {"value": 150}, False, False)
        self.assertFalse(result["ok"])


class ProviderFailureTests(unittest.TestCase):
    def test_power_without_battery(self):
        call = responder({
            "power.status": {"ok": True, "data": {"battery_present": False}},
            "power.battery": {"ok": True, "data": {"present": False}},
            "power.profiles": {"ok": True, "data": {"active": "balanced", "profiles": ["performance", "balanced"]}},
        })
        state = system_provider.read_power(call)
        self.assertFalse(state["battery"]["present"])

    def test_power_core_unavailable(self):
        state = system_provider.read_power(lambda *a, **k: None)
        self.assertFalse(state.get("available", False) and state.get("profiles", {}).get("available", False))

    def test_notification_history_hidden_when_private(self):
        call = responder({"notifications.history": {"ok": True, "data": {"lines": ["1\tRICE\tSegredo\tcorpo"]}}})
        state = activity_provider.read_notifications(call, True)
        self.assertTrue(state["hidden"])
        self.assertEqual(state["history"], [])

    def test_activity_without_core(self):
        state = activity_provider.read(lambda *a, **k: None, False)
        self.assertFalse(state["jobs"]["available"])
        self.assertFalse(state["downloads"]["available"])
        self.assertFalse(state["agents"]["available"])

    def test_section_failure_isolated(self):
        sent = []
        state = system_state.SystemState(lambda *a, **k: None, sent.append, lambda *a, **k: None)
        original = state._read

        def broken(section):
            if section == "power":
                raise RuntimeError("falha")
            return original(section)

        state._read = lambda section: system_state.SystemState._read(state, section) if section != "power" else (_ for _ in ()).throw(RuntimeError("falha"))
        try:
            state._publish("power")
        except RuntimeError:
            self.fail("a falha de um provider interrompeu a publicação")
        state._publish("connectivity")
        sections = {item["section"]: item["state"] for item in sent if item.get("kind") == "system-state"}
        self.assertFalse(sections["power"]["available"])
        self.assertIn("connectivity", sections)
        state.worker = None


if __name__ == "__main__":
    unittest.main()

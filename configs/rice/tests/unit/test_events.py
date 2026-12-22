"""Contrato, duplicação e armazenamento dos eventos."""

import json
import socket
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))

from helpers import IsolatedEnvironment  # noqa: E402


class EventTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        import os

        self.previous = {key: os.environ.get(key) for key in self.environment.env()}
        os.environ.update(self.environment.env())
        from rice_core.events import bus, schema

        self.bus_module = bus
        self.schema = schema

    def tearDown(self):
        import os

        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.environment.cleanup()

    def test_invalid_names_are_rejected(self):
        for name in ("workspace", "Workspace.Changed", "workspace..changed", "workspace.changed; rm"):
            with self.assertRaises(self.schema.InvalidEvent):
                self.schema.make_event(name, "teste")

    def test_payload_must_be_object(self):
        event = self.schema.make_event("workspace.changed", "teste", {"id": 2})
        event["payload"] = ["lista"]
        with self.assertRaises(self.schema.InvalidEvent):
            self.schema.validate(event)

    def test_publish_writes_jsonl_and_suppresses_duplicates(self):
        bus = self.bus_module.EventBus()
        first = bus.publish("workspace.changed", "hyprland", {"workspace": "2"})
        duplicate = bus.publish("workspace.changed", "hyprland", {"workspace": "2"})
        self.assertIsNotNone(first)
        self.assertIsNone(duplicate)
        self.assertEqual(bus.duplicates, 1)
        lines = self.bus_module.events_file().read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["name"], "workspace.changed")
        self.assertEqual(oct(self.bus_module.events_file().stat().st_mode & 0o777), "0o600")

    def test_unix_socket_distribution_and_permissions(self):
        bus = self.bus_module.EventBus()
        bus.start_server()
        try:
            path = self.bus_module.socket_file()
            self.assertEqual(oct(path.stat().st_mode & 0o777), "0o600")
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.connect(str(path))
            client.settimeout(3)
            time.sleep(0.7)
            bus.publish("media.playback.paused", "mpris", {"player": "teste"})
            received = client.recv(65536).decode()
            client.close()
            self.assertEqual(json.loads(received.splitlines()[0])["name"], "media.playback.paused")
            with self.assertRaises(RuntimeError):
                self.bus_module.EventBus().start_server()
        finally:
            bus.close()
        self.assertFalse(self.bus_module.socket_file().exists())

    def test_hyprland_event_mapping(self):
        from rice_core.events.adapters.hyprland import parse_line

        self.assertEqual(parse_line("workspacev2>>3,3")[0], "workspace.changed")
        self.assertEqual(parse_line("workspacev2>>3,3")[1]["name"], "3")
        self.assertEqual(parse_line("activewindow>>kitty,rice")[0], "window.focus.changed")
        self.assertEqual(parse_line("focusedmon>>HDMI-A-1,1")[0], "monitor.changed")
        self.assertEqual(parse_line("openwindow>>abc,1,kitty,titulo")[0], "window.opened")
        self.assertIsNone(parse_line("evento-desconhecido>>x"))
        self.assertIsNone(parse_line("sem separador"))


if __name__ == "__main__":
    unittest.main()

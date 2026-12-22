"""Clientes sem interface gráfica consumindo os contratos reais do RICE Core."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CLIENT = REPO / "tests/integration/clients/rice_client.py"
sys.path.insert(0, str(REPO / "core"))

from rice_core.events.schema import KNOWN_EVENTS, make_event  # noqa: E402


def run_client(*args: str, env: dict | None = None, timeout: float = 60) -> tuple[int, object]:
    completed = subprocess.run(
        [sys.executable, str(CLIENT), *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        check=False,
    )
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        payload = {"stdout": completed.stdout, "stderr": completed.stderr}
    return completed.returncode, payload


class VisualClientTests(unittest.TestCase):
    def test_json_clients_consume_core_contracts(self):
        code, results = run_client("all", "--timeout", "20", "--duration", "0.3", "--reconnects", "0")
        self.assertIsInstance(results, list, results)
        by_name = {item["query"]: item for item in results}
        for name in ("system", "network", "workspaces", "services", "modules", "terminal", "audio", "events", "stored-events"):
            self.assertEqual(by_name[name]["status"], "PASS", by_name[name])
        for name in ("media", "notifications", "monitors", "windows"):
            self.assertIn(by_name[name]["status"], {"PASS"}, by_name[name])
        self.assertIn(by_name["event-socket"]["status"], {"PASS", "NOT_AVAILABLE"})
        self.assertNotEqual(code, 1, results)

    def test_socket_client_receives_events_and_reconnects(self):
        with tempfile.TemporaryDirectory(prefix="rice-events-client-") as temporary:
            runtime = Path(temporary)
            directory = runtime / "rice"
            directory.mkdir(mode=0o700)
            path = directory / "events.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(path))
            os.chmod(path, 0o600)
            server.listen(4)
            event = make_event("workspace.changed", "test-client", {"workspace": "2"})

            def serve():
                for _ in range(2):
                    connection, _ = server.accept()
                    connection.sendall((json.dumps(event) + "\n").encode())
                    time.sleep(0.1)
                    connection.close()

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            env = os.environ.copy()
            env["XDG_RUNTIME_DIR"] = str(runtime)
            code, result = run_client("event-socket", "--timeout", "2", "--duration", "1", "--reconnects", "1", env=env)
            thread.join(timeout=3)
            server.close()
            self.assertEqual(code, 0, result)
            self.assertEqual(result["status"], "PASS", result)
            self.assertEqual(result["received"], 2)
            self.assertEqual(result["names"], ["workspace.changed"])
            self.assertTrue(all(item.get("socket_mode") == "0o600" for item in result["attempts"]))

    def test_socket_absence_and_timeout_are_reported(self):
        with tempfile.TemporaryDirectory(prefix="rice-events-absent-") as temporary:
            env = os.environ.copy()
            env["XDG_RUNTIME_DIR"] = temporary
            code, result = run_client("event-socket", "--timeout", "0.5", "--duration", "0.2", "--reconnects", "1", env=env)
            self.assertEqual(code, 0, result)
            self.assertEqual(result["status"], "NOT_AVAILABLE")
            self.assertEqual(len(result["attempts"]), 2)

        with tempfile.TemporaryDirectory(prefix="rice-events-silent-") as temporary:
            directory = Path(temporary) / "rice"
            directory.mkdir()
            path = directory / "events.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(path))
            server.listen(1)
            env = os.environ.copy()
            env["XDG_RUNTIME_DIR"] = temporary
            started = time.monotonic()
            code, result = run_client("event-socket", "--timeout", "2", "--duration", "0.4", "--reconnects", "0", env=env)
            elapsed = time.monotonic() - started
            server.close()
            self.assertEqual(code, 0, result)
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["received"], 0)
            self.assertTrue(result["attempts"][0]["read_timeout"])
            self.assertLess(elapsed, 5)

    def test_command_timeout_is_reported(self):
        code, result = run_client("system", "--timeout", "0.001")
        self.assertEqual(result["status"], "TIMEOUT", result)
        self.assertEqual(code, 0)

    def test_documented_event_names_are_known_by_schema(self):
        for name in (
            "workspace.changed",
            "network.connected",
            "network.disconnected",
            "media.track.changed",
            "media.playback.paused",
            "battery.low",
            "system.service.failed",
            "notification.received",
        ):
            self.assertIn(name, KNOWN_EVENTS)


if __name__ == "__main__":
    unittest.main()

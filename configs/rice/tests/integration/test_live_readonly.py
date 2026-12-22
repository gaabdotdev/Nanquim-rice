"""Integração somente leitura com os serviços da sessão atual.

Nenhum teste altera conexões, perfis de energia, firewall ou configurações.
"""

import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import run_json  # noqa: E402


class LiveReadOnlyTests(unittest.TestCase):
    def test_hyprland_ipc(self):
        if not shutil.which("hyprctl"):
            self.skipTest("hyprctl ausente")
        code, payload = run_json("workspace", "list")
        if code == 3:
            self.skipTest("IPC do Hyprland indisponível")
        self.assertEqual(code, 0)
        self.assertIn("workspaces", payload["data"])

    def test_hyprland_repository_config(self):
        code, payload = run_json("hyprland", "validate")
        self.assertEqual(code, 0, payload)

    def test_networkmanager_status(self):
        if not shutil.which("nmcli"):
            self.skipTest("nmcli ausente")
        code, payload = run_json("network", "status")
        self.assertEqual(code, 0)
        self.assertIn("devices", payload["data"])

    def test_ethernet_status(self):
        code, payload = run_json("network", "ethernet", "status")
        self.assertIn(code, (0, 3))

    def test_mpris_players(self):
        code, payload = run_json("media", "players")
        self.assertIn(code, (0, 3))

    def test_systemd_services(self):
        code, payload = run_json("services", "status")
        self.assertEqual(code, 0)
        self.assertIn("user_services", payload["data"])

    def test_dbus_and_portals(self):
        code, payload = run_json("services", "portals")
        self.assertEqual(code, 0)

    def test_xdg_defaults(self):
        code, payload = run_json("defaults", "status")
        self.assertEqual(code, 0)
        self.assertIn("categories", payload["data"])

    def test_kitty_terminal(self):
        code, _ = run_json("terminal", "status")
        self.assertEqual(code, 0)

    def test_health(self):
        code, payload = run_json("health")
        self.assertEqual(code, 0)
        self.assertIn("cpu", payload["data"])

    def test_security_audit_is_read_only(self):
        code, payload = run_json("security", "audit")
        self.assertEqual(code, 0)
        self.assertIn("recommendations", payload["data"])

    def test_doctor_json(self):
        code, payload = run_json("doctor")
        self.assertIn(code, (0, 1))
        self.assertIn("summary", payload["data"])


if __name__ == "__main__":
    unittest.main()

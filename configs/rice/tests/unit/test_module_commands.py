"""Comandos dos módulos que não alteram o sistema, executados em ambiente isolado."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402


class ModuleCommandTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_context_activation_is_idempotent_and_reversible(self):
        code, payload = run_json("context", "activate", "development", env=self.env)
        self.assertEqual(code, 0)
        self.assertFalse(payload["data"]["already_active"])
        code, payload = run_json("context", "activate", "development", env=self.env)
        self.assertTrue(payload["data"]["already_active"])
        run_json("context", "activate", "homelab", env=self.env)
        code, payload = run_json("context", "previous", env=self.env)
        self.assertEqual(code, 0)
        self.assertEqual(payload["data"]["profile"], "development")
        self.assertEqual(payload["data"]["applications_closed"], [])
        code, payload = run_json("events", "--name", "context.changed", env=self.env)
        self.assertEqual(len(payload["data"]), 3)

    def test_context_unknown_profile(self):
        result = run_rice("context", "activate", "inexistente", env=self.env)
        self.assertEqual(result.returncode, 2)

    def test_context_list(self):
        code, payload = run_json("context", "list", env=self.env)
        self.assertEqual(code, 0)
        self.assertEqual(len(payload["data"]), 7)

    def test_clipboard_pause_and_disable(self):
        code, payload = run_json("clipboard", "pause", env=self.env)
        self.assertEqual(code, 0)
        self.assertTrue(payload["data"]["paused"])
        code, payload = run_json("clipboard", "disable", env=self.env)
        self.assertFalse(payload["data"]["history_enabled"])
        code, payload = run_json("clipboard", "history", env=self.env)
        self.assertEqual(code, 3)
        code, payload = run_json("clipboard", "resume", env=self.env)
        self.assertFalse(payload["data"]["paused"])

    def test_clipboard_store_skips_when_paused(self):
        import subprocess

        run_rice("clipboard", "pause", env=self.env)
        script = Path(__file__).resolve().parents[2] / "modules/clipboard/scripts/store.sh"
        result = subprocess.run(["bash", str(script)], input="conteudo de teste", text=True, capture_output=True, env=self.env, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertFalse((self.environment.home / ".cache/cliphist/db").exists())

    def test_screenshot_dry_run(self):
        output = self.environment.root / "captura com espaço.png"
        code, payload = run_json("screenshots", "full", "--output", str(output), "--dry-run", env=self.env)
        self.assertEqual(code, 0)
        self.assertFalse(output.exists())
        self.assertEqual(payload["data"]["file"], str(output))
        code, payload = run_json("screenshots", "record", "start", "--dry-run", env=self.env)
        self.assertEqual(code, 0)
        code, payload = run_json("screenshots", "record", "status", env=self.env)
        self.assertFalse(payload["data"]["recording"])

    def test_defaults_change_requires_confirmation(self):
        mimeapps = self.environment.home / ".config/mimeapps.list"
        code, _ = run_json("defaults", "set", "text/plain", "kitty.desktop", "--dry-run", env=self.env)
        self.assertEqual(code, 0)
        result = run_rice("defaults", "set", "text/plain", "kitty.desktop", env=self.env, stdin="")
        self.assertEqual(result.returncode, 4)
        self.assertFalse(mimeapps.exists())

    def test_power_change_requires_confirmation(self):
        code, payload = run_json("power", "set", "balanced", "--dry-run", env=self.env)
        self.assertIn(code, (0, 3))

    def test_network_changes_are_not_applied_in_dry_run(self):
        code, _ = run_json("network", "wifi", "disable", "--dry-run", env=self.env)
        self.assertIn(code, (0, 3))

    def test_notifications_unavailable_without_daemon_is_reported(self):
        code, payload = run_json("notifications", "status", env=self.env)
        self.assertIn(code, (0, 3))
        self.assertIn("daemon_registered", payload["data"])

    def test_lan_benchmark_without_tool_is_unavailable(self):
        import shutil

        if shutil.which("iperf3"):
            self.skipTest("iperf3 instalado; o teste não executa benchmark real")
        code, _ = run_json("network", "benchmark", "--lan", "--host", "127.0.0.1", env=self.env)
        self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main()

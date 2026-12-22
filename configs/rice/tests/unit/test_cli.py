"""CLI central: ajuda, versão, opções globais e códigos de saída."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402
from rice_core.cli.parser import extract_global  # noqa: E402


class CliTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_help(self):
        result = run_rice("--help", env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for command in ("doctor", "install", "network", "media", "workspace", "terminal", "context"):
            self.assertIn(command, result.stdout)

    def test_version(self):
        result = run_rice("--version", env=self.env)
        self.assertEqual(result.returncode, 0)
        self.assertRegex(result.stdout.strip(), r"^rice \d+\.\d+\.\d+$")

    def test_unknown_command_is_usage_error(self):
        result = run_rice("comando-inexistente", env=self.env)
        self.assertEqual(result.returncode, 2)

    def test_json_envelope(self):
        code, payload = run_json("status", env=self.env)
        self.assertEqual(code, 0)
        self.assertEqual(set(payload) >= {"ok", "command", "exit_code", "message", "data"}, True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["exit_code"], 0)

    def test_global_options_in_any_position(self):
        options, rest = extract_global(["network", "--json", "status", "--timeout", "5", "--dry-run"])
        self.assertTrue(options["json"])
        self.assertTrue(options["dry_run"])
        self.assertEqual(options["timeout"], 5)
        self.assertEqual(rest, ["network", "status"])

    def test_invalid_timeout(self):
        result = run_rice("status", "--timeout", "0", env=self.env)
        self.assertEqual(result.returncode, 2)
        result = run_rice("status", "--timeout", "abc", env=self.env)
        self.assertEqual(result.returncode, 2)

    def test_path_with_spaces_in_doctor_output(self):
        target = self.environment.root / "relatório com espaços" / "doctor.json"
        result = run_rice("doctor", "--module", "core", "--output", str(target), env=self.env)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        self.assertTrue(target.is_file())
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertIn("checks", data)
        allowed = {"OK", "WARNING", "ERROR", "NOT_AVAILABLE", "NOT_TESTED"}
        self.assertTrue(all(item["status"] in allowed for item in data["checks"]))

    def test_unknown_doctor_module(self):
        code, payload = run_json("doctor", "--module", "inexistente", env=self.env)
        self.assertEqual(code, 1)
        self.assertEqual(payload["data"]["checks"][0]["status"], "ERROR")

    def test_modules_list(self):
        code, payload = run_json("modules", "list", env=self.env)
        self.assertEqual(code, 0)
        names = {item["name"] for item in payload["data"]}
        expected = {
            "terminal", "hyprland", "system-services", "network", "media", "system-health", "power",
            "security", "clipboard", "screenshots", "devices", "notifications", "context-manager",
            "application-defaults",
        }
        self.assertEqual(expected - names, set())
        self.assertTrue(all(not item["errors"] for item in payload["data"]))


if __name__ == "__main__":
    unittest.main()

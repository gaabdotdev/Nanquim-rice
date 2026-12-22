"""Perfis operacionais do Context Manager."""

import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PROFILES = ROOT / "modules" / "context-manager" / "config"


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_profiles_are_individual_files(self):
        for name in ("general", "development", "ai-lab", "homelab", "media", "presentation", "battery-saver"):
            path = PROFILES / f"{name}.yaml"
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict, name)
            self.assertEqual(data.get("name", name), name)

    def test_activation_does_not_close_applications(self):
        code, payload = run_json("context", "activate", "ai-lab", env=self.env)
        self.assertEqual(code, 0)
        self.assertEqual(payload["data"]["applications_closed"], [])
        code, payload = run_json("context", "status", env=self.env)
        self.assertEqual(payload["data"]["current"], "ai-lab")

    def test_show_profile(self):
        code, payload = run_json("context", "show", "homelab", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("homelab", str(payload["data"]))

    def test_previous_without_history(self):
        result = run_rice("context", "previous", env=self.env)
        self.assertNotEqual(result.returncode, 0)

    def test_power_setting_is_not_applied_without_flag(self):
        code, payload = run_json("context", "activate", "battery-saver", env=self.env)
        self.assertEqual(code, 0)
        applied = payload["data"].get("applied", {})
        self.assertNotEqual(str(applied.get("power_profile", "")).lower(), "power-saver")


if __name__ == "__main__":
    unittest.main()

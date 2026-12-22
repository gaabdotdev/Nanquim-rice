"""Aplicativos padrão consultados pelo XDG, sem alterar associações."""

import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class ApplicationDefaultsTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_categories_are_declared(self):
        data = yaml.safe_load((ROOT / "modules/application-defaults/config/categories.yaml").read_text(encoding="utf-8"))
        text = str(data)
        for category in ("browser", "editor", "pdf", "images", "media", "terminal"):
            self.assertIn(category, text)

    def test_status_lists_categories(self):
        code, payload = run_json("defaults", "status", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("browser", payload["data"]["categories"])
        self.assertIn("terminal", payload["data"]["categories"])

    def test_get_mime(self):
        code, payload = run_json("defaults", "get", "text/plain", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("text/plain", str(payload["data"]))

    def test_invalid_desktop_file_is_rejected(self):
        result = run_rice("defaults", "set", "text/plain", "../fora.desktop", "--yes", env=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.environment.home / ".config" / "mimeapps.list").exists())

    def test_terminal_query(self):
        code, payload = run_json("defaults", "terminal", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("file", payload["data"])
        self.assertIn("entries", payload["data"])


if __name__ == "__main__":
    unittest.main()

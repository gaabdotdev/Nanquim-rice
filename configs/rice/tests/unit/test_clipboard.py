"""Histórico da área de transferência em ambiente isolado."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / "modules" / "clipboard" / "scripts" / "store.sh"


class ClipboardTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def store(self, text: str) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", str(STORE)], input=text, text=True, capture_output=True, env=self.env, timeout=10)

    def test_status_reports_tools(self):
        code, payload = run_json("clipboard", "status", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("history_enabled", payload["data"])
        self.assertFalse(payload["data"]["external_delivery"])

    def test_disabled_history_does_not_store(self):
        code, _ = run_json("clipboard", "disable", env=self.env)
        self.assertEqual(code, 0)
        result = self.store("conteudo que nao deve ser guardado")
        self.assertEqual(result.returncode, 0)
        self.assertFalse((self.environment.home / ".cache" / "cliphist" / "db").exists())

    def test_history_hides_content_by_default(self):
        if not (Path("/usr/bin/cliphist").exists()):
            self.skipTest("cliphist não instalado")
        self.store("segredo de teste do historico")
        code, payload = run_json("clipboard", "history", env=self.env)
        self.assertIn(code, (0, 3))
        self.assertNotIn("segredo de teste do historico", str(payload))

    def test_clear_requires_confirmation(self):
        result = run_rice("clipboard", "clear", env=self.env, stdin="")
        self.assertIn(result.returncode, (3, 4))

    def test_store_script_is_executable(self):
        self.assertTrue(os.access(STORE, os.X_OK))


if __name__ == "__main__":
    unittest.main()

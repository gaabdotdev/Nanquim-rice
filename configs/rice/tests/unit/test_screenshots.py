"""Capturas e gravação: validação de argumentos e de arquivos, sem capturar a tela."""

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402

_spec = importlib.util.spec_from_file_location("rice_screenshots_commands", ROOT / "modules" / "screenshots" / "python" / "commands.py")
screenshots = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(screenshots)


class ScreenshotTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_invalid_geometry_is_usage_error(self):
        result = run_rice("screenshots", "region", "--geometry", "abc", "--dry-run", env=self.env)
        self.assertEqual(result.returncode, 2)

    def test_recording_dry_run_uses_continuous_frames(self):
        output = self.environment.root / "pasta com espaço" / "video.mp4"
        code, payload = run_json("screenshots", "record", "start", "--output", str(output), "--dry-run", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("--no-damage", payload["data"]["command"])
        self.assertEqual(payload["data"]["file"], str(output))
        self.assertFalse(output.exists())

    def test_stop_without_recording_is_unavailable(self):
        result = run_rice("screenshots", "record", "stop", env=self.env)
        self.assertEqual(result.returncode, 3)

    def test_missing_output_is_an_error(self):
        result = screenshots.recording_result(self.environment.root / "ausente.mp4")
        self.assertEqual(result.code, 1)
        self.assertFalse(result.data["exists"])

    def test_invalid_video_is_an_error(self):
        path = self.environment.root / "invalido.mp4"
        path.write_bytes(b"isto nao e um video")
        result = screenshots.recording_result(path)
        self.assertEqual(result.code, 1)
        self.assertFalse(result.data["playable"])

    def test_finished_recording_without_file_is_reported(self):
        state = self.environment.runtime / "rice"
        state.mkdir(parents=True)
        missing = self.environment.root / "nao-gerado.mp4"
        (state / "recording.json").write_text(json.dumps({"pid": 99999999, "file": str(missing)}), encoding="utf-8")
        code, payload = run_json("screenshots", "record", "stop", env=self.env)
        self.assertEqual(code, 1)
        self.assertFalse(payload["data"]["exists"])


if __name__ == "__main__":
    unittest.main()

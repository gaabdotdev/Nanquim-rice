"""Configuração modular do Hyprland no repositório."""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "modules/hyprland/config"


class HyprlandConfigTests(unittest.TestCase):
    def sources(self) -> str:
        return "\n".join(path.read_text(encoding="utf-8") for path in sorted(CONFIG.rglob("*.lua")))

    def test_entry_requires_existing_modules(self):
        entry = (CONFIG / "hyprland.lua").read_text(encoding="utf-8")
        modules = re.findall(r'require\("([^"]+)"\)', entry)
        self.assertGreater(len(modules), 10)
        for module in modules:
            self.assertTrue((CONFIG / (module.replace(".", "/") + ".lua")).is_file(), module)

    @unittest.skipUnless(shutil.which("Hyprland"), "Hyprland não instalado")
    def test_hyprland_accepts_configuration(self):
        result = subprocess.run(["Hyprland", "--verify-config", "-c", str(CONFIG / "hyprland.lua")], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("config ok", result.stdout)

    def test_required_bindings(self):
        text = self.sources()
        required = [
            'mainMod .. " + Return"',
            'mainMod .. " + Q"',
            'mainMod .. " + F"',
            'mainMod .. " + V"',
            'mainMod .. " + TAB"',
            'mainMod .. " + SHIFT + TAB"',
            'mainMod .. " + M"',
            '"PRINT"',
            '"CTRL + ALT + L"',
            'workspace = "special:rice"',
        ]
        for binding in required:
            self.assertIn(binding, text)
        for key in "HJKL":
            self.assertIn(f'mainMod .. " + {key}"', text)
            self.assertIn(f'mainMod .. " + SHIFT + {key}"', text)
        self.assertIn("for i = 1, 9 do", text)

    def test_reserved_shortcuts_are_unassigned(self):
        text = "\n".join(
            line for line in self.sources().splitlines() if not line.strip().startswith("--")
        )
        self.assertNotRegex(text, r'hl\.bind\(mainMod \.\. " \+ R"')
        self.assertNotRegex(text, r'hl\.bind\(mainMod \.\. " \+ SPACE"')
        self.assertNotRegex(text, r'hl\.bind\(mainMod \.\. " \+ SHIFT \+ SPACE"')

    def test_no_visual_settings(self):
        text = self.sources()
        for key in ("decoration", "animations", "blur", "shadow", "rounding", "gaps_in", "gaps_out", "col.active_border"):
            self.assertNotRegex(text, rf"(?m)^\s*{re.escape(key)}\s*=")

    def test_monitor_configuration_does_not_fix_resolution(self):
        text = "\n".join(
            line for line in (CONFIG / "monitors/detection.lua").read_text(encoding="utf-8").splitlines()
            if not line.strip().startswith("--")
        )
        self.assertNotRegex(text, r"\d{3,4}x\d{3,4}@")
        self.assertIn('mode = "preferred"', text)


if __name__ == "__main__":
    unittest.main()

"""Deployment, backup, conflitos, integridade e restauração em diretório temporário."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()
        self.hypr = self.environment.home / ".config" / "hypr"
        self.hypr.mkdir(parents=True)
        self.entry = self.hypr / "hyprland.lua"
        self.original = "-- configuração anterior\n"
        self.entry.write_text(self.original, encoding="utf-8")

    def tearDown(self):
        self.environment.cleanup()

    def test_dry_run_changes_nothing(self):
        code, payload = run_json("install", "--dry-run", env=self.env)
        self.assertEqual(code, 0)
        self.assertTrue(payload["data"]["dry_run"])
        self.assertEqual(self.entry.read_text(encoding="utf-8"), self.original)
        self.assertFalse(self.entry.is_symlink())
        self.assertFalse((self.environment.home / ".local/bin/rice").exists())

    def test_conflict_blocks_installation(self):
        result = run_rice("install", "hyprland", env=self.env)
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertEqual(self.entry.read_text(encoding="utf-8"), self.original)
        self.assertFalse((self.hypr / "input" / "keyboard.lua").exists())

    def test_replace_requires_confirmation_without_yes(self):
        result = run_rice("install", "hyprland", "--replace-conflicts", env=self.env, stdin="")
        self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
        self.assertEqual(self.entry.read_text(encoding="utf-8"), self.original)

    def test_install_backup_idempotence_and_restore(self):
        result = run_rice("install", "hyprland", "--replace-conflicts", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.entry.is_symlink())
        target = Path(os.readlink(self.entry))
        self.assertTrue(str(target).startswith(str(Path(__file__).resolve().parents[2])))

        code, payload = run_json("backup", "--list", env=self.env)
        self.assertEqual(code, 0)
        self.assertTrue(payload["data"])

        code, payload = run_json("install", "hyprland", env=self.env)
        self.assertEqual(code, 0)
        self.assertTrue(all(item["action"] == "unchanged" for item in payload["data"]["plan"]))

        code, payload = run_json("deployment", "verify", "hyprland", env=self.env)
        self.assertEqual(code, 0)
        self.assertTrue(all(item["status"] == "OK" for item in payload["data"]))

        result = run_rice("deployment", "uninstall", "hyprland", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.entry.is_symlink())
        self.assertEqual(self.entry.read_text(encoding="utf-8"), self.original)
        self.assertFalse((self.hypr / "input" / "keyboard.lua").exists())

    def test_external_change_and_broken_link_detection(self):
        run_rice("install", "hyprland", "--replace-conflicts", "--yes", env=self.env)
        keyboard = self.hypr / "input" / "keyboard.lua"
        keyboard.unlink()
        keyboard.write_text("-- alteração externa\n", encoding="utf-8")
        mouse = self.hypr / "input" / "mouse.lua"
        mouse.unlink()
        mouse.symlink_to("/caminho/que/nao/existe")

        code, payload = run_json("deployment", "verify", "hyprland", env=self.env)
        self.assertEqual(code, 1)
        states = {item["destination"]: item["status"] for item in payload["data"]}
        self.assertEqual(states[str(keyboard)], "WARNING")
        self.assertEqual(states[str(mouse)], "ERROR")

        result = run_rice("deployment", "uninstall", "hyprland", "--yes", env=self.env)
        self.assertEqual(result.returncode, 5)
        self.assertEqual(keyboard.read_text(encoding="utf-8"), "-- alteração externa\n")
        self.assertTrue(mouse.is_symlink())
        self.assertEqual(os.readlink(mouse), "/caminho/que/nao/existe")

    def test_uninstall_removes_empty_directories_created_by_install(self):
        result = run_rice("install", "hyprland", "--replace-conflicts", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.hypr / "keybindings").is_dir())
        preexisting = self.hypr / "modules"
        preexisting.mkdir()

        result = run_rice("deployment", "uninstall", "hyprland", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.hypr / "keybindings").exists())
        self.assertFalse((self.hypr / "input").exists())
        self.assertTrue(preexisting.is_dir())
        self.assertEqual(self.entry.read_text(encoding="utf-8"), self.original)

    def test_modules_without_deployment_files_can_be_installed(self):
        for module in ("network", "health", "power", "security", "devices", "context-manager"):
            for operation in ("install", "update"):
                with self.subTest(module=module, operation=operation):
                    code, payload = run_json(operation, module, "--dry-run", env=self.env)
                    self.assertEqual(code, 0, payload)
                    self.assertEqual(payload["data"]["errors"], [])
                    self.assertEqual(payload["data"]["deployment_files"], 0)
                    self.assertIn("não declara arquivos de deployment", payload["data"]["note"])
                    self.assertIn("nenhum arquivo precisa ser instalado", payload["message"])
        manifest = self.environment.home / ".local/state/rice/deployment/manifest.json"
        result = run_rice("install", "power", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(manifest.exists())

    def test_unknown_module_installation_fails(self):
        result = run_rice("install", "modulo-inexistente", "--dry-run", env=self.env)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Módulo desconhecido", result.stdout + result.stderr)

    def test_core_command_link(self):
        result = run_rice("install", "core", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        link = self.environment.home / ".local/bin/rice"
        self.assertTrue(link.is_symlink())


if __name__ == "__main__":
    unittest.main()

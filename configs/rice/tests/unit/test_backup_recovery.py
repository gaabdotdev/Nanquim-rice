"""Backup consistente, restauração isolada e rollback de deployment."""

import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402


def digest(path: Path) -> str:
    if path.is_symlink():
        return hashlib.sha256(os.readlink(path).encode()).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(root: Path) -> dict:
    result = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        if relative.startswith((".local/state/rice/backups", ".local/state/rice/logs", ".local/state/rice/platform", ".local/state/rice/mock", ".cache")):
            continue
        if path.name.endswith(".log"):
            continue
        info = path.lstat()
        if path.is_symlink():
            result[relative] = ("symlink", os.readlink(path))
        elif path.is_dir():
            result[relative] = ("directory", oct(info.st_mode & 0o7777))
        elif path.is_file():
            result[relative] = ("file", digest(path), oct(info.st_mode & 0o7777), info.st_uid, info.st_gid)
    return result


class BackupRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()
        self.home = self.environment.home
        self.hypr = self.home / ".config/hypr"
        (self.hypr / "modules").mkdir(parents=True)
        self.entry = self.hypr / "hyprland.lua"
        self.entry.write_text('-- original\nrequire("modules.keybinds")\n', encoding="utf-8")
        self.entry.chmod(0o640)
        (self.hypr / "modules/keybinds.lua").write_text("-- atalhos\n", encoding="utf-8")
        kitty = self.home / ".config/kitty"
        kitty.mkdir()
        (kitty / "kitty.conf").write_text("font_size 12\n", encoding="utf-8")
        (kitty / "valid-link").symlink_to(kitty / "kitty.conf")
        (kitty / "broken-link").symlink_to("/destino/inexistente")
        pulse = self.home / ".config/pulse"
        pulse.mkdir()
        (pulse / "cookie").write_text("cookie-secreto\n", encoding="utf-8")
        ssh = self.home / ".ssh"
        ssh.mkdir(mode=0o700)
        (ssh / "config").write_text("Host example\n", encoding="utf-8")
        (ssh / "id_ed25519").write_text("chave-privada\n", encoding="utf-8")
        zsh = self.home / ".config/zsh"
        zsh.mkdir()
        (zsh / "zhistory").write_text(": 1:0;comando-do-historico\n", encoding="utf-8")

    def tearDown(self):
        self.environment.cleanup()

    def create_backup(self) -> tuple[str, Path]:
        code, payload = run_json("backup", "--label", "teste", env=self.env)
        self.assertEqual(code, 0, payload)
        backup = Path(payload["data"]["backup"])
        return backup.name, backup

    def test_backup_manifest_integrity_permissions_and_exclusions(self):
        backup_id, backup = self.create_backup()
        manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["format_version"], 2)
        self.assertEqual(manifest["id"], backup_id)
        self.assertEqual(manifest["status"], "complete")
        self.assertTrue(manifest["created_at"])
        self.assertTrue((backup / "SHA256SUMS").is_file())
        self.assertTrue((backup / "report.json").is_file())
        self.assertEqual(backup.stat().st_mode & 0o777, 0o700)
        self.assertEqual((backup / "manifest.json").stat().st_mode & 0o777, 0o600)
        ignored = {item["path"] for item in manifest["ignored"]}
        self.assertIn(str(self.home / ".config/pulse/cookie"), ignored)
        self.assertIn(str(self.home / ".config/zsh/zhistory"), ignored)
        included = set(manifest["included"])
        self.assertIn(str(self.entry), included)
        self.assertIn(str(self.home / ".config/kitty/kitty.conf"), included)
        self.assertIn(str(self.home / ".ssh/config"), included)
        copied = []
        for path in backup.rglob("*"):
            if path.is_file() and not path.is_symlink():
                text = path.read_text(encoding="utf-8", errors="ignore")
                if "cookie-secreto" in text or "chave-privada" in text or "comando-do-historico" in text:
                    copied.append(str(path))
            if path.name == "id_ed25519":
                copied.append(str(path))
        self.assertEqual(copied, [])
        code, payload = run_json("backup", "--verify", backup_id, env=self.env)
        self.assertEqual(code, 0, payload)
        self.assertTrue(payload["data"]["ok"])

    def test_restore_recovers_content_permissions_and_symlinks(self):
        backup_id, _backup = self.create_backup()
        original = snapshot(self.home)
        self.entry.write_text("-- modificado\n", encoding="utf-8")
        self.entry.chmod(0o777)
        (self.hypr / "modules/keybinds.lua").unlink()
        link = self.home / ".config/kitty/valid-link"
        link.unlink()
        link.symlink_to("/outro/destino")
        (self.home / ".config/kitty/broken-link").unlink()
        (self.home / ".config/kitty/criado-depois.conf").write_text("novo\n", encoding="utf-8")

        code, payload = run_json("restore", backup_id, "--yes", env=self.env)
        self.assertEqual(code, 0, payload)
        self.assertEqual(snapshot(self.home), original)
        self.assertEqual(os.readlink(self.home / ".config/kitty/broken-link"), "/destino/inexistente")
        self.assertEqual((self.home / ".config/pulse/cookie").read_text(encoding="utf-8"), "cookie-secreto\n")
        self.assertEqual((self.home / ".ssh/id_ed25519").read_text(encoding="utf-8"), "chave-privada\n")
        displaced = [Path(item["saved_as"]) for item in payload["data"]["displaced"]]
        self.assertTrue(any(path.name.endswith("criado-depois.conf") and path.read_text(encoding="utf-8") == "novo\n" for path in displaced))
        safety = Path(payload["data"]["safety_backup"])
        code, verification = run_json("backup", "--verify", safety.name, env=self.env)
        self.assertEqual(code, 0, verification)

    def test_restore_of_older_backup_preserves_history_and_restores_other_files(self):
        backup_id, backup = self.create_backup()
        history = self.home / ".config/zsh/zhistory"
        stored = backup / "files" / "legacy-zhistory"
        stored.write_text(": 1:0;historico-antigo\n", encoding="utf-8")
        manifest_path = backup / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["items"].append({
            "type": "file",
            "original": str(history),
            "stored": "files/legacy-zhistory",
            "mode": "0o644",
            "stored_sha256": digest(stored),
        })
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        from rice_core.backup import manager
        manager.finalize(backup)

        history.write_text(": 2:0;historico-atual\n", encoding="utf-8")
        self.entry.write_text("-- modificado\n", encoding="utf-8")
        code, payload = run_json("restore", backup_id, "--yes", env=self.env)
        self.assertEqual(code, 0, payload)
        self.assertEqual(history.read_text(encoding="utf-8"), ": 2:0;historico-atual\n")
        self.assertEqual(self.entry.read_text(encoding="utf-8"), '-- original\nrequire("modules.keybinds")\n')
        self.assertEqual([item["path"] for item in payload["data"]["skipped_sensitive"]], [str(history)])

    def test_corrupted_and_incomplete_backups_are_refused(self):
        backup_id, backup = self.create_backup()
        stored = next(path for path in (backup / "files").rglob("hyprland.lua") if path.is_file())
        stored.write_text("adulterado\n", encoding="utf-8")
        before = snapshot(self.home)
        code, payload = run_json("restore", backup_id, "--yes", env=self.env)
        self.assertEqual(code, 1, payload)
        self.assertIn("integridade", payload["message"])
        self.assertEqual(snapshot(self.home), before)

        incomplete_id, incomplete = self.create_backup()
        manifest_path = incomplete / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["status"] = "in_progress"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        code, payload = run_json("restore", incomplete_id, "--yes", env=self.env)
        self.assertEqual(code, 1, payload)
        self.assertEqual(snapshot(self.home), before)

    def test_invalid_configuration_is_detected_and_snapshot_restores_it(self):
        backup_id, _backup = self.create_backup()
        original = digest(self.entry)
        self.entry.write_text('require("modules.inexistente")\n', encoding="utf-8")
        code, payload = run_json("config", "validate", env=self.env)
        self.assertEqual(code, 1, payload)
        self.assertTrue(any("configuração ativa" in problem for problem in payload["data"]["problems"]))

        self.entry.write_text("this is not lua ((((\n", encoding="utf-8")
        code, payload = run_json("config", "validate", env=self.env)
        self.assertEqual(code, 1, payload)

        code, payload = run_json("restore", backup_id, "--yes", env=self.env)
        self.assertEqual(code, 0, payload)
        self.assertEqual(digest(self.entry), original)
        code, payload = run_json("config", "validate", env=self.env)
        self.assertEqual(code, 0, payload)

    def test_deployment_creates_environment_backup_and_interrupted_state_rolls_back(self):
        original = digest(self.entry)
        result = run_rice("install", "hyprland", "--replace-conflicts", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.entry.is_symlink())
        manifest_path = self.home / ".local/state/rice/deployment/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        environment_backup = Path(manifest["environment_backup"])
        code, verification = run_json("backup", "--verify", environment_backup.name, env=self.env)
        self.assertEqual(code, 0, verification)

        for entry in manifest["entries"]:
            if entry["destination"] == str(self.entry):
                entry["state"] = "pending"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        code, payload = run_json("deployment", "verify", "hyprland", env=self.env)
        self.assertEqual(code, 1, payload)
        self.assertTrue(any("interrompido" in row["detail"] for row in payload["data"]))

        result = run_rice("deployment", "uninstall", "hyprland", "--yes", env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.entry.is_symlink())
        self.assertEqual(digest(self.entry), original)
        self.assertEqual(self.entry.stat().st_mode & 0o777, 0o640)

    def test_deployment_inventory_lists_external_conflict(self):
        code, payload = run_json("deployment", "verify", env=self.env)
        self.assertEqual(code, 5, payload)
        conflicts = [row for row in payload["data"] if row["status"] == "CONFLICT"]
        self.assertEqual([row["destination"] for row in conflicts], [str(self.entry)])
        self.assertEqual(conflicts[0]["owner"], "external")


if __name__ == "__main__":
    unittest.main()

"""Segredos, caminhos, links simbólicos e entradas inválidas."""

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / "core"))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402
from rice_core.security.paths import UnsafePath, check_destination, source_inside_repo  # noqa: E402
from rice_core.security.redaction import redact, redact_data  # noqa: E402


class SecurityTests(unittest.TestCase):
    def test_redaction_hides_credentials(self):
        samples = {
            "Authorization: Bearer abcdef123456": "abcdef123456",
            "access_token=abc123secret": "abc123secret",
            "password: minha-senha": "minha-senha",
            "https://exemplo/?code=codigo-oauth": "codigo-oauth",
            "client_secret = valor-secreto": "valor-secreto",
        }
        for text, secret in samples.items():
            self.assertNotIn(secret, redact(text), text)

    def test_redaction_keeps_status_text(self):
        self.assertEqual(redact("Secret Service para tokens: disponível"), "Secret Service para tokens: disponível")
        data = redact_data({"secret_service": "disponível", "access_token": "abc", "enabled": False})
        self.assertEqual(data["secret_service"], "disponível")
        self.assertEqual(data["access_token"], "[REDACTED]")

    def test_destination_outside_user_directories_is_rejected(self):
        for destination in ("/etc/rice.conf", "/usr/local/etc/rice.conf", "/etc/ssh/sshd_config"):
            with self.assertRaises(UnsafePath):
                check_destination(Path(destination))

    def test_source_outside_repository_is_rejected(self):
        with self.assertRaises(UnsafePath):
            source_inside_repo(Path("/etc/passwd"))

    def test_parent_symlink_cannot_escape_destination(self):
        environment = IsolatedEnvironment()
        previous = os.environ.get("HOME"), os.environ.get("XDG_CONFIG_HOME")
        try:
            os.environ["HOME"] = str(environment.home)
            os.environ["XDG_CONFIG_HOME"] = str(environment.home / ".config")
            outside = environment.root / "fora"
            outside.mkdir()
            link = environment.home / ".config" / "escape"
            link.symlink_to(outside)
            with self.assertRaises(UnsafePath):
                check_destination(link / "arquivo.conf")
        finally:
            for key, value in zip(("HOME", "XDG_CONFIG_HOME"), previous):
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            environment.cleanup()

    def test_invalid_bluetooth_address(self):
        code, _ = run_json("devices", "bluetooth", "connect", "endereco;rm")
        self.assertIn(code, (2, 3))

    def test_invalid_mime_and_desktop(self):
        code, _ = run_json("defaults", "set", "text/plain;id", "kitty.desktop", "--dry-run")
        self.assertEqual(code, 2)
        code, _ = run_json("defaults", "set", "text/plain", "../../etc/passwd", "--dry-run")
        self.assertEqual(code, 2)

    def test_invalid_workspace(self):
        code, _ = run_json("workspace", "switch", "1; reboot")
        self.assertEqual(code, 2)

    def test_invalid_screenshot_geometry(self):
        code, _ = run_json("screenshots", "region", "--geometry", "0,0 10x10; touch /tmp/x", "--dry-run")
        self.assertEqual(code, 2)

    def test_wifi_connect_has_no_password_option(self):
        result = run_rice("network", "wifi", "connect", "--help")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("--password", result.stdout)

    def test_repository_has_no_token_files(self):
        forbidden = []
        for path in ROOT.rglob("*"):
            if path.is_file() and path.name in {"token.json", "tokens.json", ".env", "credentials.json"}:
                forbidden.append(str(path))
        self.assertEqual(forbidden, [])

    def test_private_state_directory(self):
        environment = IsolatedEnvironment()
        try:
            run_rice("logs", env=environment.env())
            run_rice("context", "activate", "general", env=environment.env())
            state = environment.home / ".local/state/rice"
            self.assertTrue(state.is_dir())
            self.assertEqual(state.stat().st_mode & 0o077, 0)
        finally:
            environment.cleanup()


if __name__ == "__main__":
    unittest.main()

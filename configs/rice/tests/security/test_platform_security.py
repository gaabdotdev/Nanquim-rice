"""Controles de segurança da API local, do socket e da persistência."""

import json
import os
import socket
import stat
import subprocess
import sys
import time
import unittest

from tests.platform_support import PlatformEnvironment, REPO  # noqa: E402

from rice_sdk import RiceClient, RiceError  # noqa: E402


def raw_request(path, payload: bytes) -> dict:
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(10)
    connection.connect(str(path))
    connection.sendall(payload)
    line = connection.makefile("rb").readline()
    connection.close()
    return json.loads(line)


class PlatformSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = PlatformEnvironment()
        cls.daemon = cls.environment.start_daemon()

    @classmethod
    def tearDownClass(cls):
        cls.daemon.terminate()
        cls.daemon.wait(timeout=10)
        cls.environment.stop_all()
        cls.environment.cleanup()

    def test_socket_permissions(self):
        path = self.environment.socket()
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        self.assertTrue(stat.S_ISSOCK(path.stat().st_mode))

    def test_daemon_runs_as_current_user(self):
        with RiceClient(self.environment.socket()) as client:
            status = client.call("daemon.status")
        self.assertEqual(status["uid"], os.getuid())
        self.assertNotEqual(status["uid"], 0)

    def test_no_tcp_listener(self):
        with RiceClient(self.environment.socket()) as client:
            pid = client.call("daemon.status")["pid"]
        inodes = set()
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                target = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if target.startswith("socket:["):
                inodes.add(target[8:-1])
        for table in ("/proc/net/tcp", "/proc/net/tcp6"):
            for line in open(table).read().splitlines()[1:]:
                fields = line.split()
                self.assertNotIn(fields[9], inodes, f"o daemon possui socket TCP: {line}")

    def test_database_and_log_permissions(self):
        with RiceClient(self.environment.socket()) as client:
            client.execute("install", options={"dry_run": True})
            database = client.call("daemon.status")["database"]
        self.assertEqual(stat.S_IMODE(os.stat(database).st_mode), 0o600)

    def test_oversized_message_rejected(self):
        payload = b'{"jsonrpc":"2.0","id":1,"method":"rpc.ping","params":{"x":"' + b"a" * (1024 * 1024 + 10) + b'"}}\n'
        response = raw_request(self.environment.socket(), payload)
        self.assertEqual(response["error"]["data"]["code"], "INVALID_REQUEST")

    def test_invalid_json(self):
        response = raw_request(self.environment.socket(), b"{invalid\n")
        self.assertEqual(response["error"]["code"], -32700)

    def test_unknown_method(self):
        with RiceClient(self.environment.socket()) as client:
            with self.assertRaises(RiceError) as caught:
                client.call("shell.exec", {"command": "id"})
        self.assertEqual(caught.exception.code, "NOT_FOUND")

    def test_arbitrary_shell_is_not_available(self):
        with RiceClient(self.environment.socket()) as client:
            for arguments in (["remote", "run", "touch", "/tmp/rice-should-not-exist"], ["quick-access", "run", "--", "id"]):
                with self.assertRaises(RiceError) as caught:
                    client.execute("terminal", {"terminal_args": arguments})
                self.assertEqual(caught.exception.code, "FORBIDDEN")
            with self.assertRaises(RiceError):
                client.submit_job("sh", {"command": "id"})
            with self.assertRaises(RiceError):
                client.call("operation.execute", {"operation": "network.status", "arguments": {"argv": "id"}})

    def test_capability_enforcement(self):
        with RiceClient(self.environment.socket(), capabilities=["media.read"]) as client:
            client.execute("media.status")
            with self.assertRaises(RiceError) as caught:
                client.execute("network.status")
            self.assertEqual(caught.exception.code, "FORBIDDEN")
            with self.assertRaises(RiceError) as caught:
                client.call("jobs.submit", {"type": "diagnostics.doctor"})
            self.assertEqual(caught.exception.code, "FORBIDDEN")

    def test_confirmation_required(self):
        with RiceClient(self.environment.socket()) as client:
            with self.assertRaises(RiceError) as caught:
                client.execute("clipboard.clear")
            self.assertEqual(caught.exception.code, "CONFIRMATION_REQUIRED")

    def test_policy_denies_capability(self):
        policy = self.environment.home / ".config" / "rice" / "platform.yaml"
        policy.parent.mkdir(parents=True, exist_ok=True)
        policy.write_text("capabilities:\n  deny:\n    - deployment.read\n", encoding="utf-8")
        environment = PlatformEnvironment()
        try:
            target = environment.home / ".config" / "rice" / "platform.yaml"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("capabilities:\n  deny:\n    - deployment.read\n", encoding="utf-8")
            process = environment.start_daemon()
            with RiceClient(environment.socket()) as client:
                with self.assertRaises(RiceError) as caught:
                    client.execute("deployment.status")
                self.assertEqual(caught.exception.code, "FORBIDDEN")
            process.terminate()
            process.wait(timeout=10)
        finally:
            environment.stop_all()
            environment.cleanup()
            policy.unlink()

    def test_path_traversal(self):
        with RiceClient(self.environment.socket()) as client:
            with self.assertRaises(RiceError) as caught:
                client.call("workflows.get", {"name": "../../../etc/passwd"})
            self.assertIn(caught.exception.code, {"INVALID_ARGUMENT", "NOT_FOUND"})
            with self.assertRaises(RiceError):
                client.call("jobs.get", {"id": "../../etc/passwd"})
            result = client.invoke(["backup", "--verify", "../../etc"])
            self.assertNotEqual(result["exit_code"], 0)

    def test_command_injection_argument_is_literal(self):
        marker = self.environment.root / "injection-marker"
        with RiceClient(self.environment.socket()) as client:
            client.execute("network.ping", {"target": f"127.0.0.1; touch {marker}"}, timeout=30)
        self.assertFalse(marker.exists())

    def test_symlink_socket_path_is_refused(self):
        environment = PlatformEnvironment()
        try:
            directory = environment.runtime / "rice"
            directory.mkdir(mode=0o700)
            victim = environment.root / "victim"
            victim.write_text("preservado", encoding="utf-8")
            (directory / "rice.sock").symlink_to(victim)
            completed = subprocess.run([sys.executable, str(REPO / "rice-daemon")], env=environment.env(),
                                       capture_output=True, text=True, timeout=15)
            self.assertEqual(completed.returncode, 1)
            self.assertIn("link simbólico", completed.stderr)
            self.assertEqual(victim.read_text(encoding="utf-8"), "preservado")
        finally:
            environment.cleanup()

    def test_errors_do_not_expose_stack_traces(self):
        response = raw_request(self.environment.socket(), b'{"jsonrpc":"2.0","id":1,"method":"jobs.get","params":{"id":5}}\n')
        text = json.dumps(response)
        self.assertNotIn("Traceback", text)
        self.assertNotIn(".py", text)

    def test_rate_limit(self):
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.settimeout(20)
        connection.connect(str(self.environment.socket()))
        batch = json.dumps([{"jsonrpc": "2.0", "id": index, "method": "rpc.ping"} for index in range(50)]).encode() + b"\n"
        for _ in range(6):
            connection.sendall(batch)
        reader = connection.makefile("rb")
        limited = False
        deadline = time.monotonic() + 15
        received = 0
        while received < 300 and time.monotonic() < deadline:
            line = reader.readline()
            if not line:
                break
            messages = json.loads(line)
            for message in messages if isinstance(messages, list) else [messages]:
                received += 1
                if message.get("error", {}).get("data", {}).get("code") == "RATE_LIMITED":
                    limited = True
        connection.close()
        self.assertTrue(limited)

    def test_batch_limit(self):
        batch = json.dumps([{"jsonrpc": "2.0", "id": index, "method": "rpc.ping"} for index in range(51)]).encode() + b"\n"
        response = raw_request(self.environment.socket(), batch)
        self.assertEqual(response["error"]["code"], -32600)

    def test_mock_methods_absent_from_system_daemon(self):
        with RiceClient(self.environment.socket()) as client:
            with self.assertRaises(RiceError) as caught:
                client.call("mock.emit", {"name": "battery.low"})
        self.assertEqual(caught.exception.code, "NOT_FOUND")

    def test_audit_does_not_store_secrets(self):
        from rice_core.security.redaction import redact

        self.assertNotIn("abc123", redact("password=abc123"))


if __name__ == "__main__":
    unittest.main()

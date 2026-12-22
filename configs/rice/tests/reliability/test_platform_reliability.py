"""Recuperação após falhas: reinício, jobs interrompidos, banco indisponível e encerramento."""

import json
import os
import signal
import sqlite3
import time
import unittest

from tests.platform_support import PlatformEnvironment, run_json  # noqa: E402

from rice_sdk import RiceClient  # noqa: E402


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.environment = PlatformEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.stop_all()
        self.environment.cleanup()

    def test_graceful_shutdown_removes_socket(self):
        process = self.environment.start_daemon()
        code, payload = run_json("daemon", "stop", env=self.env)
        self.assertEqual(code, 0)
        self.assertEqual(process.wait(timeout=10), 0)
        self.assertFalse(self.environment.socket().exists())
        self.assertFalse(self.environment.socket().with_suffix(".pid").exists())

    def test_shutdown_preserves_replacement_socket(self):
        import socket

        process = self.environment.start_daemon()
        path = self.environment.socket()
        original = path.stat().st_ino
        path.unlink()
        replacement = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            replacement.bind(str(path))
            replacement.listen(1)
            replacement_inode = path.stat().st_ino
            self.assertNotEqual(original, replacement_inode)
            self.assertEqual(process.wait(timeout=10), 0)
            self.assertTrue(path.is_socket())
            self.assertEqual(path.stat().st_ino, replacement_inode)
        finally:
            replacement.close()
            if path.exists():
                path.unlink()

    def test_restart_keeps_persisted_jobs(self):
        self.environment.start_daemon(mock=True)
        with RiceClient(self.environment.socket(mock=True)) as client:
            job = client.wait_job(client.submit_job("network.benchmark")["id"])
        code, _ = run_json("daemon", "restart", "--mock", env=self.env)
        self.assertEqual(code, 0)
        with RiceClient(self.environment.socket(mock=True)) as client:
            self.assertEqual(client.job(job["id"])["state"], "SUCCEEDED")

    def test_interrupted_job_is_marked_failed_after_restart(self):
        process = self.environment.start_daemon(mock=True)
        database = self.environment.home / ".local/state/rice/mock/rice-mock.db"
        process.send_signal(signal.SIGKILL)
        process.wait(timeout=5)
        connection = sqlite3.connect(database)
        connection.execute(
            "INSERT INTO jobs(id, type, module, state, progress, created_at) VALUES ('job_aaaaaaaaaaaaaaaa', 'network.benchmark', 'network', 'RUNNING', 0.4, '2026-12-20T00:00:00+00:00')"
        )
        connection.commit()
        connection.close()
        self.environment.start_daemon(mock=True)
        with RiceClient(self.environment.socket(mock=True)) as client:
            job = client.job("job_aaaaaaaaaaaaaaaa")
        self.assertEqual(job["state"], "FAILED")
        self.assertEqual(job["error"]["code"], "INTERRUPTED")

    def test_provider_failure_does_not_stop_other_modules(self):
        (self.environment.root / "empty-path").mkdir()
        previous = os.environ.get("PATH")
        os.environ["PATH"] = str(self.environment.root / "empty-path")
        try:
            process = self.environment.start_daemon()
        finally:
            if previous is not None:
                os.environ["PATH"] = previous
        with RiceClient(self.environment.socket()) as client:
            providers = client.call("providers.list")["domains"]
            self.assertFalse(providers["network"]["available"])
            self.assertTrue(providers["system"]["available"])
            result = client.execute("modules")
            self.assertEqual(result["exit_code"], 0)
            self.assertTrue(client.call("rpc.ping")["pong"])
            health = client.call("observability.health")
            statuses = {item["check"]: item["status"] for item in health["checks"]}
            self.assertEqual(statuses["provider.network"], "NOT_AVAILABLE")
        process.terminate()
        process.wait(timeout=5)

    def test_idle_timeout_stops_daemon(self):
        process = self.environment.start_daemon(extra=["--idle-timeout", "1"])
        self.assertEqual(process.wait(timeout=15), 0)
        self.assertFalse(self.environment.socket().exists())

    def test_duplicate_daemon_refused(self):
        import subprocess
        import sys
        from tests.platform_support import DAEMON

        self.environment.start_daemon()
        completed = subprocess.run([sys.executable, str(DAEMON)], env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("Já existe um daemon ativo", completed.stderr)

    def test_corrupt_database_recovers_on_start(self):
        database = self.environment.home / ".local/state/rice/platform/rice.db"
        database.parent.mkdir(parents=True, exist_ok=True)
        database.write_bytes(b"conteudo corrompido" * 500)
        self.environment.start_daemon()
        with RiceClient(self.environment.socket()) as client:
            status = client.call("persistence.status")
            backup = client.call("persistence.backup")
        self.assertTrue(status["ok"])
        self.assertIsNotNone(status["recovery"])
        self.assertEqual(backup["integrity"], "ok")
        self.assertTrue(list(database.parent.glob("rice.db.corrupt-*")))

    def test_event_replay_after_client_reconnect(self):
        self.environment.start_daemon(mock=True)
        with RiceClient(self.environment.socket(mock=True)) as client:
            first = client.mock_emit("network.connected")["event"]
            cursor = first["sequence"]
        with RiceClient(self.environment.socket(mock=True)) as client:
            client.mock_emit("network.disconnected")
        with RiceClient(self.environment.socket(mock=True)) as client:
            subscription = client.subscribe(["network."], since=cursor)
            self.assertGreaterEqual(subscription["replayed"], 1)
            events = list(client.stream_events(duration=1)) if False else [
                message["params"]["event"] for message in client.notifications(duration=1) if message.get("method") == "events.event"
            ]
        self.assertIn("network.disconnected", [event["name"] for event in events])

    def test_observability_trace_links_request(self):
        self.environment.start_daemon()
        with RiceClient(self.environment.socket()) as client:
            result = client.call("operation.execute", {"operation": "modules"}, correlation_id="cor_fluxo_teste")
            trace = client.call("observability.trace", {"id": result.get("correlation_id", "cor_fluxo_teste")})
        names = [span["name"] for span in trace["spans"]]
        self.assertIn("api.gateway", names)
        self.assertIn("application.use_case", names)
        self.assertIn("domain.module", names)
        self.assertIn("provider.adapter", names)
        self.assertEqual(json.dumps(result["ok"]), "true")
        self.assertTrue(os.path.exists(self.environment.socket()))


if __name__ == "__main__":
    unittest.main()

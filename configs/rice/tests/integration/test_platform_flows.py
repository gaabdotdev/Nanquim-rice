"""Fluxos integrados da plataforma: CLI, API, eventos, jobs, modo simulado, SDKs e recuperação."""

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

from tests.platform_support import PlatformEnvironment, REPO, run_json, run_rice  # noqa: E402

from rice_sdk import RiceClient, RiceError  # noqa: E402


class PlatformFlowTests(unittest.TestCase):
    def setUp(self):
        self.environment = PlatformEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.stop_all()
        self.environment.cleanup()

    def test_flow_a_cli_network_status_through_api(self):
        code, payload = run_json("network", "status", env=self.env)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["command"], "network status")
        self.assertIn("state", payload["data"])
        self.assertTrue(self.environment.socket().is_socket())
        status_code, status = run_json("daemon", "status", env=self.env)
        self.assertEqual(status_code, 0)
        self.assertTrue(status["data"]["running"])
        with RiceClient(self.environment.socket()) as client:
            history = client.call("observability.metrics")
            logs = client.call("observability.logs", {"lines": 200})["logs"]
        self.assertTrue(any(key.startswith("rpc_requests_total") for key in history["counters"]))
        self.assertTrue(any(item.get("operation") == "network.status" for item in logs), "a operação não passou pelo daemon")

    def test_flow_b_media_event_reaches_state_and_subscriber(self):
        self.environment.start_daemon(mock=True)
        received = []
        with RiceClient(self.environment.socket(mock=True)) as subscriber, RiceClient(self.environment.socket(mock=True)) as actor:
            subscriber.state("media", refresh=True)
            subscriber.subscribe(["media."])

            def listen():
                for event in subscriber.stream_events(duration=5):
                    received.append(event)
                    if event["name"] == "media.track.changed":
                        break

            thread = threading.Thread(target=listen)
            thread.start()
            time.sleep(0.3)
            result = actor.execute("media.next")
            self.assertEqual(result["exit_code"], 0)
            thread.join(timeout=6)
            self.assertTrue(any(event["name"] == "media.track.changed" for event in received), received)
            snapshot = subscriber.state("media")
            self.assertEqual(snapshot["mode"], "mock")
            self.assertEqual(snapshot["data"]["track"], "N: Rei de Unova")
            self.assertFalse(snapshot["stale"])

    def test_flow_c_async_benchmark_job(self):
        code, payload = run_json("dev", "mock", "start", env=self.env)
        self.assertEqual(code, 0, payload)
        mock_env = dict(self.env, RICE_MOCK="1")
        with RiceClient(self.environment.socket(mock=True)) as client:
            client.subscribe(["job."])
            code, submitted = run_json("jobs", "submit", "network.benchmark", env=mock_env)
            self.assertEqual(code, 0, submitted)
            job_id = submitted["data"]["id"]
            job = client.wait_job(job_id, timeout=30)
            self.assertEqual(job["state"], "SUCCEEDED")
            self.assertTrue(job["result"]["mock"])
            events = [event for event in client.events(limit=200) if event["payload"].get("job_id") == job_id]
            names = {event["name"] for event in events}
            self.assertTrue({"job.queued", "job.started", "job.progress", "job.succeeded"} <= names, names)
            persisted = client.call("events.persisted", {"name": "job."})["events"]
            self.assertTrue(any(event["payload"].get("job_id") == job_id for event in persisted))
        code, logs = run_json("jobs", "logs", job_id, env=mock_env)
        self.assertEqual(code, 0)
        self.assertTrue(logs["data"]["logs"])
        code, listing = run_json("jobs", "list", env=mock_env)
        self.assertTrue(any(job["id"] == job_id for job in listing["data"]))

    def test_flow_d_ui_sandbox_with_typescript_sdk(self):
        if shutil.which("node") is None:
            self.skipTest("Node.js indisponível")
        code, payload = run_json("dev", "mock", "start", env=self.env)
        self.assertEqual(code, 0, payload)
        env = dict(self.env)
        completed = subprocess.run(
            ["node", "--no-warnings", "--experimental-strip-types", str(REPO / "shared/sdk/examples/typescript/mock-events.ts")],
            env=env, capture_output=True, text=True, timeout=30, cwd=REPO,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        data = json.loads(completed.stdout)
        self.assertEqual(data["received"][0]["name"], "media.track.changed")
        self.assertEqual(data["media_state"]["mode"], "mock")
        status = subprocess.run(
            ["node", "--no-warnings", "--experimental-strip-types", str(REPO / "shared/sdk/examples/typescript/status.ts")],
            env=dict(env, RICE_MOCK="1"), capture_output=True, text=True, timeout=30, cwd=REPO,
        )
        self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
        self.assertEqual(json.loads(status.stdout)["mode"], "mock")

    def test_flow_e_deployment_backup_failure_and_rollback(self):
        home = self.environment.home
        config = home / ".config" / "hypr"
        config.mkdir(parents=True)
        target = config / "rice-flow-e.conf"
        target.write_text("conteudo original\n", encoding="utf-8")
        code, plan = run_json("install", "--dry-run", "--local", env=self.env)
        self.assertIn(code, {0, 1, 3}, plan)
        code, backup = run_json("backup", "--label", "flow-e", "--yes", "--local", env=self.env)
        self.assertEqual(code, 0, backup)
        backup_id = backup["data"]["id"]
        target.write_text("conteudo alterado por falha controlada\n", encoding="utf-8")
        code, verification = run_json("backup", "--verify", backup_id, "--local", env=self.env)
        self.assertEqual(code, 0, verification)
        code, restore = run_json("restore", backup_id, "--yes", "--force", "--local", env=self.env)
        self.assertEqual(code, 0, restore)
        self.assertEqual(target.read_text(encoding="utf-8"), "conteudo original\n")
        code, verification = run_json("backup", "--verify", backup_id, "--local", env=self.env)
        self.assertEqual(code, 0, verification)

    def test_python_sdk_examples(self):
        self.environment.start_daemon()
        self.environment.start_daemon(mock=True)
        examples = REPO / "shared" / "sdk" / "examples" / "python"
        status = subprocess.run([sys.executable, str(examples / "status.py")], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertEqual(json.loads(status.stdout)["mode"], "system")
        events = subprocess.run([sys.executable, str(examples / "events.py"), "--duration", "2", "--emit", "battery.low"],
                                env=dict(self.env, RICE_MOCK="1"), capture_output=True, text=True, timeout=30)
        self.assertEqual(events.returncode, 0, events.stderr)
        self.assertIn("battery.low", events.stdout)
        jobs = subprocess.run([sys.executable, str(examples / "jobs.py"), "--submit", "network.benchmark"],
                              env=dict(self.env, RICE_MOCK="1"), capture_output=True, text=True, timeout=60)
        self.assertEqual(jobs.returncode, 0, jobs.stderr)
        self.assertEqual(json.loads(jobs.stdout)["submitted"]["state"], "SUCCEEDED")

    def test_sdk_disconnect_and_errors(self):
        self.environment.start_daemon(mock=True)
        client = RiceClient(self.environment.socket(mock=True)).connect()
        self.assertTrue(client.connected)
        with self.assertRaises(RiceError) as caught:
            client.call("jobs.get", {"id": "job_0000000000000000"})
        self.assertEqual(caught.exception.code, "NOT_FOUND")
        client.disconnect()
        self.assertFalse(client.connected)
        missing = RiceClient(self.environment.root / "ausente.sock")
        with self.assertRaises(RiceError) as caught:
            missing.connect()
        self.assertEqual(caught.exception.code, "NOT_AVAILABLE")

    def test_workflows_cli(self):
        code, listing = run_json("workflow", "list", env=self.env)
        self.assertEqual(code, 0)
        self.assertTrue(all(item["valid"] for item in listing["data"]))
        code, executed = run_json("workflow", "execute", "system-audit", "--wait", env=self.env)
        self.assertIn(executed["data"]["state"], {"SUCCEEDED", "FAILED"}, executed)
        code, history = run_json("workflow", "history", env=self.env)
        self.assertTrue(any(run["workflow"] == "system-audit" for run in history["data"]["runs"]))

    def test_platform_cli_commands(self):
        for args in (("daemon", "status"), ("api", "status"), ("api", "capabilities"), ("api", "methods"), ("state",),
                     ("state", "network"), ("events", "list"), ("jobs", "list"), ("jobs", "types"), ("workflow", "list"),
                     ("observability", "status"), ("observability", "metrics"), ("observability", "logs"),
                     ("observability", "health"), ("operations",), ("palette", "--list"), ("dev", "mock", "status")):
            completed = run_rice(*args, "--json", env=self.env)
            self.assertIn(completed.returncode, {0, 1}, (args, completed.stdout, completed.stderr))
            payload = json.loads(completed.stdout)
            self.assertIn("exit_code", payload, args)
        code, _ = run_json("daemon", "stop", env=self.env)
        self.assertEqual(code, 0)
        self.assertFalse(self.environment.socket().exists())

    def test_mock_mode_does_not_change_real_state(self):
        run_json("dev", "mock", "start", env=self.env)
        mock_env = dict(self.env, RICE_MOCK="1")
        before = run_json("power", "status", "--local", env=self.env)[1].get("data")
        for args in (("network", "wifi", "disconnect", "--yes"), ("media", "next"), ("power", "set", "performance", "--yes"),
                     ("workspace", "switch", "3"), ("backup", "--yes"), ("clipboard", "clear", "--yes")):
            completed = run_rice(*args, "--json", env=mock_env)
            self.assertNotIn("nenhuma operação real foi executada", completed.stderr)
            payload = json.loads(completed.stdout)
            self.assertIn("exit_code", payload)
        after = run_json("power", "status", "--local", env=self.env)[1].get("data")
        self.assertEqual(before, after)
        backups = self.environment.home / ".local/state/rice/backups"
        self.assertFalse(backups.exists() and any(backups.iterdir()))
        mock_db = self.environment.home / ".local/state/rice/mock/rice-mock.db"
        self.assertTrue(mock_db.exists())
        real_db = self.environment.home / ".local/state/rice/platform/rice.db"
        self.assertNotEqual(mock_db, real_db)
        self.assertNotEqual(self.environment.socket(), self.environment.socket(mock=True))

    def test_mock_unavailable_does_not_fall_back(self):
        env = dict(self.env, RICE_MOCK="1", RICE_DAEMON_AUTOSTART="0")
        completed = run_rice("network", "wifi", "disconnect", "--yes", "--json", env=env)
        self.assertEqual(completed.returncode, 3)
        self.assertIn("nenhuma operação real foi executada", completed.stderr)

    def test_mock_scenarios_and_events(self):
        run_json("dev", "mock", "start", env=self.env)
        for name in ("network.connected", "network.disconnected", "media.track.changed", "battery.low", "system.service.failed"):
            code, payload = run_json("dev", "mock", "emit", name, env=self.env)
            self.assertEqual(code, 0, payload)
            self.assertEqual(payload["data"]["event"]["name"], name)
        for domain, scenario in (("network", "ethernet"), ("network", "high-latency"), ("network", "signal-change"),
                                 ("media", "paused"), ("media", "disconnected"), ("system", "battery-low"),
                                 ("system", "high-temperature"), ("desktop", "focus-changed"), ("services", "failed"),
                                 ("services", "stopped"), ("services", "restarting")):
            code, payload = run_json("dev", "mock", "scenario", domain, scenario, env=self.env)
            self.assertEqual(code, 0, (domain, scenario, payload))
        code, media = run_json("media", "status", env=dict(self.env, RICE_MOCK="1"))
        self.assertEqual(code, 3)
        code, events = run_json("dev", "mock", "events", env=self.env)
        names = {event["name"] for event in events["data"]["events"]}
        self.assertIn("system.service.failed", names)


class FailureFlowTests(unittest.TestCase):
    def setUp(self):
        self.environment = PlatformEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.stop_all()
        self.environment.cleanup()

    def test_daemon_unavailable_falls_back_to_local_execution(self):
        env = dict(self.env, RICE_DAEMON_AUTOSTART="0")
        code, payload = run_json("modules", "list", env=env)
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])

    def test_disconnected_socket_is_reported_by_sdk(self):
        process = self.environment.start_daemon()
        client = RiceClient(self.environment.socket()).connect()
        process.send_signal(signal.SIGKILL)
        process.wait(timeout=5)
        with self.assertRaises(RiceError) as caught:
            client.call("rpc.ping")
        self.assertEqual(caught.exception.code, "NOT_AVAILABLE")
        self.assertTrue(caught.exception.recoverable)

    def test_restart_after_crash_removes_stale_socket(self):
        process = self.environment.start_daemon()
        process.send_signal(signal.SIGKILL)
        process.wait(timeout=5)
        self.assertTrue(self.environment.socket().exists())
        code, payload = run_json("daemon", "start", env=self.env)
        self.assertEqual(code, 0, payload)
        self.assertTrue(payload["data"]["started"])
        code, status = run_json("network", "status", env=self.env)
        self.assertEqual(code, 0)

    def test_invalid_payloads(self):
        import socket

        self.environment.start_daemon()
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.connect(str(self.environment.socket()))
        reader = connection.makefile("rb")
        connection.sendall(b"isto nao e json\n")
        response = json.loads(reader.readline())
        self.assertEqual(response["error"]["code"], -32700)
        self.assertEqual(response["error"]["data"]["code"], "INVALID_REQUEST")
        connection.sendall(b'{"jsonrpc":"1.0","id":1,"method":"rpc.ping"}\n')
        response = json.loads(reader.readline())
        self.assertEqual(response["error"]["code"], -32600)
        connection.sendall(b"[]\n")
        response = json.loads(reader.readline())
        self.assertEqual(response["error"]["code"], -32600)
        connection.sendall(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "network.status", "params": {"arguments": {"x": 1}}}).encode() + b"\n")
        response = json.loads(reader.readline())
        self.assertEqual(response["error"]["data"]["code"], "INVALID_ARGUMENT")
        connection.sendall(b'{"jsonrpc":"2.0","id":3,"method":"rpc.ping"}\n')
        response = json.loads(reader.readline())
        self.assertTrue(response["result"]["pong"])
        connection.close()

    def test_client_disconnect_does_not_stop_daemon(self):
        import socket

        self.environment.start_daemon()
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.connect(str(self.environment.socket()))
        connection.sendall(b'{"jsonrpc":"2.0","id":1,"method":"events.sub')
        connection.close()
        with RiceClient(self.environment.socket()) as client:
            self.assertTrue(client.call("rpc.ping")["pong"])


if __name__ == "__main__":
    unittest.main()

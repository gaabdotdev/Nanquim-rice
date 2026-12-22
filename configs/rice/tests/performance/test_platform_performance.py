"""Mede o desempenho da plataforma e grava os valores observados.

Os resultados são impressos e, quando RICE_PERFORMANCE_OUTPUT aponta para um
arquivo, gravados em JSON. Não há metas arbitrárias: os testes verificam apenas
que as operações terminam e registram o baseline medido.
"""

import json
import os
import statistics
import subprocess
import sys
import time
import unittest
from pathlib import Path

from tests.platform_support import PlatformEnvironment, REPO, run_rice  # noqa: E402

from rice_sdk import RiceClient  # noqa: E402

RESULTS: dict[str, object] = {}


def summary(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    return {
        "samples": len(ordered),
        "min_ms": round(ordered[0], 3),
        "median_ms": round(statistics.median(ordered), 3),
        "p95_ms": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))], 3),
        "max_ms": round(ordered[-1], 3),
    }


def timed(function, count: int) -> list[float]:
    samples = []
    for _ in range(count):
        started = time.perf_counter()
        function()
        samples.append((time.perf_counter() - started) * 1000)
    return samples


class PerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = PlatformEnvironment()
        started = time.perf_counter()
        cls.daemon = cls.environment.start_daemon()
        RESULTS["daemon_startup_until_ping_ms"] = round((time.perf_counter() - started) * 1000, 3)
        cls.mock = cls.environment.start_daemon(mock=True)

    @classmethod
    def tearDownClass(cls):
        for process in (cls.daemon, cls.mock):
            process.terminate()
            process.wait(timeout=10)
        cls.environment.stop_all()
        output = os.environ.get("RICE_PERFORMANCE_OUTPUT")
        if output:
            Path(output).write_text(json.dumps(RESULTS, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("\nPERFORMANCE " + json.dumps(RESULTS, ensure_ascii=False))
        cls.environment.cleanup()

    def test_daemon_reported_startup(self):
        with RiceClient(self.environment.socket()) as client:
            RESULTS["daemon_reported_startup_ms"] = client.call("daemon.status")["startup_ms"]
        self.assertIsNotNone(RESULTS["daemon_reported_startup_ms"])

    def test_rpc_latency(self):
        with RiceClient(self.environment.socket()) as client:
            client.call("rpc.ping")
            RESULTS["rpc_ping"] = summary(timed(lambda: client.call("rpc.ping"), 200))
            RESULTS["rpc_network_status"] = summary(timed(lambda: client.call("network.status"), 10))
            RESULTS["rpc_modules_list"] = summary(timed(lambda: client.execute("modules"), 10))

    def test_state_query(self):
        with RiceClient(self.environment.socket()) as client:
            client.state("network", refresh=True)
            RESULTS["state_network_cached"] = summary(timed(lambda: client.state("network"), 50))
            RESULTS["state_network_refresh"] = summary(timed(lambda: client.state("network", refresh=True), 10))

    def test_event_dispatch(self):
        from rice_core.events.engine import EventEngine

        previous = os.environ.get("RICE_DATABASE")
        os.environ["RICE_DATABASE"] = str(self.environment.root / "events-perf.db")
        try:
            engine = EventEngine(persist=False)
            delivered = []
            engine.subscribe(callback=lambda message: delivered.append(message))
            samples = []
            for index in range(500):
                started = time.perf_counter()
                engine.publish("media.track.changed", "perf", {"index": index})
                samples.append((time.perf_counter() - started) * 1000)
            RESULTS["event_publish_with_subscriber"] = summary(samples)
            self.assertEqual(len(delivered), 500)
        finally:
            if previous is None:
                os.environ.pop("RICE_DATABASE", None)
            else:
                os.environ["RICE_DATABASE"] = previous

    def test_job_scheduling(self):
        with RiceClient(self.environment.socket(mock=True)) as client:
            RESULTS["job_submit_response"] = summary(timed(lambda: client.submit_job("health.report"), 5))
            started = time.perf_counter()
            job = client.submit_job("network.benchmark")
            client.wait_job(job["id"], interval=0.02)
            RESULTS["mock_benchmark_job_total_ms"] = round((time.perf_counter() - started) * 1000, 3)

    def test_sqlite_operations(self):
        from rice_core.persistence.database import Database

        database = Database(self.environment.root / "perf.db")
        database.connect()
        RESULTS["sqlite_preference_write"] = summary(timed(lambda: database.set_preference("k", time.time()), 200))
        RESULTS["sqlite_preference_read"] = summary(timed(lambda: database.get_preference("k"), 200))
        database.close()

    def test_cli_startup(self):
        env = self.environment.env()
        RESULTS["cli_version"] = summary(timed(lambda: run_rice("--version", env=env), 5))
        RESULTS["cli_modules_list_via_daemon"] = summary(timed(lambda: run_rice("modules", "list", "--json", env=env), 5))
        RESULTS["cli_modules_list_local"] = summary(timed(lambda: run_rice("modules", "list", "--json", "--local", env=env), 5))

    def test_idle_resources(self):
        with RiceClient(self.environment.socket()) as client:
            pid = client.call("daemon.status")["pid"]

        def cpu_ticks() -> int:
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            return int(fields[11]) + int(fields[12])

        before = cpu_ticks()
        started = time.monotonic()
        time.sleep(5)
        after = cpu_ticks()
        elapsed = time.monotonic() - started
        ticks = os.sysconf("SC_CLK_TCK")
        RESULTS["daemon_idle_cpu_percent"] = round((after - before) / ticks / elapsed * 100, 3)
        rss = None
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1])
        RESULTS["daemon_idle_rss_kib"] = rss
        with RiceClient(self.environment.socket(mock=True)) as client:
            mock_pid = client.call("daemon.status")["pid"]
        for line in Path(f"/proc/{mock_pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                RESULTS["mock_daemon_rss_kib"] = int(line.split()[1])

    def test_adapter_queries(self):
        with RiceClient(self.environment.socket()) as client:
            RESULTS["providers_health"] = summary(timed(lambda: client.call("providers.health"), 5))
            for method in ("media.status", "desktop.workspaces", "system.health", "power.status"):
                RESULTS[f"adapter_{method}"] = summary(timed(lambda method=method: client.call(method), 3))


if __name__ == "__main__":
    unittest.main()

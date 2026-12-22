"""State, Event, Job, Workflow, Provider, Persistence e Observability engines."""

import json
import os
import sqlite3
import threading
import time
import unittest
from pathlib import Path

from tests.platform_support import PlatformEnvironment, REPO  # noqa: E402

from rice_core.application.errors import PlatformError  # noqa: E402
from rice_core.events.engine import EventEngine  # noqa: E402
from rice_core.events.schema import InvalidEvent  # noqa: E402
from rice_core.jobs.engine import JobEngine, JobType  # noqa: E402
from rice_core.persistence.database import Database, close_all  # noqa: E402
from rice_core.providers.registry import CommandProvider, ProviderRegistry, system_providers  # noqa: E402
from rice_core.state.engine import CATEGORIES, StateEngine  # noqa: E402
from rice_core.workflows.engine import WorkflowEngine, validate_definition  # noqa: E402


class IsolatedCase(unittest.TestCase):
    def setUp(self):
        self.environment = PlatformEnvironment()
        self.previous = dict(os.environ)
        os.environ.update(self.environment.env())
        os.environ["RICE_DATABASE"] = str(self.environment.root / "platform.db")
        self.engines = []

    def tearDown(self):
        for engine in self.engines:
            engine.shutdown()
        close_all()
        os.environ.clear()
        os.environ.update(self.previous)
        self.environment.cleanup()


class StateEngineTests(IsolatedCase):
    def test_snapshot_fields_and_cache(self):
        calls = []

        def query(operation, arguments):
            calls.append(operation)
            return {"exit_code": 0, "data": {"value": len(calls)}}

        engine = StateEngine(query)
        first = engine.get("network")
        second = engine.get("network")
        for field in ("data", "source", "timestamp", "available", "age_seconds", "ttl_seconds", "refresh_state", "stale", "mode"):
            self.assertIn(field, first)
        self.assertEqual(len(calls), 1)
        self.assertEqual(second["refresh_state"], "cached")
        self.assertFalse(second["stale"])
        engine.get("network", refresh=True)
        self.assertEqual(len(calls), 2)

    def test_all_categories(self):
        engine = StateEngine(lambda operation, arguments: {"exit_code": 0, "data": operation})
        result = engine.get_all()
        self.assertEqual(set(result["categories"]), set(CATEGORIES))
        for category in ("system", "hardware", "network", "media", "desktop", "terminal", "power", "services", "security", "context"):
            self.assertIn(category, result["categories"])

    def test_expired_data_is_refreshed_and_failure_marks_stale(self):
        responses = [{"exit_code": 0, "data": {"v": 1}}, {"exit_code": 3, "data": None, "message": "indisponível"}]
        engine = StateEngine(lambda operation, arguments: responses.pop(0))
        engine.get("media")
        engine._entries["media"]["fetched_at"] -= CATEGORIES["media"]["ttl"] + 1
        snapshot = engine.get("media")
        self.assertFalse(snapshot["available"])
        self.assertTrue(snapshot["stale"])
        self.assertEqual(snapshot["data"], {"v": 1})

    def test_event_invalidates_category(self):
        calls = []
        engine = StateEngine(lambda operation, arguments: calls.append(operation) or {"exit_code": 0, "data": {}})
        engine.get("media")
        engine.on_event({"name": "media.track.changed"})
        self.assertTrue(engine.get("media", refresh=False)["stale"])
        engine.get("media")
        self.assertEqual(len(calls), 2)

    def test_exception_is_reported_as_unavailable(self):
        def query(operation, arguments):
            raise RuntimeError("provider parado")

        snapshot = StateEngine(query).get("desktop")
        self.assertFalse(snapshot["available"])
        self.assertEqual(snapshot["refresh_state"], "failed")
        self.assertTrue(snapshot["stale"])

    def test_polling_intervals_are_moderate(self):
        for name, spec in CATEGORIES.items():
            self.assertGreaterEqual(spec["ttl"], 2.0, name)


class EventEngineTests(IsolatedCase):
    def test_contract_and_sequence(self):
        engine = EventEngine()
        first = engine.publish("media.track.changed", "media", {"track": "a"})
        second = engine.publish("network.connected", "network", {"device": "wlan0"})
        for field in ("id", "sequence", "name", "schema_version", "occurred_at", "source", "correlation_id", "payload", "timestamp"):
            self.assertIn(field, first)
        self.assertEqual(second["sequence"], first["sequence"] + 1)

    def test_duplicate_id_and_content(self):
        engine = EventEngine()
        self.assertIsNotNone(engine.publish("media.track.changed", "media", {"track": "a"}, event_id="evt_same"))
        self.assertIsNone(engine.publish("media.playback.paused", "media", {}, event_id="evt_same"))
        self.assertIsNone(engine.publish("media.track.changed", "media", {"track": "a"}))
        self.assertEqual(engine.duplicates, 2)

    def test_malformed_event_rejected(self):
        engine = EventEngine()
        with self.assertRaises(InvalidEvent):
            engine.publish("INVALID NAME", "media", {})
        with self.assertRaises(InvalidEvent):
            engine.publish_event({"name": "media.track.changed", "source": "media", "timestamp": "x", "payload": []})
        self.assertEqual(engine.rejected, 2)

    def test_subscription_filter_and_order(self):
        engine = EventEngine()
        subscription = engine.subscribe(["media."])
        queue = engine.subscription(subscription["subscription_id"]).queue
        engine.publish("network.connected", "network", {})
        engine.publish("media.track.changed", "media", {"n": 1})
        time.sleep(0.3)
        engine.publish("media.playback.paused", "media", {"n": 2})
        received = [queue.get(timeout=1)["event"], queue.get(timeout=1)["event"]]
        self.assertEqual([event["name"] for event in received], ["media.track.changed", "media.playback.paused"])
        self.assertLess(received[0]["sequence"], received[1]["sequence"])
        self.assertTrue(queue.empty())
        self.assertTrue(engine.unsubscribe(subscription["subscription_id"]))
        self.assertFalse(engine.unsubscribe(subscription["subscription_id"]))

    def test_replay_after_reconnect(self):
        engine = EventEngine()
        first = engine.publish("network.connected", "network", {"n": 1})
        time.sleep(0.3)
        engine.publish("network.disconnected", "network", {"n": 2})
        subscription = engine.subscribe(["network."], since=first["sequence"])
        self.assertEqual(subscription["replayed"], 1)
        message = engine.subscription(subscription["subscription_id"]).queue.get(timeout=1)
        self.assertEqual(message["event"]["name"], "network.disconnected")
        self.assertTrue(message["replay"])

    def test_gap_when_cursor_is_ahead(self):
        engine = EventEngine()
        engine.publish("network.connected", "network", {})
        subscription = engine.subscribe(since=engine.sequence + 10)
        self.assertIsNotNone(subscription["gap"])

    def test_slow_subscriber_backpressure(self):
        engine = EventEngine()
        subscription = engine.subscribe(limit=4)
        queue = engine.subscription(subscription["subscription_id"]).queue
        for index in range(20):
            engine.publish("media.track.changed", "media", {"index": index})
        self.assertLessEqual(queue.qsize(), 4)
        messages = []
        while not queue.empty():
            messages.append(queue.get())
        self.assertTrue(any(message.get("type") == "gap" for message in messages))
        self.assertGreater(engine.subscription(subscription["subscription_id"]).dropped, 0)

    def test_selected_events_are_persisted(self):
        engine = EventEngine()
        engine.publish("battery.low", "power", {"percent": 5})
        engine.publish("media.playback.started", "media", {})
        names = [event["name"] for event in engine.persisted()]
        self.assertIn("battery.low", names)
        self.assertNotIn("media.playback.started", names)

    def test_sequence_survives_restart(self):
        engine = EventEngine()
        engine.publish("network.connected", "network", {})
        last = engine.sequence
        restarted = EventEngine()
        event = restarted.publish("network.disconnected", "network", {})
        self.assertGreater(event["sequence"], last)


class JobEngineTests(IsolatedCase):
    def make_engine(self, handler):
        engine = JobEngine(max_workers=1)
        engine.register(JobType("test.job", "test", "job de teste", timeout=10, handler=handler,
                                allowed_arguments={"value"}))
        self.engines.append(engine)
        return engine

    def wait(self, engine, job_id, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = engine.get(job_id)
            if job["state"] in {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}:
                return job
            time.sleep(0.05)
        self.fail("job não terminou")

    def test_success_progress_and_logs(self):
        def handler(job_id, params, cancel, jobs):
            jobs.update_progress(job_id, 0.5, "metade")
            return {"value": params.get("value")}

        engine = self.make_engine(handler)
        job = engine.submit("test.job", {"value": 3}, correlation_id="cor_test")
        self.assertIn(job["state"], {"QUEUED", "RUNNING", "SUCCEEDED"})
        finished = self.wait(engine, job["id"])
        self.assertEqual(finished["state"], "SUCCEEDED")
        self.assertEqual(finished["result"], {"value": 3})
        self.assertEqual(finished["progress"], 1.0)
        self.assertEqual(finished["correlation_id"], "cor_test")
        self.assertTrue(any("metade" in item["line"] for item in engine.logs(job["id"])))

    def test_failure(self):
        def handler(job_id, params, cancel, jobs):
            raise RuntimeError("falhou")

        engine = self.make_engine(handler)
        job = self.wait(engine, engine.submit("test.job")["id"])
        self.assertEqual(job["state"], "FAILED")
        self.assertEqual(job["error"]["code"], "INTERNAL_ERROR")

    def test_cancellation_waits_for_handler(self):
        def handler(job_id, params, cancel, jobs):
            cancel.wait(5)
            return {"_state": "CANCELLED"}

        engine = self.make_engine(handler)
        job = engine.submit("test.job")
        time.sleep(0.2)
        requested = engine.cancel(job["id"])
        self.assertIn(requested["state"], {"CANCEL_REQUESTED", "CANCELLED"})
        self.assertEqual(self.wait(engine, job["id"])["state"], "CANCELLED")
        with self.assertRaises(PlatformError) as caught:
            engine.cancel(job["id"])
        self.assertEqual(caught.exception.code, "CONFLICT")

    def test_process_timeout_and_cancellation_stop_process(self):
        engine = JobEngine(max_workers=2, argv_builder=lambda operation, params: ["terminal", "status"] if params.get("fast") else None)
        self.engines.append(engine)
        engine.register(JobType("test.sleep", "test", "processo", operation="unused", timeout=1,
                                allowed_arguments=set()))
        engine._argv_builder = lambda operation, params: ["--version"]
        original = __import__("rice_core.jobs.engine", fromlist=["rice_executable"]).rice_executable
        module = __import__("rice_core.jobs.engine", fromlist=["rice_executable"])
        module.rice_executable = lambda: ["/bin/sh", "-c", "sleep 30 & wait"]
        try:
            job = engine.submit("test.sleep", timeout=1)
            finished = self.wait(engine, job["id"])
            self.assertEqual(finished["state"], "TIMED_OUT")
            job = engine.submit("test.sleep", timeout=30)
            deadline = time.monotonic() + 5
            while engine.get(job["id"])["pid"] is None and time.monotonic() < deadline:
                time.sleep(0.05)
            pid = engine.get(job["id"])["pid"]
            engine.cancel(job["id"])
            self.assertEqual(self.wait(engine, job["id"])["state"], "CANCELLED")
            with self.assertRaises(ProcessLookupError):
                os.killpg(pid, 0)
        finally:
            module.rice_executable = original

    def test_idempotency(self):
        engine = self.make_engine(lambda *args: {"ok": True})
        first = engine.submit("test.job", idempotency_key="chave-1")
        second = engine.submit("test.job", idempotency_key="chave-1")
        self.assertEqual(first["id"], second["id"])
        self.assertTrue(second["idempotent_replay"])

    def test_unknown_type_and_arguments(self):
        engine = self.make_engine(lambda *args: {})
        with self.assertRaises(PlatformError) as caught:
            engine.submit("shell.exec", {"command": "id"})
        self.assertEqual(caught.exception.code, "NOT_FOUND")
        with self.assertRaises(PlatformError):
            engine.submit("network.benchmark", {"command": "id"})
        with self.assertRaises(PlatformError):
            engine.get("../../etc/passwd")

    def test_registered_types(self):
        engine = JobEngine()
        self.engines.append(engine)
        for name in ("network.benchmark", "network.diagnose", "diagnostics.doctor", "backup.create", "backup.verify",
                     "deployment.verify", "deployment.dry_run", "health.report"):
            self.assertIn(name, engine.types)

    def test_recovery_marks_interrupted_jobs(self):
        from rice_core.persistence.database import get_database, utc_now

        get_database().execute(
            "INSERT INTO jobs(id, type, module, state, progress, created_at) VALUES ('job_0123456789abcdef', 'network.diagnose', 'network', 'RUNNING', 0.2, ?)",
            (utc_now(),),
        )
        engine = JobEngine()
        self.engines.append(engine)
        job = engine.get("job_0123456789abcdef")
        self.assertEqual(job["state"], "FAILED")
        self.assertEqual(job["error"]["code"], "INTERRUPTED")


class PersistenceTests(IsolatedCase):
    def test_migrations_and_wal(self):
        database = Database(self.environment.root / "db.sqlite")
        self.assertEqual(database.schema_version(), 2)
        self.assertEqual(database.query("PRAGMA journal_mode")[0]["journal_mode"], "wal")
        self.assertTrue(database.integrity()["ok"])
        self.assertEqual(oct(database.path.stat().st_mode & 0o777), "0o600")
        versions = [row["version"] for row in database.query("SELECT version FROM schema_migrations ORDER BY version")]
        self.assertEqual(versions, [1, 2])
        database.close()

    def test_transaction_rollback(self):
        database = Database(self.environment.root / "db.sqlite")
        with self.assertRaises(sqlite3.DatabaseError):
            database.transaction([
                ("INSERT INTO preferences(key, value, updated_at) VALUES ('a', '1', 'now')", ()),
                ("INSERT INTO tabela_inexistente VALUES (1)", ()),
            ])
        self.assertIsNone(database.get_preference("a"))
        database.close()

    def test_concurrent_writes(self):
        database = Database(self.environment.root / "db.sqlite")
        database.connect()

        def writer(index):
            for item in range(25):
                database.set_preference(f"k{index}-{item}", item)

        threads = [threading.Thread(target=writer, args=(index,)) for index in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(database.query("SELECT COUNT(*) AS n FROM preferences")[0]["n"], 100)
        database.close()

    def test_corrupt_database_is_quarantined(self):
        path = self.environment.root / "corrupt.db"
        path.write_bytes(b"isto nao e um banco sqlite" * 100)
        database = Database(path)
        self.assertTrue(database.integrity()["ok"])
        self.assertIsNotNone(database.recovery)
        self.assertTrue(any(Path(item).exists() for item in database.recovery["quarantined"]))
        database.close()

    def test_symlink_database_rejected(self):
        target = self.environment.root / "real.db"
        target.write_bytes(b"")
        link = self.environment.root / "link.db"
        link.symlink_to(target)
        from rice_core.persistence.database import DatabaseUnavailable

        with self.assertRaises(DatabaseUnavailable):
            Database(link).connect()

    def test_backup_and_retention(self):
        database = Database(self.environment.root / "db.sqlite")
        database.set_preference("tema", "deep-atlantic")
        backup = database.backup(self.environment.root / "backup" / "copy.db")
        self.assertEqual(backup["integrity"], "ok")
        copy = sqlite3.connect(backup["destination"])
        self.assertEqual(json.loads(copy.execute("SELECT value FROM preferences WHERE key='tema'").fetchone()[0]), "deep-atlantic")
        copy.close()
        for index in range(5):
            database.execute(
                "INSERT INTO audit(timestamp, operation, outcome) VALUES ('2000-01-01T00:00:00+00:00', ?, 'ok')", (f"op{index}",)
            )
        removed = database.apply_retention()
        self.assertEqual(removed["audit_expired"], 5)
        database.close()

    def test_newer_schema_is_refused(self):
        path = self.environment.root / "future.db"
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        connection.execute("INSERT INTO schema_migrations VALUES (99, 'now')")
        connection.commit()
        connection.close()
        from rice_core.persistence.database import DatabaseUnavailable

        with self.assertRaises(DatabaseUnavailable):
            Database(path).connect()

    def test_sql_injection_is_parameterized(self):
        database = Database(self.environment.root / "db.sqlite")
        database.set_preference("x'); DROP TABLE jobs; --", 1)
        self.assertEqual(database.get_preference("x'); DROP TABLE jobs; --"), 1)
        self.assertEqual(database.query("SELECT COUNT(*) AS n FROM jobs")[0]["n"], 0)
        database.close()


class ProviderTests(IsolatedCase):
    def test_selection_prefers_priority_and_availability(self):
        registry = ProviderRegistry()
        registry.register(CommandProvider("media", "primary", ["comando-que-nao-existe-rice"], ("media.read",), priority=10))
        registry.register(CommandProvider("media", "secondary", [], ("media.read",), priority=20))
        self.assertEqual(registry.select("media").name, "secondary")
        description = registry.describe()["domains"]["media"]
        self.assertEqual(description["active"], "secondary")
        self.assertEqual(len(description["providers"]), 2)

    def test_unavailable_domain_is_isolated(self):
        registry = ProviderRegistry()
        changes = []
        registry.on_change(lambda domain, change: changes.append((domain, change["active"])))
        registry.register(CommandProvider("media", "mpris", ["comando-que-nao-existe-rice"], ("media.read",)))
        registry.register(CommandProvider("network", "networkmanager", [], ("network.read",)))
        self.assertIsNone(registry.select("media"))
        self.assertEqual(registry.select("network").name, "networkmanager")
        with self.assertRaises(PlatformError) as caught:
            registry.require("media")
        self.assertEqual(caught.exception.code, "NOT_AVAILABLE")

    def test_duplicate_registration_rejected(self):
        registry = ProviderRegistry()
        registry.register(CommandProvider("network", "a", [], ()))
        with self.assertRaises(PlatformError):
            registry.register(CommandProvider("network", "a", [], ()))

    def test_system_providers_cover_domains(self):
        providers = system_providers()
        domains = {provider.domain for provider in providers}
        for domain in ("network", "media", "desktop", "system", "power", "services", "terminal"):
            self.assertIn(domain, domains)
        for provider in providers:
            description = provider.describe()
            for field in ("domain", "name", "version", "kind", "capabilities", "priority", "health"):
                self.assertIn(field, description)


class WorkflowTests(IsolatedCase):
    def engine(self, runner):
        return WorkflowEngine(runner)

    def test_definitions_are_valid(self):
        definitions = self.engine(lambda *args: {}).definitions()
        names = {item["name"] for item in definitions}
        self.assertTrue({"system-audit", "homelab-check", "development-start"} <= names)
        for item in definitions:
            self.assertTrue(item["valid"], item)

    def test_execution_and_history(self):
        calls = []

        def runner(operation, arguments, context):
            calls.append(operation)
            return {"exit_code": 0, "data": {}}

        result = self.engine(runner).execute("system-audit")
        self.assertEqual(result["state"], "SUCCEEDED")
        self.assertEqual(len(calls), len(result["steps"]))
        self.assertTrue(any(run["workflow"] == "system-audit" for run in self.engine(runner).history()))

    def test_failure_stops_and_runs_declared_compensation(self):
        calls = []

        def runner(operation, arguments, context):
            calls.append(operation)
            return {"exit_code": 1 if operation == "status" else 0}

        engine = self.engine(runner)
        definition = {
            "name": "x",
            "steps": [
                {"id": "a", "operation": "network.status", "compensation": "network.status"},
                {"id": "b", "operation": "status"},
                {"id": "c", "operation": "doctor"},
            ],
        }
        engine.get_definition = lambda name: definition
        result = engine.execute("x")
        self.assertEqual(result["state"], "FAILED")
        self.assertNotIn("doctor", calls)
        self.assertEqual(result["compensations"][0]["step"], "a")
        self.assertIn("não são revertidas", result["rollback"])

    def test_cancellation(self):
        cancel = threading.Event()
        cancel.set()
        result = self.engine(lambda *args: {"exit_code": 0}).execute("system-audit", cancel=cancel)
        self.assertEqual(result["state"], "CANCELLED")

    def test_rejects_arbitrary_code_and_unknown_operations(self):
        errors = validate_definition({"name": "bad", "steps": [{"id": "a", "operation": "status", "shell": "rm -rf /"}]})
        self.assertTrue(any("desconhecidos" in error for error in errors))
        errors = validate_definition({"name": "bad", "steps": [{"id": "a", "operation": "shell.run"}]})
        self.assertTrue(any("desconhecida" in error for error in errors))
        errors = validate_definition({"name": "bad", "steps": [
            {"id": "a", "operation": "status"},
            {"id": "b", "operation": "status", "depends_on": ["c"]},
        ]})
        self.assertTrue(any("dependência" in error for error in errors))

    def test_path_traversal_name_rejected(self):
        with self.assertRaises(PlatformError):
            self.engine(lambda *args: {}).get_definition("../../etc/passwd")

    def test_idempotency(self):
        engine = self.engine(lambda *args: {"exit_code": 0})
        first = engine.execute("homelab-check", idempotency_key="wf-1")
        second = engine.execute("homelab-check", idempotency_key="wf-1")
        self.assertEqual(first["run_id"], second["run_id"])
        self.assertTrue(second["idempotent_replay"])

    def test_workflow_files_location(self):
        directory = REPO / "modules" / "context-manager" / "workflows"
        self.assertTrue((directory / "system-audit.yaml").is_file())


class ObservabilityTests(IsolatedCase):
    def test_metrics_and_trace(self):
        from rice_core.observability.engine import METRICS, TRACER, correlation

        METRICS.increment("teste_total")
        METRICS.observe("teste_ms", 5)
        snapshot = METRICS.snapshot()
        self.assertGreaterEqual(snapshot["counters"]["teste_total"], 1)
        self.assertIn("teste_ms", snapshot["latency_ms"])
        with correlation("cor_trace_test", "req_test"):
            with TRACER.span("application.use_case") as parent:
                with TRACER.span("domain.module", parent_span_id=parent["span_id"]):
                    pass
        spans = TRACER.trace("cor_trace_test")
        self.assertEqual({span["name"] for span in spans}, {"application.use_case", "domain.module"})

    def test_log_redaction(self):
        from rice_core.observability.engine import log, logs

        log("info", "token=segredo-super-oculto", module="teste")
        content = json.dumps(logs(20, module="teste"))
        self.assertNotIn("segredo-super-oculto", content)

    def test_process_resources(self):
        from rice_core.observability.engine import process_resources

        resources = process_resources()
        self.assertGreater(resources["memory_rss_kib"], 0)


if __name__ == "__main__":
    unittest.main()

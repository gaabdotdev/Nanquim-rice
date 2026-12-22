"""Contratos públicos: schemas, geração, compatibilidade e respostas reais da API."""

import json
import subprocess
import sys
import unittest

from tests.platform_support import PlatformEnvironment, REPO, load_schema, validate  # noqa: E402

from rice_sdk import RiceClient  # noqa: E402

CONTRACT = json.loads((REPO / "shared" / "contracts" / "api" / "api-v1.json").read_text(encoding="utf-8"))


class ContractGenerationTests(unittest.TestCase):
    def test_generated_contracts_are_current(self):
        completed = subprocess.run([sys.executable, str(REPO / "shared" / "contracts" / "generate.py"), "--check"],
                                   capture_output=True, text=True, cwd=REPO)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_all_schema_files_are_valid_json(self):
        files = list((REPO / "shared" / "schemas").rglob("*.json"))
        self.assertGreaterEqual(len(files), 10)
        for path in files:
            schema = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("$id", schema, path)
            self.assertIn("$schema", schema, path)

    def test_contract_versions(self):
        self.assertEqual(CONTRACT["protocol_version"], "2.0")
        self.assertEqual(CONTRACT["api_version"], "1")
        self.assertEqual(CONTRACT["schema_version"], "1")
        self.assertEqual(CONTRACT["backend_version"], "0.2.0")
        self.assertFalse(CONTRACT["transport"]["tcp"])
        self.assertEqual(CONTRACT["transport"]["default_path"], "$XDG_RUNTIME_DIR/rice/rice.sock")

    def test_required_error_codes(self):
        required = {"INVALID_REQUEST", "INVALID_ARGUMENT", "UNAUTHORIZED", "FORBIDDEN", "NOT_FOUND", "NOT_AVAILABLE",
                    "NOT_CONFIGURED", "CONFLICT", "TIMEOUT", "CANCELLED", "RATE_LIMITED", "PROVIDER_ERROR", "INTERNAL_ERROR"}
        self.assertTrue(required <= set(CONTRACT["errors"]["codes"]))
        self.assertEqual(set(load_schema("errors/error.json")["properties"]["code"]["enum"]), set(CONTRACT["errors"]["codes"]))

    def test_reference_methods_are_available(self):
        methods = {item["method"] for item in CONTRACT["methods"]} | {item["id"] for item in CONTRACT["operations"]} | set(CONTRACT["aliases"])
        for name in ("system.status", "system.health", "system.capabilities", "network.status", "network.connect",
                     "network.disconnect", "media.status", "media.play", "media.pause", "media.next", "desktop.workspaces",
                     "desktop.windows", "desktop.switch_workspace", "jobs.list", "jobs.get", "jobs.cancel",
                     "events.subscribe", "events.unsubscribe", "workflows.list", "workflows.execute"):
            self.assertIn(name, methods)

    def test_operations_have_input_and_output_schemas(self):
        self.assertGreater(len(CONTRACT["operations"]), 100)
        for operation in CONTRACT["operations"]:
            self.assertEqual(operation["input_schema"]["type"], "object", operation["id"])
            self.assertEqual(operation["output_schema"]["$ref"], "rice://schemas/operation-result.json")
            self.assertTrue(operation["capability"])

    def test_typescript_contract_matches_operations(self):
        source = (REPO / "shared" / "sdk" / "typescript" / "src" / "contract.ts").read_text(encoding="utf-8")
        for operation in CONTRACT["operations"]:
            self.assertIn(json.dumps(operation["id"]), source)

    def test_job_states(self):
        self.assertEqual(CONTRACT["job_states"], ["QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCEL_REQUESTED", "CANCELLED", "TIMED_OUT"])

    def test_event_contract_keeps_v01_fields(self):
        required = set(load_schema("events/event.json")["required"])
        self.assertTrue({"id", "name", "source", "timestamp", "payload", "sequence", "schema_version", "occurred_at"} <= required)

    def test_validator_detects_invalid_documents(self):
        schema = load_schema("events/event.json")
        self.assertTrue(validate({"id": "x"}, schema))
        error = load_schema("errors/error.json")
        self.assertTrue(validate({"code": "NOPE", "message": "m", "context": {}, "recoverable": False}, error))


class LiveContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = PlatformEnvironment()
        cls.daemon = cls.environment.start_daemon()
        cls.mock = cls.environment.start_daemon(mock=True)

    @classmethod
    def tearDownClass(cls):
        for process in (cls.daemon, cls.mock):
            process.terminate()
            process.wait(timeout=10)
        cls.environment.stop_all()
        cls.environment.cleanup()

    def test_responses_match_schemas(self):
        import socket

        with RiceClient(self.environment.socket()) as client:
            hello = client.hello()
            self.assertEqual(hello["protocol_version"], CONTRACT["protocol_version"])
            self.assertEqual(hello["api_version"], CONTRACT["api_version"])

            result = client.execute("modules")
            self.assertEqual(validate(result, load_schema("api/operation-result.json")), [])
            self.assertEqual(validate(json.loads(result["stdout"]), load_schema("api/cli-envelope.json")), [])

            snapshot = client.state("network")
            self.assertEqual(validate(snapshot, load_schema("state/state-snapshot.json")), [])

            providers = client.call("providers.list")
            provider_schema = load_schema("providers/provider.json")
            count = 0
            for domain in providers["domains"].values():
                for provider in domain["providers"]:
                    count += 1
                    self.assertEqual(validate(provider, provider_schema), [], provider["name"])
            self.assertGreater(count, 0)

            try:
                client.call("metodo.inexistente")
            except Exception as exc:
                error = {"code": exc.code, "message": exc.message, "context": exc.context, "recoverable": exc.recoverable}
                self.assertEqual(validate(error, load_schema("errors/error.json")), [])
                self.assertEqual(exc.code, "NOT_FOUND")

        with RiceClient(self.environment.socket(mock=True)) as client:
            emitted = client.mock_emit("battery.low")
            self.assertEqual(validate(emitted["event"], load_schema("events/event.json")), [])
            for event in client.events():
                self.assertEqual(validate(event, load_schema("events/event.json")), [], event)
            job = client.submit_job("network.benchmark")
            job = client.wait_job(job["id"])
            self.assertEqual(validate(job, load_schema("jobs/job.json")), [])
            snapshot = client.state("media", refresh=True)
            self.assertEqual(validate(snapshot, load_schema("state/state-snapshot.json")), [])
            self.assertEqual(snapshot["mode"], "mock")

        raw = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        raw.connect(str(self.environment.socket()))
        raw.sendall(b'{"jsonrpc":"2.0","id":7,"method":"rpc.ping"}\n')
        response = json.loads(raw.makefile("rb").readline())
        raw.close()
        self.assertEqual(validate(response, load_schema("api/jsonrpc-response.json")), [])

    def test_workflow_definitions_match_schema(self):
        import yaml

        schema = load_schema("workflows/workflow.json")
        files = list((REPO / "modules" / "context-manager" / "workflows").glob("*.yaml"))
        self.assertTrue(files)
        for path in files:
            self.assertEqual(validate(yaml.safe_load(path.read_text(encoding="utf-8")), schema), [], path.name)

    def test_incompatible_version_is_reported(self):
        from rice_sdk import RiceError

        with RiceClient(self.environment.socket()) as client:
            with self.assertRaises(RiceError) as caught:
                client.hello(api_version="99")
            self.assertEqual(caught.exception.code, "INCOMPATIBLE_VERSION")
            with self.assertRaises(RiceError) as caught:
                client.call("rpc.hello", {"protocol_version": "1.0"})
            self.assertEqual(caught.exception.code, "INCOMPATIBLE_VERSION")

    def test_daemon_methods_are_in_contract(self):
        with RiceClient(self.environment.socket()) as client:
            methods = set(client.call("rpc.methods")["methods"])
        documented = {item["method"] for item in CONTRACT["methods"]} | {item["id"] for item in CONTRACT["operations"]} | set(CONTRACT["aliases"])
        mock_only = {name for name in documented if name.startswith("mock.")}
        self.assertEqual(methods - documented, set())
        self.assertEqual(documented - mock_only - methods, set())


if __name__ == "__main__":
    unittest.main()

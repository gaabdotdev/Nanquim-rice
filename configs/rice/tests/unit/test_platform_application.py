"""Application Backend: registro de operações, execução, validação, erros e permissões."""

import json
import os
import unittest
from unittest import mock

from tests.platform_support import PlatformEnvironment, run_json  # noqa: E402

from rice_core.application.errors import ERROR_CODES, PlatformError  # noqa: E402
from rice_core.application.operations import (  # noqa: E402
    ALIASES,
    arguments_to_argv,
    operation_for_argv,
    registry,
    resolve,
    terminal_api_allowed,
)
from rice_core.application.service import ApplicationService  # noqa: E402
from rice_core.capabilities.engine import PermissionEngine  # noqa: E402
from rice_core.cli import parser as parser_module  # noqa: E402
from rice_core.modules.registry import discover  # noqa: E402


class OperationRegistryTests(unittest.TestCase):
    def test_every_parser_leaf_is_registered(self):
        import argparse

        parser = parser_module.build_parser(discover())
        leaves = set()

        def walk(current, path):
            subs = [action for action in current._actions if isinstance(action, argparse._SubParsersAction)]
            optional = bool(subs) and all(not action.required for action in subs)
            if path and (not subs or optional):
                leaves.add(".".join(path))
            for action in subs:
                seen = set()
                for name, child in action.choices.items():
                    if id(child) in seen:
                        continue
                    seen.add(id(child))
                    walk(child, path + [name])

        walk(parser, [])
        self.assertTrue(leaves)
        self.assertEqual(leaves - set(registry()), set())

    def test_operations_declare_contract_fields(self):
        for operation in registry().values():
            data = operation.to_dict()
            for field in ("id", "kind", "classification", "capability", "confirmation", "timeout", "audit", "input_schema", "output_schema"):
                self.assertIn(field, data, operation.id)
            self.assertIn(operation.kind, {"query", "command"})
            self.assertIn(operation.classification, {"read-only", "reversible", "state-changing", "privileged", "destructive"})
            self.assertGreater(operation.timeout, 0)
            self.assertEqual(data["input_schema"]["additionalProperties"], False)

    def test_queries_and_commands_are_distinguished(self):
        self.assertEqual(resolve("network.status").kind, "query")
        self.assertEqual(resolve("media.status").kind, "query")
        self.assertEqual(resolve("media.next").kind, "command")
        self.assertEqual(resolve("workspace.switch").kind, "command")
        self.assertEqual(resolve("clipboard.clear").classification, "destructive")
        self.assertTrue(resolve("clipboard.clear").confirmation)

    def test_aliases_resolve_to_existing_operations(self):
        for alias, target in ALIASES.items():
            self.assertIsNotNone(resolve(alias), alias)
            self.assertEqual(resolve(alias).id, resolve(target).id)

    def test_argv_mapping(self):
        self.assertEqual(operation_for_argv(["health"]).id, "health")
        self.assertEqual(operation_for_argv(["--json", "network", "status"]).id, "network.status")
        self.assertEqual(operation_for_argv(["media", "--player", "spotify", "status"]).id, "media.status")
        self.assertIsNone(operation_for_argv(["comando-inexistente"]))

    def test_arguments_validation(self):
        operation = resolve("workspace.switch")
        with self.assertRaises(ValueError):
            arguments_to_argv(operation, {"desconhecido": 1})
        with self.assertRaises(ValueError):
            arguments_to_argv(operation, {"argv": "texto"})
        with self.assertRaises(ValueError):
            arguments_to_argv(resolve("network.ping"), {"target": "a\nb"})

    def test_terminal_allowlist_blocks_command_execution(self):
        self.assertTrue(terminal_api_allowed([]))
        self.assertTrue(terminal_api_allowed(["status"]))
        self.assertTrue(terminal_api_allowed(["session", "list"]))
        self.assertFalse(terminal_api_allowed(["remote", "run", "id"]))
        self.assertFalse(terminal_api_allowed(["quick-access", "run", "--", "id"]))
        self.assertFalse(terminal_api_allowed(["remote", "call", "send-text", "id"]))
        self.assertFalse(terminal_api_allowed(["remote", "send", "texto"]))


class ApplicationServiceTests(unittest.TestCase):
    def setUp(self):
        self.environment = PlatformEnvironment()
        self.previous = dict(os.environ)
        os.environ.update(self.environment.env())
        os.environ["RICE_DATABASE"] = str(self.environment.root / "rice.db")

    def tearDown(self):
        from rice_core.persistence.database import close_all

        close_all()
        os.environ.clear()
        os.environ.update(self.previous)
        self.environment.cleanup()

    def test_unknown_operation(self):
        with self.assertRaises(PlatformError) as caught:
            ApplicationService().execute("operacao.inexistente")
        self.assertEqual(caught.exception.code, "NOT_FOUND")

    def test_invalid_argument(self):
        with self.assertRaises(PlatformError) as caught:
            ApplicationService().execute("network.status", {"invalido": True})
        self.assertEqual(caught.exception.code, "INVALID_ARGUMENT")

    def test_unknown_option(self):
        with self.assertRaises(PlatformError) as caught:
            ApplicationService().execute("status", options={"shell": "id"})
        self.assertEqual(caught.exception.code, "INVALID_ARGUMENT")

    def test_query_returns_normalized_result(self):
        result = ApplicationService().execute("modules")
        self.assertEqual(result["operation"], "modules")
        self.assertEqual(result["exit_code"], 0)
        self.assertTrue(result["ok"])
        self.assertIsInstance(result["data"], list)
        self.assertTrue(result["correlation_id"].startswith("cor_"))
        envelope = json.loads(result["stdout"])
        self.assertEqual(set(envelope) >= {"ok", "command", "exit_code", "message", "data"}, True)

    def test_confirmation_required_for_destructive_operation(self):
        with self.assertRaises(PlatformError) as caught:
            ApplicationService().execute("clipboard.clear")
        self.assertEqual(caught.exception.code, "CONFIRMATION_REQUIRED")

    def test_dry_run_does_not_require_confirmation(self):
        result = ApplicationService().execute("install", options={"dry_run": True})
        self.assertIn(result["exit_code"], {0, 1, 3})

    def test_denied_capability(self):
        service = ApplicationService(permissions=PermissionEngine({"capabilities": {"deny": ["system.read"]}}))
        with self.assertRaises(PlatformError) as caught:
            service.execute("status")
        self.assertEqual(caught.exception.code, "FORBIDDEN")

    def test_client_capabilities_can_only_restrict(self):
        service = ApplicationService()
        with self.assertRaises(PlatformError) as caught:
            service.execute("network.status", requested_capabilities=["media.read"])
        self.assertEqual(caught.exception.code, "FORBIDDEN")
        result = service.execute("network.status", requested_capabilities=["network.read"])
        self.assertEqual(result["operation"], "network.status")

    def test_allow_list_policy(self):
        engine = PermissionEngine({"capabilities": {"allow": ["network.read"]}})
        self.assertTrue(engine.granted("network.read"))
        self.assertFalse(engine.granted("media.read"))

    def test_privileged_operations_can_be_disabled(self):
        engine = PermissionEngine({"allow_privileged": False})
        with self.assertRaises(PlatformError) as caught:
            engine.authorize(resolve("install"), confirmed=True)
        self.assertEqual(caught.exception.code, "FORBIDDEN")

    def test_error_contract_has_no_stack_trace(self):
        error = PlatformError("NOT_FOUND", "não encontrado", context={"operation": "x"}).to_jsonrpc()
        self.assertEqual(error["data"]["code"], "NOT_FOUND")
        self.assertIn(error["data"]["code"], ERROR_CODES)
        self.assertNotIn("traceback", json.dumps(error).lower())

    def test_audit_records_state_change(self):
        from rice_core.capabilities.engine import audit_entries

        ApplicationService().execute("install", options={"dry_run": True})
        entries = audit_entries()
        self.assertTrue(any(entry["operation"] == "install" for entry in entries))


class CliCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.environment = PlatformEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.stop_all()
        self.environment.cleanup()

    def test_version(self):
        completed = __import__("tests.platform_support", fromlist=["run_rice"]).run_rice("--version", env=self.env)
        self.assertEqual(completed.stdout.strip(), "rice 0.2.0")

    def test_local_and_daemon_results_match(self):
        for args in (("modules", "list"), ("status",), ("config", "validate")):
            local_code, local = run_json(*args, "--local", env=self.env)
            remote_code, remote = run_json(*args, env=self.env)
            self.assertEqual(local_code, remote_code, args)
            self.assertEqual(local.get("ok"), remote.get("ok"), args)
            self.assertEqual(set(local), set(remote), args)
            if args == ("modules", "list"):
                self.assertEqual(local["data"], remote["data"])

    def test_invalid_usage_keeps_exit_code(self):
        local = __import__("tests.platform_support", fromlist=["run_rice"]).run_rice("network", "comando-inexistente", "--local", env=self.env)
        remote = __import__("tests.platform_support", fromlist=["run_rice"]).run_rice("network", "comando-inexistente", env=self.env)
        self.assertEqual(local.returncode, 2)
        self.assertEqual(remote.returncode, local.returncode)

    def test_backend_local_environment_avoids_daemon(self):
        env = dict(self.env, RICE_BACKEND="local")
        code, payload = run_json("modules", "list", env=env)
        self.assertEqual(code, 0)
        self.assertFalse(self.environment.socket().exists())

    def test_help_lists_platform_commands(self):
        completed = __import__("tests.platform_support", fromlist=["run_rice"]).run_rice("--help", env=self.env)
        self.assertEqual(completed.returncode, 0)
        for command in ("network", "media", "health"):
            self.assertIn(command, completed.stdout)

    def test_completions_include_platform_commands(self):
        for shell in ("bash", "zsh", "fish"):
            completed = __import__("tests.platform_support", fromlist=["run_rice"]).run_rice("completion", shell, env=self.env)
            self.assertEqual(completed.returncode, 0, shell)
            for command in ("daemon", "jobs", "workflow", "observability", "network", "media"):
                self.assertIn(command, completed.stdout, (shell, command))


if __name__ == "__main__":
    unittest.main()

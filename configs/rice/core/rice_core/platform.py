"""Composição do backend: aplicação, engines, providers e métodos da API."""

from __future__ import annotations

import os
import threading
import time
from typing import Any, Callable

from rice_core import __version__
from rice_core.application.errors import PlatformError
from rice_core.application.operations import ALIASES, operation_for_argv, resolve
from rice_core.application.service import ApplicationService
from rice_core.capabilities.engine import PermissionEngine, audit, audit_entries
from rice_core.events.engine import EventEngine, LegacyEventBridge
from rice_core.jobs.engine import JobEngine, JobType
from rice_core.observability.engine import METRICS, TRACER, logs as read_logs, process_resources, status as observability_status
from rice_core.persistence.database import RETENTION, get_database
from rice_core.providers.registry import MockProvider, ProviderRegistry, system_providers
from rice_core.rpc import API_VERSION, PROTOCOL_VERSION, SCHEMA_VERSION
from rice_core.state.engine import CATEGORIES, StateEngine
from rice_core.workflows.engine import WorkflowEngine

SUPPORTED_API_VERSIONS = ["1"]
DEPRECATED_METHODS: dict[str, str] = {}

CATEGORY_METHODS = {
    "state.get_system": "system",
    "state.get_network": "network",
    "state.get_media": "media",
    "state.get_desktop": "desktop",
    "state.get_hardware": "hardware",
    "state.get_terminal": "terminal",
    "state.get_power": "power",
    "state.get_services": "services",
    "state.get_security": "security",
    "state.get_context": "context",
}

METHOD_CAPABILITIES = {
    "jobs.list": "jobs.read",
    "jobs.get": "jobs.read",
    "jobs.logs": "jobs.read",
    "jobs.types": "jobs.read",
    "jobs.submit": "jobs.manage",
    "jobs.cancel": "jobs.manage",
    "workflows.list": "workflows.read",
    "workflows.get": "workflows.read",
    "workflows.history": "workflows.read",
    "workflows.execute": "workflows.execute",
    "events.list": "events.read",
    "events.subscribe": "events.read",
    "events.unsubscribe": "events.read",
    "events.status": "events.read",
    "events.persisted": "events.read",
    "observability.status": "observability.read",
    "observability.logs": "observability.read",
    "observability.metrics": "observability.read",
    "observability.trace": "observability.read",
    "observability.health": "observability.read",
    "daemon.shutdown": "platform.manage",
    "persistence.status": "observability.read",
    "persistence.backup": "platform.manage",
    "persistence.retention": "platform.manage",
    "mock.scenario": "mock.manage",
    "mock.emit": "mock.manage",
    "mock.reset": "mock.manage",
    "mock.scenarios": "mock.manage",
}


class Platform:
    def __init__(self, *, mock: bool | None = None, start_event_bridge: bool = True) -> None:
        self.mock = os.environ.get("RICE_MOCK") == "1" if mock is None else mock
        self.started_at = time.time()
        self.started_monotonic = time.monotonic()
        self.permissions = PermissionEngine()
        self.events = EventEngine()
        self.database = get_database()
        self.providers = ProviderRegistry()
        self.mock_backend = None
        if self.mock:
            from rice_core.sandbox.mock import MockBackend

            self.mock_backend = MockBackend(self.events)
            self.application = self.mock_backend
            for domain in self.mock_backend.fixtures["domains"]:
                self.providers.register(MockProvider(domain, self.mock_backend.state, (f"{domain}.read",)))
        else:
            self.application = ApplicationService(permissions=self.permissions)
            for provider in system_providers():
                self.providers.register(provider)
        self.providers.on_change(self._provider_changed)
        self.state = StateEngine(self._state_query, source_mode="mock" if self.mock else "system")
        self.events.add_listener(self.state.on_event)
        self.bridge = None
        if start_event_bridge and not self.mock:
            self.bridge = LegacyEventBridge(self.events)
            self.bridge.start()
        self.jobs = JobEngine(event_publisher=self._publish_event, argv_builder=self._job_argv,
                              mock_runner=self._mock_job if self.mock else None)
        self.workflows = WorkflowEngine(self._workflow_step, publisher=self._publish_event)
        self.jobs.register(JobType(
            "workflow.execute", "workflows", "Execução de workflow declarativo", timeout=900,
            capability="workflows.execute", handler=self._workflow_job, allowed_arguments={"workflow", "idempotency_key"},
        ))
        if self.mock:
            self.jobs.register(JobType(
                "network.benchmark", "network", "Benchmark de rede simulado", timeout=60,
                handler=self._mock_benchmark, allowed_arguments={"lan", "host", "duration", "no_save"},
            ))
        self.shutdown_requested = threading.Event()
        self.connections = 0
        self.startup_ms: float | None = None

    # ------------------------------------------------------------------ helpers
    def _publish_event(self, name: str, source: str, payload: dict[str, Any], correlation_id: str | None = None):
        return self.events.publish(name, source, payload, correlation_id=correlation_id)

    def _provider_changed(self, domain: str, change: dict[str, Any]) -> None:
        name = "provider.available" if change.get("active") else "provider.unavailable"
        try:
            self.events.publish(name, "providers", {"domain": domain, **change})
        except Exception:
            pass

    def _job_argv(self, operation: str, params: dict[str, Any]) -> list[str]:
        return self.application.argv_for(operation, params) if hasattr(self.application, "argv_for") else [operation]

    def _state_query(self, operation: str, arguments: dict[str, Any]) -> dict[str, Any]:
        domain = operation.split(".")[0]
        domain_map = {"workspace": "desktop", "hyprland": "desktop", "health": "system", "status": "system", "services": "services"}
        provider_domain = domain_map.get(domain, domain)
        if provider_domain in {"network", "media", "desktop", "system", "power", "services", "terminal"} and not self.mock:
            provider = self.providers.select(provider_domain)
            if provider is None and provider_domain != "system":
                return {"exit_code": 3, "data": None, "message": f"Provider indisponível para {provider_domain}."}
        return self.application.execute(operation, arguments, options={"json": True}, client="state")

    def _workflow_step(self, operation: str, arguments: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return self.application.execute(operation, arguments, options={"json": True, "yes": bool(context.get("confirmed"))},
                                        client="workflow", requested_capabilities=context.get("capabilities"))

    def _workflow_job(self, job_id: str, params: dict[str, Any], cancel: threading.Event, jobs: JobEngine) -> dict[str, Any]:
        name = params.get("workflow")
        if not isinstance(name, str):
            return {"_state": "FAILED", "error": "workflow é obrigatório"}
        result = self.workflows.execute(
            name, cancel=cancel, correlation_id=job_id, job_id=job_id,
            progress=lambda value, message: jobs.update_progress(job_id, value, message),
            idempotency_key=params.get("idempotency_key"),
            context={"confirmed": bool(params.get("confirmed"))},
        )
        mapping = {"SUCCEEDED": "SUCCEEDED", "COMPLETED_WITH_ERRORS": "SUCCEEDED", "CANCELLED": "CANCELLED", "TIMED_OUT": "TIMED_OUT"}
        result["_state"] = mapping.get(result["state"], "FAILED")
        return result

    def _mock_benchmark(self, job_id: str, params: dict[str, Any], cancel: threading.Event, jobs: JobEngine) -> dict[str, Any]:
        for step in range(1, 6):
            if cancel.wait(0.2):
                return {"_state": "CANCELLED"}
            jobs.update_progress(job_id, step / 5, f"etapa simulada {step}/5")
            self._publish_event("job.progress", "jobs", {"job_id": job_id, "progress": step / 5, "mock": True})
        data = (self.mock_backend.state.get("network") or {}).get("benchmark")
        return {"ok": True, "exit_code": 0, "data": data, "mock": True}

    def _mock_job(self, job_id: str, job_type: str, params: dict[str, Any], cancel: threading.Event, jobs: JobEngine) -> dict[str, Any]:
        """Executa jobs do modo simulado sem iniciar processos nem alterar o sistema."""
        operation = {
            "network.diagnose": "network.diagnose",
            "diagnostics.doctor": "doctor",
            "backup.create": "backup",
            "backup.verify": "backup",
            "deployment.verify": "deployment.verify",
            "deployment.dry_run": "install",
            "health.report": "health.report",
        }.get(job_type)
        for step in range(1, 4):
            if cancel.wait(0.1):
                return {"_state": "CANCELLED"}
            jobs.update_progress(job_id, step / 3, f"etapa simulada {step}/3")
        if operation is None:
            return {"ok": True, "exit_code": 0, "mock": True, "type": job_type}
        arguments = {key: value for key, value in params.items() if key not in {"confirmed", "dry_run"}}
        if job_type == "backup.verify":
            arguments = {"list": True}
        if job_type == "deployment.dry_run":
            arguments = {key: value for key, value in arguments.items() if key == "module"}
        result = self.mock_backend.execute(operation, arguments, options={"json": True, "yes": True, "dry_run": job_type == "deployment.dry_run"})
        result["mock"] = True
        result["_state"] = "SUCCEEDED" if result.get("exit_code") == 0 else "FAILED"
        return result

    # ------------------------------------------------------------------ dispatch
    def methods(self) -> dict[str, Callable[..., Any]]:
        methods: dict[str, Callable[..., Any]] = {
            "rpc.hello": self.hello,
            "rpc.methods": self.list_methods,
            "rpc.ping": lambda params, ctx: {"pong": True, "time": time.time()},
            "rpc.cancel": lambda params, ctx: {"cancelled": False, "reason": "use jobs.cancel para operações assíncronas"},
            "system.status": lambda params, ctx: self._operation("status", params, ctx),
            "system.health": lambda params, ctx: self._operation("health", params, ctx),
            "system.capabilities": self.capabilities,
            "system.version": self.hello,
            "operation.list": lambda params, ctx: {"operations": self.application.operations() if hasattr(self.application, "operations") else self._mock_operations()},
            "operation.execute": self.operation_execute,
            "cli.invoke": self.cli_invoke,
            "daemon.status": self.daemon_status,
            "daemon.shutdown": self.daemon_shutdown,
            "state.get": self.state_get,
            "events.list": self.events_list,
            "events.persisted": lambda params, ctx: {"events": self.events.persisted(params.get("limit", 50), params.get("name"))},
            "events.status": self.events_status,
            "events.subscribe": self.events_subscribe,
            "events.unsubscribe": self.events_unsubscribe,
            "jobs.list": lambda params, ctx: {"jobs": self.jobs.list(state=params.get("state"), limit=params.get("limit", 50))},
            "jobs.get": lambda params, ctx: self.jobs.get(self._required(params, "id")),
            "jobs.status": lambda params, ctx: self.jobs.get(self._required(params, "id")),
            "jobs.logs": lambda params, ctx: {"id": self._required(params, "id"), "logs": self.jobs.logs(params["id"], params.get("limit", 500))},
            "jobs.cancel": self.jobs_cancel,
            "jobs.submit": self.jobs_submit,
            "jobs.types": lambda params, ctx: {"types": [
                {"name": item.name, "module": item.module, "description": item.description, "timeout": item.timeout,
                 "arguments": sorted(item.allowed_arguments)} for item in self.jobs.types.values()]},
            "workflows.list": lambda params, ctx: {"workflows": self.workflows.definitions()},
            "workflows.get": lambda params, ctx: self.workflows.get_definition(self._required(params, "name")),
            "workflows.execute": self.workflows_execute,
            "workflows.history": lambda params, ctx: {"runs": self.workflows.history(params.get("limit", 20))},
            "providers.list": lambda params, ctx: self.providers.describe(),
            "providers.health": lambda params, ctx: self.providers.describe(),
            "capabilities.list": self.capabilities,
            "audit.list": lambda params, ctx: {"entries": audit_entries(params.get("limit", 50))},
            "observability.status": lambda params, ctx: observability_status(),
            "observability.logs": lambda params, ctx: {"logs": read_logs(params.get("lines", 50), module=params.get("module"))},
            "observability.metrics": lambda params, ctx: {**METRICS.snapshot(), "process": process_resources()},
            "observability.trace": self.observability_trace,
            "observability.health": self.health,
            "persistence.status": self.persistence_status,
            "persistence.backup": self.persistence_backup,
            "persistence.retention": lambda params, ctx: {"removed": self.database.apply_retention(), "policy": RETENTION},
        }
        for method, category in CATEGORY_METHODS.items():
            methods[method] = (lambda category: lambda params, ctx: self.state.get(
                category, refresh=params.get("refresh"), max_age=params.get("max_age")))(category)
        for alias, target in ALIASES.items():
            if alias not in methods and resolve(target) is not None:
                methods[alias] = (lambda target: lambda params, ctx: self._operation(target, params, ctx))(target)
        # Todas as operações registradas ficam disponíveis pelo identificador.
        from rice_core.application.operations import registry

        for op_id in registry():
            methods.setdefault(op_id, (lambda op_id: lambda params, ctx: self._operation(op_id, params, ctx))(op_id))
        if self.mock:
            methods.update({
                "mock.scenarios": lambda params, ctx: self.mock_backend.scenarios(),
                "mock.scenario": self.mock_scenario,
                "mock.emit": self.mock_emit,
                "mock.reset": lambda params, ctx: self.mock_backend.reset(),
            })
        return methods

    def _mock_operations(self) -> list[dict[str, Any]]:
        from rice_core.application.operations import registry

        return [operation.to_dict() for operation in registry().values()]

    @staticmethod
    def _required(params: dict[str, Any], key: str) -> Any:
        if key not in params or params[key] in (None, ""):
            raise PlatformError("INVALID_ARGUMENT", f"Parâmetro obrigatório ausente: {key}.")
        return params[key]

    @staticmethod
    def _params(params: Any) -> dict[str, Any]:
        if params is None:
            return {}
        if not isinstance(params, dict):
            raise PlatformError("INVALID_ARGUMENT", "params precisa ser um objeto.")
        return params

    def _check(self, method: str, ctx: dict[str, Any]) -> None:
        capability = METHOD_CAPABILITIES.get(method)
        if capability:
            self.permissions.check_capability(capability, ctx.get("capabilities"))

    def hello(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        requested = params.get("api_version")
        if requested is not None and str(requested) not in SUPPORTED_API_VERSIONS:
            raise PlatformError("INCOMPATIBLE_VERSION", f"Versão de API não suportada: {requested}.",
                                context={"supported": SUPPORTED_API_VERSIONS})
        protocol = params.get("protocol_version")
        if protocol is not None and str(protocol) != PROTOCOL_VERSION:
            raise PlatformError("INCOMPATIBLE_VERSION", f"Versão de protocolo não suportada: {protocol}.",
                                context={"supported": [PROTOCOL_VERSION]})
        return {
            "protocol": "JSON-RPC",
            "protocol_version": PROTOCOL_VERSION,
            "api_version": API_VERSION,
            "supported_api_versions": SUPPORTED_API_VERSIONS,
            "schema_version": SCHEMA_VERSION,
            "backend_version": __version__,
            "mode": "mock" if self.mock else "system",
            "deprecated_methods": DEPRECATED_METHODS,
            "framing": "uma mensagem JSON por linha, terminada por \\n",
            "max_message_bytes": 1024 * 1024,
        }

    def list_methods(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        return {"methods": sorted(self.methods()), "deprecated": DEPRECATED_METHODS}

    def capabilities(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        from rice_core.application.operations import registry

        description = self.permissions.describe()
        description["operations"] = [
            {"operation": op.id, "capability": op.capability, "classification": op.classification,
             "confirmation": op.confirmation, "timeout": op.timeout, "audit": op.audit, "kind": op.kind}
            for op in registry().values()
        ]
        return description

    def _operation(self, name: str, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        params = self._params(params)
        arguments = params.get("arguments", {key: value for key, value in params.items()
                                             if key not in {"options", "confirmed", "capabilities", "correlation_id"}})
        options = dict(params.get("options") or {})
        operation = resolve(name)
        if operation is not None and operation.id == "terminal" and not self.mock and ctx.get("client") != "state":
            from rice_core.application.operations import terminal_api_allowed

            forwarded: list[str] = []
            if isinstance(arguments, dict):
                raw = arguments.get("terminal_args", arguments.get("argv", []))
                if isinstance(raw, list):
                    forwarded = [str(item) for item in raw]
                elif isinstance(raw, str):
                    forwarded = [raw]
            if not terminal_api_allowed(forwarded):
                raise PlatformError("FORBIDDEN", "A API não executa comandos arbitrários do terminal. Use o CLI local para esta operação.",
                                    context={"operation": "terminal"})
        confirmed = bool(params.get("confirmed") or options.get("yes"))
        if self.mock:
            options["confirmed"] = confirmed
            return self.mock_backend.execute(name, arguments, options={**options, "json": options.get("json", True)})
        return self.application.execute(
            name, arguments, options=options, client=ctx.get("client", "api"),
            correlation_id=params.get("correlation_id") or ctx.get("correlation_id"),
            request_id=ctx.get("request_id"), requested_capabilities=ctx.get("capabilities"), confirmed=confirmed,
        )

    def operation_execute(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        name = self._required(params, "operation")
        return self._operation(str(name), {key: value for key, value in params.items() if key != "operation"}, ctx)

    def cli_invoke(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        argv = self._required(params, "argv")
        if not isinstance(argv, list):
            raise PlatformError("INVALID_ARGUMENT", "argv precisa ser uma lista.")
        operation = operation_for_argv(argv)
        if self.mock:
            return self.mock_backend.invoke_argv(argv)
        if operation is not None and operation.local_only:
            raise PlatformError("NOT_AVAILABLE", f"A operação {operation.id} depende do terminal do cliente e é executada localmente.",
                                context={"operation": operation.id, "local_only": True})
        if operation is not None and operation.id == "terminal":
            from rice_core.application.operations import terminal_api_allowed

            forwarded = [item for item in argv if item not in {"terminal", "--json", "--yes", "-y", "--dry-run", "--verbose"}]
            if not terminal_api_allowed(forwarded):
                raise PlatformError("FORBIDDEN", "A API não executa comandos arbitrários do terminal. Use o CLI local para esta operação.",
                                    context={"operation": "terminal"})
        return self.application.invoke_argv(
            argv, client=ctx.get("client", "cli"), correlation_id=ctx.get("correlation_id"), request_id=ctx.get("request_id"),
            requested_capabilities=ctx.get("capabilities"), cwd=params.get("cwd"),
        )

    def daemon_status(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        from rice_core.rpc.client import default_socket_path

        return {
            "running": True,
            "pid": os.getpid(),
            "uid": os.getuid(),
            "mode": "mock" if self.mock else "system",
            "backend_version": __version__,
            "uptime_seconds": round(time.time() - self.started_at, 3),
            "startup_ms": self.startup_ms,
            "socket": str(default_socket_path(self.mock)),
            "connections": self.connections,
            "jobs_active": self.jobs.active(),
            "events": self.events.stats(),
            "database": str(self.database.path),
            "process": process_resources(),
        }

    def daemon_shutdown(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        self.shutdown_requested.set()
        return {"stopping": True, "pid": os.getpid()}

    def state_get(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        category = params.get("category")
        if category:
            if category not in CATEGORIES:
                raise PlatformError("INVALID_ARGUMENT", f"Categoria desconhecida: {category}.", context={"categories": list(CATEGORIES)})
            return self.state.get(category, refresh=params.get("refresh"), max_age=params.get("max_age"))
        categories = params.get("categories")
        if categories:
            unknown = [item for item in categories if item not in CATEGORIES]
            if unknown:
                raise PlatformError("INVALID_ARGUMENT", f"Categorias desconhecidas: {', '.join(unknown)}.")
            return {"categories": {item: self.state.get(item, refresh=params.get("refresh")) for item in categories}}
        return self.state.get_all(refresh=params.get("refresh"))

    def events_list(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        if self.bridge is not None:
            self.bridge.poll_file()
        return {"events": self.events.list(params.get("limit", 50), params.get("name"), params.get("since")),
                "sequence": self.events.sequence}

    def events_status(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        data = self.events.stats()
        data["bridge"] = self.bridge.status() if self.bridge is not None else None
        return data

    def events_subscribe(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        connection = ctx.get("connection")
        if connection is None:
            raise PlatformError("INVALID_REQUEST", "A assinatura de eventos exige uma conexão persistente.")
        prefixes = params.get("names") or params.get("prefixes") or []
        if isinstance(prefixes, str):
            prefixes = [prefixes]
        if params.get("name"):
            prefixes = [*prefixes, params["name"]]
        since = params.get("since")
        if since is not None and (isinstance(since, bool) or not isinstance(since, int) or since < 0):
            raise PlatformError("INVALID_ARGUMENT", "since precisa ser um inteiro não negativo.")
        from rice_core.events.schema import InvalidEvent

        try:
            return connection.subscribe(prefixes, since)
        except InvalidEvent as exc:
            raise PlatformError("INVALID_ARGUMENT", str(exc)) from exc

    def events_unsubscribe(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        connection = ctx.get("connection")
        subscription_id = self._required(params, "subscription_id")
        removed = connection.unsubscribe(subscription_id) if connection is not None else self.events.unsubscribe(subscription_id)
        if not removed:
            raise PlatformError("NOT_FOUND", f"Assinatura não encontrada: {subscription_id}.")
        return {"subscription_id": subscription_id, "unsubscribed": True}

    def jobs_submit(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        job_type = self._required(params, "type")
        definition = self.jobs.types.get(job_type)
        if definition is not None:
            self.permissions.check_capability(definition.capability, ctx.get("capabilities"))
        job_params = dict(params.get("params") or {})
        if params.get("confirmed"):
            job_params["confirmed"] = True
        return self.jobs.submit(job_type, job_params, timeout=params.get("timeout"),
                                correlation_id=ctx.get("correlation_id"), idempotency_key=params.get("idempotency_key"))

    def jobs_cancel(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        job = self.jobs.cancel(self._required(params, "id"))
        audit("jobs.cancel", outcome="requested", capability="jobs.manage", client=ctx.get("client"), correlation_id=ctx.get("correlation_id"),
              detail={"job": job["id"]})
        return job

    def workflows_execute(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        name = self._required(params, "name")
        self.workflows.get_definition(name)
        if params.get("async", True):
            return self.jobs.submit("workflow.execute", {"workflow": name, "idempotency_key": params.get("idempotency_key"),
                                                         "confirmed": bool(params.get("confirmed"))},
                                    correlation_id=ctx.get("correlation_id"), idempotency_key=params.get("idempotency_key"))
        return self.workflows.execute(name, correlation_id=ctx.get("correlation_id"), idempotency_key=params.get("idempotency_key"),
                                      context={"confirmed": bool(params.get("confirmed")), "capabilities": ctx.get("capabilities")})

    def observability_trace(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        trace_id = self._required(params, "id")
        spans = TRACER.trace(str(trace_id))
        if not spans:
            raise PlatformError("NOT_FOUND", f"Trace não encontrado: {trace_id}.")
        return {"trace_id": trace_id, "spans": spans}

    def health(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        checks = []
        try:
            integrity = self.database.integrity()
            checks.append({"check": "database", "status": "OK" if integrity["ok"] else "ERROR", "detail": integrity["result"]})
        except Exception as exc:
            checks.append({"check": "database", "status": "ERROR", "detail": str(exc)})
        providers = self.providers.describe()
        for domain, info in providers["domains"].items():
            checks.append({"check": f"provider.{domain}", "status": "OK" if info["available"] else "NOT_AVAILABLE",
                           "detail": info["active"] or "nenhum provider disponível"})
        checks.append({"check": "events", "status": "OK", "detail": f"sequência {self.events.sequence}"})
        checks.append({"check": "privileges", "status": "OK" if os.getuid() != 0 else "ERROR", "detail": f"uid {os.getuid()}"})
        status = "OK" if all(item["status"] in {"OK", "NOT_AVAILABLE"} for item in checks) else "ERROR"
        return {"status": status, "checks": checks, "mode": "mock" if self.mock else "system"}

    def persistence_status(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        integrity = self.database.integrity()
        counts = {}
        for table in ("jobs", "audit", "events", "workflow_runs", "traces", "operations_history", "preferences"):
            counts[table] = self.database.query(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"]
        return {**integrity, "size_bytes": self.database.size_bytes(), "rows": counts, "retention": RETENTION,
                "recovery": self.database.recovery, "journal_mode": self.database.query("PRAGMA journal_mode")[0]["journal_mode"]}

    def mock_scenario(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        if self.mock_backend is None:
            raise PlatformError("NOT_AVAILABLE", "Os cenários simulados só existem no modo simulado.")
        domain = self._required(params, "domain")
        scenario = self._required(params, "scenario")
        try:
            return self.mock_backend.set_scenario(str(domain), str(scenario))
        except (KeyError, ValueError) as exc:
            raise PlatformError("INVALID_ARGUMENT", str(exc), context={"domain": domain, "scenario": scenario}) from exc

    def mock_emit(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        if self.mock_backend is None:
            raise PlatformError("NOT_AVAILABLE", "Os eventos simulados só existem no modo simulado.")
        name = self._required(params, "name")
        payload = params.get("payload")
        if payload is not None and not isinstance(payload, dict):
            raise PlatformError("INVALID_ARGUMENT", "payload precisa ser um objeto.")
        return self.mock_backend.emit(str(name), payload)

    def persistence_backup(self, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        from rice_core import paths

        directory = paths.rice_state() / ("mock" if self.mock else "platform") / "backups"
        name = time.strftime("rice-%Y%m%d-%H%M%S.db")
        return self.database.backup(directory / name)

    def dispatch(self, method: str, params: Any, ctx: dict[str, Any]) -> Any:
        methods = getattr(self, "_methods_cache", None)
        if methods is None:
            methods = self.methods()
            self._methods_cache = methods
        handler = methods.get(method)
        if handler is None:
            raise PlatformError("NOT_FOUND", f"Método desconhecido: {method}.", context={"method": method})
        params = self._params(params)
        self._check(method, ctx)
        if method in DEPRECATED_METHODS:
            METRICS.increment("rpc_deprecated_total", method=method)
        return handler(params, ctx)

    def close(self) -> None:
        if self.bridge is not None:
            self.bridge.stop()
        self.jobs.shutdown()
        self.database.apply_retention()
        self.database.close()

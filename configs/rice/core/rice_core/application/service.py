"""Application Service: executa operações registradas e devolve resultados normalizados."""

from __future__ import annotations

import contextlib
import io
import json
import os
import threading
import time
from typing import Any

from rice_core import __version__
from rice_core.application import legacy
from rice_core.application.errors import PlatformError, code_for_exit
from rice_core.application.operations import arguments_to_argv, operation_for_argv, registry, resolve
from rice_core.capabilities.engine import PermissionEngine, audit
from rice_core.observability.engine import METRICS, TRACER, correlation, current_correlation, log, new_id
from rice_core.security.redaction import redact, redact_data

_EXECUTION_LOCK = threading.RLock()

GLOBAL_OPTION_KEYS = {"json", "yes", "dry_run", "verbose", "timeout"}


def _global_argv(options: dict[str, Any]) -> list[str]:
    argv: list[str] = []
    if options.get("json", True):
        argv.append("--json")
    if options.get("yes"):
        argv.append("--yes")
    if options.get("dry_run"):
        argv.append("--dry-run")
    if options.get("verbose"):
        argv.append("--verbose")
    if options.get("timeout") is not None:
        timeout = options["timeout"]
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0 or timeout > 3600:
            raise PlatformError("INVALID_ARGUMENT", "timeout deve estar entre 0 e 3600 segundos.")
        argv.extend(["--timeout", str(timeout)])
    return argv


def parse_envelope(stdout: str) -> dict[str, Any] | None:
    text = stdout.strip()
    if not text.startswith("{"):
        return None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict) and {"ok", "exit_code"} <= set(payload):
        return payload
    return None


class ApplicationService:
    def __init__(self, *, permissions: PermissionEngine | None = None, enforce_permissions: bool = True) -> None:
        self.permissions = permissions or PermissionEngine()
        self.enforce_permissions = enforce_permissions

    def operations(self) -> list[dict[str, Any]]:
        return [operation.to_dict() for operation in registry().values()]

    def invoke_argv(self, argv: list[str], *, client: str = "local", correlation_id: str | None = None,
                    request_id: str | None = None, requested_capabilities: list[str] | None = None,
                    enforce_confirmation: bool = False, cwd: str | None = None) -> dict[str, Any]:
        if not isinstance(argv, list) or not all(isinstance(item, str) for item in argv):
            raise PlatformError("INVALID_ARGUMENT", "argv precisa ser uma lista de textos.")
        if len(argv) > 256 or any(len(item) > 8192 or "\x00" in item for item in argv):
            raise PlatformError("INVALID_ARGUMENT", "argv excede os limites permitidos.")
        operation = operation_for_argv(argv)
        if operation is None and argv and not any(item in {"--help", "-h", "--version"} for item in argv):
            # Argumentos inválidos continuam sendo tratados pelo analisador, que produz a mensagem da v0.1.
            pass
        confirmed = any(item in {"--yes", "-y"} for item in argv)
        dry_run = "--dry-run" in argv
        if operation is not None and self.enforce_permissions:
            if enforce_confirmation:
                self.permissions.authorize(operation, confirmed=confirmed, requested=requested_capabilities, dry_run=dry_run)
            else:
                self.permissions.authorize(operation, confirmed=True, requested=requested_capabilities, dry_run=dry_run)
        return self._execute(list(argv), operation_id=operation.id if operation else None, operation=operation,
                             client=client, correlation_id=correlation_id, request_id=request_id, cwd=cwd)

    def execute(self, name: str, arguments: dict[str, Any] | None = None, *, options: dict[str, Any] | None = None,
                client: str = "api", correlation_id: str | None = None, request_id: str | None = None,
                requested_capabilities: list[str] | None = None, confirmed: bool = False) -> dict[str, Any]:
        operation = resolve(name)
        if operation is None:
            raise PlatformError("NOT_FOUND", f"Operação desconhecida: {name}.", context={"operation": name})
        options = dict(options or {})
        unknown = set(options) - GLOBAL_OPTION_KEYS
        if unknown:
            raise PlatformError("INVALID_ARGUMENT", f"Opções desconhecidas: {', '.join(sorted(unknown))}.")
        try:
            argv = arguments_to_argv(operation, dict(arguments or {}))
        except ValueError as exc:
            raise PlatformError("INVALID_ARGUMENT", str(exc), context={"operation": operation.id}) from exc
        confirmed = confirmed or bool(options.get("yes"))
        if self.enforce_permissions:
            try:
                self.permissions.authorize(operation, confirmed=confirmed, requested=requested_capabilities,
                                           dry_run=bool(options.get("dry_run")))
            except PlatformError as exc:
                if operation.audit or exc.code == "FORBIDDEN":
                    audit(operation.id, outcome=exc.code, capability=operation.capability, classification=operation.classification,
                          client=client, correlation_id=correlation_id, request_id=request_id)
                raise
        if confirmed and "--yes" not in argv:
            options["yes"] = True
        options.setdefault("json", True)
        argv = argv + _global_argv(options)
        return self._execute(argv, operation_id=operation.id, operation=operation, client=client,
                             correlation_id=correlation_id, request_id=request_id)

    def _execute(self, argv: list[str], *, operation_id: str | None, operation, client: str,
                 correlation_id: str | None, request_id: str | None, cwd: str | None = None) -> dict[str, Any]:
        correlation_id = correlation_id or current_correlation() or new_id("cor")
        request_id = request_id or new_id("req")
        stdout = io.StringIO()
        stderr = io.StringIO()
        started = time.perf_counter()
        previous_cwd = os.getcwd()
        with correlation(correlation_id, request_id), _EXECUTION_LOCK:
            with TRACER.span("application.use_case", operation=operation_id, client=client) as use_case:
                with TRACER.span("domain.module", operation=operation_id, module=getattr(operation, "module", None),
                                 parent_span_id=use_case["span_id"]) as domain:
                  with TRACER.span("provider.adapter", operation=operation_id, module=getattr(operation, "module", None),
                                   parent_span_id=domain["span_id"]):
                    try:
                        if cwd:
                            if not os.path.isdir(cwd):
                                raise PlatformError("INVALID_ARGUMENT", "Diretório de trabalho inexistente.")
                            os.chdir(cwd)
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                            try:
                                exit_code = legacy.execute_legacy(argv)
                            except SystemExit as exc:
                                exit_code = int(exc.code or 0)
                    finally:
                        if cwd:
                            os.chdir(previous_cwd)
        duration_ms = round((time.perf_counter() - started) * 1000, 3)
        out = stdout.getvalue()
        err = stderr.getvalue()
        envelope = parse_envelope(out)
        if envelope is None:
            envelope = {
                "ok": exit_code == 0,
                "command": " ".join(item for item in argv if not item.startswith("--")),
                "exit_code": exit_code,
                "message": None,
                "data": None,
            }
        result = {
            "operation": operation_id,
            "ok": exit_code == 0,
            "exit_code": exit_code,
            "error_code": code_for_exit(exit_code),
            "message": envelope.get("message"),
            "data": redact_data(envelope.get("data")),
            "stdout": out,
            "stderr": err,
            "duration_ms": duration_ms,
            "correlation_id": correlation_id,
            "request_id": request_id,
            "backend_version": __version__,
        }
        label = operation_id or "unknown"
        METRICS.observe("operation_duration_ms", duration_ms, operation=label)
        METRICS.increment("operations_total", operation=label, status="ok" if exit_code == 0 else "error")
        try:
            from rice_core.persistence.database import get_database, utc_now

            get_database().execute(
                "INSERT INTO operations_history(timestamp, operation, exit_code, duration_ms, correlation_id, transport) VALUES (?, ?, ?, ?, ?, ?)",
                (utc_now(), label, exit_code, duration_ms, correlation_id, client),
            )
        except Exception:
            pass
        if operation is not None and operation.audit:
            audit(operation.id, outcome="ok" if exit_code == 0 else (code_for_exit(exit_code) or "error"),
                  capability=operation.capability, classification=operation.classification, client=client,
                  exit_code=exit_code, correlation_id=correlation_id, request_id=request_id, duration_ms=duration_ms,
                  detail={"argv": argv})
        log("info" if exit_code == 0 else "warning", "operação executada", module=getattr(operation, "module", "core"),
            operation=label, duration_ms=duration_ms, status="ok" if exit_code == 0 else "error",
            error_code=code_for_exit(exit_code), client=client)
        return result

    def argv_for(self, name: str, arguments: dict[str, Any] | None = None) -> list[str]:
        operation = resolve(name)
        if operation is None:
            raise PlatformError("NOT_FOUND", f"Operação desconhecida: {name}.")
        try:
            return arguments_to_argv(operation, dict(arguments or {}))
        except ValueError as exc:
            raise PlatformError("INVALID_ARGUMENT", redact(str(exc))) from exc

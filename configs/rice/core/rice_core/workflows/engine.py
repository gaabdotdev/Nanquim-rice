"""Workflow Engine declarativo.

Os arquivos YAML ficam em `modules/context-manager/workflows/`. Cada etapa chama
uma operação registrada. Não há execução de código ou de shell definido no arquivo.
"""

from __future__ import annotations

import json
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import yaml

from rice_core import paths
from rice_core.application.errors import PlatformError
from rice_core.application.operations import resolve
from rice_core.persistence.database import get_database, utc_now

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
STEP_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ALLOWED_STEP_KEYS = {"id", "operation", "arguments", "depends_on", "description", "on_failure", "condition", "compensation", "timeout"}
ALLOWED_WORKFLOW_KEYS = {"name", "version", "description", "timeout", "steps"}


def workflows_dir() -> Path:
    return paths.REPO_ROOT / "modules" / "context-manager" / "workflows"


def load_definition(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data


def validate_definition(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["a definição precisa ser um mapeamento"]
    unknown = set(data) - ALLOWED_WORKFLOW_KEYS
    if unknown:
        errors.append(f"campos desconhecidos: {', '.join(sorted(unknown))}")
    name = data.get("name")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        errors.append("name inválido")
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        return errors + ["steps precisa ser uma lista não vazia"]
    ids: list[str] = []
    for index, step in enumerate(steps):
        label = f"etapa {index + 1}"
        if not isinstance(step, dict):
            errors.append(f"{label}: precisa ser um mapeamento")
            continue
        extra = set(step) - ALLOWED_STEP_KEYS
        if extra:
            errors.append(f"{label}: campos desconhecidos: {', '.join(sorted(extra))}")
        step_id = step.get("id")
        if not isinstance(step_id, str) or not STEP_ID.fullmatch(step_id):
            errors.append(f"{label}: id inválido")
        elif step_id in ids:
            errors.append(f"{label}: id duplicado {step_id}")
        else:
            ids.append(step_id)
        for key in ("operation", "compensation"):
            operation = step.get(key)
            if key == "compensation" and operation is None:
                continue
            if isinstance(operation, dict):
                operation = operation.get("operation")
            if not isinstance(operation, str) or resolve(operation) is None:
                errors.append(f"{label}: {key} desconhecida: {operation!r}")
        if "arguments" in step and not isinstance(step["arguments"], dict):
            errors.append(f"{label}: arguments precisa ser um objeto")
        if step.get("on_failure", "stop") not in {"stop", "continue"}:
            errors.append(f"{label}: on_failure precisa ser stop ou continue")
        condition = step.get("condition")
        if condition is not None:
            if not isinstance(condition, dict) or set(condition) - {"step", "exit_code", "ok"} or condition.get("step") not in ids[:-1]:
                errors.append(f"{label}: condition inválida; use step de uma etapa anterior e exit_code ou ok")
        for dependency in step.get("depends_on") or []:
            if dependency not in ids[:-1]:
                errors.append(f"{label}: dependência {dependency!r} precisa ser uma etapa anterior")
        if any(key in step for key in ("shell", "command", "script", "exec")):
            errors.append(f"{label}: execução arbitrária não é permitida")
    return errors


class WorkflowEngine:
    def __init__(self, runner: Callable[[str, dict[str, Any], dict[str, Any]], dict[str, Any]],
                 *, publisher: Callable[..., Any] | None = None) -> None:
        self._runner = runner
        self._publisher = publisher
        self.db = get_database()

    def definitions(self) -> list[dict[str, Any]]:
        result = []
        directory = workflows_dir()
        if not directory.is_dir():
            return result
        for path in sorted(directory.glob("*.yaml")):
            try:
                data = load_definition(path)
                errors = validate_definition(data)
            except (OSError, yaml.YAMLError) as exc:
                data, errors = {}, [str(exc)]
            result.append({
                "name": (data or {}).get("name") or path.stem,
                "description": (data or {}).get("description"),
                "version": (data or {}).get("version"),
                "file": str(path.relative_to(paths.REPO_ROOT)),
                "steps": [step.get("id") for step in (data or {}).get("steps") or [] if isinstance(step, dict)],
                "valid": not errors,
                "errors": errors,
            })
        return result

    def get_definition(self, name: str) -> dict[str, Any]:
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise PlatformError("INVALID_ARGUMENT", "Nome de workflow inválido.")
        path = workflows_dir() / f"{name}.yaml"
        if path.is_symlink() or not path.is_file() or path.resolve().parent != workflows_dir().resolve():
            raise PlatformError("NOT_FOUND", f"Workflow não encontrado: {name}.")
        data = load_definition(path)
        errors = validate_definition(data)
        if errors:
            raise PlatformError("INVALID_ARGUMENT", f"Workflow inválido: {name}.", context={"errors": errors})
        return data

    def execute(self, name: str, *, cancel: threading.Event | None = None, correlation_id: str | None = None,
                context: dict[str, Any] | None = None, progress: Callable[[float, str], None] | None = None,
                idempotency_key: str | None = None, job_id: str | None = None) -> dict[str, Any]:
        definition = self.get_definition(name)
        if idempotency_key:
            previous = self.db.query(
                "SELECT result FROM workflow_runs WHERE workflow = ? AND state = 'SUCCEEDED' AND result LIKE ? ORDER BY started_at DESC LIMIT 1",
                (name, f'%"idempotency_key": "{idempotency_key}"%'),
            )
            if previous:
                stored = json.loads(previous[0]["result"])
                stored["idempotent_replay"] = True
                return stored
        run_id = f"wfr_{uuid.uuid4().hex[:16]}"
        correlation_id = correlation_id or run_id
        started = time.monotonic()
        timeout = float(definition.get("timeout") or 300)
        self.db.execute(
            "INSERT INTO workflow_runs(id, workflow, state, started_at, correlation_id, job_id) VALUES (?, ?, 'RUNNING', ?, ?, ?)",
            (run_id, name, utc_now(), correlation_id, job_id),
        )
        steps = definition["steps"]
        results: dict[str, dict[str, Any]] = {}
        completed: list[dict[str, Any]] = []
        state = "SUCCEEDED"
        logs: list[str] = []
        context = context or {}
        for index, step in enumerate(steps):
            step_id = step["id"]
            if cancel is not None and cancel.is_set():
                state = "CANCELLED"
                logs.append(f"{step_id}: cancelado antes de iniciar")
                break
            if time.monotonic() - started > timeout:
                state = "TIMED_OUT"
                logs.append(f"{step_id}: tempo limite do workflow excedido")
                break
            failed_dependency = [dep for dep in step.get("depends_on") or [] if results.get(dep, {}).get("status") not in {"SUCCEEDED", "SKIPPED"}]
            condition = step.get("condition")
            skip_reason = None
            if failed_dependency:
                skip_reason = f"dependência sem sucesso: {', '.join(failed_dependency)}"
            elif condition is not None:
                source = results.get(condition["step"], {})
                if "exit_code" in condition and source.get("exit_code") != condition["exit_code"]:
                    skip_reason = "condição de exit_code não atendida"
                if "ok" in condition and bool(source.get("ok")) != bool(condition["ok"]):
                    skip_reason = "condição de ok não atendida"
            if skip_reason:
                results[step_id] = {"id": step_id, "operation": step["operation"], "status": "SKIPPED", "reason": skip_reason}
                logs.append(f"{step_id}: ignorada ({skip_reason})")
                continue
            step_started = time.monotonic()
            try:
                outcome = self._runner(step["operation"], dict(step.get("arguments") or {}), context)
                exit_code = int(outcome.get("exit_code", 1))
                status = "SUCCEEDED" if exit_code == 0 else "FAILED"
                results[step_id] = {
                    "id": step_id,
                    "operation": step["operation"],
                    "status": status,
                    "exit_code": exit_code,
                    "ok": exit_code == 0,
                    "message": outcome.get("message"),
                    "data": outcome.get("data"),
                    "duration_ms": round((time.monotonic() - step_started) * 1000, 3),
                }
            except PlatformError as exc:
                status = "FAILED"
                results[step_id] = {"id": step_id, "operation": step["operation"], "status": status, "ok": False, "error": exc.to_dict()}
            logs.append(f"{step_id}: {results[step_id]['status']}")
            if status == "SUCCEEDED":
                completed.append(step)
            if progress is not None:
                progress((index + 1) / len(steps), f"{step_id}: {status}")
            if self._publisher is not None:
                try:
                    self._publisher("workflow.step.finished", "workflows", {"run_id": run_id, "workflow": name, "step": step_id, "status": status},
                                    correlation_id=correlation_id)
                except TypeError:
                    self._publisher("workflow.step.finished", "workflows", {"run_id": run_id, "workflow": name, "step": step_id, "status": status})
            if status == "FAILED" and step.get("on_failure", "stop") == "stop":
                state = "FAILED"
                break
            if status == "FAILED":
                state = "COMPLETED_WITH_ERRORS" if state == "SUCCEEDED" else state

        compensations = []
        if state in {"FAILED", "CANCELLED", "TIMED_OUT"}:
            for step in reversed(completed):
                compensation = step.get("compensation")
                if not compensation:
                    continue
                operation = compensation.get("operation") if isinstance(compensation, dict) else compensation
                arguments = compensation.get("arguments", {}) if isinstance(compensation, dict) else {}
                try:
                    outcome = self._runner(operation, dict(arguments), context)
                    compensations.append({"step": step["id"], "operation": operation, "exit_code": outcome.get("exit_code")})
                except PlatformError as exc:
                    compensations.append({"step": step["id"], "operation": operation, "error": exc.to_dict()})

        result = {
            "run_id": run_id,
            "workflow": name,
            "state": state,
            "correlation_id": correlation_id,
            "duration_ms": round((time.monotonic() - started) * 1000, 3),
            "steps": [results[step["id"]] for step in steps if step["id"] in results],
            "logs": logs,
            "compensations": compensations,
            "rollback": "somente compensações declaradas foram executadas; operações externas não são revertidas como transação",
            "idempotency_key": idempotency_key,
        }
        self.db.execute(
            "UPDATE workflow_runs SET state = ?, finished_at = ?, result = ? WHERE id = ?",
            (state, utc_now(), json.dumps(result, ensure_ascii=False, default=str), run_id),
        )
        return result

    def history(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT id, workflow, state, started_at, finished_at, correlation_id, job_id FROM workflow_runs ORDER BY started_at DESC LIMIT ?",
            (max(1, min(int(limit), 500)),),
        )
        return rows

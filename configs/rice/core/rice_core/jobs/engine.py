"""Job Engine: execução assíncrona com estados, progresso, cancelamento e persistência.

Somente tipos registrados podem ser executados. Cada tipo corresponde a uma
operação conhecida; o cliente não envia comandos nem scripts arbitrários.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from rice_core import paths
from rice_core.application.errors import PlatformError
from rice_core.observability.engine import METRICS, log
from rice_core.persistence.database import get_database, utc_now
from rice_core.security.redaction import redact

STATES = ("QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCEL_REQUESTED", "CANCELLED", "TIMED_OUT")
TERMINAL_STATES = {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}
ID_PATTERN = re.compile(r"^job_[a-f0-9]{16}$")
MAX_LOG_LINES = 2000


@dataclass
class JobType:
    name: str
    module: str
    description: str
    operation: str | None = None
    timeout: float = 300.0
    capability: str = "jobs.manage"
    handler: Callable[..., dict[str, Any]] | None = None
    allowed_arguments: set[str] = field(default_factory=set)


def rice_executable() -> list[str]:
    return [sys.executable, str(paths.REPO_ROOT / "rice")]


class JobEngine:
    def __init__(self, *, max_workers: int = 2, event_publisher: Callable[..., Any] | None = None,
                 argv_builder: Callable[[str, dict[str, Any]], list[str]] | None = None,
                 mock_runner: Callable[..., dict[str, Any]] | None = None) -> None:
        self.types: dict[str, JobType] = {}
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="rice-job")
        self._processes: dict[str, subprocess.Popen] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._lock = threading.RLock()
        self._publish = event_publisher
        self._argv_builder = argv_builder
        self._mock_runner = mock_runner
        self.max_workers = max_workers
        self.db = get_database()
        self._register_defaults()
        self.recover()

    def _register_defaults(self) -> None:
        defaults = [
            JobType("network.benchmark", "network", "Benchmark de rede", "network.benchmark", 600,
                    allowed_arguments={"lan", "host", "reverse", "udp", "bandwidth", "duration", "tool", "accept_license", "no_save"}),
            JobType("network.diagnose", "network", "Diagnóstico de conectividade", "network.diagnose", 120,
                    allowed_arguments={"target", "save"}),
            JobType("diagnostics.doctor", "core", "Diagnóstico unificado", "doctor", 300, allowed_arguments={"module"}),
            JobType("backup.create", "core", "Backup do ambiente", "backup", 900, allowed_arguments={"label"}),
            JobType("backup.verify", "core", "Verificação de integridade de um backup", "backup", 300, allowed_arguments={"verify"}),
            JobType("deployment.verify", "core", "Verificação do deployment", "deployment.verify", 300, allowed_arguments={"module"}),
            JobType("deployment.dry_run", "core", "Plano de instalação sem alterações", "install", 300,
                    allowed_arguments={"module", "dry_run"}),
            JobType("health.report", "system-health", "Relatório de saúde do sistema", "health.report", 120, allowed_arguments=set()),
        ]
        for job_type in defaults:
            self.types[job_type.name] = job_type

    def register(self, job_type: JobType) -> None:
        self.types[job_type.name] = job_type

    def recover(self) -> int:
        """Jobs que estavam em execução quando o daemon parou são marcados como interrompidos."""
        rows = self.db.query("SELECT id, pid, state FROM jobs WHERE state IN ('QUEUED', 'RUNNING', 'CANCEL_REQUESTED')")
        for row in rows:
            pid = row.get("pid")
            if pid and row["state"] != "QUEUED":
                _terminate_group(int(pid))
            self.db.execute(
                "UPDATE jobs SET state = 'FAILED', finished_at = ?, error = ?, pid = NULL WHERE id = ?",
                (utc_now(), json.dumps({"code": "INTERRUPTED", "message": "O daemon foi reiniciado antes da conclusão do job."}), row["id"]),
            )
        return len(rows)

    def submit(self, job_type: str, params: dict[str, Any] | None = None, *, timeout: float | None = None,
               correlation_id: str | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
        if job_type not in self.types:
            raise PlatformError("NOT_FOUND", f"Tipo de job desconhecido: {job_type}.", context={"available": sorted(self.types)})
        definition = self.types[job_type]
        params = dict(params or {})
        if not isinstance(params, dict):
            raise PlatformError("INVALID_ARGUMENT", "params precisa ser um objeto.")
        unknown = sorted(set(params) - definition.allowed_arguments)
        if unknown and definition.handler is None:
            raise PlatformError("INVALID_ARGUMENT", f"Parâmetros não aceitos por {job_type}: {', '.join(unknown)}.")
        if job_type == "deployment.dry_run":
            params["dry_run"] = True
        if idempotency_key is not None:
            if not isinstance(idempotency_key, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", idempotency_key):
                raise PlatformError("INVALID_ARGUMENT", "Identificador de idempotência inválido.")
            existing = self.db.query("SELECT id FROM jobs WHERE idempotency_key = ?", (idempotency_key,))
            if existing:
                job = self.get(existing[0]["id"])
                job["idempotent_replay"] = True
                return job
        job_id = f"job_{uuid.uuid4().hex[:16]}"
        effective_timeout = float(timeout or definition.timeout)
        if effective_timeout <= 0 or effective_timeout > 3600:
            raise PlatformError("INVALID_ARGUMENT", "timeout deve estar entre 0 e 3600 segundos.")
        self.db.execute(
            """INSERT INTO jobs(id, type, module, state, progress, created_at, timeout, correlation_id, idempotency_key, params)
               VALUES (?, ?, ?, 'QUEUED', 0, ?, ?, ?, ?, ?)""",
            (job_id, job_type, definition.module, utc_now(), effective_timeout, correlation_id, idempotency_key,
             json.dumps(params, ensure_ascii=False, default=str)),
        )
        self._cancel[job_id] = threading.Event()
        self._log(job_id, "job", f"Job {job_type} enfileirado.")
        self._emit("job.queued", job_id, {"type": job_type})
        METRICS.increment("jobs_submitted_total", type=job_type)
        METRICS.gauge("job_queue_size", self._queued())
        self._executor.submit(self._run, job_id)
        return self.get(job_id)

    def _queued(self) -> int:
        return int(self.db.query("SELECT COUNT(*) AS n FROM jobs WHERE state = 'QUEUED'")[0]["n"])

    def _emit(self, name: str, job_id: str, payload: dict[str, Any]) -> None:
        if self._publish is None:
            return
        try:
            self._publish(name, "jobs", {"job_id": job_id, **payload})
        except Exception:
            pass

    def _log(self, job_id: str, stream: str, line: str) -> None:
        count = self.db.query("SELECT COUNT(*) AS n FROM job_logs WHERE job_id = ?", (job_id,))[0]["n"]
        if count >= MAX_LOG_LINES:
            return
        self.db.execute(
            "INSERT INTO job_logs(job_id, seq, timestamp, stream, line) VALUES (?, ?, ?, ?, ?)",
            (job_id, int(count) + 1, utc_now(), stream, redact(line)[:4000]),
        )

    def _set(self, job_id: str, **fields: Any) -> None:
        if not fields:
            return
        assignments = ", ".join(f"{key} = ?" for key in fields)
        self.db.execute(f"UPDATE jobs SET {assignments} WHERE id = ?", (*fields.values(), job_id))

    def _state(self, job_id: str) -> str:
        rows = self.db.query("SELECT state FROM jobs WHERE id = ?", (job_id,))
        return rows[0]["state"] if rows else "FAILED"

    def _run(self, job_id: str) -> None:
        job = self.get(job_id)
        definition = self.types[job["type"]]
        cancel = self._cancel.setdefault(job_id, threading.Event())
        if cancel.is_set() or job["state"] == "CANCEL_REQUESTED":
            self._finish(job_id, "CANCELLED", error={"code": "CANCELLED", "message": "Cancelado antes de iniciar."})
            return
        started = time.monotonic()
        self._set(job_id, state="RUNNING", started_at=utc_now(), progress=0.05)
        self._emit("job.started", job_id, {"type": job["type"]})
        self._log(job_id, "job", "Execução iniciada.")
        params = job.get("params") or {}
        try:
            if definition.handler is None and self._mock_runner is not None:
                result = self._mock_runner(job_id, job["type"], params, cancel, self)
                state = result.pop("_state", "SUCCEEDED")
                self._finish(job_id, state, result=result, duration=time.monotonic() - started)
                return
            if definition.handler is not None:
                result = definition.handler(job_id, params, cancel, self)
                state = result.pop("_state", "SUCCEEDED")
                self._finish(job_id, state, result=result, duration=time.monotonic() - started)
                return
            self._run_process(job_id, definition, params, cancel, float(job["timeout"] or definition.timeout), started)
        except Exception as exc:
            log("error", "falha no job", module="jobs", operation=job["type"], error_code="INTERNAL_ERROR", error=str(exc))
            self._finish(job_id, "FAILED", error={"code": "INTERNAL_ERROR", "message": redact(str(exc))}, duration=time.monotonic() - started)
        finally:
            with self._lock:
                self._processes.pop(job_id, None)
            METRICS.gauge("job_queue_size", self._queued())

    def _run_process(self, job_id: str, definition: JobType, params: dict[str, Any], cancel: threading.Event,
                     timeout: float, started: float) -> None:
        if self._argv_builder is None or definition.operation is None:
            raise PlatformError("NOT_CONFIGURED", f"O tipo {definition.name} não possui execução configurada.")
        argv = self._argv_builder(definition.operation, params)
        env = os.environ.copy()
        env["RICE_APPLICATION_LOCAL"] = "1"
        env["RICE_JOB_ID"] = job_id
        process = subprocess.Popen(
            [*rice_executable(), *argv, "--json"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            env=env,
            cwd=str(paths.REPO_ROOT),
            start_new_session=True,
        )
        with self._lock:
            self._processes[job_id] = process
        self._set(job_id, pid=process.pid, progress=0.1)
        output: dict[str, list[str]] = {"stdout": [], "stderr": []}

        def reader(stream, name: str) -> None:
            for line in iter(stream.readline, ""):
                output[name].append(line)
                self._log(job_id, name, line.rstrip("\n"))
            stream.close()

        threads = [
            threading.Thread(target=reader, args=(process.stdout, "stdout"), daemon=True),
            threading.Thread(target=reader, args=(process.stderr, "stderr"), daemon=True),
        ]
        for thread in threads:
            thread.start()

        deadline = started + timeout
        outcome = None
        last_progress = 0.1
        while True:
            code = process.poll()
            if code is not None:
                break
            elapsed = time.monotonic() - started
            progress = min(0.9, 0.1 + 0.8 * elapsed / timeout)
            if progress - last_progress >= 0.05:
                self._set(job_id, progress=round(progress, 3))
                self._emit("job.progress", job_id, {"progress": round(progress, 3)})
                last_progress = progress
            if cancel.is_set():
                self._set(job_id, state="CANCEL_REQUESTED")
                _terminate_group(process.pid, process)
                outcome = "CANCELLED"
                break
            if time.monotonic() > deadline:
                _terminate_group(process.pid, process)
                outcome = "TIMED_OUT"
                break
            time.sleep(0.1)
        process.wait()
        for thread in threads:
            thread.join(timeout=5)
        # Garante que nenhum processo do grupo continue antes de registrar o estado final.
        _ensure_group_gone(process.pid)
        duration = time.monotonic() - started
        stdout = "".join(output["stdout"])
        stderr = "".join(output["stderr"])
        payload: Any
        try:
            payload = json.loads(stdout) if stdout.strip() else None
        except json.JSONDecodeError:
            payload = {"stdout": stdout[-20000:]}
        if outcome == "CANCELLED":
            self._finish(job_id, "CANCELLED", error={"code": "CANCELLED", "message": "Cancelado pelo cliente; o processo foi encerrado."},
                         result={"partial_output": payload}, duration=duration)
        elif outcome == "TIMED_OUT":
            self._finish(job_id, "TIMED_OUT", error={"code": "TIMEOUT", "message": f"Tempo limite de {timeout:g} s excedido; o processo foi encerrado."},
                         result={"partial_output": payload}, duration=duration)
        elif process.returncode == 0:
            self._finish(job_id, "SUCCEEDED", result=payload, duration=duration)
        else:
            message = stderr.strip() or (payload.get("message") if isinstance(payload, dict) else None) or f"código de saída {process.returncode}"
            self._finish(job_id, "FAILED", result=payload,
                         error={"code": "PROVIDER_ERROR", "message": redact(str(message))[:1000], "exit_code": process.returncode},
                         duration=duration)

    def _finish(self, job_id: str, state: str, *, result: Any = None, error: Any = None, duration: float | None = None) -> None:
        self._set(
            job_id,
            state=state,
            finished_at=utc_now(),
            progress=1.0 if state == "SUCCEEDED" else self.get(job_id)["progress"],
            result=json.dumps(result, ensure_ascii=False, default=str) if result is not None else None,
            error=json.dumps(error, ensure_ascii=False, default=str) if error is not None else None,
            pid=None,
        )
        self._log(job_id, "job", f"Estado final: {state}.")
        self._emit(f"job.{state.lower()}", job_id, {"state": state})
        METRICS.increment("jobs_finished_total", state=state)
        if duration is not None:
            METRICS.observe("job_duration_ms", duration * 1000, type=self.get(job_id)["type"])
        self._cancel.pop(job_id, None)

    @staticmethod
    def _decode(row: dict[str, Any]) -> dict[str, Any]:
        for key in ("result", "error", "params"):
            if row.get(key):
                try:
                    row[key] = json.loads(row[key])
                except (json.JSONDecodeError, TypeError):
                    pass
        row["cancel_requested"] = bool(row.get("cancel_requested"))
        return row

    def get(self, job_id: str) -> dict[str, Any]:
        if not isinstance(job_id, str) or not ID_PATTERN.fullmatch(job_id):
            raise PlatformError("INVALID_ARGUMENT", "Identificador de job inválido.")
        rows = self.db.query("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if not rows:
            raise PlatformError("NOT_FOUND", f"Job não encontrado: {job_id}.")
        return self._decode(rows[0])

    def list(self, *, state: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 500))
        if state:
            if state not in STATES:
                raise PlatformError("INVALID_ARGUMENT", f"Estado inválido: {state}.", context={"states": list(STATES)})
            rows = self.db.query("SELECT * FROM jobs WHERE state = ? ORDER BY created_at DESC LIMIT ?", (state, limit))
        else:
            rows = self.db.query("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,))
        return [self._decode(row) for row in rows]

    def logs(self, job_id: str, limit: int = 500) -> list[dict[str, Any]]:
        self.get(job_id)
        limit = max(1, min(int(limit), MAX_LOG_LINES))
        return self.db.query("SELECT seq, timestamp, stream, line FROM job_logs WHERE job_id = ? ORDER BY seq LIMIT ?", (job_id, limit))

    def cancel(self, job_id: str) -> dict[str, Any]:
        job = self.get(job_id)
        if job["state"] in TERMINAL_STATES:
            raise PlatformError("CONFLICT", f"O job {job_id} já terminou com estado {job['state']}.", context={"state": job["state"]})
        event = self._cancel.setdefault(job_id, threading.Event())
        event.set()
        if job["state"] == "QUEUED":
            self._set(job_id, cancel_requested=1, state="CANCEL_REQUESTED")
        else:
            self._set(job_id, cancel_requested=1, state="CANCEL_REQUESTED")
        self._log(job_id, "job", "Cancelamento solicitado.")
        return self.get(job_id)

    def update_progress(self, job_id: str, progress: float, message: str | None = None) -> None:
        progress = max(0.0, min(1.0, float(progress)))
        self._set(job_id, progress=progress)
        if message:
            self._log(job_id, "job", message)
        self._emit("job.progress", job_id, {"progress": progress, "message": message})

    def active(self) -> int:
        return int(self.db.query("SELECT COUNT(*) AS n FROM jobs WHERE state IN ('QUEUED','RUNNING','CANCEL_REQUESTED')")[0]["n"])

    def shutdown(self) -> None:
        for job_id, event in list(self._cancel.items()):
            event.set()
        with self._lock:
            processes = list(self._processes.values())
        for process in processes:
            _terminate_group(process.pid, process)
        self._executor.shutdown(wait=True, cancel_futures=True)


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # Processos zumbis ainda aparecem no grupo; verifica se há algum que não seja zumbi.
    try:
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                stat = (entry / "stat").read_text()
            except OSError:
                continue
            fields = stat.rsplit(")", 1)[1].split()
            state, pgrp = fields[0], int(fields[2])
            if pgrp == pgid and state != "Z":
                return True
        return False
    except OSError:
        return True


def _terminate_group(pid: int, process: subprocess.Popen | None = None) -> None:
    for sig, wait in ((signal.SIGTERM, 3.0), (signal.SIGKILL, 3.0)):
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            if process is not None:
                try:
                    process.send_signal(sig)
                except ProcessLookupError:
                    pass
        if process is not None:
            try:
                process.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline and _group_alive(pid):
            time.sleep(0.05)
        if not _group_alive(pid):
            return


def _ensure_group_gone(pid: int) -> None:
    if _group_alive(pid):
        _terminate_group(pid)

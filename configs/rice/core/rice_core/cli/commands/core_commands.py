"""Comandos gerais: status, doctor, modules, events e logs."""

from __future__ import annotations

import json
import platform
import time
from pathlib import Path

from rice_core import __version__, paths
from rice_core.deployment import engine
from rice_core.diagnostics.doctor import run_doctor, summarize
from rice_core.events import bus
from rice_core.ipc import hyprland
from rice_core.logging.logger import log_path, read
from rice_core.modules.registry import discover
from rice_core.output import EXIT_ERROR, EXIT_OK, EXIT_UNAVAILABLE, EXIT_USAGE, Result
from rice_core.process import run


def status(args, ctx) -> Result:
    modules = discover()
    data = {
        "rice_version": __version__,
        "repository": str(paths.REPO_ROOT),
        "kernel": platform.release(),
        "hyprland_ipc": hyprland.available(),
        "modules": len(modules),
        "managed_files": len(engine.load_manifest().get("entries", [])),
        "events": bus.watcher_running(),
        "state_directory": str(paths.rice_state()),
    }
    if hyprland.available():
        try:
            workspace = hyprland.request_json("activeworkspace", timeout=ctx.timeout)
            data["active_workspace"] = workspace.get("name")
        except Exception as exc:
            data["active_workspace_error"] = str(exc)
    return Result(EXIT_OK, data, "Estado do RICE.")


def doctor(args, ctx) -> Result:
    results = run_doctor(ctx, getattr(args, "module", None))
    summary = summarize(results)
    lines = []
    for item in results:
        if not ctx.verbose and item["status"] == "OK" and getattr(args, "only_problems", False):
            continue
        lines.append(f"[{item['status']:<13}] {item['module']:<20} {item['check']}: {item['detail']}")
    lines.append("Resumo: " + ", ".join(f"{key}={value}" for key, value in summary.items()))
    data = {"summary": summary, "checks": results}
    output = getattr(args, "output", None)
    if output:
        target = Path(output).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        lines.append(f"Relatório salvo em {target}")
    code = EXIT_ERROR if summary["ERROR"] else EXIT_OK
    return Result(code, data, "Diagnóstico do RICE.", lines)


def modules_command(args, ctx) -> Result:
    action = getattr(args, "modules_action", None) or "list"
    rows = []
    verification = engine.verify()
    for module in discover():
        commands = (module.manifest.get("dependencies") or {}).get("commands") or []
        missing = []
        from rice_core.process import command_exists
        for command in commands:
            if not command_exists(str(command)):
                missing.append(command)
        deployed = [item for item in verification if item["module"] == module.name]
        if module.errors:
            state = "ERROR"
        elif module.deploy and not deployed:
            state = "NOT_DEPLOYED"
        elif deployed and any(item["status"] != "OK" for item in deployed):
            state = "MODIFIED"
        elif deployed:
            state = "DEPLOYED"
        else:
            state = "AVAILABLE"
        rows.append({
            "name": module.name,
            "version": module.version,
            "description": module.manifest.get("description"),
            "commands": module.cli_names,
            "state": state,
            "missing_commands": missing,
            "errors": module.errors,
            "deploy_entries": len(module.deploy),
        })
    lines = [f"{row['state']:<13} {row['name']:<22} {row['version']:<8} {row['description']}" for row in rows]
    if action == "status":
        for row in rows:
            if row["missing_commands"]:
                lines.append(f"  {row['name']}: comandos ausentes: {', '.join(row['missing_commands'])}")
    return Result(EXIT_OK, rows, f"{len(rows)} módulo(s).", lines)


def events_command(args, ctx) -> Result:
    action = getattr(args, "events_action", None)
    if action == "status":
        data = bus.watcher_running()
        data["stored_events"] = len(bus.recent(limit=100000))
        return Result(EXIT_OK, data, "Estado do sistema de eventos.")
    if action == "watch":
        from rice_core.events.watcher import run_watcher

        try:
            summary = run_watcher(getattr(args, "duration", None))
        except RuntimeError as exc:
            return Result(EXIT_ERROR, message=str(exc))
        except KeyboardInterrupt:
            return Result(EXIT_OK, message="Observador encerrado.")
        return Result(EXIT_OK, summary, "Observador de eventos encerrado.")
    if action == "follow" or getattr(args, "follow", False):
        if ctx.json:
            return _follow_json(args)
        path = bus.events_file()
        position = path.stat().st_size if path.exists() else 0
        print("Aguardando eventos. Ctrl+C encerra.", flush=True)
        try:
            while True:
                if path.exists():
                    with path.open("r", encoding="utf-8") as handle:
                        handle.seek(position)
                        for line in handle:
                            _print_event(json.loads(line))
                        position = handle.tell()
                time.sleep(0.5)
        except KeyboardInterrupt:
            return Result(EXIT_OK)
    records = bus.recent(getattr(args, "limit", 20), getattr(args, "name", None))
    lines = [_event_line(record) for record in records]
    if not records:
        lines.append("Nenhum evento registrado. Execute rice events watch para iniciar os adaptadores.")
    return Result(EXIT_OK, records, "", lines)


def _follow_json(args) -> Result:
    path = bus.events_file()
    position = path.stat().st_size if path.exists() else 0
    try:
        while True:
            if path.exists():
                with path.open("r", encoding="utf-8") as handle:
                    handle.seek(position)
                    for line in handle:
                        print(line.rstrip(), flush=True)
                    position = handle.tell()
            time.sleep(0.5)
    except KeyboardInterrupt:
        return Result(EXIT_OK)


def _event_line(record: dict) -> str:
    payload = json.dumps(record.get("payload", {}), ensure_ascii=False, default=str)
    return f"{record.get('timestamp')}  {record.get('name'):28} {record.get('source'):16} {payload}"


def _print_event(record: dict) -> None:
    print(_event_line(record), flush=True)


def logs_command(args, ctx) -> Result:
    if getattr(args, "follow", False):
        path = log_path()
        position = path.stat().st_size if path.exists() else 0
        try:
            while True:
                if path.exists():
                    with path.open("r", encoding="utf-8", errors="replace") as handle:
                        handle.seek(position)
                        for line in handle:
                            print(line.rstrip(), flush=True)
                        position = handle.tell()
                time.sleep(0.5)
        except KeyboardInterrupt:
            return Result(EXIT_OK)
    lines = read(getattr(args, "lines", 50))
    if not lines:
        return Result(EXIT_OK, [], f"Nenhum log em {log_path()}.")
    records = []
    for line in lines:
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            records.append({"message": line})
    return Result(EXIT_OK, records, "", lines)


def lock_command(args, ctx) -> Result:
    script = paths.REPO_ROOT / "modules/system-services/scripts/lock.sh"
    if not script.is_file():
        return Result(EXIT_UNAVAILABLE, message="Script de bloqueio ausente.")
    if ctx.dry_run:
        return Result(EXIT_OK, {"command": [str(script)]}, "Dry-run: a sessão seria bloqueada.")
    completed = run(["bash", str(script)], timeout=ctx.timeout)
    if completed.missing:
        return Result(EXIT_UNAVAILABLE, message=completed.stderr)
    if not completed.ok:
        return Result(EXIT_UNAVAILABLE if completed.returncode == 3 else EXIT_ERROR, {"output": completed.stdout + completed.stderr},
                      (completed.stderr or completed.stdout).strip() or "Não foi possível bloquear a sessão.")
    return Result(EXIT_OK, message=(completed.stdout or "Sessão bloqueada.").strip())


def usage_error(message: str) -> Result:
    return Result(EXIT_USAGE, message=message)

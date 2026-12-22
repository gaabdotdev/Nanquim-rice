"""Comandos da plataforma v0.2: daemon, api, state, jobs, workflow, observability, dev e completion."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from rice_core.application.errors import PlatformError
from rice_core.daemon import lifecycle
from rice_core.output import EXIT_ERROR, EXIT_OK, EXIT_UNAVAILABLE, EXIT_USAGE, Result
from rice_core.rpc.client import RpcClient, RpcClientError, default_socket_path

PLATFORM_COMMANDS = {"daemon", "api", "state", "jobs", "workflow", "observability", "dev", "completion", "palette", "operations", "island"}


def _client(mock: bool = False, *, autostart: bool = True, timeout: float = 60.0) -> RpcClient:
    if autostart and not lifecycle.ensure_running(mock):
        raise PlatformError("NOT_AVAILABLE", "O daemon do RICE não está disponível.")
    return RpcClient(default_socket_path(mock), timeout=timeout, mock=mock)


def _call(method: str, params: dict[str, Any] | None = None, *, mock: bool = False, autostart: bool = True) -> Any:
    with _client(mock, autostart=autostart) as client:
        return client.call(method, params or {})


def _parser(name: str, description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=f"rice {name}", description=description)
    return parser


def _lines(data: Any) -> list[str]:
    from rice_core.output import format_data

    return format_data(data).splitlines() if data is not None else []


# ---------------------------------------------------------------------- daemon
def daemon_command(argv: list[str], as_json: bool) -> Result:
    parser = _parser("daemon", "administra o rice-daemon")
    parser.add_argument("action", nargs="?", choices=["status", "start", "stop", "restart", "logs"], default="status")
    parser.add_argument("--lines", type=int, default=50)
    parser.add_argument("--mock", action="store_true", help="atua sobre o daemon do modo simulado")
    args = parser.parse_args(argv)
    mock = args.mock or os.environ.get("RICE_MOCK") == "1"
    try:
        if args.action == "status":
            data = lifecycle.status(mock)
            return Result(EXIT_OK, data, "Daemon em execução." if data["running"] else "Daemon parado.")
        if args.action == "start":
            data = lifecycle.start(mock)
            return Result(EXIT_OK, data, "Daemon já estava em execução." if data.get("already_running") else "Daemon iniciado.")
        if args.action == "stop":
            data = lifecycle.stop(mock)
            return Result(EXIT_OK, data, "Daemon encerrado." if data.get("was_running") else "Daemon não estava em execução.")
        if args.action == "restart":
            stopped = lifecycle.stop(mock)
            started = lifecycle.start(mock)
            return Result(EXIT_OK, {"stop": stopped, "start": started}, "Daemon reiniciado.")
        from rice_core.logging.logger import read

        lines = read(args.lines)
        records = []
        for line in lines:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                records.append({"message": line})
        return Result(EXIT_OK, records, "" if records else "Nenhum log registrado.", [] if as_json else lines)
    except RuntimeError as exc:
        return Result(EXIT_ERROR, message=str(exc))


# ---------------------------------------------------------------------- api
def api_command(argv: list[str]) -> Result:
    parser = _parser("api", "consulta a API local")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="estado da API e versões")
    sub.add_parser("capabilities", help="capacidades e operações")
    sub.add_parser("methods", help="métodos JSON-RPC disponíveis")
    sub.add_parser("operations", help="operações registradas")
    call = sub.add_parser("call", help="chama um método JSON-RPC")
    call.add_argument("method")
    call.add_argument("--params", default="{}", help="parâmetros em JSON")
    call.add_argument("--mock", action="store_true")
    args = parser.parse_args(argv)
    mock = getattr(args, "mock", False) or os.environ.get("RICE_MOCK") == "1"
    try:
        if args.action == "status":
            hello = _call("rpc.hello", {}, mock=mock)
            status = lifecycle.status(mock)
            return Result(EXIT_OK, {**hello, "socket": status["socket"], "socket_mode": status["socket_mode"],
                                    "transport": "Unix Domain Socket", "running": status["running"]}, "API local.")
        if args.action == "capabilities":
            return Result(EXIT_OK, _call("system.capabilities", {}, mock=mock), "Capacidades.")
        if args.action == "methods":
            return Result(EXIT_OK, _call("rpc.methods", {}, mock=mock), "Métodos JSON-RPC.")
        if args.action == "operations":
            return Result(EXIT_OK, _call("operation.list", {}, mock=mock), "Operações registradas.")
        try:
            params = json.loads(args.params)
        except json.JSONDecodeError as exc:
            return Result(EXIT_USAGE, message=f"--params precisa ser JSON válido: {exc}")
        result = _call(args.method, params, mock=mock)
        code = EXIT_OK
        if isinstance(result, dict) and isinstance(result.get("exit_code"), int):
            code = result["exit_code"]
        return Result(code, result, f"{args.method}.")
    except PlatformError as exc:
        return _platform_failure(exc)


# ---------------------------------------------------------------------- state
def state_command(argv: list[str]) -> Result:
    parser = _parser("state", "consulta o estado agregado")
    parser.add_argument("category", nargs="?", help="system, hardware, network, media, desktop, terminal, power, services, security ou context")
    parser.add_argument("--refresh", action="store_true", help="ignora o cache")
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args(argv)
    mock = args.mock or os.environ.get("RICE_MOCK") == "1"
    try:
        params: dict[str, Any] = {"refresh": True if args.refresh else None}
        if args.category:
            params["category"] = args.category
        return Result(EXIT_OK, _call("state.get", params, mock=mock), "Estado.")
    except PlatformError as exc:
        return _platform_failure(exc)


# ---------------------------------------------------------------------- jobs
def jobs_command(argv: list[str]) -> Result:
    parser = _parser("jobs", "operações assíncronas")
    sub = parser.add_subparsers(dest="action")
    listing = sub.add_parser("list", help="lista jobs")
    listing.add_argument("--state")
    listing.add_argument("--limit", type=int, default=50)
    for name in ("status", "get", "logs", "cancel"):
        item = sub.add_parser(name)
        item.add_argument("id")
    sub.add_parser("types", help="tipos de job disponíveis")
    submit = sub.add_parser("submit", help="inicia um job de um tipo registrado")
    submit.add_argument("type")
    submit.add_argument("--params", default="{}")
    submit.add_argument("--timeout", type=float)
    submit.add_argument("--idempotency-key")
    submit.add_argument("--wait", action="store_true", help="aguarda a conclusão")
    args = parser.parse_args(argv)
    mock = os.environ.get("RICE_MOCK") == "1"
    action = args.action or "list"
    try:
        if action == "list":
            data = _call("jobs.list", {"state": getattr(args, "state", None), "limit": getattr(args, "limit", 50)}, mock=mock)
            jobs = data["jobs"]
            lines = [f"{job['id']}  {job['state']:<17} {job['type']:<24} {job['created_at']}" for job in jobs]
            if not jobs:
                lines = ["Nenhum job registrado."]
            return Result(EXIT_OK, jobs, f"{len(jobs)} job(s).", lines)
        if action in {"status", "get"}:
            return Result(EXIT_OK, _call("jobs.get", {"id": args.id}, mock=mock), f"Job {args.id}.")
        if action == "logs":
            data = _call("jobs.logs", {"id": args.id}, mock=mock)
            lines = [f"{item['timestamp']} [{item['stream']}] {item['line']}" for item in data["logs"]]
            return Result(EXIT_OK, data, "", lines or ["Sem registros."])
        if action == "cancel":
            return Result(EXIT_OK, _call("jobs.cancel", {"id": args.id}, mock=mock), "Cancelamento solicitado.")
        if action == "types":
            return Result(EXIT_OK, _call("jobs.types", {}, mock=mock), "Tipos de job.")
        try:
            params = json.loads(args.params)
        except json.JSONDecodeError as exc:
            return Result(EXIT_USAGE, message=f"--params precisa ser JSON válido: {exc}")
        job = _call("jobs.submit", {"type": args.type, "params": params, "timeout": args.timeout,
                                    "idempotency_key": args.idempotency_key}, mock=mock)
        if args.wait:
            import time

            while job["state"] not in {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}:
                time.sleep(0.2)
                job = _call("jobs.get", {"id": job["id"]}, mock=mock)
            return Result(EXIT_OK if job["state"] == "SUCCEEDED" else EXIT_ERROR, job, f"Job {job['id']}: {job['state']}.")
        return Result(EXIT_OK, job, f"Job {job['id']} enfileirado.")
    except PlatformError as exc:
        return _platform_failure(exc)


# ---------------------------------------------------------------------- workflows
def workflow_command(argv: list[str]) -> Result:
    parser = _parser("workflow", "workflows declarativos")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("list")
    show = sub.add_parser("show")
    show.add_argument("name")
    execute = sub.add_parser("execute")
    execute.add_argument("name")
    execute.add_argument("--wait", action="store_true")
    execute.add_argument("--sync", action="store_true", help="executa sem criar job")
    execute.add_argument("--idempotency-key")
    history = sub.add_parser("history")
    history.add_argument("--limit", type=int, default=20)
    args = parser.parse_args(argv)
    action = args.action or "list"
    mock = os.environ.get("RICE_MOCK") == "1"
    try:
        if action == "list":
            data = _call("workflows.list", {}, mock=mock)["workflows"]
            lines = [f"{'válido' if item['valid'] else 'inválido':<9} {item['name']:<22} {item['description'] or ''}" for item in data]
            return Result(EXIT_OK, data, f"{len(data)} workflow(s).", lines)
        if action == "show":
            return Result(EXIT_OK, _call("workflows.get", {"name": args.name}, mock=mock))
        if action == "history":
            return Result(EXIT_OK, _call("workflows.history", {"limit": args.limit}, mock=mock))
        result = _call("workflows.execute", {"name": args.name, "async": not args.sync, "idempotency_key": args.idempotency_key,
                                             "confirmed": True}, mock=mock)
        if args.wait and "id" in result and str(result.get("id", "")).startswith("job_"):
            import time

            while result["state"] not in {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}:
                time.sleep(0.2)
                result = _call("jobs.get", {"id": result["id"]}, mock=mock)
            return Result(EXIT_OK if result["state"] == "SUCCEEDED" else EXIT_ERROR, result, f"Workflow {args.name}: {result['state']}.")
        return Result(EXIT_OK, result, f"Workflow {args.name} solicitado.")
    except PlatformError as exc:
        return _platform_failure(exc)


# ---------------------------------------------------------------------- observability
def observability_command(argv: list[str]) -> Result:
    parser = _parser("observability", "logs, métricas, traces e saúde do backend")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status")
    logs = sub.add_parser("logs")
    logs.add_argument("--lines", type=int, default=50)
    logs.add_argument("--module")
    sub.add_parser("metrics")
    trace = sub.add_parser("trace")
    trace.add_argument("id")
    sub.add_parser("health")
    args = parser.parse_args(argv)
    action = args.action or "status"
    try:
        if action == "logs":
            data = _call("observability.logs", {"lines": args.lines, "module": args.module})
            lines = [json.dumps(item, ensure_ascii=False) for item in data["logs"]]
            return Result(EXIT_OK, data, "", lines)
        if action == "trace":
            return Result(EXIT_OK, _call("observability.trace", {"id": args.id}))
        method = {"status": "observability.status", "metrics": "observability.metrics", "health": "observability.health"}[action]
        data = _call(method, {})
        code = EXIT_OK
        if action == "health" and data.get("status") != "OK":
            code = EXIT_ERROR
        return Result(code, data, f"Observabilidade: {action}.")
    except PlatformError as exc:
        return _platform_failure(exc)


# ---------------------------------------------------------------------- mock
def dev_command(argv: list[str], as_json: bool) -> Result:
    parser = _parser("dev", "ferramentas de desenvolvimento")
    sub = parser.add_subparsers(dest="area", required=True)
    mock = sub.add_parser("mock", help="modo simulado para interfaces")
    mock_sub = mock.add_subparsers(dest="action")
    for name in ("start", "stop", "status", "scenarios", "reset"):
        mock_sub.add_parser(name)
    events = mock_sub.add_parser("events", help="lista eventos simulados")
    events.add_argument("--limit", type=int, default=20)
    emit = mock_sub.add_parser("emit", help="emite um evento simulado")
    emit.add_argument("name")
    scenario = mock_sub.add_parser("scenario", help="seleciona um cenário")
    scenario.add_argument("domain")
    scenario.add_argument("scenario")
    args = parser.parse_args(argv)
    action = args.action or "status"
    try:
        if action == "start":
            data = lifecycle.start(mock=True, idle_timeout=0)
            return Result(EXIT_OK, {**data, "scenarios": _call("mock.scenarios", {}, mock=True)}, "Modo simulado iniciado.")
        if action == "stop":
            data = lifecycle.stop(mock=True)
            return Result(EXIT_OK, data, "Modo simulado encerrado." if data.get("was_running") else "Modo simulado não estava em execução.")
        if action == "status":
            data = lifecycle.status(mock=True)
            if data["running"]:
                data["scenarios"] = _call("mock.scenarios", {}, mock=True, autostart=False)
            return Result(EXIT_OK, data, "Modo simulado em execução." if data["running"] else "Modo simulado parado.")
        if action == "scenarios":
            return Result(EXIT_OK, _call("mock.scenarios", {}, mock=True), "Cenários simulados.")
        if action == "reset":
            return Result(EXIT_OK, _call("mock.reset", {}, mock=True), "Cenários restaurados.")
        if action == "events":
            return Result(EXIT_OK, _call("events.list", {"limit": args.limit}, mock=True), "Eventos simulados.")
        if action == "emit":
            return Result(EXIT_OK, _call("mock.emit", {"name": args.name}, mock=True), f"Evento simulado: {args.name}.")
        if action == "scenario":
            return Result(EXIT_OK, _call("mock.scenario", {"domain": args.domain, "scenario": args.scenario}, mock=True),
                          f"Cenário {args.domain}.{args.scenario}.")
    except (PlatformError, RuntimeError) as exc:
        if isinstance(exc, PlatformError):
            return _platform_failure(exc)
        return Result(EXIT_ERROR, message=str(exc))
    return Result(EXIT_USAGE, message="Ação desconhecida.")


# ---------------------------------------------------------------------- events additions
def events_platform(argv: list[str]) -> Result | None:
    if not argv or argv[0] not in {"list", "subscribe"}:
        return None
    parser = _parser("events", "eventos da plataforma")
    parser.add_argument("action", choices=["list", "subscribe"])
    parser.add_argument("--name")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--since", type=int)
    parser.add_argument("--duration", type=float)
    args = parser.parse_args(argv)
    mock = os.environ.get("RICE_MOCK") == "1"
    try:
        if args.action == "list":
            data = _call("events.list", {"limit": args.limit, "name": args.name, "since": args.since}, mock=mock)
            lines = [f"{event['sequence']:>6}  {event['occurred_at']}  {event['name']:<28} {event['source']}" for event in data["events"]]
            return Result(EXIT_OK, data, "", lines or ["Nenhum evento registrado pelo daemon."])
        import time

        with _client(mock) as client:
            subscription = client.call("events.subscribe", {"names": [args.name] if args.name else [], "since": args.since})
            print(f"Assinatura {subscription['subscription_id']}; sequência atual {subscription['sequence']}. Ctrl+C encerra.",
                  file=sys.stderr, flush=True)
            deadline = time.monotonic() + args.duration if args.duration else None
            try:
                for message in client.notifications(timeout=0.5 if deadline else None):
                    if message.get("method") == "events.event":
                        print(json.dumps(message["params"]["event"], ensure_ascii=False), flush=True)
                    elif message.get("method") == "events.gap":
                        print(json.dumps(message["params"], ensure_ascii=False), flush=True)
                    if deadline and time.monotonic() > deadline:
                        break
                while deadline and time.monotonic() <= deadline:
                    received = False
                    for message in client.notifications(timeout=0.5):
                        received = True
                        if message.get("method") == "events.event":
                            print(json.dumps(message["params"]["event"], ensure_ascii=False), flush=True)
                        elif message.get("method") == "events.gap":
                            print(json.dumps(message["params"], ensure_ascii=False), flush=True)
                    if deadline and time.monotonic() > deadline:
                        break
                    if not received and not deadline:
                        break
            except KeyboardInterrupt:
                pass
            except RpcClientError:
                pass
        return Result(EXIT_OK)
    except PlatformError as exc:
        return _platform_failure(exc)


# ---------------------------------------------------------------------- completion and palette
def command_tree() -> dict[str, Any]:
    from rice_core.application.operations import registry
    from rice_core.cli import parser as parser_module

    tree: dict[str, Any] = {}
    for operation in registry().values():
        node = tree
        for part in operation.argv_prefix:
            node = node.setdefault(part, {})
    for command, actions in {
        "daemon": ["status", "start", "stop", "restart", "logs"],
        "api": ["status", "capabilities", "methods", "operations", "call"],
        "state": ["system", "hardware", "network", "media", "desktop", "terminal", "power", "services", "security", "context"],
        "jobs": ["list", "status", "logs", "cancel", "types", "submit"],
        "workflow": ["list", "show", "execute", "history"],
        "observability": ["status", "logs", "metrics", "trace", "health"],
        "dev": ["mock"],
        "completion": ["bash", "zsh", "fish"],
        "palette": [],
        "operations": [],
        "island": ["start", "stop", "status", "restart", "dev", "media"],
    }.items():
        node = tree.setdefault(command, {})
        for action in actions:
            node.setdefault(action, {})
    tree.setdefault("island", {}).setdefault("dev", {}).update({
        name: {} for name in ("state", "simulate", "transitions", "reset", "cancel", "tall", "reduced-motion")
    })
    tree["dev"]["mock"] = {name: {} for name in ("start", "stop", "status", "events", "emit", "scenario", "scenarios", "reset")}
    tree.setdefault("events", {}).update({"list": {}, "subscribe": {}})
    options = ["--json", "--yes", "--dry-run", "--verbose", "--timeout", "--help"]
    return {"tree": tree, "options": options, "parser": parser_module}


def completion_command(argv: list[str]) -> Result:
    if argv in (["--help"], ["-h"]):
        return Result(EXIT_OK, message="Use: rice completion bash|zsh|fish", lines=[
            "Uso: rice completion bash|zsh|fish",
            "",
            "Gera o script de completion do shell a partir do registro de comandos.",
            "",
            "  bash  script para Bash",
            "  zsh   script para Zsh",
            "  fish  script para Fish",
        ])
    if len(argv) != 1 or argv[0] not in {"bash", "zsh", "fish"}:
        return Result(EXIT_USAGE, message="Use: rice completion bash|zsh|fish")
    shell = argv[0]
    data = command_tree()
    tree = data["tree"]
    top = sorted(tree)
    options = data["options"]
    if shell == "bash":
        lines = ["# Completion do rice para Bash, gerada a partir do registro de comandos.", "_rice_complete() {",
                 "  local cur=\"${COMP_WORDS[COMP_CWORD]}\"", "  local words=()",
                 "  for ((i=1; i<COMP_CWORD; i++)); do", "    case \"${COMP_WORDS[i]}\" in --*) ;; *) words+=(\"${COMP_WORDS[i]}\");; esac", "  done",
                 "  local path=\"${words[*]}\"", "  case \"$path\" in"]
        lines.append(f"    \"\") COMPREPLY=( $(compgen -W \"{' '.join(top + options)}\" -- \"$cur\") );;")

        def bash_nodes(node: dict[str, Any], prefix: list[str]) -> None:
            for name, children in sorted(node.items()):
                if children:
                    path = " ".join(prefix + [name])
                    lines.append(f"    \"{path}\") COMPREPLY=( $(compgen -W \"{' '.join(sorted(children) + options)}\" -- \"$cur\") );;")
                    bash_nodes(children, prefix + [name])

        bash_nodes(tree, [])
        lines += ["    *) COMPREPLY=( $(compgen -W \"" + " ".join(options) + "\" -- \"$cur\") );;", "  esac", "}",
                  "complete -F _rice_complete rice"]
    elif shell == "zsh":
        lines = ["#compdef rice", "# Completion do rice para Zsh, gerada a partir do registro de comandos.", "_rice() {",
                 "  local -a words_clean", "  words_clean=(${words[2,CURRENT-1]:#--*})", "  local path=\"${words_clean[*]}\"", "  case \"$path\" in",
                 f"    '') compadd -- {' '.join(top + options)} ;;"]

        def zsh_nodes(node: dict[str, Any], prefix: list[str]) -> None:
            for name, children in sorted(node.items()):
                if children:
                    lines.append(f"    '{' '.join(prefix + [name])}') compadd -- {' '.join(sorted(children) + options)} ;;")
                    zsh_nodes(children, prefix + [name])

        zsh_nodes(tree, [])
        lines += [f"    *) compadd -- {' '.join(options)} ;;", "  esac", "}", "_rice \"$@\""]
    else:
        lines = ["# Completion do rice para Fish, gerada a partir do registro de comandos.", "complete -c rice -f"]
        lines.append(f"complete -c rice -n '__fish_use_subcommand' -a '{' '.join(top)}'")
        for option in options:
            lines.append(f"complete -c rice -l {option[2:]}")

        def fish_nodes(node: dict[str, Any], prefix: list[str]) -> None:
            for name, children in sorted(node.items()):
                if children:
                    condition = " ".join(f"__fish_seen_subcommand_from {part}" for part in prefix + [name])
                    lines.append(f"complete -c rice -n '{condition}' -a '{' '.join(sorted(children))}'")
                    fish_nodes(children, prefix + [name])

        fish_nodes(tree, [])
    return Result(EXIT_OK, None, "", lines)


def operations_command(argv: list[str]) -> Result:
    from rice_core.application.operations import registry

    rows = [
        {"operation": op.id, "kind": op.kind, "classification": op.classification, "capability": op.capability,
         "command": "rice " + " ".join(op.argv_prefix), "module": op.module}
        for op in registry().values()
    ]
    lines = [f"{row['operation']:<36} {row['kind']:<8} {row['classification']:<15} {row['command']}" for row in rows]
    return Result(EXIT_OK, rows, f"{len(rows)} operação(ões).", lines)


def palette_command(argv: list[str]) -> Result:
    import shutil
    import subprocess

    from rice_core.application.operations import registry

    operations = list(registry().values())
    entries = [f"{' '.join(op.argv_prefix)}\t{op.id}\t{op.classification}" for op in operations if not op.argv_prefix[0] in {"install", "restore"}]
    if sys.stdin.isatty() and sys.stdout.isatty() and shutil.which("fzf") and "--list" not in argv:
        completed = subprocess.run(["fzf", "--prompt", "rice> ", "--with-nth", "1,2,3", "--delimiter", "\t"],
                                   input="\n".join(entries), capture_output=True, text=True)
        if completed.returncode != 0 or not completed.stdout.strip():
            return Result(EXIT_OK, message="Nenhuma operação selecionada.")
        selected = completed.stdout.split("\t", 1)[0].split()
        from rice_core.cli.main import main

        code = main(selected)
        return Result(code)
    return Result(EXIT_OK, [{"command": "rice " + entry.split("\t")[0], "operation": entry.split("\t")[1]} for entry in entries],
                  f"{len(entries)} operação(ões) disponíveis.", [entry.replace("\t", "  ") for entry in entries])


def island_command(argv: list[str], as_json: bool) -> Result:
    """Encaminha `rice island` para a interface da RICE Island no repositório."""
    import importlib.util
    import io
    from contextlib import redirect_stderr, redirect_stdout

    from rice_core.paths import REPO_ROOT

    script = REPO_ROOT / "rice-experience" / "island" / "scripts" / "island_cli.py"
    if not script.is_file():
        return Result(EXIT_UNAVAILABLE, message="A RICE Island não está presente no repositório.")
    spec = importlib.util.spec_from_file_location("rice_island_cli", script)
    if spec is None or spec.loader is None:
        return Result(EXIT_ERROR, message="Não foi possível carregar a interface da RICE Island.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    stdout = io.StringIO()
    stderr = io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = module.main(argv, as_json=as_json)
    text = stdout.getvalue()
    if as_json:
        try:
            payload = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            payload = {"output": text}
        return Result(code, payload.get("data", payload), payload.get("message"), [])
    lines = text.rstrip("\n").splitlines()
    errors = stderr.getvalue().rstrip("\n").splitlines()
    return Result(code, lines=lines + errors)


def _platform_failure(exc: PlatformError) -> Result:
    code = {"NOT_AVAILABLE": EXIT_UNAVAILABLE, "INVALID_ARGUMENT": EXIT_USAGE, "NOT_FOUND": EXIT_USAGE,
            "CONFIRMATION_REQUIRED": 4, "CONFLICT": 5}.get(exc.code, EXIT_ERROR)
    return Result(code, {"error": exc.to_dict()}, f"{exc.code}: {exc.message}")


def dispatch(command: str, argv: list[str], as_json: bool) -> Result | None:
    try:
        if command == "daemon":
            return daemon_command(argv, as_json)
        if command == "api":
            return api_command(argv)
        if command == "state":
            return state_command(argv)
        if command == "jobs":
            return jobs_command(argv)
        if command == "workflow":
            return workflow_command(argv)
        if command == "observability":
            return observability_command(argv)
        if command == "dev":
            return dev_command(argv, as_json)
        if command == "completion":
            return completion_command(argv)
        if command == "operations":
            return operations_command(argv)
        if command == "palette":
            return palette_command(argv)
        if command == "island":
            return island_command(argv, as_json)
    except SystemExit as exc:
        return Result(int(exc.code or 0))
    return None

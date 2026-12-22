"""Execução dos comandos da v0.1 pelos handlers existentes.

O CLI e o daemon usam esta função. As regras de cada módulo continuam nos
handlers registrados pelos manifestos.
"""

from __future__ import annotations

import sys

from rice_core import __version__
from rice_core.cli import parser as parser_module
from rice_core.cli.commands import core_commands, deployment
from rice_core.logging.logger import write as log
from rice_core.modules.registry import discover
from rice_core.output import EXIT_ERROR, EXIT_OK, EXIT_USAGE, Result, render
from rice_core.runtime.context import Context


def module_for(command: str, modules):
    for module in modules:
        if command in module.cli_names:
            return module
    return None


def backup_handler(args, ctx) -> Result:
    if getattr(args, "list", False):
        from rice_core.backup import manager as backups

        items = backups.list_backups()
        return Result(EXIT_OK, items, f"{len(items)} backup(s).")
    if getattr(args, "verify", None):
        from rice_core.backup import manager as backups

        backup_id = args.verify
        directory = backups.backup_root() / backup_id
        if directory.parent.resolve() != backups.backup_root().resolve():
            return Result(EXIT_ERROR, message=f"Identificador de backup inválido: {backup_id}")
        verification = backups.verify_backup(directory)
        if verification["ok"]:
            return Result(EXIT_OK, verification, f"Backup íntegro: {backup_id}")
        return Result(EXIT_ERROR, verification, f"Backup com falha de integridade: {backup_id}", verification["problems"])
    return deployment.backup_command(args, ctx)


def build_context_and_parser(argv: list[str]):
    options, rest = parser_module.extract_global(argv)
    ctx = Context(
        json=options["json"],
        yes=options["yes"],
        dry_run=options["dry_run"],
        verbose=options["verbose"],
        timeout=options["timeout"],
    )
    modules = discover()
    parser = parser_module.build_parser(modules)
    return options, rest, ctx, modules, parser


def execute_legacy(argv: list[str], *, version: str = __version__) -> int:
    """Executa um comando da v0.1 e escreve a saída nos fluxos atuais."""
    argv = list(argv)
    try:
        options, rest, ctx, modules, parser = build_context_and_parser(argv)
    except ValueError as exc:
        print(f"rice: erro: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if not rest:
        parser.print_help()
        return EXIT_OK

    try:
        args = parser.parse_args(rest)
    except SystemExit as exc:
        return int(exc.code or 0)

    command = args.command
    ctx.command = " ".join(rest)
    ctx.dry_run = ctx.dry_run or bool(getattr(args, "dry_run", False))

    handlers = {
        "status": core_commands.status,
        "doctor": core_commands.doctor,
        "modules": core_commands.modules_command,
        "events": core_commands.events_command,
        "logs": core_commands.logs_command,
        "lock": core_commands.lock_command,
        "install": deployment.install,
        "update": lambda a, c: deployment.install(a, c, update=True),
        "backup": backup_handler,
        "restore": deployment.restore_command,
        "config": deployment.config_command,
        "deployment": deployment.deployment_command,
    }

    try:
        if command in handlers:
            result = handlers[command](args, ctx)
        else:
            module = module_for(command, modules)
            entry = module.load_entrypoint() if module else None
            if entry is None or not hasattr(entry, "handle"):
                result = Result(EXIT_USAGE, message=f"Comando indisponível: {command}")
            else:
                result = entry.handle(args, ctx)
        if not isinstance(result, Result):
            result = Result(EXIT_OK, result)
    except KeyboardInterrupt:
        print("\nInterrompido.", file=sys.stderr)
        return 130
    except Exception as exc:
        log("error", "falha no comando", command=ctx.command, error=str(exc))
        if ctx.verbose:
            raise
        result = Result(EXIT_ERROR, message=f"Erro ao executar '{ctx.command}': {exc}")

    log("info" if result.ok else "warning", "comando executado", command=ctx.command, exit_code=result.code)
    render(result, as_json=ctx.json, command=ctx.command)
    return result.code

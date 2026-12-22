"""Execução do comando rice.

O CLI é um cliente da camada de aplicação. Comandos compatíveis são enviados ao
rice-daemon pela API local. Comandos que dependem do terminal, da entrada padrão
ou de acompanhamento contínuo usam a mesma camada de aplicação no processo do CLI.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from rice_core.application import legacy
from rice_core.application.operations import operation_for_argv
from rice_core.cli import parser as parser_module
from rice_core.cli import platform_commands
from rice_core.output import EXIT_OK, EXIT_USAGE, render


def ROOT_PALETTE() -> Path | None:
    """Menu de comandos do módulo de terminal, quando ele está presente."""
    palette = Path(__file__).resolve().parents[3] / "modules" / "terminal" / "scripts" / "pickers" / "command-palette.sh"
    return palette if palette.is_file() else None


def _first_command(rest: list[str]) -> str | None:
    for item in rest:
        if item == "--":
            break
        if not item.startswith("-"):
            return item
    return None


def _use_daemon(argv: list[str], rest: list[str]) -> bool:
    if os.environ.get("RICE_APPLICATION_LOCAL") == "1":
        return False
    if os.environ.get("RICE_BACKEND", "").lower() == "local" or "--local" in argv:
        return False
    if any(item in {"--help", "-h", "--version"} for item in rest):
        return False
    if not rest:
        return False
    operation = operation_for_argv(argv)
    if operation is None:
        return False
    if operation.local_only:
        return False
    if operation.id in {"events", "logs"}:
        return False
    if operation.confirmation and "--yes" not in argv and "-y" not in argv and sys.stdin.isatty():
        # A pergunta de confirmação precisa do terminal do usuário.
        return False
    if operation.id == "network.benchmark" and "--server" in argv:
        return False
    if operation.id.startswith("screenshots.record.start") and "--region" in argv and "--geometry" not in argv:
        return False
    return True


def _remote(argv: list[str], mock: bool) -> int | None:
    from rice_core.daemon import lifecycle
    from rice_core.rpc.client import RpcClient, RpcClientError, default_socket_path

    try:
        if not lifecycle.ensure_running(mock):
            return None
        with RpcClient(default_socket_path(mock), timeout=3700, mock=mock) as client:
            timeout = 3700.0
            result = client.call(
                "cli.invoke",
                {"argv": [item for item in argv if item != "--local"], "cwd": os.getcwd()},
                timeout=timeout,
            )
    except (RpcClientError, OSError, ValueError) as exc:
        if os.environ.get("RICE_VERBOSE_BACKEND") == "1":
            print(f"rice: API local indisponível ({exc}); execução local.", file=sys.stderr)
        return None
    sys.stdout.write(result.get("stdout") or "")
    sys.stdout.flush()
    sys.stderr.write(result.get("stderr") or "")
    sys.stderr.flush()
    return int(result.get("exit_code", 1))


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        options, rest = parser_module.extract_global(argv)
    except ValueError as exc:
        print(f"rice: erro: {exc}", file=sys.stderr)
        return EXIT_USAGE

    command = _first_command(rest)

    if not rest:
        palette = ROOT_PALETTE()
        if (
            palette is not None
            and sys.stdin.isatty()
            and sys.stdout.isatty()
            and not options["json"]
            and os.environ.get("RICE_NO_PALETTE") != "1"
        ):
            import subprocess

            completed = subprocess.run(["bash", str(palette)])
            return completed.returncode

    if command in platform_commands.PLATFORM_COMMANDS and os.environ.get("RICE_APPLICATION_LOCAL") != "1":
        index = rest.index(command)
        result = platform_commands.dispatch(command, rest[index + 1:], options["json"])
        if result is not None:
            render(result, as_json=options["json"], command=" ".join(rest))
            return result.code

    if command == "events" and os.environ.get("RICE_APPLICATION_LOCAL") != "1":
        index = rest.index(command)
        try:
            result = platform_commands.events_platform(rest[index + 1:])
        except SystemExit as exc:
            return int(exc.code or 0)
        if result is not None:
            if result.lines or result.data is not None or result.message or result.code:
                render(result, as_json=options["json"], command=" ".join(rest))
            return result.code

    mock = os.environ.get("RICE_MOCK") == "1"
    if _use_daemon([item for item in argv if item != "--local"], rest) or (mock and command and os.environ.get("RICE_APPLICATION_LOCAL") != "1" and not any(item in {"--help", "-h"} for item in rest)):
        code = _remote([item for item in argv if item != "--local"], mock)
        if code is not None:
            return code
        if mock:
            print("rice: o modo simulado não está disponível; nenhuma operação real foi executada.", file=sys.stderr)
            return 3

    try:
        return legacy.execute_legacy([item for item in argv if item != "--local"])
    except KeyboardInterrupt:
        print("\nInterrompido.", file=sys.stderr)
        return 130

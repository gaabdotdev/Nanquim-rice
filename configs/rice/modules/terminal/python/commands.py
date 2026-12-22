"""Integra o comando rice-terminal existente ao RICE Core."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

from rice_core import paths  # noqa: E402
from rice_module import EXIT_ERROR, EXIT_OK, EXIT_UNAVAILABLE, Result, doctor_item, run  # noqa: E402

MODULE = "terminal"
CLI = MODULE_DIR / "bin" / "rice-terminal"


def register(sub) -> None:
    terminal = sub.add_parser(
        "terminal",
        help="terminal Kitty: status, sessões, acesso rápido, painéis e controle remoto",
        description="Encaminha os argumentos ao comando rice-terminal do módulo de terminal.",
    )
    import argparse

    terminal.add_argument("terminal_args", nargs=argparse.REMAINDER, help="argumentos do rice-terminal; use rice terminal help")


def handle(args, ctx) -> Result:
    forwarded = list(args.terminal_args or [])
    if not forwarded:
        forwarded = ["status"]
    if not CLI.is_file():
        return Result(EXIT_UNAVAILABLE, message=f"Comando do módulo de terminal ausente: {CLI}")
    if ctx.dry_run and "--dry-run" not in forwarded and forwarded[0] in {"panel", "quick-access"}:
        forwarded.append("--dry-run")
    completed = run(["bash", str(CLI), *forwarded], timeout=max(ctx.timeout, 30))
    output = completed.stdout.rstrip()
    error = completed.stderr.rstrip()
    data = {
        "command": ["rice-terminal", *forwarded],
        "exit_code": completed.returncode,
        "stdout": output,
        "stderr": error,
    }
    lines = []
    if output and not ctx.json:
        lines.extend(output.splitlines())
    if error and not ctx.json:
        lines.extend(error.splitlines())
    code = EXIT_OK if completed.returncode == 0 else (EXIT_UNAVAILABLE if completed.returncode == 127 else EXIT_ERROR)
    return Result(code, data if ctx.json else None, "" if lines else f"rice-terminal terminou com código {completed.returncode}", lines)


def checks(ctx) -> list[dict]:
    items = []
    version = run(["kitty", "--version"], timeout=5)
    items.append(doctor_item(MODULE, "Kitty", "OK" if version.ok else "NOT_AVAILABLE", version.stdout.strip() or "kitty ausente"))
    if CLI.is_file() and os.access(CLI, os.X_OK):
        items.append(doctor_item(MODULE, "rice-terminal", "OK", str(CLI)))
    else:
        items.append(doctor_item(MODULE, "rice-terminal", "ERROR", f"ausente ou sem permissão de execução: {CLI}"))
    functional = paths.config_home() / "kitty" / "rice" / "kitty.conf"
    kitty_conf = paths.config_home() / "kitty" / "kitty.conf"
    included = kitty_conf.is_file() and "rice/kitty.conf" in kitty_conf.read_text(encoding="utf-8", errors="replace")
    if functional.is_file() and included:
        items.append(doctor_item(MODULE, "Configuração funcional instalada", "OK", str(functional)))
    else:
        items.append(doctor_item(MODULE, "Configuração funcional instalada", "WARNING",
                                 "a configuração funcional do módulo não está instalada na configuração ativa; rice install terminal --dry-run"))
    validator = MODULE_DIR / "scripts" / "validate-kitty.py"
    if validator.is_file():
        target = functional if functional.is_file() else MODULE_DIR / "kitty" / "rice" / "kitty.conf"
        # O módulo Python do Kitty só pode ser importado pelo interpretador embutido.
        launcher = (
            "import runpy, sys\n"
            "script = sys.argv[1]\n"
            "sys.argv = ['validate-kitty.py', sys.argv[2]]\n"
            "runpy.run_path(script, run_name='__main__')"
        )
        result = run(["kitty", "+runpy", launcher, str(validator), str(target)], timeout=30)
        detail = (result.stdout or result.stderr).strip().splitlines()[-1] if (result.stdout or result.stderr).strip() else f"código {result.returncode}"
        items.append(doctor_item(MODULE, "Validação da configuração funcional do Kitty", "OK" if result.ok else "WARNING",
                                 f"{target}: {detail}"))
    runtime = paths.runtime_dir() / "rice-terminal"
    if runtime.exists():
        mode = runtime.stat().st_mode & 0o777
        items.append(doctor_item(MODULE, "Diretório de sockets", "OK" if mode == 0o700 and not runtime.is_symlink() else "WARNING",
                                 f"{runtime} permissão {oct(mode)}"))
    else:
        items.append(doctor_item(MODULE, "Diretório de sockets", "OK", "nenhuma instância de controle remoto ativa"))
    return items

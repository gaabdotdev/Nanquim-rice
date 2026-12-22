"""Utilidades compartilhadas pelos módulos do RICE."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for candidate in (REPO_ROOT / "core", REPO_ROOT / "shared" / "libraries"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from rice_core.output import (  # noqa: E402
    EXIT_CONFIRMATION,
    EXIT_CONFLICT,
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    confirm,
)
from rice_core.process import command_exists, run  # noqa: E402


def doctor_item(module: str, name: str, status: str, detail: str) -> dict:
    return {"module": module, "check": name, "status": status, "detail": detail}


def command_check(module: str, command: str, *, required: bool = True, package: str | None = None) -> dict:
    if command_exists(command):
        return doctor_item(module, command, "OK", f"{command} disponível")
    status = "ERROR" if required else "NOT_AVAILABLE"
    hint = f"; pacote Debian: {package}" if package else ""
    return doctor_item(module, command, status, f"{command} não encontrado{hint}")


def unavailable(tool: str, package: str | None = None) -> Result:
    hint = f" Pacote Debian: {package}." if package else ""
    return Result(EXIT_UNAVAILABLE, {"available": False, "tool": tool, "package": package},
                  f"{tool} não está disponível.{hint}")


def failed(result, message: str) -> Result:
    detail = (result.stderr or result.stdout or "").strip()
    if result.timed_out:
        detail = "tempo limite excedido"
    code = EXIT_UNAVAILABLE if result.missing else EXIT_ERROR
    return Result(code, {"command": result.argv, "exit_code": result.returncode, "stderr": detail},
                  f"{message}{': ' + detail if detail else ''}")


def service_state(unit: str, *, user: bool = False) -> str:
    argv = ["systemctl"]
    if user:
        argv.append("--user")
    argv += ["is-active", unit]
    result = run(argv, timeout=5)
    if result.missing:
        return "unknown"
    return (result.stdout or result.stderr).strip() or "unknown"


def package_installed(package: str) -> bool:
    result = run(["dpkg-query", "-W", "-f=${db:Status-Status}", package], timeout=5)
    return result.stdout.strip() == "installed"

"""Execução de comandos externos com timeout e sem interpretação pelo shell."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Mapping, Sequence


@dataclass
class CommandResult:
    argv: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    missing: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out and not self.missing


def which(command: str) -> str | None:
    return shutil.which(command)


def run(
    argv: Sequence[str],
    *,
    timeout: float = 15,
    input_text: str | None = None,
    env: Mapping[str, str] | None = None,
    cwd: str | os.PathLike[str] | None = None,
) -> CommandResult:
    args = [str(item) for item in argv]
    if not args:
        raise ValueError("Comando vazio")
    if which(args[0]) is None and not os.path.isabs(args[0]) and "/" not in args[0]:
        return CommandResult(args, 127, stderr=f"Comando indisponível: {args[0]}", missing=True)
    if ("/" in args[0] or os.path.isabs(args[0])) and not os.path.exists(args[0]):
        return CommandResult(args, 127, stderr=f"Comando indisponível: {args[0]}", missing=True)

    merged_env = None
    if env is not None:
        merged_env = os.environ.copy()
        merged_env.update(env)
    # Saída em inglês facilita a interpretação estável de ferramentas do sistema.
    if merged_env is None:
        merged_env = os.environ.copy()
    merged_env.setdefault("LC_ALL", "C.UTF-8")
    merged_env["LC_ALL"] = "C.UTF-8"

    try:
        completed = subprocess.run(
            args,
            input=input_text,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env=merged_env,
            cwd=cwd,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return CommandResult(args, 124, stdout=stdout, stderr=stderr or "Tempo limite excedido", timed_out=True)
    except FileNotFoundError:
        return CommandResult(args, 127, stderr=f"Comando indisponível: {args[0]}", missing=True)
    except PermissionError as exc:
        return CommandResult(args, 126, stderr=f"Permissão negada: {exc}")
    return CommandResult(args, completed.returncode, completed.stdout, completed.stderr)


def command_exists(command: str) -> bool:
    return which(command) is not None

"""Saída textual e JSON com códigos de saída estáveis."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from typing import Any

from rice_core.security.redaction import redact, redact_data

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_UNAVAILABLE = 3
EXIT_CONFIRMATION = 4
EXIT_CONFLICT = 5


@dataclass
class Result:
    code: int = EXIT_OK
    data: Any = None
    message: str = ""
    lines: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.code == EXIT_OK


def render(result: Result, *, as_json: bool, command: str) -> None:
    if as_json:
        payload = {
            "ok": result.ok,
            "command": command,
            "exit_code": result.code,
            "message": redact(result.message) if result.message else None,
            "data": redact_data(result.data),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return

    stream = sys.stdout if result.ok or result.code == EXIT_UNAVAILABLE or result.lines else sys.stderr
    if result.message:
        print(redact(result.message), file=stream)
    for line in result.lines:
        print(redact(line), file=stream)
    if not result.lines and result.data is not None:
        print(format_data(redact_data(result.data)))


def format_data(data: Any, indent: int = 0) -> str:
    prefix = "  " * indent
    if isinstance(data, dict):
        output = []
        for key, value in data.items():
            if isinstance(value, (dict, list)) and value:
                output.append(f"{prefix}{key}:")
                output.append(format_data(value, indent + 1))
            elif isinstance(value, list):
                output.append(f"{prefix}{key}: []")
            else:
                shown = "—" if value is None else value
                if isinstance(shown, bool):
                    shown = "sim" if shown else "não"
                output.append(f"{prefix}{key}: {shown}")
        return "\n".join(output)
    if isinstance(data, list):
        output = []
        for item in data:
            if isinstance(item, dict):
                compact = ", ".join(
                    f"{key}={value}" for key, value in item.items() if not isinstance(value, (dict, list))
                )
                nested = {key: value for key, value in item.items() if isinstance(value, (dict, list)) and value}
                output.append(f"{prefix}- {compact}")
                if nested:
                    output.append(format_data(nested, indent + 1))
            elif isinstance(item, list):
                output.append(format_data(item, indent + 1))
            else:
                output.append(f"{prefix}- {item}")
        return "\n".join(output)
    return f"{prefix}{data}"


def confirm(prompt: str, *, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return False
    try:
        answer = input(f"{prompt} [s/N] ").strip().lower()
    except EOFError:
        return False
    return answer in {"s", "sim", "y", "yes"}

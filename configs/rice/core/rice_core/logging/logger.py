"""Log em JSON Lines, com rotação e ocultação de credenciais."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from rice_core import paths
from rice_core.security.redaction import redact

MAX_BYTES = 2 * 1024 * 1024
BACKUPS = 3


def log_path() -> Path:
    return paths.rice_state() / "logs" / "rice.log"


def _rotate(path: Path) -> None:
    if not path.exists() or path.stat().st_size < MAX_BYTES:
        return
    for index in range(BACKUPS - 1, 0, -1):
        older = path.with_name(f"{path.name}.{index}")
        newer = path.with_name(f"{path.name}.{index + 1}")
        if older.exists():
            older.replace(newer)
    path.replace(path.with_name(f"{path.name}.1"))


def write(level: str, message: str, **fields) -> None:
    path = log_path()
    try:
        paths.ensure_private_dir(path.parent)
        _rotate(path)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level.upper(),
            "message": redact(message),
            "pid": os.getpid(),
        }
        for key, value in fields.items():
            record[key] = redact(value) if isinstance(value, str) else value
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        os.chmod(path, 0o600)
    except OSError:
        # Falha de log não deve impedir o comando solicitado.
        return


def read(lines: int = 100) -> list[str]:
    path = log_path()
    if not path.exists():
        return []
    content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return [redact(line) for line in content[-max(1, lines):]]

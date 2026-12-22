"""Contexto passado aos comandos do Core e dos módulos."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from rice_core import paths


@dataclass
class Context:
    json: bool = False
    yes: bool = False
    dry_run: bool = False
    verbose: bool = False
    timeout: float = 15.0
    command: str = ""

    @property
    def repo(self) -> Path:
        return paths.REPO_ROOT

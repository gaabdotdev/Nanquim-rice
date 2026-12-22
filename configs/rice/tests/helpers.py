"""Apoio aos testes: execução do comando rice em ambiente isolado."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RICE = REPO / "rice"


class IsolatedEnvironment:
    """Diretório pessoal temporário com os diretórios XDG separados."""

    def __init__(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(prefix="rice-test-")
        self.root = Path(self._temporary.name)
        self.home = self.root / "home"
        for name in (".config", ".local/state", ".local/share", ".cache", ".local/bin"):
            (self.home / name).mkdir(parents=True, exist_ok=True)
        self.runtime = self.root / "runtime"
        self.runtime.mkdir(mode=0o700)

    def env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_STATE_HOME": str(self.home / ".local/state"),
            "XDG_DATA_HOME": str(self.home / ".local/share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "XDG_RUNTIME_DIR": str(self.runtime),
        })
        return env

    def cleanup(self) -> None:
        self._temporary.cleanup()


def run_rice(*args: str, env: dict[str, str] | None = None, stdin: str | None = None, timeout: float = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(RICE), *args],
        input=stdin,
        capture_output=True,
        text=True,
        errors="replace",
        env=env,
        timeout=timeout,
        check=False,
        cwd=REPO,
    )


def run_json(*args: str, env: dict[str, str] | None = None, stdin: str | None = None) -> tuple[int, dict]:
    completed = run_rice(*args, "--json", env=env, stdin=stdin)
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        payload = {"stdout": completed.stdout, "stderr": completed.stderr}
    return completed.returncode, payload

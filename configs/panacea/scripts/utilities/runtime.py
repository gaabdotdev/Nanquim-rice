"""Caminhos, processos e erros partilhados. Sem shell interpolado."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

_ACTIVE: list[subprocess.Popen] = []


class UtilError(Exception):
    def __init__(self, message: str, code: str = "error"):
        super().__init__(message)
        self.code = code
        self.message = message


def home() -> Path:
    return Path.home()


def cache_dir() -> Path:
    path = Path(os.environ.get("XDG_CACHE_HOME", home() / ".cache")) / "panacea" / "utilities"
    path.mkdir(parents=True, exist_ok=True)
    return path


def state_dir() -> Path:
    path = Path(os.environ.get("XDG_STATE_HOME", home() / ".local" / "state")) / "panacea" / "utilities"
    path.mkdir(parents=True, exist_ok=True)
    return path


def runtime_dir() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    path = Path(base) / "panacea" / "utilities"
    path.mkdir(parents=True, exist_ok=True)
    return path


def expand(path: str | Path) -> Path:
    raw = str(path)
    if raw.startswith("~/"):
        raw = str(home() / raw[2:])
    elif raw == "~":
        raw = str(home())
    return Path(raw).expanduser()


def resolve_existing(path: str | Path) -> Path:
    target = expand(path)
    try:
        resolved = target.resolve(strict=True)
    except FileNotFoundError as exc:
        raise UtilError(f"caminho inexistente: {target}", "missing") from exc
    except OSError as exc:
        raise UtilError(f"não foi possível resolver o caminho: {exc}", "path") from exc
    return resolved


def ensure_parent_writable(path: Path) -> None:
    parent = path.parent
    if not parent.exists():
        raise UtilError(f"diretório de destino inexistente: {parent}", "missing")
    if not os.access(parent, os.W_OK):
        raise UtilError(f"sem permissão de escrita em {parent}", "permission")


def unique_path(directory: Path, name: str) -> Path:
    candidate = directory / name
    if not candidate.exists():
        return candidate
    stem = Path(name).stem
    suffix = Path(name).suffix
    # .tar.gz
    lower = name.lower()
    for compound in (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst"):
        if lower.endswith(compound):
            stem = name[: -len(compound)]
            suffix = name[-len(compound) :]
            break
    n = 2
    while True:
        candidate = directory / f"{stem}-{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def which(name: str) -> str | None:
    return shutil.which(name)


def terminate_children() -> None:
    for proc in list(_ACTIVE):
        if proc.poll() is not None:
            continue
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            try:
                proc.terminate()
            except OSError:
                pass


def install_cancel_handler() -> None:
    def _stop(signum, _frame):
        terminate_children()
        raise SystemExit(128 + int(signum))

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)


def run(
    args: list[str],
    *,
    timeout: float = 60,
    input_text: str | None = None,
    cwd: str | Path | None = None,
    env: dict | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess:
    if not args or not isinstance(args, list):
        raise UtilError("comando inválido", "command")
    try:
        proc = subprocess.Popen(
            args,
            stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(cwd) if cwd else None,
            env=env,
            start_new_session=True,
        )
    except FileNotFoundError as exc:
        raise UtilError(f"ferramenta ausente: {args[0]}", "missing-tool") from exc
    _ACTIVE.append(proc)
    try:
        stdout, stderr = proc.communicate(input=input_text, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.communicate()
        raise UtilError(f"tempo esgotado: {args[0]}", "timeout") from exc
    finally:
        if proc in _ACTIVE:
            _ACTIVE.remove(proc)
    completed = subprocess.CompletedProcess(args, proc.returncode, stdout, stderr)
    if check and completed.returncode != 0:
        err = (completed.stderr or completed.stdout or "").strip() or f"código {completed.returncode}"
        raise UtilError(err, "command-failed")
    return completed


def partial_path(dest: Path) -> Path:
    return dest.with_name(f".{dest.stem}.panacea-partial{dest.suffix}")


def publish(partial: Path, dest: Path) -> None:
    if not partial.exists() or partial.stat().st_size == 0:
        raise UtilError("a operação não gerou um ficheiro válido", "empty-output")
    partial.replace(dest)


def temp_dir(prefix: str = "job-") -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(prefix=prefix, dir=str(runtime_dir()))


def append_history(kind: str, payload: dict) -> None:
    record = {"ts": int(time.time()), "kind": kind, **payload}
    path = state_dir() / "history.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_history(limit: int = 40) -> list[dict]:
    path = state_dir() / "history.jsonl"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def human_size(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{n} B"


def notify(title: str, body: str, icon: str = "") -> None:
    if not which("notify-send"):
        return
    args = ["notify-send", "-a", "Panacea", title, body]
    if icon:
        args = ["notify-send", "-a", "Panacea", "-i", icon, title, body]
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass

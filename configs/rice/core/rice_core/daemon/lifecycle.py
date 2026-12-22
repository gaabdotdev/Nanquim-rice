"""Inicialização sob demanda, estado e encerramento do rice-daemon."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from rice_core import paths
from rice_core.rpc.client import RpcClient, RpcClientError, default_socket_path

START_TIMEOUT = 10.0


def daemon_executable() -> list[str]:
    return [sys.executable, str(paths.REPO_ROOT / "rice-daemon")]


def pid_path(mock: bool = False) -> Path:
    return default_socket_path(mock).with_suffix(".pid")


def read_pid(mock: bool = False) -> int | None:
    path = pid_path(mock)
    try:
        pid = int(path.read_text().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def ping(mock: bool = False, timeout: float = 2.0) -> dict[str, Any] | None:
    path = default_socket_path(mock)
    if not path.is_socket():
        return None
    try:
        with RpcClient(path, timeout=timeout) as client:
            return client.call("daemon.status", {}, timeout=timeout)
    except (RpcClientError, OSError, ValueError):
        return None


def status(mock: bool = False) -> dict[str, Any]:
    info = ping(mock)
    path = default_socket_path(mock)
    data = {
        "running": info is not None,
        "socket": str(path),
        "socket_present": path.exists(),
        "socket_mode": oct(path.stat().st_mode & 0o777) if path.exists() else None,
        "mode": "mock" if mock else "system",
        "pid": read_pid(mock),
        "systemd_unit": "rice-daemon-mock.service" if mock else "rice-daemon.service",
    }
    if path.parent.exists():
        data["directory_mode"] = oct(path.parent.stat().st_mode & 0o777)
    if info is not None:
        data["daemon"] = info
    data["systemd"] = systemd_state(data["systemd_unit"])
    return data


def systemd_state(unit: str) -> dict[str, Any]:
    if not os.environ.get("XDG_RUNTIME_DIR"):
        return {"available": False}
    try:
        active = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True, timeout=5)
        enabled = subprocess.run(["systemctl", "--user", "is-enabled", unit], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False}
    return {
        "available": True,
        "unit": unit,
        "active": (active.stdout or active.stderr).strip(),
        "enabled": (enabled.stdout or enabled.stderr).strip(),
    }


def _systemd_start(mock: bool) -> bool:
    unit = "rice-daemon-mock.socket" if mock else "rice-daemon.socket"
    installed = Path(paths.config_home() / "systemd" / "user" / unit)
    if not installed.exists():
        return False
    try:
        completed = subprocess.run(["systemctl", "--user", "start", unit], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def start(mock: bool = False, *, idle_timeout: float | None = None, wait: float = START_TIMEOUT) -> dict[str, Any]:
    current = ping(mock)
    if current is not None:
        return {"started": False, "already_running": True, "pid": current.get("pid"), "socket": str(default_socket_path(mock))}
    if os.getuid() == 0:
        raise RuntimeError("O daemon não deve ser executado como root.")
    via_systemd = _systemd_start(mock)
    process = None
    if not via_systemd:
        argv = [*daemon_executable()]
        if mock:
            argv.append("--mock")
        timeout = idle_timeout
        if timeout is None:
            timeout = float(os.environ.get("RICE_DAEMON_IDLE_TIMEOUT", "900"))
        if timeout > 0:
            argv.extend(["--idle-timeout", str(timeout)])
        log_dir = paths.rice_state() / ("mock" if mock else "platform")
        paths.ensure_private_dir(log_dir)
        log_path = log_dir / "daemon-stderr.log"
        if log_path.is_symlink():
            raise RuntimeError(f"O log do daemon é um link simbólico: {log_path}")
        fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.fchmod(fd, 0o600)
        log_file = os.fdopen(fd, "ab")
        env = os.environ.copy()
        env["RICE_DAEMON_SPAWNED_AT"] = str(time.time())
        env.pop("RICE_API_SOCKET", None) if not mock else None
        process = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            env=env,
            cwd=str(paths.REPO_ROOT),
            start_new_session=True,
            close_fds=True,
        )
        log_file.close()
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        info = ping(mock, timeout=1.0)
        if info is not None:
            return {
                "started": True,
                "already_running": False,
                "pid": info.get("pid"),
                "socket": str(default_socket_path(mock)),
                "via": "systemd" if via_systemd else "process",
                "startup_ms": info.get("startup_ms"),
            }
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"O daemon terminou durante a inicialização com código {process.returncode}.")
        time.sleep(0.05)
    raise RuntimeError("O daemon não respondeu dentro do tempo de inicialização.")


def stop(mock: bool = False, wait: float = 10.0) -> dict[str, Any]:
    info = ping(mock)
    pid = read_pid(mock)
    if info is None and pid is None:
        return {"stopped": False, "was_running": False}
    path = default_socket_path(mock)
    if info is not None:
        try:
            with RpcClient(path, timeout=5) as client:
                client.call("daemon.shutdown", {})
        except RpcClientError:
            if pid:
                os.kill(pid, signal.SIGTERM)
    elif pid:
        os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + wait
    target = (info or {}).get("pid") or pid
    while time.monotonic() < deadline:
        alive = False
        if target:
            try:
                os.kill(int(target), 0)
                alive = True
            except OSError:
                alive = False
        if not alive and ping(mock, timeout=0.5) is None:
            return {"stopped": True, "was_running": True, "pid": target}
        time.sleep(0.05)
    if target:
        try:
            os.kill(int(target), signal.SIGKILL)
        except OSError:
            pass
    return {"stopped": True, "was_running": True, "pid": target, "forced": True}


def ensure_running(mock: bool = False) -> bool:
    if ping(mock, timeout=1.0) is not None:
        return True
    if os.environ.get("RICE_DAEMON_AUTOSTART", "1") == "0":
        return False
    try:
        start(mock)
        return True
    except RuntimeError:
        return False

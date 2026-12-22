"""Cliente dos sockets de comando e de eventos do Hyprland."""

from __future__ import annotations

import json
import os
import socket
from pathlib import Path

from rice_core import paths


class HyprlandUnavailable(RuntimeError):
    pass


def instance_signature() -> str | None:
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if signature:
        return signature
    base = paths.runtime_dir() / "hypr"
    if not base.is_dir():
        return None
    candidates = [item for item in base.iterdir() if (item / ".socket.sock").exists()]
    if len(candidates) == 1:
        return candidates[0].name
    return None


def socket_path(name: str = ".socket.sock") -> Path:
    signature = instance_signature()
    if not signature:
        raise HyprlandUnavailable("Nenhuma instância do Hyprland foi encontrada nesta sessão.")
    path = paths.runtime_dir() / "hypr" / signature / name
    if not path.exists():
        raise HyprlandUnavailable(f"Socket do Hyprland ausente: {path}")
    return path


def request(command: str, timeout: float = 5) -> str:
    path = socket_path()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(str(path))
        client.sendall(command.encode())
        chunks = []
        while True:
            try:
                data = client.recv(65536)
            except socket.timeout:
                break
            if not data:
                break
            chunks.append(data)
    return b"".join(chunks).decode("utf-8", errors="replace")


def request_json(command: str, timeout: float = 5):
    raw = request(f"j/{command}", timeout=timeout)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HyprlandUnavailable(f"Resposta inválida do Hyprland para '{command}': {raw[:200]}") from exc


def dispatch(lua_expression: str, timeout: float = 5) -> str:
    """Executa um dispatcher Lua, sintaxe usada pelo Hyprland 0.55."""
    if "\n" in lua_expression or "\x00" in lua_expression:
        raise ValueError("Expressão de dispatcher inválida")
    return request(f"dispatch {lua_expression}", timeout=timeout)


def available() -> bool:
    try:
        socket_path()
        return True
    except HyprlandUnavailable:
        return False

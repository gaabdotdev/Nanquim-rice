"""Caminhos do repositório e dos diretórios XDG usados em tempo de execução."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _xdg(env_name: str, fallback: Path) -> Path:
    value = os.environ.get(env_name)
    if value and os.path.isabs(value):
        return Path(value)
    return fallback


def home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def config_home() -> Path:
    return _xdg("XDG_CONFIG_HOME", home() / ".config")


def state_home() -> Path:
    return _xdg("XDG_STATE_HOME", home() / ".local" / "state")


def cache_home() -> Path:
    return _xdg("XDG_CACHE_HOME", home() / ".cache")


def data_home() -> Path:
    return _xdg("XDG_DATA_HOME", home() / ".local" / "share")


def runtime_dir() -> Path:
    value = os.environ.get("XDG_RUNTIME_DIR")
    if value and os.path.isabs(value):
        return Path(value)
    return Path(f"/run/user/{os.getuid()}")


def rice_state() -> Path:
    return state_home() / "rice"


def rice_cache() -> Path:
    return cache_home() / "rice"


def rice_config() -> Path:
    return config_home() / "rice"


def rice_runtime() -> Path:
    return runtime_dir() / "rice"


def expand_destination(value: str) -> Path:
    """Expande variáveis aceitas nos destinos declarados pelos manifestos."""
    replacements = {
        "${HOME}": str(home()),
        "${XDG_CONFIG_HOME}": str(config_home()),
        "${XDG_STATE_HOME}": str(state_home()),
        "${XDG_CACHE_HOME}": str(cache_home()),
        "${XDG_DATA_HOME}": str(data_home()),
        "${XDG_RUNTIME_DIR}": str(runtime_dir()),
    }
    expanded = value
    for key, replacement in replacements.items():
        expanded = expanded.replace(key, replacement)
    if "$" in expanded or expanded.startswith("~"):
        expanded = os.path.expanduser(os.path.expandvars(expanded))
    path = Path(expanded)
    if not path.is_absolute():
        raise ValueError(f"O destino precisa ser absoluto: {value}")
    return path


def ensure_private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        path.chmod(0o700)
    except PermissionError:
        pass
    # Os diretórios intermediários criados por mkdir(parents=True) seguem o umask.
    # A raiz do estado do RICE também precisa ficar restrita ao usuário.
    root = rice_state()
    try:
        if root.is_dir() and not root.is_symlink() and root.stat().st_uid == os.getuid():
            if is_within_path(path, root):
                root.chmod(0o700)
    except OSError:
        pass
    return path


def is_within_path(path: Path, root: Path) -> bool:
    try:
        Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(root)))
        return True
    except ValueError:
        return False

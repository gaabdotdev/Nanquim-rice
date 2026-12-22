"""Validação de caminhos usados pelo deployment."""

from __future__ import annotations

import os
from pathlib import Path

from rice_core import paths


class UnsafePath(ValueError):
    pass


def is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def source_inside_repo(source: Path) -> Path:
    resolved = source.resolve()
    repo = paths.REPO_ROOT.resolve()
    if not is_within(resolved, repo):
        raise UnsafePath(f"A origem está fora do repositório RICE: {source}")
    return resolved


def allowed_destination_roots() -> list[Path]:
    home = paths.home().resolve()
    return [
        paths.config_home().resolve(),
        paths.data_home().resolve(),
        paths.state_home().resolve(),
        paths.cache_home().resolve(),
        (home / ".local" / "bin").resolve(),
        (home / ".local" / "share").resolve(),
    ]


def check_destination(destination: Path) -> Path:
    """Aceita somente destinos do usuário em diretórios previstos.

    O caminho é normalizado sem seguir o último componente, para que um link
    simbólico existente no destino possa ser inspecionado e salvo.
    """
    destination = Path(os.path.abspath(destination))
    if ".." in Path(destination).parts:
        raise UnsafePath(f"Destino inválido: {destination}")

    parent = destination.parent
    resolved_parent = parent.resolve(strict=False)
    roots = allowed_destination_roots()
    lexical_ok = any(is_within(destination, Path(os.path.abspath(root))) for root in roots)
    resolved_ok = any(is_within(resolved_parent, root) or resolved_parent == root for root in roots)
    if not lexical_ok or not resolved_ok:
        raise UnsafePath(
            f"Destino fora dos diretórios permitidos do usuário: {destination}. "
            "O RICE não instala arquivos em /etc ou em diretórios do sistema."
        )
    if destination == paths.home().resolve():
        raise UnsafePath("O diretório pessoal não pode ser um destino de deployment.")
    return destination


def validate_name(value: str, *, label: str = "nome") -> str:
    import re

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value or ""):
        raise ValueError(f"{label} inválido: {value!r}")
    return value

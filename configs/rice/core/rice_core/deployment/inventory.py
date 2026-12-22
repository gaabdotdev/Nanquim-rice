"""Inventário das configurações ativas e da origem de cada arquivo gerenciado.

O módulo de terminal instala arquivos por instaladores próprios. Este inventário
reúne esses registros com o manifesto do Core, sem alterar os destinos.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from rice_core import paths
from rice_core.backup import manager as backups


def _sha(path: Path) -> str | None:
    return backups.sha256_file(path)


def _repo_files_by_hash() -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    root = paths.REPO_ROOT / "modules" / "terminal"
    if not root.is_dir():
        return index
    for path in root.rglob("*"):
        if "__pycache__" in path.parts or path.is_symlink() or not path.is_file():
            continue
        digest = _sha(path)
        if digest:
            index.setdefault(digest, []).append(path)
    return index


def _inside_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(paths.REPO_ROOT.resolve())
        return True
    except (ValueError, OSError):
        return False


def _inside(path: Path, root: Path) -> bool:
    try:
        Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(root)))
        return True
    except ValueError:
        return False


def _link_target(path: Path) -> Path | None:
    if not path.is_symlink():
        return None
    target = Path(os.readlink(path))
    if not target.is_absolute():
        target = path.parent / target
    return target


def _choose_source(destination: Path, digest: str | None, index: dict[str, list[Path]]) -> Path | None:
    target = _link_target(destination)
    if target is not None and _inside_repo(target):
        return target
    if target is not None and target.is_symlink():
        nested = _link_target(target)
        if nested is not None and _inside_repo(nested):
            return nested
    if target is not None and target.is_file():
        try:
            relative = target.relative_to(paths.data_home() / "rice-terminal")
            candidate = paths.REPO_ROOT / "modules" / "terminal" / relative
            if candidate.is_file():
                return candidate
        except ValueError:
            pass
    module = paths.REPO_ROOT / "modules" / "terminal"
    runtime = paths.data_home() / "rice-terminal"
    candidates: list[Path] = []
    try:
        relative = destination.relative_to(runtime)
        candidates.append(module / relative)
    except ValueError:
        pass
    try:
        relative = destination.relative_to(paths.config_home() / "kitty" / "rice")
        candidates.append(module / "kitty" / "rice" / relative)
    except ValueError:
        pass
    fish = paths.config_home() / "fish"
    if destination == fish / "conf.d" / "rice-terminal.fish":
        candidates.append(module / "shell" / "fish" / "conf.d" / "rice-terminal.fish")
    if destination.parent == fish / "completions":
        candidates.append(module / "shell" / "fish" / "completions" / destination.name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    if digest and digest in index:
        matches = index[digest]
        same_name = [item for item in matches if item.name == destination.name]
        return (same_name or matches)[0]
    return None


def _status(destination: Path, source: Path | None, method: str, recorded_hash: str | None = None) -> tuple[str, str]:
    if destination.is_symlink() and not destination.exists():
        return "ERROR", "link simbólico quebrado"
    if not destination.exists() and not destination.is_symlink():
        return "ERROR", "destino ausente"
    if method == "symlink":
        target = _link_target(destination)
        if source is not None and target is not None:
            try:
                if target.resolve() == source.resolve():
                    return "OK", "link simbólico aponta para a origem do repositório"
            except OSError:
                pass
            runtime = paths.data_home() / "rice-terminal"
            if target is not None and target.is_file() and _inside(target, runtime):
                if _sha(target) == _sha(source):
                    return "OK", f"link aponta para a cópia gerenciada {target}, com conteúdo igual à origem do repositório"
                return "WARNING", f"link aponta para a cópia gerenciada {target}, com conteúdo diferente da origem"
            return "WARNING", f"link simbólico aponta para {target}"
        if destination.is_symlink():
            return "WARNING", "origem do link não identificada no repositório"
    current = _sha(destination)
    if source is not None and source.is_file():
        if current == _sha(source):
            return "OK", "conteúdo igual à origem do repositório"
        return "WARNING", "conteúdo diferente da origem do repositório"
    if recorded_hash and current == recorded_hash:
        return "OK", "conteúdo igual ao registrado na instalação"
    if recorded_hash and current != recorded_hash:
        return "WARNING", "conteúdo modificado depois da instalação"
    return "WARNING", "origem não identificada"


def terminal_entries() -> list[dict]:
    rows: list[dict] = []
    index = _repo_files_by_hash()
    seen: set[str] = set()

    experience = paths.rice_state() / "terminal" / "experience" / "manifest.json"
    if experience.is_file():
        try:
            data = json.loads(experience.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        for destination, item in (data.get("files") or {}).items():
            path = Path(destination)
            source = Path(item["source"]) if item.get("source") else None
            method = "symlink" if item.get("kind") == "link" else "copy"
            status, detail = _status(path, source, method, item.get("digest"))
            if source is not None and not _inside_repo(source):
                status = "ERROR" if status == "OK" else status
                detail = f"origem fora do repositório: {source}"
            rows.append({
                "module": "terminal",
                "owner": "terminal-experience",
                "source": str(source) if source else None,
                "destination": str(path),
                "method": method,
                "status": status,
                "detail": detail,
                "sha256": _sha(path) if path.exists() or path.is_symlink() else None,
                "manifest": str(experience),
            })
            seen.add(str(path))
        for destination, item in (data.get("blocks") or {}).items():
            path = Path(destination)
            text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
            begin = "# >>> rice-deep-atlantic >>>"
            end = "# <<< rice-deep-atlantic <<<"
            status = "OK"
            detail = "bloco gerenciado presente"
            if begin not in text or end not in text:
                status, detail = "ERROR", "bloco gerenciado ausente"
            else:
                start = text.index(begin)
                finish = text.index(end, start) + len(end)
                current = text[start:finish].rstrip("\n") + "\n"
                digest = hashlib.sha256(current.encode()).hexdigest()
                if item.get("digest") and digest != item["digest"]:
                    status, detail = "WARNING", "bloco modificado depois da instalação"
            rows.append({
                "module": "terminal",
                "owner": "terminal-experience",
                "source": str(paths.REPO_ROOT / "modules" / "terminal" / "experience" / "deploy.py"),
                "destination": str(path),
                "method": "managed-block",
                "status": status,
                "detail": detail,
                "sha256": _sha(path) if path.is_file() else None,
                "manifest": str(experience),
            })

    record = paths.state_home() / "rice-terminal" / "installed-files.tsv"
    if record.is_file():
        for line in record.read_text(encoding="utf-8", errors="replace").splitlines():
            columns = line.split("\t")
            if len(columns) < 2:
                continue
            destination = columns[0]
            kind = columns[1]
            recorded = columns[2] if len(columns) > 2 else None
            if destination.startswith("block:"):
                path = Path(destination[len("block:"):])
                text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
                present = "# >>> rice-terminal >>>" in text and "# <<< rice-terminal <<<" in text
                rows.append({
                    "module": "terminal",
                    "owner": "terminal-installer",
                    "source": str(paths.REPO_ROOT / "modules" / "terminal" / "install.sh"),
                    "destination": str(path),
                    "method": "managed-block",
                    "status": "OK" if present else "ERROR",
                    "detail": "bloco gerenciado presente" if present else "bloco gerenciado ausente",
                    "sha256": _sha(path) if path.is_file() else None,
                    "manifest": str(record),
                })
                continue
            path = Path(destination)
            if str(path) in seen:
                continue
            method = "symlink" if kind == "link" or path.is_symlink() else "copy"
            source = _choose_source(path, _sha(path) if path.exists() else recorded, index)
            status, detail = _status(path, source, method, recorded)
            rows.append({
                "module": "terminal",
                "owner": "terminal-installer",
                "source": str(source) if source else None,
                "destination": str(path),
                "method": method,
                "status": status,
                "detail": detail,
                "sha256": _sha(path) if path.exists() or path.is_symlink() else None,
                "manifest": str(record),
            })
            seen.add(str(path))
    return rows


def external_entries(declared: list[dict]) -> list[dict]:
    """Configurações ativas que ocupam destinos declarados e não pertencem ao deployment."""
    rows = []
    for item in declared:
        if item.get("action") != "conflict":
            continue
        destination = Path(item["destination"])
        rows.append({
            "module": item.get("module"),
            "owner": "external",
            "source": None,
            "repository_candidate": item.get("source"),
            "destination": str(destination),
            "method": "regular-file" if destination.is_file() and not destination.is_symlink() else "existing",
            "status": "CONFLICT",
            "detail": "configuração ativa externa ao deployment do RICE; preservada",
            "sha256": _sha(destination) if destination.exists() or destination.is_symlink() else None,
        })
    return rows

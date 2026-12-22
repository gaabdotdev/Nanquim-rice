"""Backup e restauração das configurações do ambiente.

O backup registra identificação, horário, manifesto, hashes de integridade,
arquivos incluídos, arquivos ignorados e erros. A restauração confere a
integridade antes de alterar qualquer destino e guarda o estado atual em um
backup de segurança.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import stat
from datetime import datetime
from pathlib import Path

from rice_core import paths
from rice_core.state.store import read_json, write_json, write_text_atomic

FORMAT_VERSION = 2

SENSITIVE_NAMES = {
    "cookie",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "authorized_keys",
    "known_hosts",
    "known_hosts.old",
    "credentials",
    "credentials.json",
    ".netrc",
    "netrc",
    "fish_history",
    ".zsh_history",
    ".bash_history",
    "zhistory",
    "zsh_history",
    "history.db",
    "db.zo",
    "key",
    "zcompdump",
    "zcompdump.zwc",
}
SENSITIVE_FRAGMENTS = ("token", "secret", "password", "passwd", "credential", "private_key", "private-key")
SENSITIVE_SUFFIXES = (".key", ".pem", ".p12", ".pfx", ".kdbx")
HISTORY_SUFFIXES = (".db", ".db-wal", ".db-shm", "_history")
CACHE_NAMES = {"__pycache__", ".cache", "cache"}


class BackupError(RuntimeError):
    pass


def backup_root() -> Path:
    return paths.rice_state() / "backups"


def sha256_file(path: Path) -> str | None:
    if path.is_symlink() or not path.is_file():
        if path.is_symlink():
            return hashlib.sha256(os.readlink(path).encode()).hexdigest()
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree_hash(path: Path) -> str | None:
    """Hash reproduzível de um diretório, sem seguir links simbólicos."""
    if path.is_symlink() or not path.is_dir():
        return None
    rows = []
    for current, directories, files in os.walk(path, followlinks=False):
        current_path = Path(current)
        directories.sort()
        for name in sorted(directories + files):
            entry = current_path / name
            relative = entry.relative_to(path).as_posix()
            try:
                info = entry.lstat()
            except OSError as exc:
                rows.append([relative, "unreadable", str(exc)])
                continue
            mode = oct(info.st_mode & 0o7777)
            if entry.is_symlink():
                rows.append([relative, "symlink", mode, os.readlink(entry)])
            elif entry.is_dir():
                rows.append([relative, "directory", mode])
            elif entry.is_file():
                rows.append([relative, "file", mode, sha256_file(entry)])
            else:
                rows.append([relative, "special", mode])
    return _sha256_bytes(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode())


def describe(path: Path) -> dict:
    if path.is_symlink():
        target = os.readlink(path)
        info = path.lstat()
        return {
            "type": "symlink",
            "target": target,
            "broken": not path.exists(),
            "mode": oct(info.st_mode & 0o7777),
            "uid": info.st_uid,
            "gid": info.st_gid,
            "sha256": hashlib.sha256(target.encode()).hexdigest(),
        }
    if not path.exists():
        return {"type": "absent"}
    info = path.stat()
    common = {
        "mode": oct(info.st_mode & 0o7777),
        "uid": info.st_uid,
        "gid": info.st_gid,
    }
    if path.is_dir():
        return {"type": "directory", **common, "sha256": tree_hash(path)}
    return {
        "type": "file",
        **common,
        "sha256": sha256_file(path),
        "size": info.st_size,
    }


def sensitive_reason(path: Path) -> str | None:
    name = path.name.lower()
    parts = {part.lower() for part in path.parts}
    if name in SENSITIVE_NAMES:
        if name == "cookie" and "pulse" not in parts:
            pass
        elif name == "key" and "atuin" not in parts:
            pass
        else:
            if name in {"fish_history", ".zsh_history", ".bash_history", "zhistory", "zsh_history", "history.db", "db.zo"}:
                return "histórico sensível"
            if name in {"zcompdump", "zcompdump.zwc"}:
                return "cache descartável"
            if name in {"known_hosts", "known_hosts.old", "authorized_keys"}:
                return "dado de acesso pessoal não necessário"
            return "credencial, chave privada ou segredo"
    if any(fragment in name for fragment in SENSITIVE_FRAGMENTS):
        return "nome indica credencial ou segredo"
    if name.endswith(SENSITIVE_SUFFIXES):
        return "arquivo de chave ou certificado privado"
    if name.endswith(HISTORY_SUFFIXES) and ("atuin" in parts or name.endswith("_history")):
        return "histórico sensível"
    if name in CACHE_NAMES or name.endswith(".pyc"):
        return "cache descartável"
    if not path.is_symlink():
        try:
            mode = path.lstat().st_mode
        except OSError:
            return None
        if stat.S_ISSOCK(mode) or stat.S_ISFIFO(mode):
            return "socket ou fila temporária"
    return None


def _inside(path: Path, root: Path) -> bool:
    try:
        Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(root)))
        return True
    except ValueError:
        return False


def new_backup(label: str, *, scope: str = "deployment") -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in label)[:40] or "backup"
    root = backup_root()
    paths.ensure_private_dir(root)
    directory = root / f"{stamp}-{safe}-{secrets.token_hex(3)}"
    while directory.exists():
        directory = root / f"{stamp}-{safe}-{secrets.token_hex(3)}"
    paths.ensure_private_dir(directory)
    directory.chmod(0o700)
    write_json(directory / "manifest.json", {
        "format_version": FORMAT_VERSION,
        "id": directory.name,
        "label": label,
        "created_at": datetime.now().astimezone().isoformat(),
        "status": "in_progress",
        "scope": scope,
        "items": [],
        "included": [],
        "ignored": [],
        "errors": [],
        "retention": {"policy": "preserve-all", "deleted": 0},
    })
    return directory


def _read_manifest(backup: Path) -> dict:
    manifest = backup / "manifest.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError(f"Manifesto ilegível em {backup}: {exc}") from exc
    if not isinstance(data, dict):
        raise BackupError(f"Manifesto inválido em {backup}")
    data.setdefault("items", [])
    return data


def _stored_hash(stored: Path, item_type: str) -> str | None:
    if item_type == "symlink":
        if not stored.is_symlink():
            return None
        return hashlib.sha256(os.readlink(stored).encode()).hexdigest()
    if item_type == "directory":
        return tree_hash(stored)
    if item_type == "file":
        if stored.is_symlink() or not stored.is_file():
            return None
        return sha256_file(stored)
    return None


def save_path(backup: Path, source: Path, key: str) -> dict:
    """Copia source para o backup, preservando links e diretórios. Retorna o registro do item."""
    stored = backup / "files" / key
    stored.parent.mkdir(parents=True, exist_ok=True)
    info = describe(source)
    info["original"] = str(source)
    info["stored"] = str(stored.relative_to(backup))
    if info["type"] == "symlink":
        os.symlink(os.readlink(source), stored)
    elif info["type"] == "file":
        shutil.copy2(source, stored, follow_symlinks=False)
    elif info["type"] == "directory":
        shutil.copytree(source, stored, symlinks=True)

    if info["type"] in {"file", "symlink", "directory"}:
        info["stored_sha256"] = _stored_hash(stored, info["type"])
    manifest = _read_manifest(backup)
    manifest.setdefault("items", []).append(info)
    if info["type"] != "absent" or manifest.get("scope") == "environment":
        manifest.setdefault("included", []).append(str(source))
    write_json(backup / "manifest.json", manifest)
    return info


def _save_directory_metadata(backup: Path, source: Path, key: str) -> dict:
    stored = backup / "files" / key
    stored.parent.mkdir(parents=True, exist_ok=True)
    stored.mkdir(exist_ok=True)
    shutil.copymode(source, stored, follow_symlinks=False)
    info = describe(source)
    children = sorted(child.name for child in source.iterdir())
    info.update({
        "original": str(source),
        "stored": str(stored.relative_to(backup)),
        "children": children,
        "content": "entries",
    })
    info["stored_sha256"] = _sha256_bytes(json.dumps({
        "mode": info.get("mode"),
        "children": children,
    }, sort_keys=True).encode())
    return info


def _append_items(backup: Path, items: list[dict], *, included: list[str], ignored: list[dict], errors: list[dict]) -> None:
    manifest = _read_manifest(backup)
    manifest.setdefault("items", []).extend(items)
    manifest.setdefault("included", []).extend(included)
    manifest.setdefault("ignored", []).extend(ignored)
    manifest.setdefault("errors", []).extend(errors)
    write_json(backup / "manifest.json", manifest)


def save_tree(backup: Path, source: Path, key: str) -> tuple[list[dict], list[str], list[dict], list[dict]]:
    """Salva um arquivo, link ou árvore, excluindo conteúdo sensível."""
    items: list[dict] = []
    included: list[str] = []
    ignored: list[dict] = []
    errors: list[dict] = []

    def visit(path: Path, relative: str) -> None:
        reason = sensitive_reason(path)
        if reason:
            ignored.append({"path": str(path), "reason": reason})
            return
        if _inside(path, backup_root()) or _inside(path, backup):
            ignored.append({"path": str(path), "reason": "diretório de backup"})
            return
        try:
            if path.is_symlink() or not path.is_dir():
                stored = backup / "files" / relative
                stored.parent.mkdir(parents=True, exist_ok=True)
                info = describe(path)
                info["original"] = str(path)
                info["stored"] = str(stored.relative_to(backup))
                if info["type"] == "symlink":
                    os.symlink(os.readlink(path), stored)
                elif info["type"] == "file":
                    shutil.copy2(path, stored, follow_symlinks=False)
                elif info["type"] == "absent":
                    pass
                else:
                    ignored.append({"path": str(path), "reason": "tipo de arquivo não suportado"})
                    return
                if info["type"] in {"file", "symlink"}:
                    info["stored_sha256"] = _stored_hash(stored, info["type"])
                items.append(info)
                included.append(str(path))
                return
            info = _save_directory_metadata(backup, path, relative)
            items.append(info)
            included.append(str(path))
            for child in sorted(path.iterdir(), key=lambda item: item.name):
                visit(child, f"{relative}/{child.name}")
        except OSError as exc:
            errors.append({"path": str(path), "error": str(exc)})

    visit(source, key)
    return items, included, ignored, errors


def _checksum_lines(backup: Path) -> list[str]:
    lines = []
    for current, directories, files in os.walk(backup, followlinks=False):
        directories.sort()
        current_path = Path(current)
        for name in sorted(directories + files):
            path = current_path / name
            relative = path.relative_to(backup).as_posix()
            if relative == "SHA256SUMS":
                continue
            if path.is_symlink():
                digest = hashlib.sha256(("symlink:" + os.readlink(path)).encode()).hexdigest()
            elif path.is_file():
                digest = sha256_file(path)
            else:
                continue
            lines.append(f"{digest}  {relative}")
    return sorted(lines, key=lambda line: line.split("  ", 1)[1])


def finalize(backup: Path, *, status: str | None = None) -> dict:
    manifest = _read_manifest(backup)
    if status is None:
        status = "failed" if manifest.get("errors") else "complete"
    manifest["status"] = status
    manifest["completed_at"] = datetime.now().astimezone().isoformat()
    write_json(backup / "manifest.json", manifest)
    report = {
        "id": manifest.get("id", backup.name),
        "label": manifest.get("label"),
        "created_at": manifest.get("created_at"),
        "completed_at": manifest["completed_at"],
        "status": status,
        "scope": manifest.get("scope"),
        "items": len(manifest.get("items") or []),
        "included": manifest.get("included") or [],
        "ignored": manifest.get("ignored") or [],
        "errors": manifest.get("errors") or [],
        "retention": manifest.get("retention"),
        "directory_mode": oct(backup.stat().st_mode & 0o777),
    }
    write_json(backup / "report.json", report)
    lines = [
        f"Backup: {report['id']}",
        f"Estado: {status}",
        f"Escopo: {report['scope']}",
        f"Itens: {report['items']}",
        f"Incluídos: {len(report['included'])}",
        f"Ignorados: {len(report['ignored'])}",
        f"Erros: {len(report['errors'])}",
        "",
        "Arquivos ignorados:",
    ]
    lines.extend(f"- {item['path']}: {item['reason']}" for item in report["ignored"])
    lines.append("")
    lines.append("Erros:")
    lines.extend(f"- {item['path']}: {item['error']}" for item in report["errors"])
    write_text_atomic(backup / "report.txt", "\n".join(lines) + "\n")
    write_text_atomic(backup / "SHA256SUMS", "\n".join(_checksum_lines(backup)) + "\n")
    for path in (backup / "manifest.json", backup / "report.json", backup / "report.txt", backup / "SHA256SUMS"):
        path.chmod(0o600)
    backup.chmod(0o700)
    return manifest


def verify_backup(backup: Path) -> dict:
    problems: list[str] = []
    if not backup.is_dir():
        return {"ok": False, "backup": str(backup), "problems": ["backup inexistente"]}
    try:
        manifest = _read_manifest(backup)
    except BackupError as exc:
        return {"ok": False, "backup": str(backup), "problems": [str(exc)]}

    version = manifest.get("format_version", 1)
    status = manifest.get("status")
    if version >= FORMAT_VERSION and status != "complete":
        problems.append(f"backup incompleto: estado {status or 'desconhecido'}")
    if manifest.get("errors"):
        problems.append(f"backup contém {len(manifest['errors'])} erro(s) registrado(s)")

    sums = backup / "SHA256SUMS"
    if version >= FORMAT_VERSION:
        if not sums.is_file():
            problems.append("arquivo de integridade SHA256SUMS ausente")
        else:
            expected = {}
            for line in sums.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                digest, _, relative = line.partition("  ")
                expected[relative] = digest
            actual = {}
            for line in _checksum_lines(backup):
                digest, _, relative = line.partition("  ")
                actual[relative] = digest
            for relative, digest in expected.items():
                if relative not in actual:
                    problems.append(f"arquivo registrado em SHA256SUMS ausente: {relative}")
                elif actual[relative] != digest:
                    problems.append(f"integridade divergente: {relative}")
            for relative in actual:
                if relative not in expected:
                    problems.append(f"arquivo não registrado em SHA256SUMS: {relative}")

    for index, item in enumerate(manifest.get("items") or []):
        item_type = item.get("type")
        if item_type == "absent":
            continue
        stored_name = item.get("stored")
        if not stored_name:
            problems.append(f"item {index} sem caminho armazenado")
            continue
        stored = backup / stored_name
        if not _inside(stored, backup):
            problems.append(f"caminho armazenado fora do backup: {stored_name}")
            continue
        if item_type == "symlink":
            if not stored.is_symlink():
                problems.append(f"link armazenado ausente: {stored_name}")
                continue
        elif item_type == "directory":
            if stored.is_symlink() or not stored.is_dir():
                problems.append(f"diretório armazenado ausente: {stored_name}")
                continue
        elif not stored.is_file() or stored.is_symlink():
            problems.append(f"arquivo armazenado ausente: {stored_name}")
            continue
        if item.get("content") == "entries":
            current = _sha256_bytes(json.dumps({
                "mode": item.get("mode"),
                "children": item.get("children", []),
            }, sort_keys=True).encode())
            if item.get("stored_sha256") and current != item["stored_sha256"]:
                problems.append(f"metadados de diretório divergentes: {item.get('original')}")
            continue
        current = _stored_hash(stored, item_type)
        expected_hash = item.get("stored_sha256") or (item.get("sha256") if item_type != "directory" else None)
        if expected_hash and current != expected_hash:
            problems.append(f"conteúdo armazenado divergente: {item.get('original')}")
        if item_type == "symlink" and item.get("target") is not None and os.readlink(stored) != item["target"]:
            problems.append(f"destino do link armazenado divergente: {item.get('original')}")

    return {
        "ok": not problems,
        "backup": str(backup),
        "id": backup.name,
        "format_version": version,
        "status": status or "legacy",
        "items": len(manifest.get("items") or []),
        "problems": problems,
    }


def environment_roots() -> list[Path]:
    home = paths.home()
    config = paths.config_home()
    state = paths.state_home()
    data = paths.data_home()
    roots = [
        config / "hypr",
        config / "kitty",
        config / "fish",
        config / "zsh",
        home / ".zshrc",
        home / ".bashrc",
        home / ".bash_profile",
        home / ".profile",
        config / "starship",
        config / "atuin",
        config / "fzf",
        config / "mise",
        config / "carapace",
        config / "zoxide",
        config / "btop",
        config / "cava",
        config / "fastfetch",
        config / "bat",
        config / "eza",
        config / "rice",
        config / "rice-terminal",
        config / "mako",
        config / "xdg-desktop-portal",
        config / "systemd" / "user",
        config / "pipewire",
        config / "wireplumber",
        config / "pulse",
        home / ".gitconfig",
        home / ".ssh" / "config",
        home / ".local" / "bin" / "rice",
        home / ".local" / "bin" / "rice-terminal",
        data / "rice-terminal",
        state / "rice" / "deployment" / "manifest.json",
        state / "rice-terminal" / "installed-files.tsv",
        state / "rice" / "terminal" / "experience" / "manifest.json",
    ]
    return roots


def _delegated_paths() -> list[Path]:
    found: list[Path] = []
    record = paths.state_home() / "rice-terminal" / "installed-files.tsv"
    if record.is_file():
        for line in record.read_text(encoding="utf-8", errors="replace").splitlines():
            destination = line.split("\t", 1)[0]
            if destination.startswith("block:"):
                destination = destination[len("block:"):]
            if destination.startswith("/"):
                found.append(Path(destination))
    experience = paths.rice_state() / "terminal" / "experience" / "manifest.json"
    if experience.is_file():
        try:
            data = json.loads(experience.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        for group in ("files", "blocks"):
            for destination in (data.get(group) or {}):
                found.append(Path(destination))
    return found


def create_environment_backup(label: str = "environment", extra: list[Path] | None = None) -> dict:
    from rice_core.deployment import engine

    directory = new_backup(label, scope="environment")
    candidates: list[Path] = list(environment_roots())
    candidates.extend(_delegated_paths())
    candidates.extend(Path(entry["destination"]) for entry in engine.load_manifest().get("entries", []) if entry.get("destination"))
    for _owner, item, _base in engine.declared_entries():
        try:
            candidates.append(paths.expand_destination(str(item["destination"])))
        except ValueError:
            continue
    candidates.extend(extra or [])

    selected: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        candidate = Path(os.path.abspath(candidate))
        key = str(candidate)
        if key in seen:
            continue
        if not _inside(candidate, paths.home()):
            continue
        seen.add(key)
        selected.append(candidate)

    roots: list[Path] = []
    for candidate in sorted(selected, key=lambda item: len(item.parts)):
        if any(_inside(candidate, root) and candidate != root for root in roots if root.is_dir() and not root.is_symlink()):
            continue
        roots.append(candidate)

    items: list[dict] = []
    included: list[str] = []
    ignored: list[dict] = [
        {"path": str(paths.home() / ".ssh"), "reason": "somente ~/.ssh/config é incluído; chaves privadas e arquivos de acesso são excluídos"},
        {"path": str(paths.data_home() / "atuin"), "reason": "histórico e chave do Atuin excluídos"},
        {"path": str(paths.data_home() / "zoxide"), "reason": "banco de histórico do Zoxide excluído"},
        {"path": str(paths.data_home() / "fish"), "reason": "histórico do Fish excluído"},
        {"path": str(paths.cache_home()), "reason": "caches descartáveis excluídos"},
        {"path": str(backup_root()), "reason": "backups existentes não são copiados para dentro de novos backups"},
    ]
    errors: list[dict] = []
    for index, root in enumerate(roots):
        key = f"{index:03d}-{root.name}"
        if not root.exists() and not root.is_symlink():
            reason = sensitive_reason(root)
            if reason:
                ignored.append({"path": str(root), "reason": reason})
                continue
            items.append({"type": "absent", "original": str(root), "stored": f"files/{key}"})
            included.append(str(root))
            continue
        tree_items, tree_included, tree_ignored, tree_errors = save_tree(directory, root, key)
        items.extend(tree_items)
        included.extend(tree_included)
        ignored.extend(tree_ignored)
        errors.extend(tree_errors)
    _append_items(directory, items, included=included, ignored=ignored, errors=errors)
    manifest = finalize(directory)
    return {
        "backup": str(directory),
        "id": directory.name,
        "status": manifest["status"],
        "items": manifest["items"],
        "included": manifest["included"],
        "ignored": manifest["ignored"],
        "errors": manifest["errors"],
    }


def _restore_allowed(destination: Path) -> None:
    destination = Path(os.path.abspath(destination))
    if not _inside(destination, paths.home()) or destination == Path(os.path.abspath(paths.home())):
        raise BackupError(f"Destino de restauração fora do diretório pessoal: {destination}")
    if _inside(destination, backup_root()):
        raise BackupError(f"A restauração não altera diretórios de backup: {destination}")
    reason = sensitive_reason(destination)
    if reason:
        raise BackupError(f"A restauração não altera arquivo excluído ({reason}): {destination}")


def _apply_metadata(destination: Path, item: dict, warnings: list[str]) -> None:
    mode = item.get("mode")
    try:
        if mode and not destination.is_symlink():
            os.chmod(destination, int(mode, 8))
        uid = item.get("uid")
        gid = item.get("gid")
        if uid is not None and gid is not None:
            current = destination.lstat()
            if current.st_uid != uid or current.st_gid != gid:
                os.chown(destination, uid, gid, follow_symlinks=False)
    except (OSError, ValueError) as exc:
        warnings.append(f"metadados não restaurados em {destination}: {exc}")


def _displace(destination: Path, safety: Path, index: int) -> str | None:
    if not destination.exists() and not destination.is_symlink():
        return None
    target = safety / "displaced" / f"{index:04d}-{destination.name}"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.rename(destination, target)
    except OSError:
        if destination.is_symlink():
            os.symlink(os.readlink(destination), target)
            destination.unlink()
        elif destination.is_dir():
            shutil.copytree(destination, target, symlinks=True)
            shutil.rmtree(destination)
        else:
            shutil.copy2(destination, target, follow_symlinks=False)
            destination.unlink()
    return str(target)


def restore_item(backup: Path, item: dict, destination: Path) -> None:
    stored = backup / item["stored"]
    if destination.is_symlink() or destination.is_file():
        destination.unlink()
    elif destination.is_dir():
        raise IsADirectoryError(f"O destino é um diretório e não será removido: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if item["type"] == "symlink":
        os.symlink(os.readlink(stored), destination)
    elif item["type"] == "file":
        shutil.copy2(stored, destination, follow_symlinks=False)
    elif item["type"] == "directory":
        shutil.copytree(stored, destination, symlinks=True)


def restore_backup(backup: Path, *, safety_label: str = "before-manual-restore") -> dict:
    verification = verify_backup(backup)
    if not verification["ok"]:
        raise BackupError("Backup recusado pela verificação de integridade: " + "; ".join(verification["problems"]))
    manifest = _read_manifest(backup)
    items = manifest.get("items") or []
    skipped_sensitive: list[dict] = []
    restorable: list[dict] = []
    for item in items:
        destination = Path(item["original"])
        reason = sensitive_reason(destination)
        if reason and _inside(destination, paths.home()) and not _inside(destination, backup_root()):
            # Backups anteriores podem conter históricos que agora são excluídos.
            # Esses destinos permanecem como estão, e o restante do backup continua restaurável.
            skipped_sensitive.append({"path": str(destination), "reason": reason})
            continue
        _restore_allowed(destination)
        stored_name = item.get("stored")
        if stored_name and not _inside(backup / stored_name, backup):
            raise BackupError(f"Caminho armazenado fora do backup: {stored_name}")
        restorable.append(item)
    items = restorable

    version = manifest.get("format_version", 1)
    safety = new_backup(safety_label, scope="safety")
    safety_items: list[dict] = []
    safety_ignored: list[dict] = []
    safety_errors: list[dict] = []
    restored: list[str] = []
    removed: list[str] = []
    displaced: list[dict] = []
    warnings: list[str] = []

    # Guarda o estado atual antes de qualquer alteração.
    for index, item in enumerate(items):
        destination = Path(item["original"])
        if destination.exists() or destination.is_symlink():
            if destination.is_dir() and not destination.is_symlink():
                tree_items, _included, tree_ignored, tree_errors = save_tree(safety, destination, f"{index:04d}-{destination.name}")
                safety_items.extend(tree_items)
                safety_ignored.extend(tree_ignored)
                safety_errors.extend(tree_errors)
            elif sensitive_reason(destination):
                safety_ignored.append({"path": str(destination), "reason": sensitive_reason(destination)})
            else:
                try:
                    safety_items.append(save_path(safety, destination, f"{index:04d}-{destination.name}"))
                except OSError as exc:
                    safety_errors.append({"path": str(destination), "error": str(exc)})
    tree_records = [item for item in safety_items if item.get("content") == "entries" or item.get("original") not in {
        recorded.get("original") for recorded in _read_manifest(safety).get("items", [])
    }]
    _append_items(safety, tree_records, included=[str(item.get("original")) for item in tree_records], ignored=safety_ignored, errors=safety_errors)
    finalize(safety)
    if safety_errors:
        raise BackupError("O backup de segurança falhou; nenhum destino foi restaurado: " + "; ".join(item["error"] for item in safety_errors))

    directories = [item for item in items if item["type"] == "directory"]
    others = [item for item in items if item["type"] != "directory"]

    for index, item in enumerate(sorted(directories, key=lambda entry: len(Path(entry["original"]).parts))):
        destination = Path(item["original"])
        if item.get("content") == "entries":
            if destination.is_symlink() or (destination.exists() and not destination.is_dir()):
                moved = _displace(destination, safety, 10000 + index)
                displaced.append({"path": str(destination), "saved_as": moved})
            destination.mkdir(parents=True, exist_ok=True)
            _apply_metadata(destination, item, warnings)
            restored.append(str(destination))
        else:
            if destination.exists() or destination.is_symlink():
                moved = _displace(destination, safety, 10000 + index)
                displaced.append({"path": str(destination), "saved_as": moved})
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(backup / item["stored"], destination, symlinks=True)
            _apply_metadata(destination, item, warnings)
            restored.append(str(destination))

    for index, item in enumerate(others):
        destination = Path(item["original"])
        if item["type"] == "absent":
            if version < FORMAT_VERSION or manifest.get("scope") != "environment":
                continue
            if destination.exists() or destination.is_symlink():
                moved = _displace(destination, safety, 20000 + index)
                displaced.append({"path": str(destination), "saved_as": moved})
                removed.append(str(destination))
            continue
        if destination.is_dir() and not destination.is_symlink():
            moved = _displace(destination, safety, 30000 + index)
            displaced.append({"path": str(destination), "saved_as": moved})
        restore_item(backup, item, destination)
        _apply_metadata(destination, item, warnings)
        restored.append(str(destination))

    # Arquivos acrescentados depois do snapshot dentro dos diretórios salvos
    # são movidos para o backup de segurança, preservando seu conteúdo.
    if version >= FORMAT_VERSION and manifest.get("scope") == "environment":
        ignored_paths = {str(Path(entry["path"])) for entry in manifest.get("ignored") or []}
        for index, item in enumerate(directories):
            if item.get("content") != "entries":
                continue
            destination = Path(item["original"])
            if not destination.is_dir() or destination.is_symlink():
                continue
            expected = set(item.get("children") or [])
            for child in list(destination.iterdir()):
                if child.name in expected:
                    continue
                if str(child) in ignored_paths or sensitive_reason(child):
                    warnings.append(f"arquivo excluído do backup preservado: {child}")
                    continue
                moved = _displace(child, safety, 40000 + index * 1000 + len(displaced))
                displaced.append({"path": str(child), "saved_as": moved, "reason": "criado depois do backup"})
                removed.append(str(child))

    finalize(safety)
    return {
        "backup": str(backup),
        "restored": restored,
        "removed": removed,
        "displaced": displaced,
        "warnings": warnings + [f"arquivo excluído do backup preservado sem alteração: {item['path']}" for item in skipped_sensitive],
        "skipped_sensitive": skipped_sensitive,
        "safety_backup": str(safety),
        "verification": verification,
    }


def list_backups() -> list[dict]:
    root = backup_root()
    if not root.is_dir():
        return []
    result = []
    for directory in sorted(root.iterdir(), reverse=True):
        manifest = directory / "manifest.json"
        if not manifest.is_file():
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {"items": []}
        result.append({
            "id": directory.name,
            "path": str(directory),
            "label": data.get("label"),
            "created_at": data.get("created_at"),
            "status": data.get("status", "legacy"),
            "scope": data.get("scope"),
            "items": len(data.get("items") or []),
            "mode": oct(directory.stat().st_mode & 0o777),
        })
    return result

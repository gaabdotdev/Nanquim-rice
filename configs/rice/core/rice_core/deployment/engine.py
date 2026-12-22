"""Instala, verifica, atualiza e remove arquivos gerenciados pelo RICE.

Cada módulo declara em module.yaml quais arquivos do repositório correspondem
a quais destinos. O manifesto de deployment registra origem, destino, método,
checksums e backup do conteúdo anterior.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

from rice_core import paths
from rice_core.backup import manager as backups
from rice_core.modules.registry import Module, discover
from rice_core.security.paths import UnsafePath, check_destination, source_inside_repo
from rice_core.state.store import read_json, write_json

MANIFEST_VERSION = 1


def manifest_path() -> Path:
    return paths.rice_state() / "deployment" / "manifest.json"


def load_manifest() -> dict:
    data = read_json(manifest_path(), None)
    if not isinstance(data, dict):
        return {"version": MANIFEST_VERSION, "entries": []}
    data.setdefault("entries", [])
    return data


def save_manifest(data: dict) -> None:
    data["version"] = MANIFEST_VERSION
    data["updated_at"] = datetime.now().isoformat()
    write_json(manifest_path(), data)


@dataclass
class PlanItem:
    module: str
    source: Path
    destination: Path
    method: str
    action: str
    reason: str = ""
    managed: bool = False
    mode: int | None = None

    def as_dict(self) -> dict:
        return {
            "module": self.module,
            "source": str(self.source),
            "destination": str(self.destination),
            "method": self.method,
            "action": self.action,
            "reason": self.reason,
            "managed": self.managed,
        }


@dataclass
class Plan:
    items: list[PlanItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def conflicts(self) -> list[PlanItem]:
        return [item for item in self.items if item.action == "conflict"]

    @property
    def changes(self) -> list[PlanItem]:
        return [item for item in self.items if item.action in {"create", "replace", "update", "repair"}]


def core_deploy_entries() -> list[tuple[str, dict]]:
    """O executável rice é instalado como link para o arquivo do repositório."""
    return [(
        "core",
        {
            "source": "rice",
            "destination": "${HOME}/.local/bin/rice",
            "method": "symlink",
        },
    )]


def declared_entries(modules: Iterable[Module] | None = None, selected: str | None = None) -> list[tuple[str, dict, Path]]:
    entries: list[tuple[str, dict, Path]] = []
    if selected in (None, "core"):
        for owner, item in core_deploy_entries():
            entries.append((owner, item, paths.REPO_ROOT))
    for module in modules if modules is not None else discover():
        if selected and selected not in {module.name, *module.cli_names}:
            aliases = {"health": "system-health", "defaults": "application-defaults", "context": "context-manager", "services": "system-services"}
            if aliases.get(selected, selected) != module.name:
                continue
        for item in module.deploy:
            entries.append((module.name, item, module.path))
    return entries


def _entry_key(destination: Path) -> str:
    return str(destination)


def _managed_index(manifest: dict) -> dict[str, dict]:
    return {entry["destination"]: entry for entry in manifest.get("entries", [])}


def _same_symlink(destination: Path, source: Path) -> bool:
    if not destination.is_symlink():
        return False
    target = Path(os.readlink(destination))
    if not target.is_absolute():
        target = destination.parent / target
    try:
        return target.resolve() == source.resolve()
    except OSError:
        return False


def classify(owner: str, item: dict, base: Path, managed: dict[str, dict]) -> PlanItem:
    source = (base / str(item["source"])).resolve() if not Path(str(item["source"])).is_absolute() else Path(str(item["source"]))
    if owner == "core":
        source = (paths.REPO_ROOT / str(item["source"])).resolve()
    method = item.get("method", "symlink")
    destination = paths.expand_destination(str(item["destination"]))
    plan = PlanItem(owner, source, destination, method, "create")
    try:
        source_inside_repo(source)
        check_destination(destination)
    except UnsafePath as exc:
        plan.action = "error"
        plan.reason = str(exc)
        return plan
    if not source.exists():
        plan.action = "error"
        plan.reason = f"origem ausente: {source}"
        return plan

    record = managed.get(_entry_key(destination))
    plan.managed = record is not None
    exists = destination.exists() or destination.is_symlink()

    if method == "symlink":
        if _same_symlink(destination, source):
            plan.action = "unchanged"
            plan.reason = "link simbólico aponta para a origem do repositório"
            return plan
        if destination.is_symlink() and not destination.exists():
            if record:
                plan.action = "repair"
                plan.reason = "link simbólico gerenciado está quebrado"
            else:
                plan.action = "conflict"
                plan.reason = "existe um link simbólico quebrado que não pertence ao RICE"
            return plan
    else:
        if destination.is_file() and not destination.is_symlink() and record:
            current = backups.sha256_file(destination)
            source_hash = backups.sha256_file(source)
            if current == record.get("deployed_sha256") and current == source_hash:
                plan.action = "unchanged"
                plan.reason = "cópia igual à origem"
                return plan
            if current != record.get("deployed_sha256"):
                plan.action = "conflict"
                plan.reason = "a cópia gerenciada foi modificada fora do RICE"
                return plan
            plan.action = "update"
            plan.reason = "a origem no repositório mudou"
            return plan

    if not exists:
        plan.action = "create"
        plan.reason = "destino inexistente"
        return plan

    if record:
        if destination.is_symlink():
            plan.action = "conflict"
            plan.reason = "o link gerenciado aponta para outro local"
            return plan
        current = backups.sha256_file(destination)
        if destination.is_file() and current == record.get("deployed_sha256"):
            plan.action = "update" if method == "copy" else "replace"
            plan.reason = "arquivo gerenciado será atualizado"
            return plan
        plan.action = "conflict"
        plan.reason = "arquivo gerenciado foi alterado externamente"
        return plan

    if destination.is_dir() and not destination.is_symlink():
        plan.action = "conflict"
        plan.reason = "o destino é um diretório existente"
        return plan

    plan.action = "conflict"
    plan.reason = "já existe um arquivo que não é gerenciado pelo RICE; será salvo em backup antes de qualquer substituição"
    return plan


def build_plan(selected: str | None = None, *, replace_conflicts: bool = False) -> Plan:
    manifest = load_manifest()
    managed = _managed_index(manifest)
    plan = Plan()
    seen: dict[str, str] = {}
    for owner, item, base in declared_entries(selected=selected):
        planned = classify(owner, item, base, managed)
        key = str(planned.destination)
        if key in seen:
            planned.action = "error"
            planned.reason = f"destino declarado também por {seen[key]}"
        seen[key] = owner
        if planned.action == "conflict" and replace_conflicts:
            planned.action = "replace"
            planned.reason += "; substituição autorizada, com backup"
        if planned.action == "error":
            plan.errors.append(f"{planned.destination}: {planned.reason}")
        plan.items.append(planned)
    if selected and selected != "core" and not plan.items:
        from rice_core.modules.registry import find

        if find(selected) is None:
            plan.errors.append(f"módulo desconhecido: {selected}")
    return plan


def _missing_parents(destination: Path) -> list[str]:
    """Diretórios que ainda não existem e serão criados para o destino."""
    missing = []
    parent = destination.parent
    while not parent.exists() and parent != parent.parent:
        missing.append(str(parent))
        parent = parent.parent
    return missing


def _install_item(item: PlanItem) -> str:
    item.destination.parent.mkdir(parents=True, exist_ok=True)
    if item.destination.is_symlink() or item.destination.is_file():
        item.destination.unlink()
    if item.method == "symlink":
        os.symlink(item.source, item.destination)
        return backups.sha256_file(item.source) or ""
    shutil.copy2(item.source, item.destination)
    return backups.sha256_file(item.destination) or ""


def apply(plan: Plan, *, label: str = "deploy") -> dict:
    if plan.errors:
        raise RuntimeError("; ".join(plan.errors))
    if plan.conflicts:
        raise RuntimeError("há conflitos; use --dry-run para revisar e --replace-conflicts --yes para substituir com backup")

    manifest = load_manifest()
    managed = _managed_index(manifest)
    backup_dir = None
    applied = []
    created_directories = set(manifest.get("created_directories") or [])
    changing = [item for item in plan.items if item.action in {"create", "replace", "update", "repair"}]
    environment_backup = None
    if changing:
        snapshot = backups.create_environment_backup(f"before-{label}")
        environment_backup = snapshot["backup"]
        if snapshot["status"] != "complete" or snapshot["errors"]:
            raise RuntimeError(f"o backup do ambiente falhou; o deployment não foi aplicado: {environment_backup}")
        verification = backups.verify_backup(Path(environment_backup))
        if not verification["ok"]:
            raise RuntimeError("o backup do ambiente não passou na verificação de integridade; o deployment não foi aplicado")

    for item in plan.items:
        if item.action == "unchanged":
            applied.append({**item.as_dict(), "result": "unchanged"})
            continue
        if item.action not in {"create", "replace", "update", "repair"}:
            continue
        created_directories.update(_missing_parents(item.destination))
        previous = backups.describe(item.destination)
        backup_ref = None
        if previous["type"] != "absent":
            if backup_dir is None:
                backup_dir = backups.new_backup(label)
            key = f"{len(applied):03d}-{item.destination.name}"
            saved = backups.save_path(backup_dir, item.destination, key)
            backup_ref = {"backup": str(backup_dir), "stored": saved["stored"], "previous": previous}
        elif environment_backup:
            backup_ref = {
                "backup": environment_backup,
                "stored": None,
                "previous": previous,
                "environment": True,
            }

        pending = {
            "module": item.module,
            "source": str(item.source),
            "destination": str(item.destination),
            "method": item.method,
            "source_sha256": backups.sha256_file(item.source),
            "deployed_sha256": backups.sha256_file(item.source),
            "installed_at": datetime.now().isoformat(),
            "backup": backup_ref,
            "state": "pending",
            "previous": previous,
        }
        old_pending = managed.get(str(item.destination))
        if old_pending and old_pending.get("backup") and previous["type"] != "absent":
            pending["original_backup"] = old_pending.get("original_backup") or old_pending.get("backup")
        if previous["type"] == "absent" and not old_pending:
            pending["original_backup"] = backup_ref
        managed[str(item.destination)] = pending
        manifest["entries"] = list(managed.values())
        manifest["created_directories"] = sorted(created_directories)
        manifest["environment_backup"] = environment_backup
        save_manifest(manifest)

        deployed_hash = _install_item(item)
        record = {
            "module": item.module,
            "source": str(item.source),
            "destination": str(item.destination),
            "method": item.method,
            "source_sha256": backups.sha256_file(item.source),
            "deployed_sha256": deployed_hash,
            "installed_at": datetime.now().isoformat(),
            "backup": backup_ref,
            "state": "applied",
        }
        old = managed.get(str(item.destination))
        if old and old.get("backup") and not backup_ref:
            record["backup"] = old["backup"]
        elif old and old.get("backup") and backup_ref:
            # Mantém o backup do conteúdo que existia antes da primeira instalação.
            record["original_backup"] = old.get("original_backup") or old.get("backup")
        if previous["type"] != "absent" and not old:
            record["original_backup"] = backup_ref
        managed[str(item.destination)] = record
        manifest["entries"] = list(managed.values())
        manifest["created_directories"] = sorted(created_directories)
        save_manifest(manifest)
        applied.append({**item.as_dict(), "result": "applied", "backup": str(backup_dir) if backup_dir else None})

    if backup_dir is not None:
        backups.finalize(backup_dir)
    manifest["entries"] = list(managed.values())
    manifest["created_directories"] = sorted(created_directories)
    if environment_backup:
        manifest["environment_backup"] = environment_backup
    save_manifest(manifest)
    return {
        "applied": applied,
        "backup": str(backup_dir) if backup_dir else None,
        "environment_backup": environment_backup,
        "manifest": str(manifest_path()),
    }


def verify(selected: str | None = None) -> list[dict]:
    manifest = load_manifest()
    results = []
    entries = manifest.get("entries", [])
    for entry in entries:
        if selected and selected not in {entry.get("module"), "all"}:
            aliases = {"health": "system-health", "defaults": "application-defaults", "context": "context-manager", "services": "system-services"}
            if aliases.get(selected, selected) != entry.get("module"):
                continue
        destination = Path(entry["destination"])
        source = Path(entry["source"])
        status = "OK"
        detail = ""
        if entry.get("state") == "pending":
            status = "ERROR"
            detail = "deployment interrompido antes da conclusão deste destino"
        elif not source.exists():
            status = "ERROR"
            detail = "origem ausente no repositório"
        elif destination.is_symlink():
            if not destination.exists():
                status = "ERROR"
                detail = "link simbólico quebrado"
            elif not _same_symlink(destination, source):
                status = "WARNING"
                detail = "link simbólico aponta para outro destino: modificação externa"
            elif entry.get("method") != "symlink":
                status = "WARNING"
                detail = "o destino virou link simbólico"
        elif not destination.exists():
            status = "ERROR"
            detail = "destino ausente"
        elif destination.is_file():
            current = backups.sha256_file(destination)
            if entry.get("method") == "symlink":
                status = "WARNING"
                detail = "o link gerenciado foi substituído por um arquivo: modificação externa"
            elif current != entry.get("deployed_sha256"):
                status = "WARNING"
                detail = "arquivo modificado externamente"
            elif current != backups.sha256_file(source):
                status = "WARNING"
                detail = "a origem mudou e a atualização ainda não foi aplicada"
        else:
            status = "WARNING"
            detail = "destino com tipo inesperado"
        results.append({
            "module": entry.get("module"),
            "destination": str(destination),
            "source": str(source),
            "method": entry.get("method"),
            "status": status,
            "detail": detail,
        })
    return results


def diff(selected: str | None = None) -> list[dict]:
    plan = build_plan(selected)
    output = []
    for item in plan.items:
        row = item.as_dict()
        destination = item.destination
        if destination.is_file() and item.source.is_file() and not destination.is_symlink():
            try:
                import difflib

                before = destination.read_text(encoding="utf-8", errors="replace").splitlines()
                after = item.source.read_text(encoding="utf-8", errors="replace").splitlines()
                row["diff"] = list(difflib.unified_diff(before, after, fromfile=str(destination), tofile=str(item.source), lineterm=""))
            except OSError as exc:
                row["diff_error"] = str(exc)
        elif destination.is_symlink():
            row["current_target"] = os.readlink(destination)
        output.append(row)
    return output


def _remove_managed(destination: Path) -> None:
    if destination.is_symlink() or destination.is_file():
        destination.unlink()


def restore_previous(selected: str | None = None, *, force: bool = False) -> dict:
    """Remove arquivos gerenciados e restaura o conteúdo anterior salvo no backup."""
    manifest = load_manifest()
    kept = []
    restored = []
    refused = []
    safety_dir = None
    aliases = {"health": "system-health", "defaults": "application-defaults", "context": "context-manager", "services": "system-services"}
    for entry in manifest.get("entries", []):
        if selected and aliases.get(selected, selected) != entry.get("module") and selected != entry.get("module"):
            kept.append(entry)
            continue
        destination = Path(entry["destination"])
        source = Path(entry["source"])
        externally_changed = False
        if entry.get("method") == "symlink":
            externally_changed = destination.exists() and not destination.is_symlink()
            if destination.is_symlink() and not _same_symlink(destination, source):
                # Inclui link quebrado que aponta para um destino diferente da origem.
                externally_changed = True
        elif destination.is_file() and backups.sha256_file(destination) != entry.get("deployed_sha256"):
            externally_changed = True
        if externally_changed and not force:
            refused.append({"destination": str(destination), "reason": "modificado externamente; preservado"})
            kept.append(entry)
            continue

        safety = None
        if destination.exists() or destination.is_symlink():
            if safety_dir is None:
                safety_dir = backups.new_backup("before-restore")
            backups.save_path(safety_dir, destination, f"{len(restored) + len(refused):03d}-{destination.name}")
            safety = str(safety_dir)
            _remove_managed(destination)

        original = entry.get("original_backup") or entry.get("backup")
        if original and original.get("previous", {}).get("type") != "absent":
            backup_dir = Path(original["backup"])
            item = {
                "stored": original["stored"],
                "type": original["previous"]["type"],
            }
            backups.restore_item(backup_dir, item, destination)
            action = "restored-previous"
        else:
            action = "removed"
        restored.append({"destination": str(destination), "action": action, "safety_backup": safety})
    removed_directories = []
    created = [Path(item) for item in manifest.get("created_directories") or []]
    remaining_directories = []
    for directory in sorted(created, key=lambda item: len(item.parts), reverse=True):
        if kept and any(Path(entry["destination"]).is_relative_to(directory) for entry in kept):
            remaining_directories.append(str(directory))
            continue
        try:
            if directory.is_dir() and not directory.is_symlink() and not any(directory.iterdir()):
                directory.rmdir()
                removed_directories.append(str(directory))
            elif directory.exists() or directory.is_symlink():
                remaining_directories.append(str(directory))
        except OSError:
            remaining_directories.append(str(directory))
    if safety_dir is not None:
        backups.finalize(safety_dir)
    manifest["entries"] = kept
    manifest["created_directories"] = remaining_directories
    save_manifest(manifest)
    return {"restored": restored, "refused": refused, "removed_directories": removed_directories}


def create_backup(label: str = "manual") -> dict:
    """Salva o ambiente de configuração, incluindo destinos gerenciados pelo terminal."""
    return backups.create_environment_backup(label)

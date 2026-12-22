"""Descoberta dos módulos a partir de module.yaml."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

from rice_core import paths

REQUIRED_FIELDS = ("name", "version", "description")


@dataclass
class Module:
    name: str
    path: Path
    manifest: dict[str, Any]
    errors: list[str] = field(default_factory=list)
    _entrypoint: ModuleType | None = None
    _loaded: bool = False

    @property
    def version(self) -> str:
        return str(self.manifest.get("version", ""))

    @property
    def cli_names(self) -> list[str]:
        cli = self.manifest.get("cli") or {}
        names = cli.get("names") or [self.name]
        return [str(name) for name in names]

    @property
    def deploy(self) -> list[dict[str, Any]]:
        return list(self.manifest.get("deploy") or [])

    def load_entrypoint(self) -> ModuleType | None:
        if self._loaded:
            return self._entrypoint
        self._loaded = True
        relative = self.manifest.get("entrypoint")
        if not relative:
            return None
        entry = (self.path / str(relative)).resolve()
        if not str(entry).startswith(str(self.path.resolve())):
            self.errors.append(f"entrypoint fora do módulo: {relative}")
            return None
        if not entry.is_file():
            self.errors.append(f"entrypoint ausente: {relative}")
            return None
        module_name = "rice_module_" + self.name.replace("-", "_")
        spec = importlib.util.spec_from_file_location(module_name, entry)
        if spec is None or spec.loader is None:
            self.errors.append(f"não foi possível carregar {relative}")
            return None
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception as exc:  # o erro é exposto pelo diagnóstico
            self.errors.append(f"falha ao carregar {relative}: {exc}")
            return None
        self._entrypoint = module
        return module


def modules_dir() -> Path:
    return paths.REPO_ROOT / "modules"


def validate_manifest(data: Any, path: Path) -> list[str]:
    errors = []
    if not isinstance(data, dict):
        return [f"{path}: o manifesto precisa ser um mapeamento"]
    for field_name in REQUIRED_FIELDS:
        if not data.get(field_name):
            errors.append(f"{path}: campo obrigatório ausente: {field_name}")
    name = data.get("name")
    if name and path.parent.name != name:
        errors.append(f"{path}: name '{name}' difere do diretório '{path.parent.name}'")
    for item in data.get("deploy") or []:
        if not isinstance(item, dict) or not item.get("source") or not item.get("destination"):
            errors.append(f"{path}: entrada de deploy precisa de source e destination")
            continue
        method = item.get("method", "symlink")
        if method not in {"symlink", "copy"}:
            errors.append(f"{path}: método de deploy inválido: {method}")
    return errors


def discover() -> list[Module]:
    found: list[Module] = []
    root = modules_dir()
    if not root.is_dir():
        return found
    for manifest_path in sorted(root.glob("*/module.yaml")):
        try:
            data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            found.append(Module(manifest_path.parent.name, manifest_path.parent, {}, [f"YAML inválido: {exc}"]))
            continue
        errors = validate_manifest(data, manifest_path)
        if not isinstance(data, dict):
            data = {}
        name = str(data.get("name") or manifest_path.parent.name)
        found.append(Module(name, manifest_path.parent, data, errors))
    return found


def find(name: str) -> Module | None:
    aliases = {"health": "system-health", "defaults": "application-defaults", "context": "context-manager", "services": "system-services"}
    wanted = aliases.get(name, name)
    for module in discover():
        if module.name == wanted or name in module.cli_names:
            return module
    return None

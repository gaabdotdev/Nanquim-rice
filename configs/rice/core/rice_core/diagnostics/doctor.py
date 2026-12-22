"""Diagnóstico do Core e dos módulos.

Cada item recebe um destes estados: OK, WARNING, ERROR, NOT_AVAILABLE, NOT_TESTED.
"""

from __future__ import annotations

import os
import platform
from pathlib import Path
from typing import Any

from rice_core import __version__, paths
from rice_core.deployment import engine
from rice_core.events.bus import watcher_running
from rice_core.ipc import hyprland
from rice_core.modules.registry import discover
from rice_core.process import command_exists, run

STATES = ("OK", "WARNING", "ERROR", "NOT_AVAILABLE", "NOT_TESTED")


def check(name: str, status: str, detail: str, module: str = "core", **extra) -> dict[str, Any]:
    if status not in STATES:
        raise ValueError(status)
    item = {"module": module, "check": name, "status": status, "detail": detail}
    item.update(extra)
    return item


def core_checks(ctx) -> list[dict[str, Any]]:
    checks = []
    os_release = {}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                key, _, value = line.partition("=")
                os_release[key] = value.strip('"')
    except OSError:
        pass
    if os_release.get("ID") == "debian":
        checks.append(check("Debian", "OK", os_release.get("PRETTY_NAME", "Debian")))
    else:
        checks.append(check("Debian", "WARNING", f"Distribuição detectada: {os_release.get('PRETTY_NAME', 'desconhecida')}"))
    checks.append(check("Kernel", "OK", platform.release()))
    checks.append(check("Python", "OK", platform.python_version()))
    checks.append(check("RICE Core", "OK", f"versão {__version__} em {paths.REPO_ROOT}"))

    try:
        import yaml  # noqa: F401
        checks.append(check("PyYAML", "OK", "disponível para ler os manifestos"))
    except ImportError:
        checks.append(check("PyYAML", "ERROR", "python3-yaml não está instalado"))

    shell = os.environ.get("SHELL", "")
    checks.append(check("Shell de login", "OK" if shell else "NOT_AVAILABLE", shell or "SHELL não definido"))

    if hyprland.available():
        version = run(["hyprctl", "version"], timeout=ctx.timeout)
        first = version.stdout.splitlines()[0] if version.stdout else "versão não informada"
        checks.append(check("IPC do Hyprland", "OK", first))
        errors = run(["hyprctl", "configerrors"], timeout=ctx.timeout)
        text = errors.stdout.strip()
        checks.append(check("Erros da configuração ativa do Hyprland", "OK" if not text else "ERROR", text or "nenhum erro informado"))
    else:
        checks.append(check("IPC do Hyprland", "NOT_AVAILABLE", "socket de comando não encontrado"))

    modules = discover()
    broken = [module for module in modules if module.errors]
    if not modules:
        checks.append(check("Manifestos dos módulos", "ERROR", "nenhum module.yaml encontrado"))
    elif broken:
        checks.append(check("Manifestos dos módulos", "ERROR", "; ".join(err for module in broken for err in module.errors)))
    else:
        checks.append(check("Manifestos dos módulos", "OK", f"{len(modules)} módulos descobertos"))

    for module in modules:
        entry = module.load_entrypoint()
        if module.manifest.get("entrypoint") and entry is None:
            checks.append(check(f"Carregamento de {module.name}", "ERROR", "; ".join(module.errors), module=module.name))

    deployment = engine.verify()
    if not deployment:
        checks.append(check("Deployment", "WARNING", "nenhum arquivo gerenciado foi instalado; execute rice install --dry-run para revisar o plano"))
    else:
        problems = [item for item in deployment if item["status"] != "OK"]
        if problems:
            checks.append(check("Deployment", "WARNING" if all(item["status"] == "WARNING" for item in problems) else "ERROR",
                                "; ".join(f"{item['destination']}: {item['detail']}" for item in problems)))
        else:
            checks.append(check("Deployment", "OK", f"{len(deployment)} arquivos gerenciados íntegros"))

    for directory, label in (
        (paths.rice_state(), "Diretório de estado"),
        (paths.rice_runtime(), "Diretório de runtime"),
    ):
        if directory.exists():
            mode = directory.stat().st_mode & 0o777
            owner_ok = directory.stat().st_uid == os.getuid()
            if mode & 0o077 or not owner_ok:
                checks.append(check(label, "WARNING", f"{directory} tem permissão {oct(mode)}"))
            else:
                checks.append(check(label, "OK", f"{directory} com permissão {oct(mode)}"))
        else:
            checks.append(check(label, "OK", f"{directory} ainda não foi criado; será criado com permissão 0700"))

    events = watcher_running()
    checks.append(check(
        "Observador de eventos",
        "OK" if events["running"] else "WARNING",
        f"em execução, PID {events['pid']}" if events["running"] else "parado; inicie com rice events watch quando quiser registrar eventos",
    ))
    if not command_exists("systemctl"):
        checks.append(check("systemd", "NOT_AVAILABLE", "systemctl ausente"))
    else:
        checks.append(check("systemd", "OK", "systemctl disponível"))
    return checks


def run_doctor(ctx, module_name: str | None = None) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    aliases = {"health": "system-health", "defaults": "application-defaults", "context": "context-manager", "services": "system-services"}
    wanted = aliases.get(module_name, module_name) if module_name else None
    if wanted in (None, "core"):
        results.extend(core_checks(ctx))
    known = {module.name for module in discover()}
    if wanted and wanted != "core" and wanted not in known:
        return [check("Módulo", "ERROR", f"módulo desconhecido: {module_name}")]
    for module in discover():
        if wanted and wanted != module.name:
            continue
        entry = module.load_entrypoint()
        if entry is None or not hasattr(entry, "checks"):
            results.append(check("Diagnóstico do módulo", "NOT_TESTED", "o módulo não fornece verificações", module=module.name))
            continue
        try:
            results.extend(entry.checks(ctx))
        except Exception as exc:
            results.append(check("Diagnóstico do módulo", "ERROR", f"falha durante a verificação: {exc}", module=module.name))
    return results


def summarize(results: list[dict[str, Any]]) -> dict[str, int]:
    summary = {state: 0 for state in STATES}
    for item in results:
        summary[item["status"]] += 1
    return summary

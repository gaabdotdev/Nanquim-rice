"""Comandos install, update, backup, restore, config e deployment."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from rice_core import paths
from rice_core.backup import manager as backups
from rice_core.deployment import engine
from rice_core.modules.registry import discover, find
from rice_core.output import EXIT_CONFIRMATION, EXIT_CONFLICT, EXIT_ERROR, EXIT_OK, EXIT_UNAVAILABLE, Result, confirm
from rice_core.process import command_exists, run


def _delegate(module, action: str, ctx) -> Result | None:
    delegate = module.manifest.get("deploy_delegate")
    if not delegate or action not in delegate:
        return None
    argv = [str(part) for part in delegate[action]]
    argv = [str(module.path / argv[0]) if argv[0].startswith("./") else argv[0], *argv[1:]]
    if ctx.dry_run and "--dry-run" not in argv and action != "uninstall":
        argv.append("--dry-run")
    if action == "uninstall" and ctx.dry_run and "--dry-run" not in argv:
        argv.append("--dry-run")
    completed = run(argv, timeout=max(ctx.timeout, 120))
    output = (completed.stdout + completed.stderr).strip()
    return Result(
        EXIT_OK if completed.ok else EXIT_ERROR,
        {"module": module.name, "command": argv, "exit_code": completed.returncode, "output": output},
        f"Instalador do módulo {module.name}: código {completed.returncode}",
        output.splitlines() if ctx.verbose and output else [],
    )


def _missing_packages(modules) -> list[dict]:
    missing = []
    for module in modules:
        packages = module.manifest.get("packages") or {}
        for kind in ("required", "optional"):
            for package in packages.get(kind) or []:
                status = run(["dpkg-query", "-W", "-f=${db:Status-Status}", str(package)], timeout=10)
                if status.stdout.strip() != "installed":
                    missing.append({"module": module.name, "package": package, "kind": kind})
    return missing


def install(args, ctx, *, update: bool = False) -> Result:
    selected = getattr(args, "module", None)
    modules = discover()
    if selected and selected != "core" and find(selected) is None:
        return Result(EXIT_ERROR, message=f"Módulo desconhecido: {selected}")

    if selected and selected != "core":
        module = find(selected)
        if module.manifest.get("deploy_delegate") and "install" in module.manifest["deploy_delegate"] and not module.deploy:
            if not ctx.dry_run:
                snapshot = backups.create_environment_backup(f"before-install-{module.name}")
                if snapshot["status"] != "complete" or not backups.verify_backup(Path(snapshot["backup"]))["ok"]:
                    return Result(EXIT_ERROR, snapshot, "O backup do ambiente falhou; o instalador do módulo não foi executado.")
            delegated = _delegate(module, "install", ctx)
            if delegated is not None:
                if isinstance(delegated.data, dict) and not ctx.dry_run:
                    delegated.data["environment_backup"] = snapshot["backup"]
                return delegated

    plan = engine.build_plan(selected, replace_conflicts=getattr(args, "replace_conflicts", False))
    targets = [module for module in modules if not selected or module.name == getattr(find(selected), "name", selected)]
    missing = _missing_packages(targets)
    data = {
        "operation": "update" if update else "install",
        "dry_run": ctx.dry_run,
        "plan": [item.as_dict() for item in plan.items],
        "errors": plan.errors,
        "missing_packages": missing,
        "delegated": [],
    }
    lines = []
    for item in plan.items:
        lines.append(f"{item.action:10} {item.module:22} {item.destination}  ({item.reason})")
    if missing:
        lines.append("Pacotes ausentes, não instalados automaticamente:")
        for item in missing:
            lines.append(f"  {item['kind']:8} {item['package']} ({item['module']})")
    if plan.errors:
        return Result(EXIT_ERROR, data, "O plano contém erros.", lines)

    if selected and selected != "core" and not plan.items:
        module = find(selected)
        data["deployment_files"] = 0
        data["note"] = (
            f"O módulo {module.name} não declara arquivos de deployment. "
            "Suas funções são executadas diretamente a partir do repositório."
        )
        lines.append(
            f"O módulo {module.name} não declara arquivos de deployment. "
            "Suas funções são executadas diretamente a partir do repositório."
        )
        required_missing = [item for item in missing if item["kind"] == "required"]
        commands = (module.manifest.get("dependencies") or {}).get("commands") or []
        missing_commands = [str(command) for command in commands if not command_exists(str(command))]
        data["missing_commands"] = missing_commands
        for command in missing_commands:
            lines.append(f"Comando obrigatório ausente: {command}")
        if ctx.dry_run:
            lines.append("Dry-run: nenhum arquivo foi alterado.")
        if required_missing or missing_commands:
            names = [item["package"] for item in required_missing] + missing_commands
            return Result(
                EXIT_UNAVAILABLE,
                data,
                f"O módulo {module.name} não pode operar porque faltam dependências obrigatórias: {', '.join(names)}.",
                lines,
            )
        return Result(
            EXIT_OK,
            data,
            f"Módulo {module.name}: nenhum arquivo precisa ser instalado.",
            lines,
        )

    if ctx.dry_run:
        if selected in (None, "terminal"):
            terminal = find("terminal")
            if terminal and terminal.manifest.get("deploy_delegate"):
                delegated = _delegate(terminal, "install", ctx)
                if delegated:
                    data["delegated"].append(delegated.data)
        lines.append("Dry-run: nenhum arquivo foi alterado.")
        return Result(EXIT_OK, data, "Plano de instalação.", lines)

    if plan.conflicts and not getattr(args, "replace_conflicts", False):
        lines.append("Há conflitos com arquivos existentes. Nenhum arquivo foi alterado.")
        lines.append("Revise com --dry-run. Para substituir depois do backup, use --replace-conflicts --yes.")
        return Result(EXIT_CONFLICT, data, "Conflitos impediram a instalação.", lines)

    changes = [item for item in plan.items if item.action != "unchanged"]
    replacing = [item for item in plan.items if item.action == "replace"]
    if replacing and not confirm(
        f"{len(replacing)} arquivo(s) existente(s) serão substituídos após backup. Continuar?",
        assume_yes=ctx.yes,
    ):
        return Result(EXIT_CONFIRMATION, data, "Operação cancelada: a substituição exige confirmação com --yes ou em terminal interativo.", lines)

    if getattr(args, "install_packages", False) and missing:
        names = sorted({item["package"] for item in missing if item["kind"] == "required"})
        if not names:
            names = []
        if names:
            if not confirm(f"Instalar pacotes do Debian com sudo apt-get: {', '.join(names)}?", assume_yes=ctx.yes):
                return Result(EXIT_CONFIRMATION, data, "Instalação de pacotes cancelada.", lines)
            if not command_exists("sudo"):
                return Result(EXIT_UNAVAILABLE, data, "sudo indisponível para instalar pacotes.")
            completed = subprocess.run(["sudo", "apt-get", "install", "-y", *names], check=False)
            data["package_install_exit_code"] = completed.returncode
            if completed.returncode != 0:
                return Result(EXIT_ERROR, data, "A instalação de pacotes falhou. As configurações não foram aplicadas.", lines)

    try:
        result = engine.apply(plan, label="update" if update else "install")
    except (RuntimeError, OSError) as exc:
        return Result(EXIT_ERROR, data, f"Falha no deployment: {exc}", lines)
    data["result"] = result

    if selected in (None, "terminal"):
        terminal = find("terminal")
        if terminal and terminal.manifest.get("deploy_delegate"):
            if confirm("Executar o instalador do módulo de terminal, que preserva a aparência do Kitty?", assume_yes=ctx.yes or getattr(args, "with_terminal", False)):
                if not result.get("environment_backup"):
                    snapshot = backups.create_environment_backup("before-install-terminal")
                    if snapshot["status"] != "complete" or not backups.verify_backup(Path(snapshot["backup"]))["ok"]:
                        return Result(EXIT_ERROR, snapshot, "O backup do ambiente falhou; o instalador do terminal não foi executado.")
                delegated = _delegate(terminal, "install", ctx)
                if delegated:
                    data["delegated"].append(delegated.data)
            else:
                data["delegated"].append({"module": "terminal", "skipped": True, "reason": "sem confirmação; execute rice install terminal"})

    lines.append(f"Manifesto: {result['manifest']}")
    if result.get("backup"):
        lines.append(f"Backup: {result['backup']}")
    if selected in (None, "hyprland") and any(item.module == "hyprland" for item in changes):
        lines.append("A configuração do Hyprland foi instalada. Ela passa a valer após hyprctl reload; o reload não foi executado automaticamente.")
    return Result(EXIT_OK, data, "Deployment concluído.", lines)


def backup_command(args, ctx) -> Result:
    if ctx.dry_run:
        return Result(EXIT_OK, {"dry_run": True}, "Dry-run: o backup não foi criado.")
    result = engine.create_backup(getattr(args, "label", None) or "manual")
    if result.get("status") != "complete" or result.get("errors"):
        return Result(EXIT_ERROR, result, f"Backup incompleto em {result['backup']}; consulte os erros registrados.")
    verification = backups.verify_backup(Path(result["backup"]))
    result["verification"] = verification
    if not verification["ok"]:
        return Result(EXIT_ERROR, result, f"Backup criado em {result['backup']}, mas a verificação de integridade falhou.")
    return Result(
        EXIT_OK,
        result,
        f"Backup criado em {result['backup']} com {len(result['items'])} item(ns). "
        f"Ignorados: {len(result.get('ignored') or [])}. Integridade verificada.",
    )


def restore_command(args, ctx) -> Result:
    backup_id = getattr(args, "backup_id", None)
    if getattr(args, "list", False):
        items = backups.list_backups()
        return Result(EXIT_OK, items, f"{len(items)} backup(s).")
    if backup_id:
        directory = backups.backup_root() / backup_id
        if directory.parent.resolve() != backups.backup_root().resolve() or not (directory / "manifest.json").is_file():
            return Result(EXIT_ERROR, message=f"Backup não encontrado: {backup_id}")
        manifest = json.loads((directory / "manifest.json").read_text())
        verification = backups.verify_backup(directory)
        data = {"backup": str(directory), "items": manifest.get("items", []), "verification": verification}
        if not verification["ok"]:
            return Result(
                EXIT_ERROR,
                data,
                "Restauração recusada: o backup está incompleto ou falhou na verificação de integridade. Nenhum destino foi alterado.",
                verification["problems"],
            )
        if ctx.dry_run:
            return Result(EXIT_OK, data, "Dry-run: estes itens seriam restaurados. Integridade verificada.")
        if not confirm(f"Restaurar {len(manifest.get('items', []))} item(ns) de {backup_id}?", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, data, "Restauração cancelada; confirme com --yes.")
        try:
            result = backups.restore_backup(directory)
        except (backups.BackupError, OSError) as exc:
            return Result(EXIT_ERROR, data, f"Restauração interrompida: {exc}")
        return Result(EXIT_OK, result, "Backup restaurado.")

    if ctx.dry_run:
        return Result(EXIT_OK, {"managed": engine.load_manifest().get("entries", [])}, "Dry-run: os arquivos gerenciados voltariam ao conteúdo anterior.")
    if not confirm("Remover os arquivos gerenciados pelo RICE e restaurar o conteúdo anterior?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, message="Restauração cancelada; confirme com --yes.")
    result = engine.restore_previous(getattr(args, "module", None), force=getattr(args, "force", False))
    code = EXIT_CONFLICT if result["refused"] else EXIT_OK
    return Result(code, result, "Restauração concluída." if code == EXIT_OK else "Alguns arquivos modificados externamente foram preservados.")


def config_command(args, ctx) -> Result:
    action = args.config_action
    selected = getattr(args, "module", None)
    if action == "validate":
        problems = []
        checked = []
        for module in discover():
            problems.extend(module.errors)
        hypr = paths.REPO_ROOT / "modules/hyprland/config/hyprland.lua"
        if hypr.is_file():
            verified = run(["Hyprland", "--verify-config", "-c", str(hypr)], timeout=30)
            checked.append({"file": str(hypr), "exit_code": verified.returncode})
            if verified.returncode != 0 or "config ok" not in verified.stdout:
                problems.append(f"Hyprland recusou {hypr}: {(verified.stdout + verified.stderr).strip()[-500:]}")
        import yaml

        for yaml_file in sorted((paths.REPO_ROOT / "modules").rglob("*.yaml")):
            try:
                yaml.safe_load(yaml_file.read_text(encoding="utf-8"))
                checked.append({"file": str(yaml_file), "exit_code": 0})
            except yaml.YAMLError as exc:
                problems.append(f"{yaml_file}: {exc}")
        from rice_core.deployment import inventory

        integrity = engine.verify()
        delegated = inventory.terminal_entries()
        integrity.extend(delegated)
        for row in integrity:
            if row["status"] == "ERROR":
                problems.append(f"deployment: {row['destination']}: {row['detail']}")
        active_hyprland = paths.config_home() / "hypr" / "hyprland.lua"
        if active_hyprland.is_file():
            verified = run(["Hyprland", "--verify-config", "-c", str(active_hyprland)], timeout=30)
            checked.append({"file": str(active_hyprland), "exit_code": verified.returncode, "owner": "active"})
            if verified.returncode != 0 or "config ok" not in verified.stdout:
                problems.append(f"Hyprland recusou a configuração ativa {active_hyprland}: {(verified.stdout + verified.stderr).strip()[-500:]}")
        data = {"checked": checked, "problems": problems, "deployment": integrity}
        return Result(EXIT_ERROR if problems else EXIT_OK, data, "Configuração inválida." if problems else "Configuração válida.")
    if action == "deploy":
        args.replace_conflicts = getattr(args, "replace_conflicts", False)
        args.install_packages = False
        return install(args, ctx)
    if action == "diff":
        if selected and selected != "core" and find(selected) is None:
            return Result(EXIT_ERROR, message=f"Módulo desconhecido: {selected}")
        rows = engine.diff(selected)
        lines = []
        for row in rows:
            lines.append(f"{row['action']:10} {row['destination']} ({row['reason']})")
            for line in row.get("diff") or []:
                lines.append("    " + line)
        return Result(EXIT_OK, rows, "Diferenças entre o repositório e os destinos.", lines)
    if action == "restore":
        return restore_command(args, ctx)
    return Result(EXIT_ERROR, message=f"Ação desconhecida: {action}")


def deployment_command(args, ctx) -> Result:
    action = args.deployment_action
    if action == "verify":
        from rice_core.deployment import inventory

        selected = getattr(args, "module", None)
        rows = engine.verify(selected)
        for row in rows:
            row.setdefault("owner", "core-deployment")
        if selected in (None, "all", "terminal"):
            rows.extend(inventory.terminal_entries())
        plan = engine.build_plan(selected)
        known = {row["destination"] for row in rows}
        rows.extend(
            row for row in inventory.external_entries([item.as_dict() for item in plan.items])
            if row["destination"] not in known
        )
        bad = [row for row in rows if row["status"] not in {"OK"}]
        lines = [f"{row['status']:8} {row['module']:20} {row.get('owner', ''):20} {row['destination']} {row['detail']}" for row in rows]
        if not rows:
            lines.append("Nenhum arquivo gerenciado registrado.")
        if any(row["status"] == "ERROR" for row in bad):
            code = EXIT_ERROR
        elif bad:
            code = EXIT_CONFLICT
        else:
            code = EXIT_OK
        return Result(code, rows, "Verificação de integridade.", lines)
    if action == "status":
        from rice_core.deployment import inventory

        manifest = engine.load_manifest()
        delegated = inventory.terminal_entries()
        external = inventory.external_entries([item.as_dict() for item in engine.build_plan().items])
        return Result(EXIT_OK, {
            "manifest": str(engine.manifest_path()),
            "entries": manifest.get("entries", []),
            "verification": engine.verify(),
            "delegated_entries": delegated,
            "external_conflicts": external,
            "managed_files": len(manifest.get("entries", [])) + len(delegated),
        }, "Estado do deployment.")
    if action == "uninstall":
        args.backup_id = None
        args.list = False
        return restore_command(args, ctx)
    return Result(EXIT_ERROR, message=f"Ação desconhecida: {action}")

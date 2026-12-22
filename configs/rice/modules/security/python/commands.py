"""Security Center: auditoria somente leitura."""

from __future__ import annotations

import os
import re
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

from rice_core import paths  # noqa: E402
from rice_module import EXIT_ERROR, EXIT_OK, EXIT_USAGE, Result, command_exists, doctor_item, package_installed, run, service_state  # noqa: E402

MODULE = "security"


def register(sub) -> None:
    security = sub.add_parser("security", help="auditoria de segurança")
    actions = security.add_subparsers(dest="action")
    for name in ("status", "audit", "firewall", "ssh", "services", "permissions", "ports"):
        actions.add_parser(name)


def firewall() -> dict:
    data = {
        "packages": {name: package_installed(name) for name in ("nftables", "ufw", "firewalld", "iptables")},
        "services": {name: service_state(f"{name}.service") for name in ("nftables", "ufw", "firewalld")},
    }
    if command_exists("nft"):
        result = run(["nft", "list", "ruleset"], timeout=10)
        if result.ok:
            rules = result.stdout
            data["nftables"] = {
                "readable": True,
                "tables": re.findall(r"^table\s+(\S+\s+\S+)", rules, re.M),
                "rule_lines": sum(1 for line in rules.splitlines() if line.strip() and not line.strip().startswith(("table", "chain", "}", "#"))),
                "input_policies": re.findall(r"hook input.*?policy (\w+)", rules),
            }
        else:
            data["nftables"] = {"readable": False, "reason": (result.stderr or "sem permissão para ler as regras").strip()}
    if command_exists("ufw"):
        result = run(["ufw", "status"], timeout=10)
        data["ufw"] = result.stdout.strip() if result.ok else (result.stderr.strip() or "consulta exige privilégios")
    iptables_names = Path("/proc/net/ip_tables_names")
    try:
        if iptables_names.exists():
            data["iptables_tables"] = iptables_names.read_text().split()
            data["iptables_tables_readable"] = True
    except OSError as exc:
        data["iptables_tables"] = None
        data["iptables_tables_readable"] = False
        data["iptables_tables_reason"] = f"leitura indisponível sem privilégios: {exc.strerror}"
    return data


def ports() -> list[dict]:
    result = run(["ss", "-H", "-lntup"], timeout=10)
    rows = []
    for line in result.stdout.splitlines():
        parts = line.split(None, 6)
        if len(parts) < 5:
            continue
        local = parts[4]
        address, _, port = local.rpartition(":")
        process = None
        if len(parts) > 6:
            match = re.search(r'\("([^"]+)"', parts[6])
            process = match.group(1) if match else None
        exposed = address.strip("[]") not in {"127.0.0.1", "::1"} and not address.startswith("127.")
        rows.append({"protocol": parts[0], "address": address, "port": port, "process": process,
                     "scope": "todas as interfaces" if address.strip("[]") in {"0.0.0.0", "*", "::"} else ("local" if not exposed else "interface específica")})
    return rows


def ssh() -> dict:
    data: dict = {}
    data["server_package"] = package_installed("openssh-server")
    data["service"] = service_state("ssh.service")
    data["service_enabled"] = run(["systemctl", "is-enabled", "ssh.service"], timeout=5).stdout.strip()
    config_files = [Path("/etc/ssh/sshd_config"), *sorted(Path("/etc/ssh/sshd_config.d").glob("*.conf"))]
    settings = {}
    readable = []
    for file in config_files:
        try:
            text = file.read_text()
        except OSError:
            continue
        readable.append(str(file))
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, _, value = line.partition(" ")
            settings.setdefault(key.lower(), value.strip())
    effective = run(["sshd", "-T"], timeout=5) if Path("/usr/sbin/sshd").exists() else None
    if effective and effective.ok:
        for line in effective.stdout.splitlines():
            key, _, value = line.partition(" ")
            if key in {"permitrootlogin", "passwordauthentication", "pubkeyauthentication", "port", "x11forwarding", "kbdinteractiveauthentication"}:
                settings[f"effective.{key}"] = value
    data["config_files"] = readable
    data["settings"] = {key: value for key, value in settings.items()
                        if key.split(".")[-1] in {"permitrootlogin", "passwordauthentication", "pubkeyauthentication", "port", "x11forwarding", "kbdinteractiveauthentication", "allowusers", "include"}}

    ssh_dir = paths.home() / ".ssh"
    files = []
    if ssh_dir.is_dir():
        data["directory_mode"] = oct(ssh_dir.stat().st_mode & 0o777)
        for item in sorted(ssh_dir.iterdir()):
            if item.is_dir():
                continue
            mode = item.stat().st_mode & 0o777
            kind = "other"
            if item.suffix == ".pub":
                kind = "public-key"
            elif item.name in {"config", "known_hosts", "known_hosts.old", "authorized_keys"}:
                kind = item.name
            else:
                try:
                    with item.open("rb") as handle:
                        header = handle.read(64)
                    if b"PRIVATE KEY" in header:
                        kind = "private-key"
                except OSError:
                    kind = "unreadable"
            files.append({"name": item.name, "kind": kind, "mode": oct(mode), "symlink": item.is_symlink()})
    data["user_files"] = files
    data["agent"] = {
        "SSH_AUTH_SOCK": bool(os.environ.get("SSH_AUTH_SOCK")),
        "ssh_agent_service": service_state("ssh-agent.service", user=True),
        "gcr_ssh_agent_service": service_state("gcr-ssh-agent.service", user=True),
    }
    if os.environ.get("SSH_AUTH_SOCK") and command_exists("ssh-add"):
        listed = run(["ssh-add", "-l"], timeout=5)
        data["agent"]["loaded_keys"] = len([line for line in listed.stdout.splitlines() if line.strip()]) if listed.returncode == 0 else 0
    sessions = run(["ss", "-Htn", "state", "established", "( sport = :22 or dport = :22 )"], timeout=5)
    data["established_sessions"] = len([line for line in sessions.stdout.splitlines() if line.strip()])
    return data


def services() -> dict:
    failed_system = [line.split()[0].lstrip("●").strip() for line in run(["systemctl", "--failed", "--no-legend", "--no-pager", "--plain"], timeout=10).stdout.splitlines() if line.strip()]
    failed_user = [line.split()[0].lstrip("●").strip() for line in run(["systemctl", "--user", "--failed", "--no-legend", "--no-pager", "--plain"], timeout=10).stdout.splitlines() if line.strip()]
    user_dir = paths.config_home() / "systemd" / "user"
    user_units = []
    if user_dir.is_dir():
        for item in sorted(user_dir.rglob("*")):
            if item.is_file() or item.is_symlink():
                user_units.append({"path": str(item.relative_to(user_dir)), "symlink": item.is_symlink(),
                                   "target": os.readlink(item) if item.is_symlink() else None,
                                   "broken": item.is_symlink() and not item.exists()})
    enabled = [line.split()[0] for line in run(["systemctl", "list-unit-files", "--state=enabled", "--type=service", "--no-legend", "--no-pager"], timeout=10).stdout.splitlines() if line.strip()]
    return {
        "failed_system": failed_system,
        "failed_user": failed_user,
        "enabled_system_services": enabled,
        "user_unit_files": user_units,
    }


def permissions() -> list[dict]:
    home = paths.home()
    candidates = [
        (home, 0o022, "diretório pessoal sem escrita para grupo e outros"),
        (home / ".ssh", 0o077, "diretório ~/.ssh acessível somente pelo usuário"),
        (home / ".gnupg", 0o077, "diretório ~/.gnupg acessível somente pelo usuário"),
        (paths.config_home(), 0o022, "diretório de configuração sem escrita para outros"),
        (paths.rice_state(), 0o077, "estado do RICE acessível somente pelo usuário"),
        (paths.runtime_dir() / "rice", 0o077, "runtime do RICE acessível somente pelo usuário"),
        (paths.runtime_dir() / "rice-terminal", 0o077, "sockets do terminal acessíveis somente pelo usuário"),
        (paths.cache_home() / "cliphist", 0o077, "histórico do clipboard acessível somente pelo usuário"),
        (paths.cache_home() / "cliphist" / "db", 0o077, "banco do histórico do clipboard acessível somente pelo usuário"),
        (Path("/etc/shadow"), 0o137, "senhas do sistema protegidas"),
    ]
    rows = []
    for path, forbidden, description in candidates:
        if not path.exists():
            rows.append({"path": str(path), "status": "NOT_AVAILABLE", "expected": description})
            continue
        mode = path.stat().st_mode & 0o777
        issue = bool(mode & forbidden)
        if path.is_symlink():
            issue = True
        rows.append({"path": str(path), "mode": oct(mode), "owner_uid": path.stat().st_uid,
                     "status": "WARNING" if issue else "OK", "expected": description})
    ssh_dir = home / ".ssh"
    if ssh_dir.is_dir():
        for item in ssh_dir.iterdir():
            if item.is_file() and item.suffix != ".pub" and item.name not in {"config", "known_hosts", "known_hosts.old", "authorized_keys"}:
                try:
                    with item.open("rb") as handle:
                        private = b"PRIVATE KEY" in handle.read(64)
                except OSError:
                    private = False
                if private:
                    mode = item.stat().st_mode & 0o777
                    rows.append({"path": str(item), "mode": oct(mode), "status": "WARNING" if mode & 0o077 else "OK",
                                 "expected": "chave privada acessível somente pelo usuário"})
    return rows


def sockets() -> list[dict]:
    rows = []
    runtime = paths.runtime_dir()
    for directory in (runtime / "rice", runtime / "rice-terminal"):
        if not directory.is_dir():
            continue
        for item in directory.iterdir():
            if stat.S_ISSOCK(item.lstat().st_mode):
                mode = item.stat().st_mode & 0o777
                rows.append({"socket": str(item), "mode": oct(mode), "status": "OK" if not mode & 0o077 else "WARNING"})
    hypr = runtime / "hypr"
    if hypr.is_dir():
        for item in hypr.glob("*/*.sock"):
            mode = item.stat().st_mode & 0o777
            rows.append({"socket": str(item), "mode": oct(mode), "status": "OK" if item.stat().st_uid == os.getuid() else "WARNING"})
    return rows


def recommendations(report: dict) -> list[str]:
    notes = []
    fw = report.get("firewall", {})
    if not any(state == "active" for state in fw.get("services", {}).values()):
        notes.append("Nenhum serviço de firewall está ativo. Avalie habilitar nftables com uma política adequada; o RICE não altera regras automaticamente.")
    listening = [p for p in report.get("ports", []) if p["scope"] == "todas as interfaces"]
    if listening:
        notes.append(f"{len(listening)} porta(s) escutam em todas as interfaces. Revise se todas precisam estar acessíveis pela rede.")
    ssh_info = report.get("ssh", {})
    if ssh_info.get("service") == "active":
        root_login = ssh_info.get("settings", {}).get("effective.permitrootlogin") or ssh_info.get("settings", {}).get("permitrootlogin")
        if root_login in {"yes", None}:
            notes.append("O servidor SSH está ativo. Confirme se PermitRootLogin e PasswordAuthentication seguem a política desejada.")
    for item in report.get("permissions", []):
        if item.get("status") == "WARNING":
            notes.append(f"Permissão a revisar: {item['path']} ({item.get('mode')}).")
    failed = report.get("services", {}).get("failed_system", []) + report.get("services", {}).get("failed_user", [])
    if failed:
        notes.append("Serviços com falha: " + ", ".join(failed))
    return notes


def handle(args, ctx) -> Result:
    action = args.action or "status"
    if action == "firewall":
        return Result(EXIT_OK, firewall())
    if action == "ports":
        rows = ports()
        return Result(EXIT_OK, rows, f"{len(rows)} porta(s) em escuta.")
    if action == "ssh":
        return Result(EXIT_OK, ssh())
    if action == "services":
        return Result(EXIT_OK, services())
    if action == "permissions":
        return Result(EXIT_OK, {"files": permissions(), "sockets": sockets()})
    if action in {"status", "audit"}:
        report = {
            "firewall": firewall(),
            "ports": ports(),
            "ssh": ssh(),
            "services": services(),
            "permissions": permissions(),
            "sockets": sockets(),
        }
        report["recommendations"] = recommendations(report)
        if action == "status":
            summary = {
                "firewall_services": report["firewall"]["services"],
                "listening_ports": len(report["ports"]),
                "ports_on_all_interfaces": len([p for p in report["ports"] if p["scope"] == "todas as interfaces"]),
                "ssh_service": report["ssh"]["service"],
                "failed_services": report["services"]["failed_system"] + report["services"]["failed_user"],
                "permission_warnings": len([p for p in report["permissions"] if p["status"] == "WARNING"]),
                "recommendations": report["recommendations"],
            }
            return Result(EXIT_OK, summary)
        return Result(EXIT_OK, report, "Auditoria de segurança. Nenhuma alteração foi feita.")
    return Result(EXIT_USAGE, message="Use rice security --help.")


def checks(ctx) -> list[dict]:
    items = []
    fw = firewall()
    active = [name for name, state in fw["services"].items() if state == "active"]
    items.append(doctor_item(MODULE, "Firewall", "OK" if active else "WARNING", "ativo: " + ", ".join(active) if active else "nenhum serviço de firewall ativo"))
    if fw.get("nftables", {}).get("readable") is False:
        items.append(doctor_item(MODULE, "Regras nftables", "NOT_AVAILABLE", fw["nftables"]["reason"]))
    ssh_info = ssh()
    items.append(doctor_item(MODULE, "Servidor SSH", "OK", f"serviço {ssh_info['service']}"))
    warnings = [item for item in permissions() if item["status"] == "WARNING"]
    items.append(doctor_item(MODULE, "Permissões", "WARNING" if warnings else "OK",
                             "; ".join(f"{item['path']} {item.get('mode')}" for item in warnings) if warnings else "permissões verificadas sem alertas"))
    svc = services()
    failed = svc["failed_system"] + svc["failed_user"]
    items.append(doctor_item(MODULE, "Serviços com falha", "WARNING" if failed else "OK", ", ".join(failed) if failed else "nenhum"))
    return items

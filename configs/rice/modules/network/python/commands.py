"""Network Center: Wi-Fi, Ethernet, DNS, diagnósticos, benchmarks e histórico."""

from __future__ import annotations

import ipaddress
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
from rice_core.state.store import append_jsonl, read_jsonl  # noqa: E402
from rice_module import (  # noqa: E402
    EXIT_CONFIRMATION,
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    command_exists,
    confirm,
    doctor_item,
    failed,
    run,
    service_state,
)

MODULE = "network"
CONFIG_FILE = Path(__file__).resolve().parents[1] / "config" / "network.yaml"


def config() -> dict:
    try:
        return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def history_dir() -> Path:
    return paths.rice_state() / "network"


def register(sub) -> None:
    network = sub.add_parser("network", help="conectividade, diagnósticos e benchmarks")
    actions = network.add_subparsers(dest="action")
    actions.add_parser("status", help="estado geral da conectividade")

    wifi = actions.add_parser("wifi", help="redes Wi-Fi")
    wifi_actions = wifi.add_subparsers(dest="wifi_action")
    wifi_actions.add_parser("status")
    scan = wifi_actions.add_parser("scan")
    scan.add_argument("--rescan", action="store_true", help="solicita uma nova varredura")
    scan.add_argument("--show-bssid", action="store_true")
    connect = wifi_actions.add_parser("connect")
    connect.add_argument("ssid")
    connect.add_argument("--interface")
    connect.add_argument("--hidden", action="store_true")
    disconnect = wifi_actions.add_parser("disconnect")
    disconnect.add_argument("--interface")
    reconnect = wifi_actions.add_parser("reconnect")
    reconnect.add_argument("profile", nargs="?")
    forget = wifi_actions.add_parser("forget")
    forget.add_argument("profile")
    wifi_actions.add_parser("enable")
    wifi_actions.add_parser("disable")
    wifi_actions.add_parser("signal")
    wifi_actions.add_parser("profiles")
    monitor = wifi_actions.add_parser("monitor", help="abre o Wavemon, quando instalado")

    ethernet = actions.add_parser("ethernet", help="interfaces Ethernet")
    eth = ethernet.add_subparsers(dest="eth_action")
    eth.add_parser("status")
    eth.add_parser("interfaces")
    eth.add_parser("diagnostics")
    eth.add_parser("profiles")
    static = eth.add_parser("set-static", help="configura IPv4 estático em um perfil")
    static.add_argument("profile")
    static.add_argument("--address", required=True, help="endereço com prefixo, por exemplo 192.168.1.50/24")
    static.add_argument("--gateway", required=True)
    static.add_argument("--dns", action="append", default=[])
    dhcp = eth.add_parser("set-dhcp", help="volta um perfil para DHCP")
    dhcp.add_argument("profile")
    dns_set = eth.add_parser("set-dns", help="define servidores DNS de um perfil")
    dns_set.add_argument("profile")
    dns_set.add_argument("servers", nargs="+")
    dns_set.add_argument("--automatic", action="store_true", help="volta a aceitar DNS do DHCP")

    dns = actions.add_parser("dns", help="consulta DNS")
    dns.add_argument("name", nargs="?")
    dns.add_argument("--server")
    actions.add_parser("routes")

    diagnose = actions.add_parser("diagnose", help="diagnóstico de conectividade")
    diagnose.add_argument("--target")
    diagnose.add_argument("--save", action="store_true", help="registra o resultado no histórico")

    ping = actions.add_parser("ping")
    ping.add_argument("target")
    ping.add_argument("--count", type=int, default=5)

    trace = actions.add_parser("traceroute")
    trace.add_argument("target")

    public = actions.add_parser("public-ip", help="consulta o endereço público; requer acesso externo")

    benchmark = actions.add_parser("benchmark", help="benchmark de internet ou de rede local")
    benchmark.add_argument("--lan", action="store_true")
    benchmark.add_argument("--host")
    benchmark.add_argument("--reverse", action="store_true")
    benchmark.add_argument("--udp", action="store_true")
    benchmark.add_argument("--bandwidth", default="10M", help="taxa UDP")
    benchmark.add_argument("--duration", type=int)
    benchmark.add_argument("--server", action="store_true", help="inicia um servidor iPerf3 em primeiro plano")
    benchmark.add_argument("--bind", help="endereço local do servidor iPerf3")
    benchmark.add_argument("--tool", choices=["speedtest", "librespeed-cli"])
    benchmark.add_argument("--accept-license", action="store_true", help="aceita a licença do Ookla Speedtest CLI")
    benchmark.add_argument("--no-save", action="store_true")

    history = actions.add_parser("history")
    history.add_argument("--kind", choices=["internet", "lan", "diagnostics"], default=None)
    history.add_argument("--limit", type=int, default=20)
    actions.add_parser("compare")
    actions.add_parser("report")


def nmcli(*args: str, timeout: float = 15, input_text: str | None = None):
    return run(["nmcli", *args], timeout=timeout, input_text=input_text)


def split_terse(line: str) -> list[str]:
    """Divide uma linha do modo terse do nmcli, respeitando ':' escapado."""
    fields, current, escaped = [], [], False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    fields.append("".join(current))
    return fields


def devices() -> list[dict]:
    result = nmcli("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status")
    rows = []
    for line in result.stdout.splitlines():
        parts = split_terse(line)
        if len(parts) >= 4:
            rows.append({"device": parts[0], "type": parts[1], "state": parts[2], "connection": parts[3]})
    return rows


def wifi_devices() -> list[dict]:
    return [device for device in devices() if device["type"] == "wifi"]


def band(freq: str) -> str | None:
    match = re.search(r"(\d+)", freq or "")
    if not match:
        return None
    value = int(match.group(1))
    if value < 3000:
        return "2.4 GHz"
    if value < 5925:
        return "5 GHz"
    return "6 GHz"


def default_route() -> dict | None:
    result = run(["ip", "-j", "route", "show", "default"], timeout=5)
    try:
        routes = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return None
    if not routes:
        return None
    route = sorted(routes, key=lambda item: item.get("metric", 0))[0]
    return {"gateway": route.get("gateway"), "device": route.get("dev"), "metric": route.get("metric")}


def dns_servers() -> list[str]:
    result = nmcli("-t", "-f", "IP4.DNS,IP6.DNS", "device", "show")
    servers = []
    for line in result.stdout.splitlines():
        _, _, value = line.partition(":")
        value = value.replace("\\:", ":").strip()
        if value and value not in servers:
            servers.append(value)
    if not servers:
        try:
            for line in Path("/etc/resolv.conf").read_text().splitlines():
                if line.startswith("nameserver"):
                    servers.append(line.split()[1])
        except OSError:
            pass
    return servers


def active_interface() -> str | None:
    route = default_route()
    return route.get("device") if route else None


def status_data(ctx) -> dict:
    general = nmcli("-t", "-f", "STATE,CONNECTIVITY,WIFI-HW,WIFI,WWAN-HW,WWAN", "general")
    fields = split_terse(general.stdout.strip()) if general.stdout.strip() else []
    keys = ["state", "connectivity", "wifi_hw", "wifi", "wwan_hw", "wwan"]
    data = dict(zip(keys, fields))
    data["networkmanager_service"] = service_state("NetworkManager.service")
    data["devices"] = [d for d in devices() if d["type"] not in {"loopback"} and not d["device"].startswith("veth")]
    data["default_route"] = default_route()
    data["dns"] = dns_servers()
    return data


def parse_ping(output: str) -> dict:
    result: dict = {"transmitted": None, "received": None, "loss_percent": None, "rtt_min_ms": None,
                    "rtt_avg_ms": None, "rtt_max_ms": None, "jitter_ms": None}
    match = re.search(r"(\d+) packets transmitted, (\d+) received.*?([\d.]+)% packet loss", output)
    if match:
        result.update({"transmitted": int(match.group(1)), "received": int(match.group(2)), "loss_percent": float(match.group(3))})
    match = re.search(r"= ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms", output)
    if match:
        result.update({"rtt_min_ms": float(match.group(1)), "rtt_avg_ms": float(match.group(2)),
                       "rtt_max_ms": float(match.group(3)), "jitter_ms": float(match.group(4))})
    samples = [float(value) for value in re.findall(r"time=([\d.]+) ms", output)]
    if len(samples) > 1:
        result["jitter_ms"] = round(statistics.mean(abs(b - a) for a, b in zip(samples, samples[1:])), 3)
    return result


def ping_target(target: str, count: int, timeout: float) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,253}", target):
        return {"target": target, "error": "destino inválido"}
    count = max(1, min(count, 50))
    result = run(["ping", "-n", "-c", str(count), "-W", "2", target], timeout=max(timeout, count * 3))
    data = parse_ping(result.stdout)
    data.update({"target": target, "exit_code": result.returncode, "reachable": result.returncode == 0})
    if not result.ok and result.stderr.strip():
        data["error"] = result.stderr.strip()
    return data


def resolve(name: str, server: str | None, timeout: float) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,253}", name):
        return {"name": name, "resolved": False, "error": "nome inválido"}
    if command_exists("dig"):
        argv = ["dig", "+time=3", "+tries=1", "+noall", "+answer", "+stats"]
        if server:
            argv.append(f"@{server}")
        argv.append(name)
        result = run(argv, timeout=timeout)
        answers = []
        for line in result.stdout.splitlines():
            if line.startswith(";"):
                continue
            parts = line.split()
            if len(parts) >= 5:
                answers.append({"name": parts[0], "type": parts[3], "value": " ".join(parts[4:])})
        query_time = re.search(r"Query time: (\d+) msec", result.stdout)
        return {"name": name, "server": server, "resolved": bool(answers), "answers": answers,
                "query_time_ms": int(query_time.group(1)) if query_time else None, "tool": "dig"}
    import socket

    try:
        infos = socket.getaddrinfo(name, None)
        addresses = sorted({info[4][0] for info in infos})
        return {"name": name, "resolved": True, "answers": [{"value": address} for address in addresses], "tool": "getaddrinfo"}
    except socket.gaierror as exc:
        return {"name": name, "resolved": False, "error": str(exc), "tool": "getaddrinfo"}


def diagnose(ctx, target: str | None) -> dict:
    cfg = config().get("diagnostics", {})
    target = target or cfg.get("ping_target", "1.1.1.1")
    route = default_route()
    devs = devices()
    connected = [d for d in devs if d["state"].startswith("connected") and d["type"] in {"ethernet", "wifi"}]
    report: dict = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "connected_interfaces": connected,
        "default_route": route,
        "dns_servers": dns_servers(),
        "checks": {},
    }
    findings = []
    if not connected:
        findings.append("Nenhuma interface Wi-Fi ou Ethernet conectada.")
    if route and route.get("gateway"):
        gateway = ping_target(route["gateway"], 3, ctx.timeout)
        report["checks"]["gateway"] = gateway
        if not gateway.get("reachable"):
            findings.append(f"O gateway {route['gateway']} não respondeu ao ping.")
    else:
        findings.append("Não há rota padrão.")
    internet = ping_target(target, int(cfg.get("ping_count", 5)), ctx.timeout)
    report["checks"]["internet_ip"] = internet
    if not internet.get("reachable"):
        findings.append(f"O endereço externo {target} não respondeu ao ping.")
    dns = resolve(cfg.get("dns_name", "debian.org"), None, ctx.timeout)
    report["checks"]["dns"] = dns
    if not dns.get("resolved"):
        findings.append("A resolução DNS falhou.")
    elif internet.get("reachable"):
        name_ping = ping_target(cfg.get("dns_name", "debian.org"), 3, ctx.timeout)
        report["checks"]["internet_name"] = name_ping

    if not connected:
        layer = "link"
    elif route and not report["checks"].get("gateway", {}).get("reachable", True):
        layer = "gateway"
    elif not internet.get("reachable"):
        layer = "internet"
    elif not dns.get("resolved"):
        layer = "dns"
    else:
        layer = "ok"
    wifi_connected = any(d["type"] == "wifi" for d in connected)
    ethernet_connected = any(d["type"] == "ethernet" for d in connected)
    report["classification"] = layer
    report["link_type"] = "wifi" if wifi_connected and not ethernet_connected else ("ethernet" if ethernet_connected else None)
    report["findings"] = findings or ["Conectividade, gateway e DNS responderam."]
    return report


def ethernet_interfaces() -> list[dict]:
    rows = []
    for device in devices():
        if device["type"] != "ethernet" or device["device"].startswith("veth"):
            continue
        name = device["device"]
        base = Path("/sys/class/net") / name
        def read(field):
            try:
                return (base / field).read_text().strip()
            except OSError:
                return None
        details = nmcli("-t", "-f", "GENERAL.HWADDR,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS,IP6.ADDRESS,WIRED-PROPERTIES.CARRIER", "device", "show", name)
        info = {}
        for line in details.stdout.splitlines():
            key, _, value = line.partition(":")
            info.setdefault(key.split("[")[0], []).append(value.replace("\\:", ":"))
        method = None
        if device["connection"]:
            method_result = nmcli("-g", "ipv4.method", "connection", "show", device["connection"])
            method = method_result.stdout.strip() or None
        speed = read("speed")
        rows.append({
            "device": name,
            "state": device["state"],
            "connection": device["connection"] or None,
            "carrier": read("carrier") == "1",
            "operstate": read("operstate"),
            "mac": read("address"),
            "speed_mbps": int(speed) if speed and speed.lstrip("-").isdigit() and int(speed) > 0 else None,
            "duplex": read("duplex"),
            "mtu": read("mtu"),
            "ipv4": info.get("IP4.ADDRESS", []),
            "gateway": (info.get("IP4.GATEWAY") or [None])[0] or None,
            "dns": info.get("IP4.DNS", []),
            "ipv6": info.get("IP6.ADDRESS", []),
            "ipv4_method": {"auto": "dhcp", "manual": "static"}.get(method or "", method),
            "driver": (base / "device" / "driver").resolve().name if (base / "device" / "driver").exists() else None,
        })
    return rows


def profiles(kind: str | None = None) -> list[dict]:
    result = nmcli("-t", "-f", "NAME,UUID,TYPE,DEVICE,AUTOCONNECT", "connection", "show")
    rows = []
    for line in result.stdout.splitlines():
        parts = split_terse(line)
        if len(parts) < 5:
            continue
        if kind and parts[2] != kind:
            continue
        rows.append({"name": parts[0], "uuid": parts[1], "type": parts[2], "device": parts[3] or None, "autoconnect": parts[4]})
    return rows


def wifi_scan(rescan: bool, show_bssid: bool, timeout: float) -> Result:
    if not wifi_devices():
        return Result(EXIT_UNAVAILABLE, {"wifi_devices": [], "networks": []},
                      "Nenhuma interface Wi-Fi foi encontrada neste computador.")
    fields = "IN-USE,SSID,BSSID,SIGNAL,SECURITY,FREQ,CHAN,RATE,DEVICE"
    argv = ["-t", "-f", fields, "device", "wifi", "list"]
    if rescan:
        argv += ["--rescan", "yes"]
    result = nmcli(*argv, timeout=max(timeout, 30))
    if not result.ok:
        return failed(result, "Falha ao listar redes Wi-Fi")
    networks = []
    for line in result.stdout.splitlines():
        parts = split_terse(line)
        if len(parts) < 9:
            continue
        network = {
            "active": parts[0] == "*",
            "ssid": parts[1] or None,
            "signal_percent": int(parts[3]) if parts[3].isdigit() else None,
            "security": parts[4] or "aberta",
            "frequency": parts[5],
            "band": band(parts[5]),
            "channel": parts[6],
            "rate": parts[7],
            "interface": parts[8],
        }
        if show_bssid:
            network["bssid"] = parts[2]
        networks.append(network)
    networks.sort(key=lambda item: item["signal_percent"] or 0, reverse=True)
    return Result(EXIT_OK, networks, f"{len(networks)} rede(s).")


def wifi_command(args, ctx) -> Result:
    action = args.wifi_action or "status"
    interfaces = wifi_devices()
    if action == "status":
        radio = nmcli("-t", "radio", "wifi").stdout.strip()
        return Result(EXIT_OK if interfaces else EXIT_UNAVAILABLE, {
            "radio": radio,
            "hardware": nmcli("-t", "-f", "WIFI-HW", "general").stdout.strip(),
            "interfaces": interfaces,
        }, "" if interfaces else "Nenhuma interface Wi-Fi foi encontrada neste computador.")
    if action == "scan":
        return wifi_scan(args.rescan, args.show_bssid, ctx.timeout)
    if action == "profiles":
        return Result(EXIT_OK, profiles("802-11-wireless"))
    if action == "signal":
        if not interfaces:
            return Result(EXIT_UNAVAILABLE, message="Nenhuma interface Wi-Fi foi encontrada neste computador.")
        scan = wifi_scan(False, False, ctx.timeout)
        active = [item for item in (scan.data or []) if item.get("active")]
        data = {"active": active}
        if command_exists("iw"):
            data["iw"] = run(["iw", "dev", interfaces[0]["device"], "link"], timeout=ctx.timeout).stdout.strip()
        data["wavemon"] = command_exists("wavemon")
        return Result(EXIT_OK, data)
    if action == "monitor":
        if not command_exists("wavemon"):
            return Result(EXIT_UNAVAILABLE, message="wavemon não está instalado. Pacote Debian: wavemon.")
        if not interfaces:
            return Result(EXIT_UNAVAILABLE, message="Nenhuma interface Wi-Fi foi encontrada neste computador.")
        import subprocess
        return Result(subprocess.call(["wavemon"]))
    if not interfaces and action in {"connect", "disconnect", "reconnect"}:
        return Result(EXIT_UNAVAILABLE, message="Nenhuma interface Wi-Fi foi encontrada neste computador.")
    if action == "connect":
        if ctx.dry_run:
            return Result(EXIT_OK, message=f"Dry-run: conectar à rede {args.ssid}; a senha seria solicitada pelo nmcli.")
        if not sys.stdin.isatty():
            known = [p["name"] for p in profiles("802-11-wireless")]
            if args.ssid not in known:
                return Result(EXIT_CONFIRMATION, message="A conexão com uma rede nova exige terminal interativo para que o nmcli solicite a senha sem expô-la.")
        argv = ["nmcli", "--ask", "device", "wifi", "connect", args.ssid]
        if args.interface:
            argv += ["ifname", args.interface]
        if args.hidden:
            argv += ["hidden", "yes"]
        import subprocess
        code = subprocess.call(argv)
        return Result(EXIT_OK if code == 0 else EXIT_ERROR, {"ssid": args.ssid, "exit_code": code},
                      "Conectado." if code == 0 else "Não foi possível conectar.")
    if action == "disconnect":
        interface = args.interface or interfaces[0]["device"]
        if ctx.dry_run:
            return Result(EXIT_OK, {"interface": interface}, f"Dry-run: a interface {interface} seria desconectada.")
        if not confirm(f"Desconectar a interface {interface}?", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, message="Desconexão cancelada; confirme com --yes.")
        result = nmcli("device", "disconnect", interface, timeout=ctx.timeout)
        return Result(EXIT_OK, message=result.stdout.strip()) if result.ok else failed(result, "Falha ao desconectar")
    if action == "reconnect":
        name = args.profile or next((d["connection"] for d in interfaces if d["connection"]), None)
        if not name:
            saved = profiles("802-11-wireless")
            if not saved:
                return Result(EXIT_ERROR, message="Nenhum perfil Wi-Fi salvo para reconectar.")
            name = saved[0]["name"]
        result = nmcli("connection", "up", "id", name, timeout=max(ctx.timeout, 45))
        return Result(EXIT_OK, message=result.stdout.strip()) if result.ok else failed(result, "Falha ao reconectar")
    if action == "forget":
        if ctx.dry_run:
            return Result(EXIT_OK, {"profile": args.profile}, f"Dry-run: o perfil '{args.profile}' seria excluído.")
        if not confirm(f"Excluir o perfil de conexão '{args.profile}'?", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, message="Exclusão cancelada; confirme com --yes.")
        result = nmcli("connection", "delete", "id", args.profile, timeout=ctx.timeout)
        return Result(EXIT_OK, message=result.stdout.strip()) if result.ok else failed(result, "Falha ao excluir o perfil")
    if action in {"enable", "disable"}:
        if ctx.dry_run:
            return Result(EXIT_OK, {"action": action}, f"Dry-run: o rádio Wi-Fi seria alterado por '{action}'.")
        if action == "disable" and not confirm("Desativar o Wi-Fi?", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, message="Operação cancelada; confirme com --yes.")
        result = nmcli("radio", "wifi", "on" if action == "enable" else "off")
        return Result(EXIT_OK, message=result.stdout.strip() or f"Wi-Fi: {action}") if result.ok else failed(result, "Falha ao alterar o rádio Wi-Fi")
    return Result(EXIT_USAGE, message="Use rice network wifi --help.")


def backup_profile(profile: str) -> Path | None:
    """Salva as propriedades não secretas do perfil antes de alterá-lo."""
    result = nmcli("connection", "show", "id", profile)
    if not result.ok:
        return None
    directory = history_dir() / "profile-backups"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", profile)
    target = directory / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{safe}.txt"
    lines = [line for line in result.stdout.splitlines() if not re.search(r"(?i)(psk|password|secret|wep-key)\s*[:=]\s*\S", line) or "<hidden>" in line]
    target.write_text("\n".join(lines) + "\n")
    target.chmod(0o600)
    return target


def ethernet_command(args, ctx) -> Result:
    action = args.eth_action or "status"
    if action in {"status", "interfaces"}:
        rows = ethernet_interfaces()
        return Result(EXIT_OK, rows, f"{len(rows)} interface(s) Ethernet.")
    if action == "profiles":
        return Result(EXIT_OK, profiles("802-3-ethernet"))
    if action == "diagnostics":
        rows = ethernet_interfaces()
        report = diagnose(ctx, None)
        return Result(EXIT_OK, {"interfaces": rows, "connectivity": report})
    if action in {"set-static", "set-dhcp", "set-dns"}:
        profile = args.profile
        existing = {p["name"]: p for p in profiles()}
        if profile not in existing:
            return Result(EXIT_ERROR, message=f"Perfil não encontrado: {profile}")
        changes: list[str] = []
        if action == "set-static":
            try:
                ipaddress.ip_interface(args.address)
                ipaddress.ip_address(args.gateway)
                for server in args.dns:
                    ipaddress.ip_address(server)
            except ValueError as exc:
                return Result(EXIT_USAGE, message=f"Endereço inválido: {exc}")
            changes = ["ipv4.method", "manual", "ipv4.addresses", args.address, "ipv4.gateway", args.gateway]
            if args.dns:
                changes += ["ipv4.dns", ",".join(args.dns)]
        elif action == "set-dhcp":
            changes = ["ipv4.method", "auto", "ipv4.addresses", "", "ipv4.gateway", ""]
        else:
            try:
                for server in args.servers:
                    ipaddress.ip_address(server)
            except ValueError as exc:
                return Result(EXIT_USAGE, message=f"Servidor DNS inválido: {exc}")
            changes = ["ipv4.dns", ",".join(args.servers), "ipv4.ignore-auto-dns", "no" if args.automatic else "yes"]
        active = bool(existing[profile]["device"])
        plan = {"profile": profile, "active": active, "changes": changes}
        if ctx.dry_run:
            return Result(EXIT_OK, plan, "Dry-run: o perfil não foi alterado.")
        if not confirm(f"Alterar o perfil '{profile}'{' (ativo)' if active else ''}? Alterações: {' '.join(changes)}", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, plan, "Alteração cancelada; confirme com --yes.")
        backup = backup_profile(profile)
        result = nmcli("connection", "modify", "id", profile, *changes, timeout=ctx.timeout)
        if not result.ok:
            return failed(result, "Falha ao alterar o perfil")
        plan["backup"] = str(backup) if backup else None
        plan["note"] = "A alteração passa a valer quando a conexão for reativada com nmcli connection up."
        return Result(EXIT_OK, plan, "Perfil alterado.")
    return Result(EXIT_USAGE, message="Use rice network ethernet --help.")


def save_history(kind: str, record: dict) -> Path:
    if kind == "diagnostics":
        target = history_dir() / "diagnostics" / "history.jsonl"
    else:
        target = history_dir() / "benchmarks" / f"{kind}.jsonl"
    append_jsonl(target, record)
    return target


def parse_librespeed(output: str) -> dict:
    data = json.loads(output)
    if isinstance(data, list):
        data = data[0] if data else {}
    server = data.get("server") or {}
    client = data.get("client") or {}
    return {
        "tool": "librespeed-cli",
        "download_mbps": data.get("download"),
        "upload_mbps": data.get("upload"),
        "latency_ms": data.get("ping"),
        "jitter_ms": data.get("jitter"),
        "packet_loss_percent": None,
        "server": server.get("name"),
        "isp": client.get("org"),
    }


def parse_ookla(output: str) -> dict:
    data = json.loads(output)
    ping = data.get("ping") or {}
    return {
        "tool": "speedtest",
        "download_mbps": round((data.get("download") or {}).get("bandwidth", 0) * 8 / 1_000_000, 2),
        "upload_mbps": round((data.get("upload") or {}).get("bandwidth", 0) * 8 / 1_000_000, 2),
        "latency_ms": ping.get("latency"),
        "jitter_ms": ping.get("jitter"),
        "packet_loss_percent": data.get("packetLoss"),
        "server": (data.get("server") or {}).get("name"),
        "isp": data.get("isp"),
        "interface": ((data.get("interface") or {}).get("name")),
    }


def internet_benchmark(args, ctx) -> Result:
    tool = args.tool
    if tool is None:
        for candidate in config().get("benchmark", {}).get("internet_tools", ["speedtest", "librespeed-cli"]):
            if command_exists(candidate):
                tool = candidate
                break
    if tool is None or not command_exists(tool):
        return Result(EXIT_UNAVAILABLE, {
            "speedtest": command_exists("speedtest"),
            "librespeed-cli": command_exists("librespeed-cli"),
        }, "Nenhuma ferramenta de benchmark de internet está instalada. O LibreSpeed CLI está disponível no Debian como librespeed-cli. "
           "O Ookla Speedtest CLI é distribuído pelo próprio fornecedor, sob licença própria.")
    if ctx.dry_run:
        return Result(EXIT_OK, {"tool": tool}, f"Dry-run: o benchmark seria executado com {tool}.")
    if tool == "speedtest":
        argv = ["speedtest", "--format=json", "--progress=no"]
        if args.accept_license:
            argv += ["--accept-license", "--accept-gdpr"]
        result = run(argv, timeout=180)
        parser = parse_ookla
    else:
        result = run(["librespeed-cli", "--json"], timeout=180)
        parser = parse_librespeed
    if not result.ok:
        return failed(result, f"O benchmark com {tool} falhou")
    try:
        record = parser(result.stdout)
    except (json.JSONDecodeError, IndexError, AttributeError) as exc:
        return Result(EXIT_ERROR, {"output": result.stdout[:2000]}, f"Saída inesperada de {tool}: {exc}")
    record.update({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "interface": record.get("interface") or active_interface(),
    })
    if not args.no_save:
        record["history"] = str(save_history("internet", record))
    return Result(EXIT_OK, record, "Benchmark de internet concluído.")


def parse_iperf(output: str) -> dict:
    data = json.loads(output)
    end = data.get("end") or {}
    summary = end.get("sum_received") or end.get("sum") or {}
    sent = end.get("sum_sent") or {}
    start = data.get("start") or {}
    connected = (start.get("connected") or [{}])[0]
    result = {
        "tool": "iperf3",
        "protocol": (start.get("test_start") or {}).get("protocol"),
        "bits_per_second": summary.get("bits_per_second"),
        "mbps": round(summary.get("bits_per_second", 0) / 1_000_000, 2) if summary else None,
        "seconds": summary.get("seconds"),
        "retransmits": sent.get("retransmits"),
        "local_host": connected.get("local_host"),
        "remote_host": connected.get("remote_host"),
        "reverse": bool((start.get("test_start") or {}).get("reverse")),
    }
    if "jitter_ms" in summary:
        result["jitter_ms"] = summary.get("jitter_ms")
        result["packet_loss_percent"] = summary.get("lost_percent")
    return result


def lan_benchmark(args, ctx) -> Result:
    if not command_exists("iperf3"):
        return Result(EXIT_UNAVAILABLE, {"tool": "iperf3", "package": "iperf3"}, "iperf3 não está instalado. Pacote Debian: iperf3.")
    if args.server:
        bind = args.bind or config().get("benchmark", {}).get("lan_server_bind", "127.0.0.1")
        try:
            ipaddress.ip_address(bind)
        except ValueError:
            return Result(EXIT_USAGE, message=f"Endereço de bind inválido: {bind}")
        if ctx.dry_run:
            return Result(EXIT_OK, message=f"Dry-run: iperf3 -s -B {bind}")
        if not confirm(f"Iniciar servidor iPerf3 em primeiro plano em {bind}? Ctrl+C encerra.", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, message="Servidor não iniciado; confirme com --yes.")
        import subprocess
        code = subprocess.call(["iperf3", "-s", "-B", bind])
        return Result(EXIT_OK if code == 0 else EXIT_ERROR, {"exit_code": code}, "Servidor iPerf3 encerrado.")
    if not args.host:
        return Result(EXIT_USAGE, message="Informe o servidor com --host, ou inicie um servidor local explicitamente com --server.")
    try:
        ipaddress.ip_address(args.host)
    except ValueError:
        if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", args.host):
            return Result(EXIT_USAGE, message=f"Host inválido: {args.host}")
    duration = args.duration or int(config().get("benchmark", {}).get("lan_duration_seconds", 10))
    duration = max(1, min(duration, 300))
    argv = ["iperf3", "-c", args.host, "-J", "-t", str(duration)]
    if args.reverse:
        argv.append("-R")
    if args.udp:
        if not re.fullmatch(r"\d+[KMG]?", args.bandwidth):
            return Result(EXIT_USAGE, message="Largura de banda UDP inválida.")
        argv += ["-u", "-b", args.bandwidth]
    if ctx.dry_run:
        return Result(EXIT_OK, {"command": argv}, "Dry-run: o teste não foi executado.")
    result = run(argv, timeout=duration + 30)
    if not result.ok:
        return failed(result, "O teste iPerf3 falhou")
    try:
        record = parse_iperf(result.stdout)
    except (json.JSONDecodeError, AttributeError) as exc:
        return Result(EXIT_ERROR, message=f"Saída inesperada do iperf3: {exc}")
    record.update({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "host": args.host,
        "direction": "servidor → cliente" if args.reverse else "cliente → servidor",
        "interface": active_interface(),
    })
    if not args.no_save:
        record["history"] = str(save_history("lan", record))
    return Result(EXIT_OK, record, "Benchmark de rede local concluído.")


def read_history(kind: str | None, limit: int | None = None) -> dict:
    kinds = [kind] if kind else ["internet", "lan", "diagnostics"]
    data = {}
    for item in kinds:
        path = history_dir() / ("diagnostics/history.jsonl" if item == "diagnostics" else f"benchmarks/{item}.jsonl")
        data[item] = read_jsonl(path, limit)
    return data


def handle(args, ctx) -> Result:
    action = args.action or "status"
    if not command_exists("nmcli") and action not in {"benchmark", "history", "compare", "report", "ping"}:
        return Result(EXIT_UNAVAILABLE, message="nmcli não está disponível. O NetworkManager é necessário para este módulo.")
    if action == "status":
        return Result(EXIT_OK, status_data(ctx))
    if action == "wifi":
        return wifi_command(args, ctx)
    if action == "ethernet":
        return ethernet_command(args, ctx)
    if action == "dns":
        name = args.name or config().get("diagnostics", {}).get("dns_name", "debian.org")
        data = resolve(name, args.server, ctx.timeout)
        data["configured_servers"] = dns_servers()
        return Result(EXIT_OK if data.get("resolved") else EXIT_ERROR, data)
    if action == "routes":
        result = run(["ip", "-j", "route"], timeout=ctx.timeout)
        try:
            routes = json.loads(result.stdout or "[]")
        except json.JSONDecodeError:
            routes = []
        return Result(EXIT_OK, [{"destination": r.get("dst"), "gateway": r.get("gateway"), "device": r.get("dev"), "metric": r.get("metric")} for r in routes])
    if action == "diagnose":
        report = diagnose(ctx, args.target)
        if args.save:
            report["history"] = str(save_history("diagnostics", report))
        return Result(EXIT_OK if report["classification"] == "ok" else EXIT_ERROR, report)
    if action == "ping":
        data = ping_target(args.target, args.count, ctx.timeout)
        return Result(EXIT_OK if data.get("reachable") else EXIT_ERROR, data)
    if action == "traceroute":
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,253}", args.target):
            return Result(EXIT_USAGE, message="Destino inválido.")
        if not command_exists("traceroute"):
            return Result(EXIT_UNAVAILABLE, message="traceroute não está instalado.")
        result = run(["traceroute", "-n", "-w", "2", "-m", "20", args.target], timeout=90)
        return Result(EXIT_OK if result.ok else EXIT_ERROR, {"target": args.target, "hops": result.stdout.splitlines()},
                      "" if result.ok else result.stderr.strip())
    if action == "public-ip":
        if ctx.dry_run:
            return Result(EXIT_OK, message="Dry-run: o endereço público não foi consultado.")
        if not command_exists("curl"):
            return Result(EXIT_UNAVAILABLE, message="curl não está disponível.")
        result = run(["curl", "-fsS", "--max-time", "10", "https://api.ipify.org"], timeout=15)
        if not result.ok:
            return failed(result, "Não foi possível consultar o endereço público")
        return Result(EXIT_OK, {"public_ip": result.stdout.strip(), "source": "https://api.ipify.org"})
    if action == "benchmark":
        return lan_benchmark(args, ctx) if args.lan or args.server else internet_benchmark(args, ctx)
    if action == "history":
        return Result(EXIT_OK, read_history(args.kind, args.limit))
    if action == "compare":
        history = read_history(None)
        comparison = {}
        for kind in ("internet", "lan"):
            records = history.get(kind) or []
            if len(records) < 2:
                comparison[kind] = {"records": len(records), "message": "são necessários ao menos dois registros"}
                continue
            previous, latest = records[-2], records[-1]
            key = "download_mbps" if kind == "internet" else "mbps"
            delta = None
            if isinstance(previous.get(key), (int, float)) and isinstance(latest.get(key), (int, float)):
                delta = round(latest[key] - previous[key], 2)
            comparison[kind] = {"previous": previous, "latest": latest, "difference": delta, "metric": key}
        return Result(EXIT_OK, comparison)
    if action == "report":
        history = read_history(None)
        report = {"generated_at": datetime.now(timezone.utc).isoformat(), "status": status_data(ctx)}
        for kind, records in history.items():
            values = [r.get("download_mbps" if kind == "internet" else "mbps") for r in records]
            values = [v for v in values if isinstance(v, (int, float))]
            report[kind] = {
                "records": len(records),
                "average": round(statistics.mean(values), 2) if values else None,
                "latest": records[-1] if records else None,
            }
        return Result(EXIT_OK, report)
    return Result(EXIT_USAGE, message="Use rice network --help.")


def checks(ctx) -> list[dict]:
    items = []
    state = service_state("NetworkManager.service")
    items.append(doctor_item(MODULE, "NetworkManager", "OK" if state == "active" else "ERROR", state))
    items.append(doctor_item(MODULE, "nmcli", "OK" if command_exists("nmcli") else "ERROR", "disponível" if command_exists("nmcli") else "ausente"))
    if command_exists("nmcli"):
        ethernet = ethernet_interfaces()
        connected = [item for item in ethernet if item["state"].startswith("connected")]
        items.append(doctor_item(MODULE, "Ethernet", "OK" if connected else "WARNING",
                                 ", ".join(f"{item['device']} {item['state']} {item['speed_mbps'] or '?'} Mb/s {item['duplex'] or ''}".strip() for item in ethernet) or "nenhuma interface"))
        wifi = wifi_devices()
        items.append(doctor_item(MODULE, "Wi-Fi", "OK" if wifi else "NOT_AVAILABLE",
                                 ", ".join(item["device"] for item in wifi) if wifi else "nenhuma interface Wi-Fi presente"))
        route = default_route()
        items.append(doctor_item(MODULE, "Rota padrão", "OK" if route else "ERROR", json.dumps(route) if route else "ausente"))
        servers = dns_servers()
        items.append(doctor_item(MODULE, "DNS configurado", "OK" if servers else "WARNING", ", ".join(servers) or "nenhum servidor"))
    for tool, package in (("iperf3", "iperf3"), ("librespeed-cli", "librespeed-cli"), ("speedtest", None), ("wavemon", "wavemon"), ("traceroute", "traceroute")):
        present = command_exists(tool)
        items.append(doctor_item(MODULE, f"Ferramenta {tool}", "OK" if present else "NOT_AVAILABLE",
                                 "instalada" if present else ("não instalada" + (f"; pacote Debian {package}" if package else "; distribuída pelo fornecedor"))))
    return items

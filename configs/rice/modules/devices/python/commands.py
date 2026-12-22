"""Dispositivos Bluetooth, USB e de áudio."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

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
    run,
    service_state,
    unavailable,
)

MODULE = "devices"
MAC = re.compile(r"^(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")


def register(sub) -> None:
    devices = sub.add_parser("devices", help="Bluetooth, USB e dispositivos de áudio")
    actions = devices.add_subparsers(dest="action")
    actions.add_parser("list", help="resumo dos dispositivos")
    actions.add_parser("usb", help="dispositivos USB")
    actions.add_parser("audio", help="entradas e saídas de áudio")
    bluetooth = actions.add_parser("bluetooth", help="Bluetooth pelo bluetoothctl")
    bt = bluetooth.add_subparsers(dest="bt_action")
    bt.add_parser("status")
    bt.add_parser("devices", help="dispositivos conhecidos")
    scan = bt.add_parser("scan", help="procura dispositivos por tempo limitado")
    scan.add_argument("--seconds", type=int, default=10)
    for name in ("pair", "connect", "disconnect", "remove", "info", "trust"):
        command = bt.add_parser(name)
        command.add_argument("address", help="endereço MAC do dispositivo")
    power = bt.add_parser("power")
    power.add_argument("state", choices=["on", "off"])


def bluetooth_service() -> str:
    return service_state("bluetooth.service")


def bluetooth_adapters() -> list[str]:
    directory = Path("/sys/class/bluetooth")
    if not directory.is_dir():
        return []
    return sorted(item.name for item in directory.iterdir() if re.fullmatch(r"hci\d+", item.name))


def bluetooth_guard() -> Result | None:
    if not command_exists("bluetoothctl"):
        return unavailable("bluetoothctl", "bluez")
    state = bluetooth_service()
    if state != "active":
        return Result(
            EXIT_UNAVAILABLE,
            {"service": state, "adapters": bluetooth_adapters(), "available": False},
            f"O serviço bluetooth está {state}. O bluetoothctl não foi chamado porque pode ficar sem resposta enquanto o serviço está inativo.",
        )
    if not bluetooth_adapters():
        return Result(EXIT_UNAVAILABLE, {"service": state, "adapters": [], "available": False}, "Nenhum adaptador Bluetooth foi encontrado.")
    return None


def bt(argv: list[str], timeout: float = 10):
    return run(["bluetoothctl", *argv], timeout=timeout)


def parse_devices(text: str) -> list[dict]:
    devices = []
    for line in text.splitlines():
        match = re.match(r"Device\s+((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2})\s*(.*)", line.strip())
        if match:
            devices.append({"address": match.group(1), "name": match.group(2).strip() or None})
    return devices


def bluetooth_status() -> Result:
    guard = bluetooth_guard()
    if guard:
        return guard
    show = bt(["show"])
    if show.timed_out:
        return Result(EXIT_UNAVAILABLE, message="bluetoothctl não respondeu dentro do tempo limite.")
    info = {}
    for line in show.stdout.splitlines():
        stripped = line.strip()
        if ":" in stripped:
            key, _, value = stripped.partition(":")
            if key in {"Name", "Alias", "Powered", "Discoverable", "Pairable", "Discovering"}:
                info[key.lower()] = value.strip()
        elif stripped.startswith("Controller "):
            info["controller"] = stripped.removeprefix("Controller ").strip()
    known = parse_devices(bt(["devices"]).stdout)
    paired = parse_devices(bt(["devices", "Paired"]).stdout)
    connected = parse_devices(bt(["devices", "Connected"]).stdout)
    data = {
        "service": bluetooth_service(),
        "adapters": bluetooth_adapters(),
        "controller": info,
        "known": known,
        "paired": paired,
        "connected": connected,
    }
    if not show.ok:
        return Result(EXIT_ERROR, data, "bluetoothctl show falhou: " + (show.stderr or show.stdout).strip())
    return Result(EXIT_OK, data, "Estado do Bluetooth.")


def bluetooth_action(args, ctx) -> Result:
    action = getattr(args, "bt_action", None) or "status"
    if action == "status":
        return bluetooth_status()
    guard = bluetooth_guard()
    if guard:
        return guard
    if action == "devices":
        devices = parse_devices(bt(["devices"]).stdout)
        return Result(EXIT_OK, {"devices": devices}, f"{len(devices)} dispositivo(s) conhecido(s).")
    if action == "scan":
        seconds = args.seconds
        if seconds < 1 or seconds > 60:
            return Result(EXIT_USAGE, message="--seconds deve estar entre 1 e 60.")
        if ctx.dry_run:
            return Result(EXIT_OK, {"seconds": seconds}, "Dry-run: a busca não foi iniciada.")
        result = bt(["--timeout", str(seconds), "scan", "on"], timeout=seconds + 10)
        devices = parse_devices(bt(["devices"]).stdout)
        discovered = parse_devices(result.stdout.replace("[NEW] ", ""))
        return Result(EXIT_OK if result.ok or devices else EXIT_ERROR,
                      {"seconds": seconds, "devices": devices, "discovered_during_scan": discovered},
                      f"Busca encerrada após {seconds} s. Nenhum dispositivo foi pareado ou conectado.")
    if action == "power":
        if ctx.dry_run:
            return Result(EXIT_OK, {"power": args.state}, "Dry-run: o adaptador não foi alterado.")
        if args.state == "off" and not confirm("Desligar o adaptador Bluetooth?", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, message="Operação cancelada; confirme com --yes.")
        result = bt(["power", args.state])
        return Result(EXIT_OK if result.ok else EXIT_ERROR, {"power": args.state, "output": result.stdout.strip()},
                      result.stdout.strip() or result.stderr.strip())

    address = args.address.upper()
    if not MAC.fullmatch(address):
        return Result(EXIT_USAGE, message=f"Endereço Bluetooth inválido: {args.address}")
    if action == "info":
        result = bt(["info", address])
        fields = {}
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if ":" in stripped:
                key, _, value = stripped.partition(":")
                if key in {"Name", "Alias", "Paired", "Trusted", "Blocked", "Connected", "Icon", "Battery Percentage"}:
                    fields[key.lower().replace(" ", "_")] = value.strip()
        if not result.ok:
            return Result(EXIT_ERROR, {"address": address}, (result.stderr or result.stdout).strip() or "Dispositivo não encontrado.")
        return Result(EXIT_OK, {"address": address, **fields})
    if action == "remove" and not ctx.dry_run and not confirm(f"Remover o dispositivo Bluetooth {address}?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, message="Remoção cancelada; confirme com --yes.")
    if action == "pair" and not ctx.dry_run and not confirm(f"Parear com o dispositivo Bluetooth {address}?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, message="Pareamento cancelado; confirme com --yes.")
    if ctx.dry_run:
        return Result(EXIT_OK, {"action": action, "address": address}, f"Dry-run: {action} não foi executado.")
    timeout = 30 if action in {"pair", "connect"} else 10
    result = bt([action, address], timeout=timeout)
    output = (result.stdout + "\n" + result.stderr).strip()
    failed_text = any(word in output.lower() for word in ("failed", "not available", "not available"))
    if result.timed_out:
        return Result(EXIT_ERROR, {"action": action, "address": address}, f"{action} excedeu o tempo limite.")
    if not result.ok or failed_text:
        return Result(EXIT_ERROR, {"action": action, "address": address, "output": output}, f"Falha em {action}: {output}")
    return Result(EXIT_OK, {"action": action, "address": address, "output": output}, output or f"{action} concluído.")


def usb_devices() -> Result:
    if not command_exists("lsusb"):
        devices = usb_from_sysfs()
        return Result(EXIT_OK, {"source": "sysfs", "devices": devices}, f"{len(devices)} dispositivo(s) USB pelo sysfs.")
    result = run(["lsusb"], timeout=10)
    if not result.ok:
        return Result(EXIT_ERROR, message="lsusb falhou: " + result.stderr.strip())
    devices = []
    for line in result.stdout.splitlines():
        match = re.match(r"Bus (\d+) Device (\d+): ID ([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\s*(.*)", line)
        if match:
            devices.append({
                "bus": match.group(1),
                "device": match.group(2),
                "vendor_id": match.group(3),
                "product_id": match.group(4),
                "description": match.group(5).strip(),
            })
    sysfs = {(item["vendor_id"], item["product_id"], item.get("busnum"), item.get("devnum")): item for item in usb_from_sysfs()}
    for device in devices:
        key = (device["vendor_id"], device["product_id"], int(device["bus"]), int(device["device"]))
        extra = sysfs.get(key)
        if extra:
            for field in ("manufacturer", "product", "class", "speed"):
                if extra.get(field):
                    device[field] = extra[field]
    return Result(EXIT_OK, {"source": "lsusb", "devices": devices}, f"{len(devices)} dispositivo(s) USB.")


def read_sysfs(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def usb_from_sysfs() -> list[dict]:
    devices = []
    root = Path("/sys/bus/usb/devices")
    if not root.is_dir():
        return devices
    for entry in sorted(root.iterdir()):
        vendor = read_sysfs(entry / "idVendor")
        product_id = read_sysfs(entry / "idProduct")
        if not vendor or not product_id:
            continue
        busnum = read_sysfs(entry / "busnum")
        devnum = read_sysfs(entry / "devnum")
        devices.append({
            "sysfs": entry.name,
            "vendor_id": vendor,
            "product_id": product_id,
            "manufacturer": read_sysfs(entry / "manufacturer"),
            "product": read_sysfs(entry / "product"),
            "class": read_sysfs(entry / "bDeviceClass"),
            "speed": read_sysfs(entry / "speed"),
            "busnum": int(busnum) if busnum and busnum.isdigit() else None,
            "devnum": int(devnum) if devnum and devnum.isdigit() else None,
        })
    return devices


def audio_devices() -> Result:
    if not command_exists("wpctl"):
        return unavailable("wpctl", "wireplumber")
    result = run(["wpctl", "status"], timeout=10)
    if not result.ok:
        return Result(EXIT_ERROR, message="wpctl status falhou: " + (result.stderr or result.stdout).strip())
    section = None
    group = None
    data: dict[str, list] = {"devices": [], "sinks": [], "sources": []}
    for raw in result.stdout.splitlines():
        line = raw.replace("│", " ").replace("├─", " ").replace("└─", " ")
        stripped = line.strip()
        if stripped in {"Audio", "Video", "Settings"}:
            section = stripped
            group = None
            continue
        if section != "Audio":
            continue
        if stripped.rstrip(":") in {"Devices", "Sinks", "Sources", "Filters", "Streams"} and stripped.endswith(":"):
            group = stripped.rstrip(":").lower()
            continue
        if group not in data:
            continue
        match = re.match(r"(\*)?\s*(\d+)\.\s+(.*?)(?:\s+\[(.*)\])?$", stripped)
        if match:
            data[group].append({
                "id": int(match.group(2)),
                "name": match.group(3).strip(),
                "default": bool(match.group(1)),
                "details": match.group(4),
            })
    volume = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], timeout=5)
    data["default_sink_volume"] = volume.stdout.strip() if volume.ok else None
    source_volume = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"], timeout=5)
    data["default_source_volume"] = source_volume.stdout.strip() if source_volume.ok else None
    return Result(EXIT_OK, data, "Dispositivos de áudio.")


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "list"
    if action == "bluetooth":
        return bluetooth_action(args, ctx)
    if action == "usb":
        return usb_devices()
    if action == "audio":
        return audio_devices()
    if action == "list":
        usb = usb_devices()
        audio = audio_devices()
        data = {
            "bluetooth": {
                "service": bluetooth_service(),
                "adapters": bluetooth_adapters(),
                "bluetoothctl": command_exists("bluetoothctl"),
            },
            "usb": usb.data,
            "audio": audio.data,
        }
        return Result(EXIT_OK, data, "Dispositivos detectados.")
    return Result(EXIT_USAGE, message=f"Ação desconhecida: {action}")


def checks(ctx) -> list[dict]:
    items = [
        doctor_item(MODULE, "lsusb", "OK" if command_exists("lsusb") else "NOT_AVAILABLE",
                    "lsusb disponível" if command_exists("lsusb") else "lsusb ausente; a listagem usa o sysfs"),
    ]
    state = bluetooth_service()
    adapters = bluetooth_adapters()
    if not command_exists("bluetoothctl"):
        items.append(doctor_item(MODULE, "Bluetooth", "NOT_AVAILABLE", "bluetoothctl ausente"))
    elif state != "active":
        items.append(doctor_item(MODULE, "Bluetooth", "WARNING", f"serviço bluetooth {state}; adaptadores em /sys/class/bluetooth: {', '.join(adapters) or 'nenhum'}"))
    elif not adapters:
        items.append(doctor_item(MODULE, "Bluetooth", "NOT_AVAILABLE", "serviço ativo, mas nenhum adaptador encontrado"))
    else:
        items.append(doctor_item(MODULE, "Bluetooth", "OK", f"serviço ativo; adaptadores: {', '.join(adapters)}"))
    items.append(doctor_item(MODULE, "Áudio", "OK" if command_exists("wpctl") else "NOT_AVAILABLE",
                             "wpctl disponível" if command_exists("wpctl") else "wpctl ausente"))
    return items

"""System Health: métricas reais de hardware, somente leitura."""

from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

from rice_core import paths  # noqa: E402
from rice_module import EXIT_OK, EXIT_USAGE, Result, command_exists, doctor_item, package_installed, run  # noqa: E402

MODULE = "system-health"


def read(path: Path | str) -> str | None:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def read_int(path: Path | str) -> int | None:
    value = read(path)
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def register(sub) -> None:
    health = sub.add_parser("health", help="saúde do hardware")
    actions = health.add_subparsers(dest="action")
    for name in ("cpu", "gpu", "memory", "storage", "battery", "temperatures"):
        actions.add_parser(name)
    report = actions.add_parser("report", help="relatório completo")
    report.add_argument("--output", help="salva o relatório JSON")
    alias = sub.add_parser("system-health", help="atalho para rice health")
    alias.add_argument("action", nargs="?", choices=["cpu", "gpu", "memory", "storage", "battery", "temperatures", "report"])


def cpu_times() -> list[tuple[str, list[int]]]:
    rows = []
    for line in Path("/proc/stat").read_text().splitlines():
        if line.startswith("cpu"):
            parts = line.split()
            rows.append((parts[0], [int(value) for value in parts[1:]]))
    return rows


def cpu_usage(interval: float = 0.3) -> dict:
    first = dict(cpu_times())
    time.sleep(interval)
    second = dict(cpu_times())
    usage = {}
    for name, values in second.items():
        before = first.get(name)
        if not before:
            continue
        total = sum(values) - sum(before)
        idle = (values[3] + (values[4] if len(values) > 4 else 0)) - (before[3] + (before[4] if len(before) > 4 else 0))
        usage[name] = round(100 * (total - idle) / total, 1) if total else None
    return usage


def hwmon() -> list[dict]:
    chips = []
    for chip in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        name = read(chip / "name") or chip.name
        entry = {"chip": name, "path": str(chip), "temperatures": [], "fans": [], "power": []}
        for sensor in sorted(chip.glob("temp*_input")):
            value = read_int(sensor)
            if value is None:
                continue
            label = read(sensor.with_name(sensor.name.replace("_input", "_label"))) or sensor.name.replace("_input", "")
            crit = read_int(sensor.with_name(sensor.name.replace("_input", "_crit")))
            entry["temperatures"].append({
                "label": label,
                "celsius": round(value / 1000, 1),
                "critical_celsius": round(crit / 1000, 1) if crit and crit > 0 else None,
            })
        for sensor in sorted(chip.glob("fan*_input")):
            value = read_int(sensor)
            if value is not None:
                entry["fans"].append({"label": read(sensor.with_name(sensor.name.replace("_input", "_label"))) or sensor.name.replace("_input", ""), "rpm": value})
        for sensor in sorted(chip.glob("power*_average")) + sorted(chip.glob("power*_input")):
            value = read_int(sensor)
            if value is not None:
                entry["power"].append({"label": sensor.name, "watts": round(value / 1_000_000, 2)})
        chips.append(entry)
    return chips


def cpu() -> dict:
    info = {}
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            info.setdefault(key.strip(), value.strip())
    usage = cpu_usage()
    frequencies = []
    for cpu_dir in sorted(Path("/sys/devices/system/cpu").glob("cpu[0-9]*")):
        freq = read_int(cpu_dir / "cpufreq" / "scaling_cur_freq")
        if freq:
            frequencies.append(freq / 1000)
    cores = set()
    for line in Path("/proc/cpuinfo").read_text().split("\n\n"):
        core = None
        physical = None
        for item in line.splitlines():
            if item.startswith("core id"):
                core = item.split(":")[1].strip()
            if item.startswith("physical id"):
                physical = item.split(":")[1].strip()
        if core is not None:
            cores.add((physical, core))
    temperatures = []
    for chip in hwmon():
        if chip["chip"] in {"k10temp", "coretemp", "zenpower", "cpu_thermal"}:
            temperatures.extend({"chip": chip["chip"], **temp} for temp in chip["temperatures"])
    load = os.getloadavg()
    threads = os.cpu_count()
    return {
        "model": info.get("model name"),
        "vendor": info.get("vendor_id"),
        "cores": len(cores) or None,
        "threads": threads,
        "usage_percent": usage.get("cpu"),
        "per_thread_usage_percent": {key: value for key, value in usage.items() if key != "cpu"},
        "frequency_mhz": {
            "average": round(sum(frequencies) / len(frequencies), 0) if frequencies else None,
            "min": round(min(frequencies), 0) if frequencies else None,
            "max": round(max(frequencies), 0) if frequencies else None,
        },
        "load_average": {"1m": load[0], "5m": load[1], "15m": load[2]},
        "governor": read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
        "driver": read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver"),
        "temperatures": temperatures or None,
    }


def gpu() -> list[dict]:
    gpus = []
    vendors = {"0x1002": "AMD", "0x10de": "NVIDIA", "0x8086": "Intel"}
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]")):
        if not card.name[4:].isdigit():
            continue
        device = card / "device"
        vendor_id = read(device / "vendor")
        driver = (device / "driver").resolve().name if (device / "driver").exists() else None
        pci = device.resolve().name
        entry = {
            "card": card.name,
            "pci_address": pci,
            "vendor": vendors.get(vendor_id or "", vendor_id),
            "vendor_id": vendor_id,
            "device_id": read(device / "device"),
            "driver": driver,
        }
        description = run(["lspci", "-s", pci, "-nn"], timeout=5) if command_exists("lspci") else None
        if description and description.ok:
            entry["description"] = description.stdout.strip().split(": ", 1)[-1]
        busy = read_int(device / "gpu_busy_percent")
        entry["usage_percent"] = busy
        vram_total = read_int(device / "mem_info_vram_total")
        vram_used = read_int(device / "mem_info_vram_used")
        entry["memory"] = {
            "vram_total_mib": round(vram_total / 2**20) if vram_total else None,
            "vram_used_mib": round(vram_used / 2**20) if vram_used is not None else None,
        } if vram_total else None
        clocks = {}
        for name in ("pp_dpm_sclk", "pp_dpm_mclk"):
            content = read(device / name)
            if content:
                active = [line for line in content.splitlines() if line.endswith("*")]
                clocks[name.removeprefix("pp_dpm_")] = active[0].split(":", 1)[1].replace("*", "").strip() if active else None
        entry["clocks"] = clocks or None
        temps = []
        for chip in (device / "hwmon").glob("hwmon*"):
            for sensor in sorted(chip.glob("temp*_input")):
                value = read_int(sensor)
                if value is not None:
                    temps.append({"label": read(sensor.with_name(sensor.name.replace("_input", "_label"))) or sensor.name, "celsius": round(value / 1000, 1)})
        entry["temperatures"] = temps or None
        if entry["vendor"] == "NVIDIA" and command_exists("nvidia-smi"):
            query = run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total,clocks.sm",
                         "--format=csv,noheader,nounits"], timeout=10)
            if query.ok:
                entry["nvidia_smi"] = query.stdout.strip()
        gpus.append(entry)
    return gpus


def memory() -> dict:
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, _, value = line.partition(":")
        values[key] = int(value.strip().split()[0])
    mib = lambda key: round(values[key] / 1024, 1) if key in values else None
    pressure = {}
    content = read("/proc/pressure/memory")
    if content:
        for line in content.splitlines():
            kind, *fields = line.split()
            pressure[kind] = {item.split("=")[0]: float(item.split("=")[1]) for item in fields}
    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    return {
        "total_mib": mib("MemTotal"),
        "available_mib": mib("MemAvailable"),
        "used_mib": round((total - available) / 1024, 1) if total and available is not None else None,
        "used_percent": round(100 * (total - available) / total, 1) if total and available is not None else None,
        "free_mib": mib("MemFree"),
        "buffers_mib": mib("Buffers"),
        "cached_mib": mib("Cached"),
        "swap_total_mib": mib("SwapTotal"),
        "swap_free_mib": mib("SwapFree"),
        "swap_used_mib": round((values["SwapTotal"] - values["SwapFree"]) / 1024, 1) if "SwapTotal" in values else None,
        "pressure": pressure or None,
    }


def storage() -> dict:
    result = run(["lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,SIZE,MODEL,TRAN,ROTA,FSTYPE,MOUNTPOINT,PKNAME"], timeout=10)
    try:
        devices = json.loads(result.stdout).get("blockdevices", [])
    except (json.JSONDecodeError, AttributeError):
        devices = []
    filesystems = []
    seen = set()
    for line in run(["df", "-B1", "--output=source,fstype,size,used,avail,pcent,target", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs", "-x", "overlay"], timeout=10).stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 7 and parts[0] not in seen:
            seen.add(parts[0])
            filesystems.append({"source": parts[0], "fstype": parts[1], "size_bytes": int(parts[2]), "used_bytes": int(parts[3]),
                                "available_bytes": int(parts[4]), "used_percent": parts[5], "mountpoint": " ".join(parts[6:])})
    disks = []
    for device in devices:
        if device.get("type") != "disk":
            continue
        name = device["name"]
        disk = {
            "name": name,
            "model": (device.get("model") or "").strip() or None,
            "transport": device.get("tran"),
            "size_bytes": device.get("size"),
            "rotational": bool(device.get("rota")),
            "partitions": [
                {"name": child.get("name"), "size_bytes": child.get("size"), "fstype": child.get("fstype"), "mountpoint": child.get("mountpoint")}
                for child in device.get("children") or []
            ],
        }
        temp = None
        for chip in Path(f"/sys/block/{name}/device").glob("hwmon*/temp1_input"):
            value = read_int(chip)
            temp = round(value / 1000, 1) if value is not None else None
        disk["temperature_celsius"] = temp
        if name.startswith("nvme"):
            if command_exists("nvme"):
                smart = run(["nvme", "smart-log", f"/dev/{name}", "-o", "json"], timeout=10)
                if smart.ok:
                    try:
                        data = json.loads(smart.stdout)
                        disk["nvme_health"] = {key: data.get(key) for key in ("critical_warning", "temperature", "avail_spare", "percent_used", "media_errors", "power_on_hours")}
                    except json.JSONDecodeError:
                        disk["nvme_health"] = {"status": "saída inválida"}
                else:
                    disk["nvme_health"] = {"status": "NOT_AVAILABLE", "reason": (smart.stderr or "sem permissão").strip()}
            else:
                disk["nvme_health"] = {"status": "NOT_AVAILABLE", "reason": "nvme-cli não instalado"}
        if command_exists("smartctl"):
            smart = run(["smartctl", "-H", "-A", "-j", f"/dev/{name}"], timeout=15)
            try:
                data = json.loads(smart.stdout or "{}")
            except json.JSONDecodeError:
                data = {}
            messages = [item.get("string") for item in (data.get("smartctl") or {}).get("messages") or []]
            if data.get("smart_status"):
                disk["smart"] = {
                    "passed": data["smart_status"].get("passed"),
                    "temperature_celsius": (data.get("temperature") or {}).get("current"),
                    "power_on_hours": (data.get("power_on_time") or {}).get("hours"),
                }
            else:
                disk["smart"] = {"status": "NOT_AVAILABLE", "reason": "; ".join(m for m in messages if m) or "leitura SMART indisponível"}
        else:
            disk["smart"] = {"status": "NOT_AVAILABLE", "reason": "smartmontools não instalado"}
        disks.append(disk)
    return {"disks": disks, "filesystems": filesystems}


def battery() -> dict:
    supplies = []
    base = Path("/sys/class/power_supply")
    if base.is_dir():
        for item in sorted(base.iterdir()):
            kind = read(item / "type")
            entry = {"name": item.name, "type": kind, "online": read(item / "online")}
            if kind == "Battery":
                energy_full = read_int(item / "energy_full") or read_int(item / "charge_full")
                energy_design = read_int(item / "energy_full_design") or read_int(item / "charge_full_design")
                power = read_int(item / "power_now")
                energy_now = read_int(item / "energy_now")
                entry.update({
                    "percent": read_int(item / "capacity"),
                    "status": read(item / "status"),
                    "cycle_count": read_int(item / "cycle_count"),
                    "health_percent": round(100 * energy_full / energy_design, 1) if energy_full and energy_design else None,
                    "discharge_rate_w": round(power / 1_000_000, 2) if power else None,
                    "estimated_hours": round(energy_now / power, 2) if energy_now and power else None,
                })
            supplies.append(entry)
    upower = []
    if command_exists("upower"):
        upower = [line.strip() for line in run(["upower", "-e"], timeout=5).stdout.splitlines() if line.strip()]
    batteries = [item for item in supplies if item["type"] == "Battery"]
    return {
        "present": bool(batteries),
        "batteries": batteries,
        "power_supplies": supplies,
        "upower_devices": upower,
        "ac_online": next((item["online"] == "1" for item in supplies if item["type"] == "Mains"), None),
    }


def collect(section: str | None):
    sections = {
        "cpu": cpu,
        "gpu": gpu,
        "memory": memory,
        "storage": storage,
        "battery": battery,
        "temperatures": hwmon,
    }
    if section in sections:
        return sections[section]()
    return {name: function() for name, function in sections.items()}


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None)
    if action == "report":
        data = {"generated_at": datetime.now(timezone.utc).isoformat(), "kernel": platform.release(), **collect(None)}
        output = getattr(args, "output", None)
        if output:
            target = Path(output).expanduser()
            target.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n")
            return Result(EXIT_OK, {"output": str(target)}, f"Relatório salvo em {target}")
        target = paths.rice_state() / "health" / f"report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n")
        target.chmod(0o600)
        data["saved_to"] = str(target)
        return Result(EXIT_OK, data, "Relatório de saúde do sistema.")
    if action and action not in {"cpu", "gpu", "memory", "storage", "battery", "temperatures"}:
        return Result(EXIT_USAGE, message="Seção desconhecida.")
    return Result(EXIT_OK, collect(action))


def checks(ctx) -> list[dict]:
    items = []
    data = cpu()
    items.append(doctor_item(MODULE, "CPU", "OK", f"{data['model']}; uso {data['usage_percent']}%"))
    temps = data.get("temperatures") or []
    items.append(doctor_item(MODULE, "Temperatura da CPU", "OK" if temps else "NOT_AVAILABLE",
                             ", ".join(f"{t['label']} {t['celsius']} °C" for t in temps) if temps else "sensor indisponível"))
    gpus = gpu()
    items.append(doctor_item(MODULE, "GPU", "OK" if gpus else "NOT_AVAILABLE",
                             "; ".join(f"{g.get('description') or g['card']} driver {g['driver']}" for g in gpus) or "nenhuma GPU"))
    mem = memory()
    items.append(doctor_item(MODULE, "Memória", "WARNING" if (mem["used_percent"] or 0) > 90 else "OK", f"{mem['used_percent']}% em uso"))
    disk = storage()
    for fs in disk["filesystems"]:
        if fs["mountpoint"] == "/":
            percent = int(fs["used_percent"].rstrip("%"))
            items.append(doctor_item(MODULE, "Espaço em /", "WARNING" if percent >= 85 else "OK", f"{fs['used_percent']} usado"))
    items.append(doctor_item(MODULE, "SMART", "OK" if command_exists("smartctl") else "NOT_AVAILABLE",
                             "smartctl disponível" if command_exists("smartctl") else "smartmontools não instalado"))
    if any(d["name"].startswith("nvme") for d in disk["disks"]):
        items.append(doctor_item(MODULE, "NVMe", "OK" if command_exists("nvme") else "NOT_AVAILABLE", "nvme-cli " + ("disponível" if command_exists("nvme") else "não instalado")))
    else:
        items.append(doctor_item(MODULE, "NVMe", "NOT_AVAILABLE", "nenhum dispositivo NVMe"))
    bat = battery()
    items.append(doctor_item(MODULE, "Bateria", "OK" if bat["present"] else "NOT_AVAILABLE",
                             "presente" if bat["present"] else "nenhuma bateria detectada"))
    items.append(doctor_item(MODULE, "lm-sensors", "OK" if command_exists("sensors") or package_installed("lm-sensors") else "NOT_AVAILABLE",
                             "disponível" if command_exists("sensors") else "não instalado; as leituras usam /sys/class/hwmon"))
    return items

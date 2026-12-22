"""Eventos de conexão de dispositivos pelo monitor do udev."""

from __future__ import annotations

import subprocess
import threading

from rice_core.process import command_exists

SUBSYSTEMS = {"usb", "block", "input", "bluetooth", "sound", "drm", "net", "power_supply"}


def parse_block(lines: list[str]) -> tuple[str, dict] | None:
    if not lines:
        return None
    header = lines[0]
    parts = header.split()
    if len(parts) < 3 or parts[0] != "UDEV":
        return None
    action = parts[2]
    properties = {}
    for line in lines[1:]:
        if "=" in line:
            key, _, value = line.partition("=")
            properties[key.strip()] = value.strip()
    subsystem = properties.get("SUBSYSTEM", "")
    if subsystem not in SUBSYSTEMS:
        return None
    if action not in {"add", "remove"}:
        return None
    if subsystem == "usb" and properties.get("DEVTYPE") not in {None, "usb_device"}:
        return None
    if subsystem == "block" and properties.get("DEVTYPE") == "partition":
        return None
    payload = {
        "subsystem": subsystem,
        "devpath": properties.get("DEVPATH"),
        "devname": properties.get("DEVNAME"),
        "vendor": properties.get("ID_VENDOR_FROM_DATABASE") or properties.get("ID_VENDOR"),
        "model": properties.get("ID_MODEL_FROM_DATABASE") or properties.get("ID_MODEL"),
        "action": action,
    }
    return ("device.connected" if action == "add" else "device.disconnected"), payload


class UdevAdapter:
    name = "udev"

    def __init__(self, bus) -> None:
        self.bus = bus
        self.process: subprocess.Popen | None = None
        self.available = command_exists("udevadm")
        self.error = "" if self.available else "udevadm indisponível"

    def start(self) -> threading.Thread | None:
        if not self.available:
            return None
        thread = threading.Thread(target=self.run, name="rice-events-udev", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()

    def run(self) -> None:
        try:
            self.process = subprocess.Popen(
                ["udevadm", "monitor", "--udev", "--property"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
        except OSError as exc:
            self.error = str(exc)
            return
        block: list[str] = []
        assert self.process.stdout is not None
        for line in self.process.stdout:
            line = line.rstrip("\n")
            if not line.strip():
                parsed = parse_block(block)
                if parsed:
                    self.bus.publish(parsed[0], self.name, parsed[1])
                block = []
                continue
            block.append(line)

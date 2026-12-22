"""Eventos do socket .socket2.sock do Hyprland."""

from __future__ import annotations

import socket
import threading
import time

from rice_core.ipc.hyprland import HyprlandUnavailable, socket_path

MAPPING = {
    "workspace": "workspace.changed",
    "workspacev2": "workspace.changed",
    "focusedmon": "monitor.changed",
    "monitoradded": "monitor.changed",
    "monitoraddedv2": "monitor.changed",
    "monitorremoved": "monitor.changed",
    "activewindow": "window.focus.changed",
    "activewindowv2": "window.focus.changed",
    "openwindow": "window.opened",
    "closewindow": "window.closed",
    "lockgroups": None,
}


def parse_line(line: str) -> tuple[str, dict] | None:
    if ">>" not in line:
        return None
    event, _, data = line.partition(">>")
    name = MAPPING.get(event)
    if not name:
        return None
    payload: dict = {"hyprland_event": event, "raw": data}
    if event == "workspacev2":
        workspace_id, _, workspace_name = data.partition(",")
        payload.update({"id": workspace_id, "name": workspace_name})
    elif event == "workspace":
        payload["name"] = data
    elif event == "focusedmon":
        monitor, _, workspace = data.partition(",")
        payload.update({"monitor": monitor, "workspace": workspace})
    elif event in {"monitoradded", "monitoraddedv2", "monitorremoved"}:
        payload.update({"monitor": data.split(",", 1)[0], "change": "removed" if event == "monitorremoved" else "added"})
    elif event == "activewindow":
        window_class, _, title = data.partition(",")
        payload.update({"class": window_class, "title": title})
    elif event == "activewindowv2":
        payload["address"] = data
    elif event == "openwindow":
        parts = data.split(",", 3)
        if len(parts) == 4:
            payload.update({"address": parts[0], "workspace": parts[1], "class": parts[2], "title": parts[3]})
    elif event == "closewindow":
        payload["address"] = data
    return name, payload


class HyprlandAdapter:
    name = "hyprland"

    def __init__(self, bus) -> None:
        self.bus = bus
        self.stop_event = threading.Event()
        self.connected = False
        self.last_error = ""

    def start(self) -> threading.Thread:
        thread = threading.Thread(target=self.run, name="rice-events-hyprland", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        self.stop_event.set()

    def run(self) -> None:
        delay = 1.0
        while not self.stop_event.is_set():
            try:
                path = socket_path(".socket2.sock")
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.settimeout(1.0)
                    client.connect(str(path))
                    self.connected = True
                    self.last_error = ""
                    delay = 1.0
                    buffer = b""
                    while not self.stop_event.is_set():
                        try:
                            chunk = client.recv(65536)
                        except socket.timeout:
                            continue
                        if not chunk:
                            raise ConnectionError("socket de eventos do Hyprland fechado")
                        buffer += chunk
                        while b"\n" in buffer:
                            raw, buffer = buffer.split(b"\n", 1)
                            parsed = parse_line(raw.decode("utf-8", errors="replace"))
                            if not parsed:
                                continue
                            name, payload = parsed
                            # workspace e workspacev2 descrevem a mesma mudança.
                            if payload.get("hyprland_event") == "workspace":
                                continue
                            if payload.get("hyprland_event") == "activewindowv2":
                                continue
                            if payload.get("hyprland_event") == "monitoraddedv2":
                                continue
                            self.bus.publish(name, self.name, payload)
            except (HyprlandUnavailable, OSError, ConnectionError) as exc:
                self.connected = False
                self.last_error = str(exc)
                self.stop_event.wait(delay)
                delay = min(delay * 2, 30.0)

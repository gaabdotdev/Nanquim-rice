"""Executa os adaptadores de eventos enquanto o processo estiver ativo."""

from __future__ import annotations

import os
import signal
import threading
import time

from rice_core import paths
from rice_core.events.adapters.dbus_sources import DBusAdapters
from rice_core.events.adapters.hyprland import HyprlandAdapter
from rice_core.events.adapters.udev import UdevAdapter
from rice_core.events.bus import EventBus, pid_file, watcher_running
from rice_core.logging.logger import write as log


def run_watcher(duration: float | None = None) -> dict:
    status = watcher_running()
    if status["running"]:
        raise RuntimeError(f"O observador de eventos já está em execução (PID {status['pid']}).")

    bus = EventBus()
    bus.start_server()
    paths.ensure_private_dir(paths.rice_runtime())
    pid_file().write_text(str(os.getpid()))
    os.chmod(pid_file(), 0o600)

    hyprland = HyprlandAdapter(bus)
    dbus_sources = DBusAdapters(bus)
    udev = UdevAdapter(bus)
    hyprland.start()
    dbus_sources.start()
    udev.start()

    stopped = threading.Event()

    def stop(_signum=None, _frame=None):
        stopped.set()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    started = time.monotonic()
    log("info", "observador de eventos iniciado")
    try:
        while not stopped.is_set():
            if duration is not None and time.monotonic() - started >= duration:
                break
            # Dá tempo para as inscrições D-Bus terminarem antes de informar estado.
            stopped.wait(0.5)
    finally:
        hyprland.stop()
        dbus_sources.stop()
        udev.stop()
        summary = {
            "published": bus.published,
            "duplicates": bus.duplicates,
            "dropped": bus.dropped,
            "hyprland_connected": hyprland.connected,
            "hyprland_error": hyprland.last_error or None,
            "dbus_sources": dict(dbus_sources.sources),
            "dbus_error": dbus_sources.error or None,
            "udev": "ativo" if udev.available and not udev.error else (udev.error or "indisponível"),
        }
        bus.close()
        try:
            pid_file().unlink()
        except FileNotFoundError:
            pass
        log("info", "observador de eventos encerrado", **{k: str(v) for k, v in summary.items()})
    return summary

"""Contrato e validação dos eventos internos."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

EVENT_NAME = re.compile(r"^[a-z][a-z0-9]*(\.[a-z][a-z0-9_]*)+$")

KNOWN_EVENTS = {
    "workspace.changed",
    "monitor.changed",
    "window.focus.changed",
    "window.opened",
    "window.closed",
    "network.connected",
    "network.disconnected",
    "network.signal.changed",
    "network.state.changed",
    "media.track.changed",
    "media.playback.started",
    "media.playback.paused",
    "media.playback.resumed",
    "media.playback.stopped",
    "media.player.appeared",
    "media.player.disappeared",
    "battery.low",
    "battery.charging",
    "battery.changed",
    "power.profile.changed",
    "device.connected",
    "device.disconnected",
    "notification.received",
    "notification.closed",
    "system.service.failed",
    "session.locked",
    "session.unlocked",
    "context.changed",
    "terminal.event",
}


class InvalidEvent(ValueError):
    pass


def make_event(name: str, source: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    event = {
        "id": uuid.uuid4().hex,
        "name": name,
        "source": source,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload or {},
    }
    validate(event)
    return event


def validate(event: Any) -> dict[str, Any]:
    if not isinstance(event, dict):
        raise InvalidEvent("O evento precisa ser um objeto JSON.")
    name = event.get("name")
    if not isinstance(name, str) or not EVENT_NAME.fullmatch(name):
        raise InvalidEvent(f"Nome de evento inválido: {name!r}")
    if not isinstance(event.get("source"), str) or not event["source"]:
        raise InvalidEvent("O evento precisa identificar a fonte.")
    if not isinstance(event.get("payload", {}), dict):
        raise InvalidEvent("O payload precisa ser um objeto.")
    if not isinstance(event.get("timestamp"), str):
        raise InvalidEvent("O evento precisa de timestamp.")
    return event

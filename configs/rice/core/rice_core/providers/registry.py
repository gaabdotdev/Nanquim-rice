"""Contratos de providers e seleção do provider ativo de cada domínio.

Os providers do sistema delegam às operações dos módulos existentes, que usam
NetworkManager, MPRIS, Hyprland IPC, systemd e as APIs do Linux. Os providers
simulados usam somente fixtures e estado em memória.
"""

from __future__ import annotations

import shutil
import threading
import time
from typing import Any, Callable

from rice_core.application.errors import PlatformError
from rice_core.observability.engine import log


class Provider:
    domain = ""
    name = ""
    version = "1"
    kind = "system"
    capabilities: tuple[str, ...] = ()
    priority = 100

    def health(self) -> dict[str, Any]:
        raise NotImplementedError

    def available(self) -> bool:
        try:
            return bool(self.health().get("available"))
        except Exception:
            return False

    def describe(self) -> dict[str, Any]:
        try:
            health = self.health()
        except Exception as exc:
            health = {"available": False, "error": str(exc)}
        return {
            "domain": self.domain,
            "name": self.name,
            "version": self.version,
            "kind": self.kind,
            "capabilities": list(self.capabilities),
            "priority": self.priority,
            "health": health,
        }


class CommandProvider(Provider):
    """Provider apoiado em ferramentas externas e nos módulos da v0.1."""

    def __init__(self, domain: str, name: str, commands: list[str], capabilities: tuple[str, ...], *,
                 operations: dict[str, str] | None = None, optional: bool = False, priority: int = 100,
                 technology: str = "") -> None:
        self.domain = domain
        self.name = name
        self.commands = commands
        self.capabilities = capabilities
        self.operations = operations or {}
        self.optional = optional
        self.priority = priority
        self.technology = technology
        self.failures = 0
        self.last_error: str | None = None

    def health(self) -> dict[str, Any]:
        missing = [command for command in self.commands if shutil.which(command) is None]
        available = not missing
        return {
            "available": available,
            "status": "OK" if available else ("NOT_AVAILABLE" if self.optional else "NOT_CONFIGURED"),
            "missing_commands": missing,
            "technology": self.technology,
            "failures": self.failures,
            "last_error": self.last_error,
        }


class SpotifyWebApiProvider(CommandProvider):
    """Integração opcional. Só fica disponível quando estiver habilitada na configuração."""

    def health(self) -> dict[str, Any]:
        from pathlib import Path

        import yaml

        from rice_core import paths

        enabled = False
        client_id = ""
        detail = "integração Spotify Web API desativada"
        candidates = [paths.config_home() / "rice" / "media.local.yaml", paths.REPO_ROOT / "modules" / "media" / "config" / "media.local.yaml",
                      paths.REPO_ROOT / "modules" / "media" / "config" / "media.yaml"]
        for candidate in candidates:
            if not Path(candidate).is_file():
                continue
            try:
                data = yaml.safe_load(Path(candidate).read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError):
                continue
            spotify = data.get("spotify") if isinstance(data, dict) else None
            if isinstance(spotify, dict) and "enabled" in spotify:
                enabled = bool(spotify.get("enabled"))
                client_id = str(spotify.get("client_id") or "")
                break
        available = enabled and bool(client_id)
        if enabled and not client_id:
            detail = "Spotify Web API habilitada sem client_id"
        elif available:
            detail = "Spotify Web API habilitada"
        return {
            "available": available,
            "status": "OK" if available else "NOT_CONFIGURED",
            "missing_commands": [],
            "technology": self.technology,
            "detail": detail,
            "failures": self.failures,
            "last_error": self.last_error,
        }


class MockProvider(Provider):
    kind = "mock"
    priority = 10

    def __init__(self, domain: str, state: "MockState", capabilities: tuple[str, ...]) -> None:
        self.domain = domain
        self.name = f"mock-{domain}"
        self.state = state
        self.capabilities = capabilities

    def health(self) -> dict[str, Any]:
        return {"available": True, "status": "OK", "technology": "fixtures", "scenario": self.state.scenario(self.domain)}


class MockState:
    def __init__(self, fixtures: dict[str, Any]) -> None:
        self._lock = threading.RLock()
        self.fixtures = fixtures
        self.data: dict[str, Any] = {}
        self.scenarios: dict[str, str] = {}
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.data = {}
            self.scenarios = {}
            for domain, definition in self.fixtures.get("domains", {}).items():
                default = definition.get("default")
                self.scenarios[domain] = default
                self.data[domain] = json_copy(definition["scenarios"][default])

    def scenario(self, domain: str) -> str | None:
        return self.scenarios.get(domain)

    def set_scenario(self, domain: str, scenario: str) -> dict[str, Any]:
        domains = self.fixtures.get("domains", {})
        if domain not in domains:
            raise PlatformError("NOT_FOUND", f"Domínio simulado desconhecido: {domain}.", context={"domains": sorted(domains)})
        if scenario not in domains[domain]["scenarios"]:
            raise PlatformError("NOT_FOUND", f"Cenário desconhecido: {domain}.{scenario}.",
                                context={"scenarios": sorted(domains[domain]["scenarios"])})
        with self._lock:
            self.scenarios[domain] = scenario
            self.data[domain] = json_copy(domains[domain]["scenarios"][scenario])
            return json_copy(self.data[domain])

    def get(self, domain: str) -> Any:
        with self._lock:
            return json_copy(self.data.get(domain))

    def update(self, domain: str, changes: dict[str, Any]) -> Any:
        with self._lock:
            current = self.data.setdefault(domain, {})
            if isinstance(current, dict):
                current.update(changes)
            return json_copy(current)


def json_copy(value: Any) -> Any:
    import copy

    return copy.deepcopy(value)


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, list[Provider]] = {}
        self._active: dict[str, str] = {}
        self._lock = threading.RLock()
        self._listeners: list[Callable[[str, dict[str, Any]], None]] = []

    def register(self, provider: Provider) -> None:
        with self._lock:
            providers = self._providers.setdefault(provider.domain, [])
            if any(existing.name == provider.name for existing in providers):
                raise PlatformError("CONFLICT", f"Provider já registrado: {provider.domain}/{provider.name}.")
            providers.append(provider)

    def on_change(self, listener: Callable[[str, dict[str, Any]], None]) -> None:
        self._listeners.append(listener)

    def select(self, domain: str) -> Provider | None:
        with self._lock:
            candidates = sorted(self._providers.get(domain, []), key=lambda item: item.priority)
            explicit = self._active.get(domain)
            if explicit:
                chosen = next((item for item in candidates if item.name == explicit), None)
                if chosen is not None and chosen.available():
                    return chosen
            for provider in candidates:
                if provider.available():
                    previous = self._active.get(domain)
                    if previous != provider.name:
                        self._active[domain] = provider.name
                        for listener in self._listeners:
                            listener(domain, {"previous": previous, "active": provider.name})
                    return provider
            if domain in self._active:
                previous = self._active.pop(domain)
                log("warning", "provider indisponível", module="providers", operation=domain, status="unavailable", provider=previous)
                for listener in self._listeners:
                    listener(domain, {"previous": previous, "active": None})
            return None

    def require(self, domain: str) -> Provider:
        provider = self.select(domain)
        if provider is None:
            raise PlatformError("NOT_AVAILABLE", f"Nenhum provider disponível para {domain}.", context={"domain": domain})
        return provider

    def activate(self, domain: str, name: str) -> None:
        with self._lock:
            if not any(item.name == name for item in self._providers.get(domain, [])):
                raise PlatformError("NOT_FOUND", f"Provider não registrado: {domain}/{name}.")
            self._active[domain] = name

    def describe(self) -> dict[str, Any]:
        started = time.perf_counter()
        domains = {}
        with self._lock:
            names = sorted(self._providers)
        for domain in names:
            active = self.select(domain)
            domains[domain] = {
                "active": active.name if active else None,
                "available": active is not None,
                "providers": [provider.describe() for provider in self._providers[domain]],
            }
        return {"domains": domains, "duration_ms": round((time.perf_counter() - started) * 1000, 3),
                "policy": "um provider ativo por domínio; a seleção segue a prioridade e a disponibilidade"}


def system_providers() -> list[Provider]:
    return [
        CommandProvider("network", "networkmanager", ["nmcli"], ("network.read", "network.connect", "network.configure"),
                        operations={"status": "network.status"}, technology="NetworkManager via nmcli"),
        CommandProvider("media", "mpris", ["playerctl"], ("media.read", "media.playback.control"),
                        operations={"status": "media.status"}, technology="MPRIS via D-Bus e playerctl"),
        SpotifyWebApiProvider("media", "spotify-web-api", [], ("media.read",), optional=True, priority=200,
                              technology="Spotify Web API opcional"),
        CommandProvider("desktop", "hyprland", ["hyprctl"], ("desktop.read", "desktop.window.manage"),
                        operations={"workspaces": "workspace.list", "windows": "hyprland.windows"}, technology="Hyprland IPC"),
        CommandProvider("system", "linux", [], ("system.read",), operations={"health": "health", "status": "status"},
                        technology="/proc, /sys e ferramentas do sistema"),
        CommandProvider("power", "power-profiles-daemon", ["powerprofilesctl"], ("system.power.read", "system.power.manage"),
                        operations={"status": "power.status"}, technology="power-profiles-daemon"),
        CommandProvider("services", "systemd", ["systemctl"], ("services.read",), operations={"status": "services.status"},
                        technology="systemd"),
        CommandProvider("terminal", "kitty", ["kitty"], ("terminal.read", "terminal.execute"), operations={"status": "terminal"},
                        technology="Kitty e rice-terminal"),
        CommandProvider("audio", "pipewire", ["wpctl"], ("audio.read", "audio.manage"), operations={"status": "audio.status"},
                        technology="PipeWire e WirePlumber"),
        CommandProvider("devices", "bluez", ["bluetoothctl"], ("devices.read", "devices.manage"), optional=True,
                        operations={"status": "devices.bluetooth.status"}, technology="BlueZ"),
        CommandProvider("notifications", "mako", ["makoctl"], ("notifications.read", "notifications.manage"), optional=True,
                        operations={"status": "notifications.status"}, technology="mako"),
        CommandProvider("clipboard", "wl-clipboard", ["wl-paste"], ("clipboard.read", "clipboard.manage"),
                        operations={"status": "clipboard.status"}, technology="wl-clipboard"),
    ]

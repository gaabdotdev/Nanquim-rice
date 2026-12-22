"""Registro das operações públicas, derivado do analisador de argumentos da CLI."""

from __future__ import annotations

import argparse
import threading
from dataclasses import asdict, dataclass, field
from typing import Any

from rice_core.cli import parser as parser_module
from rice_core.modules.registry import discover

READ_ACTIONS = {
    "status", "list", "get", "show", "history", "report", "diagnose", "audit", "validate", "diff",
    "verify", "players", "windows", "monitors", "binds", "cpu", "gpu", "memory", "storage", "battery",
    "temperatures", "routes", "dns", "ping", "profiles", "signal", "scan", "interfaces", "diagnostics",
    "devices", "usb", "candidates", "types", "paste", "selection", "ports", "firewall", "ssh",
    "permissions", "services", "dbus", "polkit", "portals", "idle", "doctor", "artwork", "lyrics",
    "current", "suspend-status", "public-ip", "compare", "traceroute", "info", "audio", "modules",
    "events", "logs",
}

DESTRUCTIVE = {
    "network.wifi.forget",
    "clipboard.clear",
    "deployment.uninstall",
    "restore",
    "config.restore",
    "devices.bluetooth.remove",
    "media.spotify.logout",
    "network.wifi.disable",
}

CONFIRMATION = DESTRUCTIVE | {
    "network.wifi.disconnect",
    "network.ethernet.set-static",
    "network.ethernet.set-dhcp",
    "network.ethernet.set-dns",
    "power.set",
    "power.previous",
    "defaults.set",
    "defaults.terminal",
    "defaults.restore",
    "devices.bluetooth.pair",
    "devices.bluetooth.power",
    "install",
    "update",
    "config.deploy",
    "media.spotify.login",
    "context.activate",
    "context.previous",
}

# Operações que dependem do terminal do cliente, da entrada padrão ou de execução contínua.
LOCAL_ONLY = {
    "clipboard.copy",
    "network.wifi.monitor",
    "network.wifi.connect",
    "media.spotify.login",
    "events",
    "logs",
    "screenshots.region",
    "terminal",
}

# Subcomandos do rice-terminal que a API pode executar. Os demais podem iniciar
# comandos escolhidos pelo chamador e ficam disponíveis somente no CLI local.
TERMINAL_API_COMMANDS = {
    (),
    ("help",),
    ("status",),
    ("doctor",),
    ("features",),
    ("shortcuts",),
    ("session", "list"),
    ("panel", "list"),
    ("panel", "status"),
    ("quick-access", "status"),
    ("remote", "status"),
    ("experience", "status"),
    ("experience", "diff"),
    ("experience", "verify"),
    ("kittens",),
    ("recipes",),
}


def terminal_api_allowed(arguments: list[str]) -> bool:
    tokens = [item for item in arguments if item != "--"]
    if not tokens:
        return True
    if tokens[0] == "shortcuts" and tokens[1:] in ([], ["--pager"]):
        return True
    return tuple(tokens) in TERMINAL_API_COMMANDS

MODULE_BY_COMMAND = {
    "network": "network",
    "media": "media",
    "health": "system-health",
    "system-health": "system-health",
    "power": "power",
    "hyprland": "hyprland",
    "workspace": "hyprland",
    "terminal": "terminal",
    "security": "security",
    "clipboard": "clipboard",
    "screenshots": "screenshots",
    "devices": "devices",
    "notifications": "notifications",
    "context": "context-manager",
    "defaults": "application-defaults",
    "services": "system-services",
    "audio": "system-services",
}

CAPABILITY_DOMAIN = {
    "network": "network",
    "media": "media",
    "health": "system",
    "system-health": "system",
    "status": "system",
    "doctor": "system",
    "modules": "system",
    "power": "system.power",
    "hyprland": "desktop",
    "workspace": "desktop",
    "terminal": "terminal",
    "security": "security",
    "clipboard": "clipboard",
    "screenshots": "screenshots",
    "devices": "devices",
    "notifications": "notifications",
    "context": "context",
    "defaults": "defaults",
    "services": "services",
    "audio": "audio",
    "lock": "system.power",
    "install": "deployment",
    "update": "deployment",
    "backup": "backup",
    "restore": "backup",
    "config": "deployment",
    "deployment": "deployment",
    "events": "events",
    "logs": "observability",
}

ALIASES = {
    "network.status": "network.status",
    "network.connect": "network.wifi.connect",
    "network.disconnect": "network.wifi.disconnect",
    "media.status": "media.status",
    "media.play": "media.play",
    "media.pause": "media.pause",
    "media.next": "media.next",
    "media.get_now_playing": "media.status",
    "network.get_status": "network.status",
    "system.health": "health",
    "system.get_health": "health",
    "desktop.workspaces": "workspace.list",
    "desktop.windows": "hyprland.windows",
    "desktop.get_workspaces": "workspace.list",
    "desktop.switch_workspace": "workspace.switch",
    "desktop.monitors": "workspace.monitors",
    "power.set_profile": "power.set",
    "system.status": "status",
}


@dataclass
class Parameter:
    name: str
    option_strings: list[str]
    kind: str
    positional: bool
    required: bool
    nargs: str | int | None
    choices: list[Any] | None
    value_type: str
    help: str


@dataclass
class Operation:
    id: str
    argv_prefix: list[str]
    module: str
    kind: str
    classification: str
    capability: str
    confirmation: bool
    timeout: float
    audit: bool
    local_only: bool
    description: str
    parameters: list[Parameter] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["input_schema"] = input_schema(self)
        data["output_schema"] = {"$ref": "rice://schemas/operation-result.json"}
        return data


def _value_type(action: argparse.Action) -> str:
    if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction)):
        return "boolean"
    if action.type is int:
        return "integer"
    if action.type is float:
        return "number"
    if isinstance(action, argparse._AppendAction) or action.nargs in {"+", "*", "..."}:
        return "array"
    return "string"


def _parameters(parser: argparse.ArgumentParser) -> list[Parameter]:
    result = []
    for action in parser._actions:
        if action.dest == "help" or isinstance(action, argparse._SubParsersAction):
            continue
        positional = not action.option_strings
        if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction)):
            kind = "flag"
        elif isinstance(action, argparse._AppendAction):
            kind = "append"
        else:
            kind = "value"
        required = bool(action.required) or (positional and action.nargs not in {"?", "*", "..."})
        nargs = action.nargs
        if isinstance(nargs, int):
            nargs_value: str | int | None = nargs
        else:
            nargs_value = nargs
        result.append(Parameter(
            name=action.dest,
            option_strings=list(action.option_strings),
            kind=kind,
            positional=positional,
            required=required,
            nargs=nargs_value,
            choices=list(action.choices) if action.choices is not None else None,
            value_type=_value_type(action),
            help=action.help or "",
        ))
    return result


def input_schema(operation: Operation) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required = []
    type_map = {"boolean": "boolean", "integer": "integer", "number": "number", "array": "array", "string": "string"}
    for parameter in operation.parameters:
        schema: dict[str, Any] = {"type": type_map[parameter.value_type]}
        if parameter.value_type == "array":
            schema["items"] = {"type": "string"}
        if parameter.choices is not None:
            schema["enum"] = parameter.choices
        if parameter.help:
            schema["description"] = parameter.help
        properties[parameter.name] = schema
        if parameter.required:
            required.append(parameter.name)
    properties["argv"] = {
        "type": "array",
        "items": {"type": "string"},
        "description": "Argumentos adicionais, validados pelo analisador da operação.",
    }
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


def _classify(op_id: str, path: list[str]) -> tuple[str, str, str, bool]:
    leaf = path[-1]
    root = path[0]
    domain = CAPABILITY_DOMAIN.get(root, root)
    read = leaf in READ_ACTIONS or op_id in {"status", "doctor", "modules", "health", "system-health"}
    if path and all(part in READ_ACTIONS or part in {"network", "media", "wifi", "ethernet", "bluetooth", "spotify", "record", "health", "power", "audio", "services", "hyprland", "workspace", "clipboard", "screenshots", "devices", "notifications", "context", "defaults", "security", "config", "deployment"} for part in path) and leaf in READ_ACTIONS:
        read = True
    if len(path) == 1 and subcommand_default_is_status(op_id):
        read = True
    if op_id in {"backup"}:
        read = False
    if root == "security":
        read = True
    if op_id == "media.volume":
        read = False
    if op_id == "notifications.dnd":
        read = False
    if op_id in {"clipboard.search", "services.lock"}:
        read = True
    if op_id == "backup":
        read = False
    if op_id == "media.artwork":
        read = True
    if op_id in {"events", "logs"}:
        read = True
    kind = "query" if read else "command"
    if op_id in DESTRUCTIVE:
        classification = "destructive"
    elif op_id in {"install", "update"}:
        classification = "privileged"
    elif read:
        classification = "read-only"
    elif op_id in {"media.play", "media.pause", "media.play-pause", "media.next", "media.previous", "media.stop", "workspace.switch", "workspace.previous", "power.set", "power.previous", "notifications.dnd"}:
        classification = "reversible"
    else:
        classification = "state-changing"
    if root == "security" and read:
        capability = "security.audit"
    elif op_id in DESTRUCTIVE:
        capability = f"{domain}.destructive"
    elif read:
        capability = f"{domain}.read"
    elif domain == "network" and leaf in {"connect", "disconnect", "reconnect"}:
        capability = "network.connect"
    elif domain == "network":
        capability = "network.configure"
    elif domain == "media":
        capability = "media.playback.control"
    elif domain == "desktop":
        capability = "desktop.window.manage"
    elif domain == "terminal":
        capability = "terminal.execute"
    elif domain == "system.power":
        capability = "system.power.manage"
    else:
        capability = f"{domain}.manage"
    return kind, classification, capability, op_id in CONFIRMATION


def subcommand_default_is_status(op_id: str) -> bool:
    return op_id in {
        "network", "media", "health", "power", "security", "clipboard", "screenshots", "devices",
        "notifications", "context", "defaults", "services", "audio", "hyprland", "workspace",
        "network.wifi", "network.ethernet", "devices.bluetooth", "media.spotify", "screenshots.record",
    }


def _timeout(op_id: str) -> float:
    if op_id in {"network.benchmark", "network.traceroute", "doctor", "backup", "install", "update", "health.report"}:
        return 300.0
    if op_id.startswith("devices.bluetooth.scan"):
        return 60.0
    return 30.0


_CACHE: dict[str, Operation] | None = None
_LOCK = threading.Lock()


def _walk(parser: argparse.ArgumentParser, path: list[str], found: dict[str, Operation], inherited: list[Parameter]) -> None:
    subparsers = [action for action in parser._actions if isinstance(action, argparse._SubParsersAction)]
    own = _parameters(parser)
    optional_children = bool(subparsers) and all(not action.required for action in subparsers)
    if path and (not subparsers or optional_children):
        op_id = ".".join(path)
        kind, classification, capability, confirmation = _classify(op_id, path)
        root = path[0]
        found[op_id] = Operation(
            id=op_id,
            argv_prefix=list(path),
            module=MODULE_BY_COMMAND.get(root, "core"),
            kind=kind,
            classification=classification,
            capability=capability,
            confirmation=confirmation,
            timeout=_timeout(op_id),
            audit=classification != "read-only",
            local_only=op_id in LOCAL_ONLY or root in {"events", "logs"},
            description=parser.description or "",
            parameters=inherited + own,
        )
    if not subparsers:
        return
    for action in subparsers:
        seen = set()
        for name, child in action.choices.items():
            if id(child) in seen:
                continue
            seen.add(id(child))
            _walk(child, path + [name], found, inherited + own if path else [])


def registry(refresh: bool = False) -> dict[str, Operation]:
    global _CACHE
    with _LOCK:
        if _CACHE is not None and not refresh:
            return _CACHE
        parser = parser_module.build_parser(discover())
        found: dict[str, Operation] = {}
        _walk(parser, [], found, [])
        for alias, target in ALIASES.items():
            if target in found and alias != target:
                found[target].aliases.append(alias)
        _CACHE = found
        return found


def resolve(name: str) -> Operation | None:
    operations = registry()
    if name in operations:
        return operations[name]
    target = ALIASES.get(name)
    if target and target in operations:
        return operations[target]
    return None


def arguments_to_argv(operation: Operation, arguments: dict[str, Any]) -> list[str]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments precisa ser um objeto")
    known = {parameter.name: parameter for parameter in operation.parameters}
    unknown = sorted(set(arguments) - set(known) - {"argv"})
    if unknown:
        raise ValueError(f"argumentos desconhecidos para {operation.id}: {', '.join(unknown)}")
    argv = list(operation.argv_prefix)
    extra = arguments.get("argv", [])
    if not isinstance(extra, list) or not all(isinstance(item, str) for item in extra):
        raise ValueError("argv precisa ser uma lista de textos")
    positionals = []
    options = []
    for name, value in arguments.items():
        if name == "argv":
            continue
        parameter = known[name]
        _check_value(parameter, value)
        if parameter.kind == "flag":
            if value:
                options.extend(parameter.option_strings[:1])
            continue
        values = value if isinstance(value, list) else [value]
        rendered = [str(item) for item in values]
        if parameter.positional:
            positionals.extend(rendered)
        elif parameter.kind == "append":
            for item in rendered:
                options.extend([parameter.option_strings[0], item])
        else:
            options.append(parameter.option_strings[0])
            options.extend(rendered)
    # Posicionais seguem a ordem declarada.
    ordered_positionals = []
    for parameter in operation.parameters:
        if parameter.positional and parameter.name in arguments:
            value = arguments[parameter.name]
            values = value if isinstance(value, list) else [value]
            ordered_positionals.extend(str(item) for item in values)
    return argv + options + ordered_positionals + extra


def _check_value(parameter: Parameter, value: Any) -> None:
    values = value if isinstance(value, list) else [value]
    if parameter.value_type == "array" and not isinstance(value, list):
        raise ValueError(f"{parameter.name} precisa ser uma lista")
    if parameter.value_type != "array" and isinstance(value, list):
        raise ValueError(f"{parameter.name} não aceita lista")
    for item in values:
        if isinstance(item, str) and ("\x00" in item or "\n" in item):
            raise ValueError(f"{parameter.name} contém caractere inválido")
        if parameter.kind == "flag":
            if not isinstance(item, bool):
                raise ValueError(f"{parameter.name} precisa ser booleano")
            continue
        if parameter.value_type == "integer" and (isinstance(item, bool) or not isinstance(item, int)):
            raise ValueError(f"{parameter.name} precisa ser inteiro")
        if parameter.value_type == "number" and (isinstance(item, bool) or not isinstance(item, (int, float))):
            raise ValueError(f"{parameter.name} precisa ser número")
        if parameter.value_type in {"string", "array"} and not isinstance(item, (str, int, float)):
            raise ValueError(f"{parameter.name} precisa ser texto")
        if parameter.choices is not None and item not in parameter.choices and str(item) not in [str(c) for c in parameter.choices]:
            raise ValueError(f"{parameter.name} precisa ser um de: {', '.join(map(str, parameter.choices))}")
    if parameter.required and (value is None or value == "" or value == []):
        raise ValueError(f"{parameter.name} é obrigatório")


def operation_for_argv(argv: list[str]) -> Operation | None:
    """Identifica a operação correspondente aos argumentos da linha de comando."""
    try:
        _, rest = parser_module.extract_global(list(argv))
    except ValueError:
        return None
    tokens = [token for token in rest if token != "--"]
    if not tokens:
        return None
    operations = registry()
    best: Operation | None = None
    for operation in operations.values():
        prefix = operation.argv_prefix
        if tokens[: len(prefix)] == prefix and (best is None or len(prefix) > len(best.argv_prefix)):
            best = operation
    if best is not None and best.id == "terminal":
        return best
    # Opções antes do subcomando, como `media --player spotify status`.
    if best is None or len(best.argv_prefix) == 1:
        positional = []
        skip = False
        option_values = set()
        for operation in operations.values():
            for parameter in operation.parameters:
                if parameter.option_strings and parameter.kind != "flag":
                    option_values.update(parameter.option_strings)
        for token in tokens:
            if skip:
                skip = False
                continue
            if token in option_values:
                skip = True
                continue
            if token.startswith("-"):
                continue
            positional.append(token)
        for operation in operations.values():
            prefix = operation.argv_prefix
            if positional[: len(prefix)] == prefix and (best is None or len(prefix) > len(best.argv_prefix)):
                best = operation
    return best

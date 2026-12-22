"""Apoio aos testes da plataforma v0.2: ambiente isolado, daemon e validação de schemas."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for entry in (REPO / "core", REPO / "shared" / "libraries", REPO / "shared" / "sdk" / "python", REPO / "tests"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402,F401

DAEMON = REPO / "rice-daemon"
SCHEMAS = REPO / "shared" / "schemas"


class PlatformEnvironment(IsolatedEnvironment):
    def env(self) -> dict[str, str]:
        env = super().env()
        env.pop("RICE_MOCK", None)
        env.pop("RICE_API_SOCKET", None)
        env.pop("RICE_DATABASE", None)
        env["RICE_NO_PALETTE"] = "1"
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={self.runtime}/no-session-bus"
        return env

    def socket(self, mock: bool = False) -> Path:
        base = self.runtime / "rice"
        return base / "mock" / "rice.sock" if mock else base / "rice.sock"

    def start_daemon(self, mock: bool = False, extra: list[str] | None = None) -> subprocess.Popen:
        argv = [sys.executable, str(DAEMON), *(["--mock"] if mock else []), *(extra or [])]
        process = subprocess.Popen(argv, env=self.env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=REPO)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.socket(mock).is_socket():
                try:
                    from rice_core.rpc.client import RpcClient

                    with RpcClient(self.socket(mock), timeout=2) as client:
                        client.call("rpc.ping")
                    return process
                except Exception:
                    pass
            if process.poll() is not None:
                stderr = process.stderr.read().decode("utf-8", "replace") if process.stderr else ""
                raise RuntimeError(f"daemon terminou com {process.returncode}: {stderr}")
            time.sleep(0.05)
        process.kill()
        raise RuntimeError("daemon não respondeu")

    def stop_all(self) -> None:
        for mock in (False, True):
            pid_file = self.socket(mock).with_suffix(".pid")
            try:
                pid = int(pid_file.read_text().strip())
                os.kill(pid, signal.SIGTERM)
            except (OSError, ValueError):
                pass
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            alive = []
            for mock in (False, True):
                pid_file = self.socket(mock).with_suffix(".pid")
                if pid_file.exists():
                    try:
                        os.kill(int(pid_file.read_text().strip()), 0)
                        alive.append(pid_file)
                    except (OSError, ValueError):
                        pass
            if not alive:
                break
            time.sleep(0.05)


def load_schema(relative: str) -> dict:
    return json.loads((SCHEMAS / relative).read_text(encoding="utf-8"))


def validate(instance, schema: dict, path: str = "$") -> list[str]:
    """Valida um subconjunto de JSON Schema usado pelos contratos do RICE."""
    errors: list[str] = []
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: esperado {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: valor {instance!r} fora de {schema['enum']}")
    expected = schema.get("type")
    if expected is not None:
        types = expected if isinstance(expected, list) else [expected]
        checks = {
            "object": lambda value: isinstance(value, dict),
            "array": lambda value: isinstance(value, list),
            "string": lambda value: isinstance(value, str),
            "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
            "number": lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
            "boolean": lambda value: isinstance(value, bool),
            "null": lambda value: value is None,
        }
        if not any(checks[item](instance) for item in types):
            return errors + [f"{path}: tipo inválido, esperado {types}"]
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: campo obrigatório ausente: {key}")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate(value, properties[key], f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: campo não permitido: {key}")
    if isinstance(instance, list) and isinstance(schema.get("items"), dict):
        for index, value in enumerate(instance):
            errors.extend(validate(value, schema["items"], f"{path}[{index}]"))
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: lista menor que {schema['minItems']}")
    if isinstance(instance, str):
        import re

        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: não corresponde a {schema['pattern']}")
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: texto curto demais")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: menor que {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: maior que {schema['maximum']}")
    if "oneOf" in schema:
        matches = sum(1 for option in schema["oneOf"] if not validate(instance, option, path))
        if matches != 1:
            errors.append(f"{path}: deve corresponder a exatamente uma alternativa de oneOf")
    if "not" in schema and not validate(instance, schema["not"], path):
        errors.append(f"{path}: corresponde a uma estrutura proibida")
    return errors

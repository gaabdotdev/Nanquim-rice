"""Política de capacidades, confirmação e auditoria.

As capacidades restringem o que cada cliente solicita pela API. Processos com
o mesmo UID podem acessar o socket e os arquivos do usuário, portanto este
controle não isola processos do mesmo usuário entre si.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml

from rice_core import paths
from rice_core.application.errors import PlatformError
from rice_core.application.operations import Operation
from rice_core.persistence.database import get_database, utc_now
from rice_core.security.redaction import redact, redact_data

CAPABILITIES = (
    "system.read",
    "system.power.read",
    "system.power.manage",
    "network.read",
    "network.connect",
    "network.configure",
    "network.destructive",
    "media.read",
    "media.playback.control",
    "media.destructive",
    "desktop.read",
    "desktop.window.manage",
    "terminal.read",
    "terminal.execute",
    "security.audit",
    "security.configure",
    "clipboard.read",
    "clipboard.manage",
    "clipboard.destructive",
    "screenshots.read",
    "screenshots.manage",
    "devices.read",
    "devices.manage",
    "devices.destructive",
    "notifications.read",
    "notifications.manage",
    "context.read",
    "context.manage",
    "defaults.read",
    "defaults.manage",
    "services.read",
    "services.manage",
    "audio.read",
    "audio.manage",
    "deployment.read",
    "deployment.manage",
    "deployment.destructive",
    "backup.manage",
    "backup.destructive",
    "events.read",
    "observability.read",
    "jobs.read",
    "jobs.manage",
    "workflows.read",
    "workflows.execute",
    "platform.manage",
    "mock.manage",
)

CLASSIFICATIONS = ("read-only", "reversible", "state-changing", "privileged", "destructive")


def policy_path() -> Path:
    override = os.environ.get("RICE_CAPABILITY_POLICY")
    if override:
        return Path(override)
    return paths.rice_config() / "platform.yaml"


def load_policy() -> dict[str, Any]:
    path = policy_path()
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise PlatformError("NOT_CONFIGURED", f"Política de capacidades inválida: {exc}") from exc
    if not isinstance(data, dict):
        raise PlatformError("NOT_CONFIGURED", "A política de capacidades precisa ser um mapeamento.")
    return data


class PermissionEngine:
    def __init__(self, policy: dict[str, Any] | None = None) -> None:
        self.policy = load_policy() if policy is None else policy

    def denied(self) -> set[str]:
        capabilities = self.policy.get("capabilities") or {}
        return {str(item) for item in capabilities.get("deny") or []}

    def allowed_only(self) -> set[str] | None:
        capabilities = self.policy.get("capabilities") or {}
        allow = capabilities.get("allow")
        if allow is None:
            return None
        return {str(item) for item in allow}

    def granted(self, capability: str, requested: list[str] | None = None) -> bool:
        if capability in self.denied():
            return False
        allowed = self.allowed_only()
        if allowed is not None and capability not in allowed and "*" not in allowed:
            return False
        if requested is not None and capability not in requested and "*" not in requested:
            return False
        return True

    def authorize(self, operation: Operation, *, confirmed: bool, requested: list[str] | None = None, dry_run: bool = False) -> None:
        if not self.granted(operation.capability, requested):
            raise PlatformError(
                "FORBIDDEN",
                f"A operação {operation.id} exige a capacidade {operation.capability}.",
                context={"operation": operation.id, "capability": operation.capability},
                recoverable=False,
            )
        if operation.classification == "privileged" and self.policy.get("allow_privileged") is False:
            raise PlatformError(
                "FORBIDDEN",
                f"Operações privilegiadas estão desativadas pela política: {operation.id}.",
                context={"operation": operation.id},
            )
        if operation.confirmation and not confirmed and not dry_run:
            raise PlatformError(
                "CONFIRMATION_REQUIRED",
                f"A operação {operation.id} exige confirmação explícita (confirmed: true).",
                context={"operation": operation.id, "classification": operation.classification},
            )

    def check_capability(self, capability: str, requested: list[str] | None = None) -> None:
        if not self.granted(capability, requested):
            raise PlatformError("FORBIDDEN", f"Capacidade negada: {capability}.", context={"capability": capability})

    def describe(self) -> dict[str, Any]:
        return {
            "capabilities": [
                {"name": name, "granted": self.granted(name)} for name in CAPABILITIES
            ],
            "classifications": list(CLASSIFICATIONS),
            "policy_file": str(policy_path()),
            "policy_present": policy_path().is_file(),
            "isolation_limit": (
                "As capacidades restringem as solicitações feitas pela API. "
                "Processos executados com o mesmo UID podem acessar o socket e não ficam isolados entre si."
            ),
        }


def audit(
    operation: str,
    *,
    outcome: str,
    capability: str | None = None,
    classification: str | None = None,
    client: str | None = None,
    exit_code: int | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    duration_ms: float | None = None,
    detail: Any = None,
) -> None:
    try:
        get_database().execute(
            """INSERT INTO audit(timestamp, operation, capability, classification, client, outcome,
               exit_code, correlation_id, request_id, duration_ms, detail)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                utc_now(),
                operation,
                capability,
                classification,
                client,
                outcome,
                exit_code,
                correlation_id,
                request_id,
                duration_ms,
                redact(json.dumps(redact_data(detail), ensure_ascii=False, default=str))[:4000] if detail is not None else None,
            ),
        )
    except Exception:
        # A auditoria não deve impedir a resposta quando o banco estiver indisponível.
        return


def audit_entries(limit: int = 50) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 1000))
    return get_database().query("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,))

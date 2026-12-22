"""Erros padronizados da API local."""

from __future__ import annotations

from typing import Any

from rice_core.security.redaction import redact

ERROR_CODES = (
    "INVALID_REQUEST",
    "INVALID_ARGUMENT",
    "UNAUTHORIZED",
    "FORBIDDEN",
    "NOT_FOUND",
    "NOT_AVAILABLE",
    "NOT_CONFIGURED",
    "CONFLICT",
    "TIMEOUT",
    "CANCELLED",
    "RATE_LIMITED",
    "PROVIDER_ERROR",
    "INTERNAL_ERROR",
    "CONFIRMATION_REQUIRED",
    "INCOMPATIBLE_VERSION",
)

JSONRPC_CODES = {
    "INVALID_REQUEST": -32600,
    "INVALID_ARGUMENT": -32602,
    "NOT_FOUND": -32601,
    "INTERNAL_ERROR": -32603,
}

EXIT_TO_CODE = {
    1: "PROVIDER_ERROR",
    2: "INVALID_ARGUMENT",
    3: "NOT_AVAILABLE",
    4: "CONFIRMATION_REQUIRED",
    5: "CONFLICT",
}

RECOVERABLE = {
    "TIMEOUT",
    "RATE_LIMITED",
    "NOT_AVAILABLE",
    "PROVIDER_ERROR",
    "CONFLICT",
    "CONFIRMATION_REQUIRED",
    "CANCELLED",
}


class PlatformError(Exception):
    def __init__(self, code: str, message: str, *, context: dict[str, Any] | None = None, recoverable: bool | None = None):
        if code not in ERROR_CODES:
            code = "INTERNAL_ERROR"
        super().__init__(message)
        self.code = code
        self.message = redact(message)
        self.context = context or {}
        self.recoverable = code in RECOVERABLE if recoverable is None else recoverable

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "context": self.context,
            "recoverable": self.recoverable,
        }

    def to_jsonrpc(self) -> dict[str, Any]:
        return {
            "code": JSONRPC_CODES.get(self.code, -32000),
            "message": self.message,
            "data": self.to_dict(),
        }


def code_for_exit(exit_code: int) -> str | None:
    if exit_code == 0:
        return None
    return EXIT_TO_CODE.get(exit_code, "PROVIDER_ERROR")

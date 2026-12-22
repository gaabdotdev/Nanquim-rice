"""Ocultação de credenciais antes de registrar ou exibir mensagens."""

from __future__ import annotations

import re

_PATTERNS = [
    re.compile(r"(?i)(authorization\s*[:=]\s*)(bearer\s+)?\S+"),
    re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]+"),
    # Credenciais atribuídas com "=" ou ":".
    re.compile(
        r"(?i)\b(access_token|refresh_token|client_secret|password|passwd|psk|secret|token)"
        r"(\s*[:=]\s*)([^\s,;&]+)"
    ),
    # Credenciais precedidas pelo nome, separadas por espaço, quando o valor
    # tem formato de segredo: comprimento mínimo e presença de dígito ou símbolo.
    re.compile(
        r"(?i)\b(access_token|refresh_token|client_secret|password|passwd|psk|secret|token)"
        r"(\s+)(?=[^\s,;&]*[0-9_./+=-])([^\s,;&]{8,})"
    ),
    re.compile(r"(?i)([?&](?:access_token|refresh_token|client_secret|code)=)[^&\s]+"),
]


def redact(text: object) -> str:
    value = "" if text is None else str(text)
    value = _PATTERNS[0].sub(r"\1[REDACTED]", value)
    value = _PATTERNS[1].sub(r"\1 [REDACTED]", value)
    value = _PATTERNS[2].sub(r"\1\2[REDACTED]", value)
    value = _PATTERNS[3].sub(r"\1[REDACTED]", value)
    value = _PATTERNS[4].sub(r"\1[REDACTED]", value)
    return value


def redact_data(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            sensitive_key = re.search(r"(?i)(token|secret|password|passwd|psk|authorization)", str(key))
            status_key = str(key).lower() in {"secret_service", "token_storage", "secrets_available"}
            if sensitive_key and not status_key and not isinstance(item, bool):
                result[key] = "[REDACTED]" if item not in (None, "") else item
            else:
                result[key] = redact_data(item)
        return result
    if isinstance(value, list):
        return [redact_data(item) for item in value]
    if isinstance(value, str):
        return redact(value)
    return value

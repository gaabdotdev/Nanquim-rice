"""Acesso de leitura à API local do RICE Core para os providers da ilha.

Cada consulta devolve um resultado uniforme:
  {"available": bool, "ok": bool, "data": ..., "message": str, "updatedAt": float}

Quando a API ou o provider falha, `available` é falso e os dados anteriores
não são reapresentados como atuais.
"""

from __future__ import annotations

import time
from typing import Any, Callable


def query(call: Callable[..., dict | None], method: str, params: dict[str, Any] | None = None,
          timeout: float = 8.0) -> dict[str, Any]:
    now = time.time()
    try:
        response = call(method, params or {}, timeout=timeout)
    except Exception as exc:  # o provider não pode derrubar o adaptador
        return {"available": False, "ok": False, "data": None, "message": f"Falha ao consultar {method}: {type(exc).__name__}", "updatedAt": now}
    if response is None:
        return {"available": False, "ok": False, "data": None, "message": "RICE Core indisponível", "updatedAt": now}
    if "error" in response and "result" not in response and ("data" not in response or response.get("ok") is False):
        error = response.get("error") or {}
        message = error.get("message") if isinstance(error, dict) else str(error)
        return {"available": False, "ok": False, "data": None, "message": str(message or "Operação recusada"), "updatedAt": now}
    ok = response.get("ok", True) is not False
    message = response.get("message") or ""
    if not ok and response.get("error_code") not in {None, "NOT_AVAILABLE"}:
        return {"available": False, "ok": False, "data": response.get("data"), "message": str(message), "updatedAt": now}
    return {
        "available": True,
        "ok": ok,
        "data": response.get("data"),
        "message": str(message or ""),
        "errorCode": response.get("error_code"),
        "updatedAt": now,
        "raw": response,
    }


def text(value: Any, limit: int = 160) -> str:
    if value is None or isinstance(value, (dict, list, tuple)):
        return ""
    result = " ".join(str(value).split())
    result = "".join(ch for ch in result if ch >= " ")
    return result if len(result) <= limit else result[: limit - 1] + "…"

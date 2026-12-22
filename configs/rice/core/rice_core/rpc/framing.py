"""Framing por linhas: cada mensagem JSON-RPC ocupa uma linha terminada por \\n.

O limite de tamanho é aplicado durante a leitura, antes de acumular a mensagem
inteira. Uma mensagem maior que o limite encerra a conexão depois de uma
resposta de erro.
"""

from __future__ import annotations

import json
from typing import Any, BinaryIO

from rice_core.rpc import MAX_MESSAGE_BYTES


class MessageTooLarge(ValueError):
    pass


class FrameReader:
    def __init__(self, stream: BinaryIO, limit: int = MAX_MESSAGE_BYTES) -> None:
        self.stream = stream
        self.limit = limit
        self._buffer = b""

    def read_message(self) -> bytes | None:
        while b"\n" not in self._buffer:
            if len(self._buffer) > self.limit:
                raise MessageTooLarge(f"mensagem maior que {self.limit} bytes")
            chunk = self.stream.read1(65536) if hasattr(self.stream, "read1") else self.stream.read(65536)
            if not chunk:
                if self._buffer.strip():
                    line, self._buffer = self._buffer, b""
                    if len(line) > self.limit:
                        raise MessageTooLarge(f"mensagem maior que {self.limit} bytes")
                    return line
                return None
            self._buffer += chunk
        line, self._buffer = self._buffer.split(b"\n", 1)
        if len(line) > self.limit:
            raise MessageTooLarge(f"mensagem maior que {self.limit} bytes")
        return line


def encode(message: Any) -> bytes:
    data = json.dumps(message, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
    if len(data) > MAX_MESSAGE_BYTES:
        data = json.dumps({
            "jsonrpc": "2.0",
            "id": message.get("id") if isinstance(message, dict) else None,
            "error": {"code": -32603, "message": "Resposta maior que o limite de mensagem.",
                      "data": {"code": "INTERNAL_ERROR", "message": "Resposta maior que o limite de mensagem.", "context": {}, "recoverable": False}},
        }).encode("utf-8")
    return data + b"\n"


def decode(line: bytes) -> Any:
    return json.loads(line.decode("utf-8"))

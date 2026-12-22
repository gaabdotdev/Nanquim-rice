#!/usr/bin/env python3
"""Gera os contratos públicos da API a partir do registro de operações e dos engines.

Uso:
    python3 shared/contracts/generate.py          # grava os arquivos
    python3 shared/contracts/generate.py --check  # verifica se os arquivos estão atualizados
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "shared" / "libraries"))

from rice_core import __version__  # noqa: E402
from rice_core.application.errors import ERROR_CODES, JSONRPC_CODES  # noqa: E402
from rice_core.application.operations import ALIASES, registry  # noqa: E402
from rice_core.capabilities.engine import CAPABILITIES, CLASSIFICATIONS  # noqa: E402
from rice_core.events.engine import SCHEMA_VERSION as EVENT_SCHEMA_VERSION  # noqa: E402
from rice_core.events.schema import KNOWN_EVENTS  # noqa: E402
from rice_core.jobs.engine import STATES  # noqa: E402
from rice_core.rpc import API_VERSION, MAX_MESSAGE_BYTES, PROTOCOL_VERSION, SCHEMA_VERSION  # noqa: E402
from rice_core.state.engine import CATEGORIES  # noqa: E402

CONTRACTS = ROOT / "shared" / "contracts"
SCHEMAS = ROOT / "shared" / "schemas"
DRAFT = "https://json-schema.org/draft/2020-12/schema"

PLATFORM_METHODS = {
    "rpc.hello": "Negociação de versão e informações do protocolo.",
    "rpc.methods": "Lista os métodos disponíveis.",
    "rpc.ping": "Verifica se o daemon responde.",
    "rpc.cancel": "Informa que o cancelamento de operações longas usa jobs.cancel.",
    "system.capabilities": "Capacidades, política e operações registradas.",
    "system.version": "Versões do protocolo, da API, do schema e do backend.",
    "operation.list": "Operações registradas com schemas de entrada.",
    "operation.execute": "Executa uma operação registrada pelo identificador.",
    "cli.invoke": "Executa argumentos da linha de comando correspondentes a uma operação registrada.",
    "daemon.status": "Estado do daemon.",
    "daemon.shutdown": "Solicita o encerramento do daemon.",
    "state.get": "Snapshot de uma ou de todas as categorias de estado.",
    "state.get_system": "Snapshot da categoria system.",
    "state.get_network": "Snapshot da categoria network.",
    "state.get_media": "Snapshot da categoria media.",
    "state.get_desktop": "Snapshot da categoria desktop.",
    "state.get_hardware": "Snapshot da categoria hardware.",
    "state.get_terminal": "Snapshot da categoria terminal.",
    "state.get_power": "Snapshot da categoria power.",
    "state.get_services": "Snapshot da categoria services.",
    "state.get_security": "Snapshot da categoria security.",
    "state.get_context": "Snapshot da categoria context.",
    "events.list": "Eventos recentes mantidos em memória.",
    "events.persisted": "Eventos persistidos.",
    "events.status": "Estatísticas do Event Engine.",
    "events.subscribe": "Assina eventos na conexão atual, com replay opcional a partir de since.",
    "events.unsubscribe": "Remove uma assinatura.",
    "jobs.list": "Lista jobs.",
    "jobs.get": "Consulta um job.",
    "jobs.status": "Consulta o estado de um job.",
    "jobs.logs": "Logs de um job.",
    "jobs.cancel": "Solicita o cancelamento de um job.",
    "jobs.submit": "Inicia um job de tipo registrado.",
    "jobs.types": "Tipos de job registrados.",
    "workflows.list": "Workflows declarativos.",
    "workflows.get": "Definição de um workflow.",
    "workflows.execute": "Executa um workflow.",
    "workflows.history": "Histórico de execuções de workflows.",
    "providers.list": "Providers registrados e provider ativo de cada domínio.",
    "providers.health": "Disponibilidade dos providers.",
    "capabilities.list": "Capacidades e política.",
    "audit.list": "Registros de auditoria.",
    "observability.status": "Estado da observabilidade.",
    "observability.logs": "Logs estruturados.",
    "observability.metrics": "Métricas do processo do daemon.",
    "observability.trace": "Spans de um identificador de correlação.",
    "observability.health": "Verificações de saúde do backend.",
    "persistence.status": "Integridade, tamanho e retenção do banco.",
    "persistence.backup": "Backup consistente do banco SQLite.",
    "persistence.retention": "Aplica a política de retenção.",
    "mock.scenarios": "Cenários do modo simulado. Disponível somente no daemon simulado.",
    "mock.scenario": "Seleciona um cenário simulado. Disponível somente no daemon simulado.",
    "mock.emit": "Emite um evento simulado. Disponível somente no daemon simulado.",
    "mock.reset": "Restaura os cenários padrão. Disponível somente no daemon simulado.",
}


def dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


def schemas() -> dict[Path, dict]:
    error = {
        "$schema": DRAFT,
        "$id": "rice://schemas/error.json",
        "title": "Erro da API",
        "type": "object",
        "required": ["code", "message", "context", "recoverable"],
        "properties": {
            "code": {"type": "string", "enum": list(ERROR_CODES)},
            "message": {"type": "string"},
            "context": {"type": "object"},
            "recoverable": {"type": "boolean"},
        },
        "additionalProperties": False,
    }
    request = {
        "$schema": DRAFT,
        "$id": "rice://schemas/jsonrpc-request.json",
        "title": "Requisição JSON-RPC 2.0",
        "type": "object",
        "required": ["jsonrpc", "method"],
        "properties": {
            "jsonrpc": {"const": PROTOCOL_VERSION},
            "method": {"type": "string", "minLength": 1},
            "params": {"type": ["object", "array"]},
            "id": {"type": ["string", "integer", "null"]},
        },
        "additionalProperties": False,
    }
    response = {
        "$schema": DRAFT,
        "$id": "rice://schemas/jsonrpc-response.json",
        "title": "Resposta JSON-RPC 2.0",
        "type": "object",
        "required": ["jsonrpc", "id"],
        "properties": {
            "jsonrpc": {"const": PROTOCOL_VERSION},
            "id": {"type": ["string", "integer", "null"]},
            "result": {},
            "error": {
                "type": "object",
                "required": ["code", "message"],
                "properties": {
                    "code": {"type": "integer"},
                    "message": {"type": "string"},
                    "data": {"$ref": "rice://schemas/error.json"},
                },
            },
        },
        "oneOf": [{"required": ["result"]}, {"required": ["error"]}],
        "additionalProperties": False,
    }
    notification = {
        "$schema": DRAFT,
        "$id": "rice://schemas/jsonrpc-notification.json",
        "title": "Notificação JSON-RPC 2.0",
        "type": "object",
        "required": ["jsonrpc", "method"],
        "properties": {
            "jsonrpc": {"const": PROTOCOL_VERSION},
            "method": {"type": "string"},
            "params": {"type": ["object", "array"]},
        },
        "not": {"required": ["id"]},
        "additionalProperties": False,
    }
    event = {
        "$schema": DRAFT,
        "$id": "rice://schemas/event.json",
        "title": "Evento da plataforma",
        "type": "object",
        "required": ["id", "sequence", "name", "schema_version", "occurred_at", "timestamp", "source", "payload"],
        "properties": {
            "id": {"type": "string"},
            "sequence": {"type": "integer", "minimum": 1},
            "name": {"type": "string", "pattern": "^[a-z][a-z0-9]*(\\.[a-z][a-z0-9_]*)+$"},
            "schema_version": {"type": "string"},
            "occurred_at": {"type": "string"},
            "timestamp": {"type": "string", "description": "Campo preservado do contrato da v0.1."},
            "source": {"type": "string", "minLength": 1},
            "correlation_id": {"type": ["string", "null"]},
            "payload": {"type": "object"},
        },
        "additionalProperties": False,
    }
    job = {
        "$schema": DRAFT,
        "$id": "rice://schemas/job.json",
        "title": "Job",
        "type": "object",
        "required": ["id", "type", "module", "state", "progress", "created_at"],
        "properties": {
            "id": {"type": "string", "pattern": "^job_[a-f0-9]{16}$"},
            "type": {"type": "string"},
            "module": {"type": "string"},
            "state": {"type": "string", "enum": list(STATES)},
            "progress": {"type": "number", "minimum": 0, "maximum": 1},
            "created_at": {"type": "string"},
            "started_at": {"type": ["string", "null"]},
            "finished_at": {"type": ["string", "null"]},
            "result": {},
            "error": {},
            "timeout": {"type": ["number", "null"]},
            "correlation_id": {"type": ["string", "null"]},
            "idempotency_key": {"type": ["string", "null"]},
            "cancel_requested": {"type": "boolean"},
            "pid": {"type": ["integer", "null"]},
            "params": {},
            "idempotent_replay": {"type": "boolean"},
        },
    }
    snapshot = {
        "$schema": DRAFT,
        "$id": "rice://schemas/state-snapshot.json",
        "title": "Snapshot de estado",
        "type": "object",
        "required": ["category", "data", "source", "timestamp", "available", "age_seconds", "ttl_seconds", "refresh_state", "stale", "mode"],
        "properties": {
            "category": {"type": "string", "enum": list(CATEGORIES)},
            "data": {},
            "source": {"type": "string"},
            "timestamp": {"type": ["string", "null"]},
            "available": {"type": "boolean"},
            "age_seconds": {"type": ["number", "null"]},
            "ttl_seconds": {"type": "number"},
            "refresh_state": {"type": "string", "enum": ["cached", "empty", "updated", "unavailable", "failed"]},
            "stale": {"type": "boolean"},
            "invalidated_by": {"type": ["string", "null"]},
            "exit_code": {"type": ["integer", "null"]},
            "message": {"type": ["string", "null"]},
            "mode": {"type": "string", "enum": ["system", "mock"]},
            "correlation_id": {"type": "string"},
        },
        "additionalProperties": False,
    }
    operation_result = {
        "$schema": DRAFT,
        "$id": "rice://schemas/operation-result.json",
        "title": "Resultado de operação",
        "type": "object",
        "required": ["operation", "ok", "exit_code", "stdout", "stderr", "duration_ms", "correlation_id", "backend_version"],
        "properties": {
            "operation": {"type": ["string", "null"]},
            "ok": {"type": "boolean"},
            "exit_code": {"type": "integer"},
            "error_code": {"type": ["string", "null"]},
            "message": {"type": ["string", "null"]},
            "data": {},
            "stdout": {"type": "string"},
            "stderr": {"type": "string"},
            "duration_ms": {"type": "number"},
            "correlation_id": {"type": "string"},
            "request_id": {"type": "string"},
            "backend_version": {"type": "string"},
            "mock": {"type": "boolean"},
        },
    }
    cli_envelope = {
        "$schema": DRAFT,
        "$id": "rice://schemas/cli-envelope.json",
        "title": "Envelope JSON do CLI, compatível com a v0.1",
        "type": "object",
        "required": ["ok", "command", "exit_code"],
        "properties": {
            "ok": {"type": "boolean"},
            "command": {"type": "string"},
            "exit_code": {"type": "integer"},
            "message": {"type": ["string", "null"]},
            "data": {},
        },
    }
    workflow = {
        "$schema": DRAFT,
        "$id": "rice://schemas/workflow.json",
        "title": "Definição de workflow",
        "type": "object",
        "required": ["name", "steps"],
        "properties": {
            "name": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{0,63}$"},
            "version": {"type": ["integer", "string"]},
            "description": {"type": "string"},
            "timeout": {"type": "number", "exclusiveMinimum": 0},
            "steps": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["id", "operation"],
                    "properties": {
                        "id": {"type": "string"},
                        "operation": {"type": "string"},
                        "arguments": {"type": "object"},
                        "depends_on": {"type": "array", "items": {"type": "string"}},
                        "description": {"type": "string"},
                        "on_failure": {"type": "string", "enum": ["stop", "continue"]},
                        "condition": {
                            "type": "object",
                            "properties": {
                                "step": {"type": "string"},
                                "exit_code": {"type": "integer"},
                                "ok": {"type": "boolean"},
                            },
                            "required": ["step"],
                            "additionalProperties": False,
                        },
                        "compensation": {"type": ["string", "object"]},
                        "timeout": {"type": "number"},
                    },
                    "additionalProperties": False,
                },
            },
        },
        "additionalProperties": False,
    }
    provider = {
        "$schema": DRAFT,
        "$id": "rice://schemas/provider.json",
        "title": "Descrição de provider",
        "type": "object",
        "required": ["domain", "name", "version", "kind", "capabilities", "priority", "health"],
        "properties": {
            "domain": {"type": "string"},
            "name": {"type": "string"},
            "version": {"type": "string"},
            "kind": {"type": "string", "enum": ["system", "mock"]},
            "capabilities": {"type": "array", "items": {"type": "string"}},
            "priority": {"type": "integer"},
            "health": {
                "type": "object",
                "required": ["available"],
                "properties": {"available": {"type": "boolean"}, "status": {"type": "string"}},
            },
        },
        "additionalProperties": False,
    }
    return {
        SCHEMAS / "errors" / "error.json": error,
        SCHEMAS / "api" / "jsonrpc-request.json": request,
        SCHEMAS / "api" / "jsonrpc-response.json": response,
        SCHEMAS / "api" / "jsonrpc-notification.json": notification,
        SCHEMAS / "events" / "event.json": event,
        SCHEMAS / "jobs" / "job.json": job,
        SCHEMAS / "state" / "state-snapshot.json": snapshot,
        SCHEMAS / "api" / "operation-result.json": operation_result,
        SCHEMAS / "api" / "cli-envelope.json": cli_envelope,
        SCHEMAS / "workflows" / "workflow.json": workflow,
        SCHEMAS / "providers" / "provider.json": provider,
    }


def api_contract() -> dict:
    operations = []
    for operation in sorted(registry().values(), key=lambda item: item.id):
        operations.append(operation.to_dict())
    return {
        "protocol": "JSON-RPC",
        "protocol_version": PROTOCOL_VERSION,
        "api_version": API_VERSION,
        "schema_version": SCHEMA_VERSION,
        "backend_version": __version__,
        "transport": {
            "type": "unix-domain-socket",
            "default_path": "$XDG_RUNTIME_DIR/rice/rice.sock",
            "mock_path": "$XDG_RUNTIME_DIR/rice/mock/rice.sock",
            "framing": "newline-delimited JSON",
            "max_message_bytes": MAX_MESSAGE_BYTES,
            "socket_mode": "0600",
            "directory_mode": "0700",
            "tcp": False,
        },
        "methods": [{"method": name, "description": description} for name, description in sorted(PLATFORM_METHODS.items())],
        "aliases": dict(sorted(ALIASES.items())),
        "operations": operations,
        "errors": {"codes": list(ERROR_CODES), "jsonrpc_codes": JSONRPC_CODES},
        "capabilities": list(CAPABILITIES),
        "classifications": list(CLASSIFICATIONS),
        "job_states": list(STATES),
        "state_categories": {name: {"operation": spec["operation"], "ttl_seconds": spec["ttl"], "source": spec["source"]} for name, spec in CATEGORIES.items()},
        "events": {"schema_version": EVENT_SCHEMA_VERSION, "known": sorted(KNOWN_EVENTS)},
        "deprecation": "Métodos removidos são anunciados em rpc.hello.deprecated_methods antes de deixarem de responder.",
    }


def typescript_contract(contract: dict) -> str:
    methods = sorted({item["method"] for item in contract["methods"]} | {item["id"] for item in contract["operations"]} | set(contract["aliases"]))
    codes = " | ".join(json.dumps(code) for code in contract["errors"]["codes"])
    states = " | ".join(json.dumps(state) for state in contract["job_states"])
    categories = " | ".join(json.dumps(name) for name in contract["state_categories"])
    method_union = " |\n  ".join(json.dumps(name) for name in methods)
    operations = json.dumps([
        {"id": item["id"], "kind": item["kind"], "capability": item["capability"], "classification": item["classification"],
         "confirmation": item["confirmation"], "command": item["argv_prefix"]}
        for item in contract["operations"]
    ], ensure_ascii=False, indent=2)
    return f"""// Gerado por shared/contracts/generate.py. Não edite manualmente.
export const PROTOCOL_VERSION = {json.dumps(contract["protocol_version"])};
export const API_VERSION = {json.dumps(contract["api_version"])};
export const SCHEMA_VERSION = {json.dumps(contract["schema_version"])};
export const MAX_MESSAGE_BYTES = {contract["transport"]["max_message_bytes"]};

export type MethodName =
  {method_union};

export type ErrorCode = {codes};
export type JobState = {states};
export type StateCategory = {categories};

export interface ApiError {{
  code: ErrorCode;
  message: string;
  context: Record<string, unknown>;
  recoverable: boolean;
}}

export interface RiceEvent {{
  id: string;
  sequence: number;
  name: string;
  schema_version: string;
  occurred_at: string;
  timestamp: string;
  source: string;
  correlation_id: string | null;
  payload: Record<string, unknown>;
}}

export interface Job {{
  id: string;
  type: string;
  module: string;
  state: JobState;
  progress: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  result: unknown;
  error: unknown;
  timeout: number | null;
  correlation_id: string | null;
  idempotency_key: string | null;
  cancel_requested: boolean;
}}

export interface StateSnapshot {{
  category: StateCategory;
  data: unknown;
  source: string;
  timestamp: string | null;
  available: boolean;
  age_seconds: number | null;
  ttl_seconds: number;
  refresh_state: "cached" | "empty" | "updated" | "unavailable" | "failed";
  stale: boolean;
  mode: "system" | "mock";
}}

export interface OperationResult {{
  operation: string | null;
  ok: boolean;
  exit_code: number;
  error_code: string | null;
  message: string | null;
  data: unknown;
  stdout: string;
  stderr: string;
  duration_ms: number;
  correlation_id: string;
  request_id: string;
  backend_version: string;
  mock?: boolean;
}}

export interface OperationDescription {{
  id: string;
  kind: string;
  capability: string;
  classification: string;
  confirmation: boolean;
  command: string[];
}}

export const OPERATIONS: OperationDescription[] = {operations};
"""


def outputs() -> dict[Path, str]:
    contract = api_contract()
    result = {path: dump(data) for path, data in schemas().items()}
    result[CONTRACTS / "api" / "api-v1.json"] = dump(contract)
    result[CONTRACTS / "events" / "events-v1.json"] = dump({
        "schema_version": EVENT_SCHEMA_VERSION,
        "schema": "rice://schemas/event.json",
        "known_events": sorted(KNOWN_EVENTS),
        "compatibility": "Os campos id, name, source, timestamp e payload da v0.1 permanecem presentes.",
    })
    result[CONTRACTS / "errors" / "errors-v1.json"] = dump(contract["errors"])
    result[ROOT / "shared" / "sdk" / "typescript" / "src" / "contract.ts"] = typescript_contract(contract)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="falha se algum contrato gerado estiver desatualizado")
    args = parser.parse_args(argv)
    stale = []
    for path, content in outputs().items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(str(path.relative_to(ROOT)))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if stale:
        print("Contratos desatualizados:\n" + "\n".join(stale))
        return 1
    print("Contratos verificados." if args.check else "Contratos gerados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

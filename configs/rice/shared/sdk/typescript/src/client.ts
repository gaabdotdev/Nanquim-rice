// Cliente TypeScript da API local do RICE. Usa somente módulos nativos do Node.js.
import net from "node:net";
import {
  API_VERSION,
  MAX_MESSAGE_BYTES,
  PROTOCOL_VERSION,
  type ApiError,
  type Job,
  type JobState,
  type MethodName,
  type OperationResult,
  type RiceEvent,
  type StateCategory,
  type StateSnapshot,
} from "./contract.ts";

export * from "./contract.ts";

export class RiceError extends Error {
  readonly code: string;
  readonly context: Record<string, unknown>;
  readonly recoverable: boolean;
  readonly jsonrpcCode: number | null;

  constructor(error: Partial<ApiError> & { code: string; message: string }, jsonrpcCode: number | null = null) {
    super(`${error.code}: ${error.message}`);
    this.name = "RiceError";
    this.code = error.code;
    this.context = error.context ?? {};
    this.recoverable = Boolean(error.recoverable);
    this.jsonrpcCode = jsonrpcCode;
  }
}

export function defaultSocketPath(mock = false, env: NodeJS.ProcessEnv = process.env): string {
  if (!mock && env.RICE_API_SOCKET) return env.RICE_API_SOCKET;
  const runtime = env.XDG_RUNTIME_DIR ?? `/run/user/${typeof process.getuid === "function" ? process.getuid() : 1000}`;
  return mock ? `${runtime}/rice/mock/rice.sock` : `${runtime}/rice/rice.sock`;
}

interface Pending {
  resolve: (value: unknown) => void;
  reject: (error: Error) => void;
  timer: NodeJS.Timeout;
}

type NotificationHandler = (message: { method: string; params?: any }) => void;

export interface RiceClientOptions {
  socketPath?: string;
  mock?: boolean;
  timeoutMs?: number;
  capabilities?: string[];
}

export class RiceClient {
  readonly path: string;
  readonly timeoutMs: number;
  readonly capabilities?: string[];
  serverInfo: Record<string, unknown> | null = null;

  private socket: net.Socket | null = null;
  private buffer = Buffer.alloc(0);
  private nextId = 1;
  private pending = new Map<number | string, Pending>();
  private handlers = new Set<NotificationHandler>();

  constructor(options: RiceClientOptions = {}) {
    this.path = options.socketPath ?? defaultSocketPath(options.mock ?? false);
    this.timeoutMs = options.timeoutMs ?? 30000;
    this.capabilities = options.capabilities;
  }

  get connected(): boolean {
    return this.socket !== null && !this.socket.destroyed;
  }

  connect(): Promise<this> {
    if (this.connected) return Promise.resolve(this);
    return new Promise((resolve, reject) => {
      const socket = net.createConnection({ path: this.path });
      socket.once("connect", () => {
        this.socket = socket;
        resolve(this);
      });
      socket.once("error", (error) => {
        reject(new RiceError({
          code: "NOT_AVAILABLE",
          message: `Não foi possível conectar a ${this.path}: ${error.message}`,
          context: { socket: this.path },
          recoverable: true,
        }));
      });
      socket.on("data", (chunk: Buffer) => this.onData(chunk));
      socket.on("close", () => this.onClose());
    });
  }

  async reconnect(attempts = 5, delayMs = 200): Promise<this> {
    this.disconnect();
    let last: unknown;
    for (let attempt = 1; attempt <= Math.max(1, attempts); attempt++) {
      try {
        return await this.connect();
      } catch (error) {
        last = error;
        await new Promise((resolve) => setTimeout(resolve, delayMs * attempt));
      }
    }
    throw last;
  }

  disconnect(): void {
    if (this.socket) {
      this.socket.removeAllListeners();
      this.socket.destroy();
      this.socket = null;
    }
    this.failPending(new RiceError({ code: "NOT_AVAILABLE", message: "Conexão encerrada pelo cliente.", recoverable: true }));
  }

  async hello(apiVersion = API_VERSION): Promise<Record<string, unknown>> {
    this.serverInfo = await this.call<Record<string, unknown>>("rpc.hello", {
      protocol_version: PROTOCOL_VERSION,
      api_version: apiVersion,
    });
    return this.serverInfo;
  }

  private onData(chunk: Buffer): void {
    this.buffer = Buffer.concat([this.buffer, chunk]);
    if (this.buffer.length > MAX_MESSAGE_BYTES + 1 && !this.buffer.includes(0x0a)) {
      this.disconnect();
      return;
    }
    let index = this.buffer.indexOf(0x0a);
    while (index >= 0) {
      const line = this.buffer.subarray(0, index).toString("utf8");
      this.buffer = this.buffer.subarray(index + 1);
      if (line.trim()) this.onMessage(line);
      index = this.buffer.indexOf(0x0a);
    }
  }

  private onMessage(line: string): void {
    let message: any;
    try {
      message = JSON.parse(line);
    } catch {
      return;
    }
    const items = Array.isArray(message) ? message : [message];
    for (const item of items) {
      if (item && typeof item === "object" && !("id" in item) && typeof item.method === "string") {
        for (const handler of this.handlers) handler(item);
        continue;
      }
      const pending = this.pending.get(item?.id);
      if (!pending) continue;
      this.pending.delete(item.id);
      clearTimeout(pending.timer);
      if (item.error) {
        const data = item.error.data ?? {};
        pending.reject(new RiceError({
          code: data.code ?? "INTERNAL_ERROR",
          message: data.message ?? item.error.message ?? "Erro",
          context: data.context ?? {},
          recoverable: Boolean(data.recoverable),
        }, item.error.code ?? null));
      } else {
        pending.resolve(item.result);
      }
    }
  }

  private onClose(): void {
    this.socket = null;
    this.failPending(new RiceError({ code: "NOT_AVAILABLE", message: "A conexão com o daemon foi encerrada.", recoverable: true }));
  }

  private failPending(error: Error): void {
    for (const pending of this.pending.values()) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.pending.clear();
  }

  call<T = unknown>(method: MethodName | string, params: Record<string, unknown> = {}, options: { timeoutMs?: number; correlationId?: string } = {}): Promise<T> {
    if (!this.socket || this.socket.destroyed) {
      return Promise.reject(new RiceError({ code: "NOT_AVAILABLE", message: "O cliente não está conectado.", recoverable: true }));
    }
    const id = this.nextId++;
    const body: Record<string, unknown> = { ...params };
    const meta: Record<string, unknown> = {};
    if (options.correlationId) meta.correlation_id = options.correlationId;
    if (this.capabilities) meta.capabilities = this.capabilities;
    if (Object.keys(meta).length) body._meta = meta;
    const payload = JSON.stringify({ jsonrpc: PROTOCOL_VERSION, id, method, params: body }) + "\n";
    if (Buffer.byteLength(payload) > MAX_MESSAGE_BYTES) {
      return Promise.reject(new RiceError({ code: "INVALID_REQUEST", message: "Requisição maior que o limite de mensagem." }));
    }
    return new Promise<T>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new RiceError({ code: "TIMEOUT", message: `Tempo limite aguardando resposta de ${method}.`, recoverable: true }));
      }, options.timeoutMs ?? this.timeoutMs);
      this.pending.set(id, { resolve: resolve as (value: unknown) => void, reject, timer });
      this.socket!.write(payload);
    });
  }

  execute(operation: string, args: Record<string, unknown> = {}, options: { confirmed?: boolean; requestOptions?: Record<string, unknown>; timeoutMs?: number } = {}): Promise<OperationResult> {
    return this.call<OperationResult>("operation.execute", {
      operation,
      arguments: args,
      options: options.requestOptions ?? { json: true },
      confirmed: Boolean(options.confirmed),
    }, { timeoutMs: options.timeoutMs });
  }

  async query<T = unknown>(operation: string, args: Record<string, unknown> = {}): Promise<T> {
    return (await this.execute(operation, args)).data as T;
  }

  invoke(argv: string[], timeoutMs?: number): Promise<OperationResult> {
    return this.call<OperationResult>("cli.invoke", { argv }, { timeoutMs });
  }

  state(category: StateCategory, options: { refresh?: boolean } = {}): Promise<StateSnapshot> {
    return this.call<StateSnapshot>("state.get", { category, refresh: options.refresh ? true : null });
  }

  stateAll(): Promise<{ categories: Record<string, StateSnapshot>; stale_categories: string[] }> {
    return this.call("state.get", {});
  }

  networkStatus(): Promise<OperationResult> {
    return this.call<OperationResult>("network.status", {});
  }

  mediaStatus(): Promise<OperationResult> {
    return this.call<OperationResult>("media.status", {});
  }

  systemStatus(): Promise<OperationResult> {
    return this.call<OperationResult>("system.status", {});
  }

  async jobs(state?: JobState, limit = 50): Promise<Job[]> {
    return (await this.call<{ jobs: Job[] }>("jobs.list", { state: state ?? null, limit })).jobs;
  }

  job(id: string): Promise<Job> {
    return this.call<Job>("jobs.get", { id });
  }

  async jobLogs(id: string): Promise<Array<{ seq: number; timestamp: string; stream: string; line: string }>> {
    return (await this.call<{ logs: Array<{ seq: number; timestamp: string; stream: string; line: string }> }>("jobs.logs", { id })).logs;
  }

  submitJob(type: string, params: Record<string, unknown> = {}, options: { idempotencyKey?: string; timeout?: number } = {}): Promise<Job> {
    return this.call<Job>("jobs.submit", { type, params, idempotency_key: options.idempotencyKey ?? null, timeout: options.timeout ?? null });
  }

  cancelJob(id: string): Promise<Job> {
    return this.call<Job>("jobs.cancel", { id });
  }

  async waitJob(id: string, timeoutMs = 600000, intervalMs = 200): Promise<Job> {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
      const job = await this.job(id);
      if (["SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"].includes(job.state)) return job;
      if (Date.now() > deadline) {
        throw new RiceError({ code: "TIMEOUT", message: `O job ${id} não terminou dentro do tempo limite.`, recoverable: true });
      }
      await new Promise((resolve) => setTimeout(resolve, intervalMs));
    }
  }

  async workflows(): Promise<Array<Record<string, unknown>>> {
    return (await this.call<{ workflows: Array<Record<string, unknown>> }>("workflows.list", {})).workflows;
  }

  executeWorkflow(name: string, idempotencyKey?: string): Promise<Job> {
    return this.call<Job>("workflows.execute", { name, async: true, idempotency_key: idempotencyKey ?? null });
  }

  async events(limit = 50, name?: string): Promise<RiceEvent[]> {
    return (await this.call<{ events: RiceEvent[] }>("events.list", { limit, name: name ?? null })).events;
  }

  subscribe(names: string[] = [], since?: number): Promise<{ subscription_id: string; sequence: number; replayed: number; gap: unknown }> {
    const params: Record<string, unknown> = { names };
    if (since !== undefined) params.since = since;
    return this.call("events.subscribe", params);
  }

  unsubscribe(subscriptionId: string): Promise<{ subscription_id: string; unsubscribed: boolean }> {
    return this.call("events.unsubscribe", { subscription_id: subscriptionId });
  }

  onNotification(handler: NotificationHandler): () => void {
    this.handlers.add(handler);
    return () => this.handlers.delete(handler);
  }

  onEvent(handler: (event: RiceEvent, replay: boolean) => void, onGap?: (gap: Record<string, unknown>) => void): () => void {
    return this.onNotification((message) => {
      if (message.method === "events.event") handler(message.params.event as RiceEvent, Boolean(message.params.replay));
      if (message.method === "events.gap" && onGap) onGap(message.params ?? {});
    });
  }

  mockEmit(name: string, payload?: Record<string, unknown>): Promise<Record<string, unknown>> {
    return this.call("mock.emit", { name, payload: payload ?? null });
  }

  mockScenario(domain: string, scenario: string): Promise<Record<string, unknown>> {
    return this.call("mock.scenario", { domain, scenario });
  }
}

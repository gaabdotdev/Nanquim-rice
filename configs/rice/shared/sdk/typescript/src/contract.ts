// Gerado por shared/contracts/generate.py. Não edite manualmente.
export const PROTOCOL_VERSION = "2.0";
export const API_VERSION = "1";
export const SCHEMA_VERSION = "1";
export const MAX_MESSAGE_BYTES = 1048576;

export type MethodName =
  "audio" |
  "audio.mute" |
  "audio.set-default" |
  "audio.status" |
  "audio.volume" |
  "audit.list" |
  "backup" |
  "capabilities.list" |
  "cli.invoke" |
  "clipboard" |
  "clipboard.clear" |
  "clipboard.copy" |
  "clipboard.decode" |
  "clipboard.disable" |
  "clipboard.enable" |
  "clipboard.history" |
  "clipboard.paste" |
  "clipboard.pause" |
  "clipboard.resume" |
  "clipboard.search" |
  "clipboard.selection" |
  "clipboard.status" |
  "clipboard.types" |
  "clipboard.watch" |
  "config.deploy" |
  "config.diff" |
  "config.restore" |
  "config.validate" |
  "context" |
  "context.activate" |
  "context.list" |
  "context.previous" |
  "context.show" |
  "context.status" |
  "daemon.shutdown" |
  "daemon.status" |
  "defaults" |
  "defaults.candidates" |
  "defaults.get" |
  "defaults.history" |
  "defaults.list" |
  "defaults.restore" |
  "defaults.set" |
  "defaults.status" |
  "defaults.terminal" |
  "deployment.status" |
  "deployment.uninstall" |
  "deployment.verify" |
  "desktop.get_workspaces" |
  "desktop.monitors" |
  "desktop.switch_workspace" |
  "desktop.windows" |
  "desktop.workspaces" |
  "devices" |
  "devices.audio" |
  "devices.bluetooth" |
  "devices.bluetooth.connect" |
  "devices.bluetooth.devices" |
  "devices.bluetooth.disconnect" |
  "devices.bluetooth.info" |
  "devices.bluetooth.pair" |
  "devices.bluetooth.power" |
  "devices.bluetooth.remove" |
  "devices.bluetooth.scan" |
  "devices.bluetooth.status" |
  "devices.bluetooth.trust" |
  "devices.list" |
  "devices.usb" |
  "doctor" |
  "events" |
  "events.list" |
  "events.persisted" |
  "events.status" |
  "events.subscribe" |
  "events.unsubscribe" |
  "health" |
  "health.battery" |
  "health.cpu" |
  "health.gpu" |
  "health.memory" |
  "health.report" |
  "health.storage" |
  "health.temperatures" |
  "hyprland" |
  "hyprland.binds" |
  "hyprland.reload" |
  "hyprland.status" |
  "hyprland.validate" |
  "hyprland.windows" |
  "install" |
  "jobs.cancel" |
  "jobs.get" |
  "jobs.list" |
  "jobs.logs" |
  "jobs.status" |
  "jobs.submit" |
  "jobs.types" |
  "lock" |
  "logs" |
  "media" |
  "media.artwork" |
  "media.get_now_playing" |
  "media.lyrics" |
  "media.next" |
  "media.pause" |
  "media.play" |
  "media.play-pause" |
  "media.players" |
  "media.previous" |
  "media.seek" |
  "media.spotify" |
  "media.spotify.control" |
  "media.spotify.current" |
  "media.spotify.devices" |
  "media.spotify.login" |
  "media.spotify.logout" |
  "media.spotify.status" |
  "media.status" |
  "media.stop" |
  "media.volume" |
  "mock.emit" |
  "mock.reset" |
  "mock.scenario" |
  "mock.scenarios" |
  "modules" |
  "network" |
  "network.benchmark" |
  "network.compare" |
  "network.connect" |
  "network.diagnose" |
  "network.disconnect" |
  "network.dns" |
  "network.ethernet" |
  "network.ethernet.diagnostics" |
  "network.ethernet.interfaces" |
  "network.ethernet.profiles" |
  "network.ethernet.set-dhcp" |
  "network.ethernet.set-dns" |
  "network.ethernet.set-static" |
  "network.ethernet.status" |
  "network.get_status" |
  "network.history" |
  "network.ping" |
  "network.public-ip" |
  "network.report" |
  "network.routes" |
  "network.status" |
  "network.traceroute" |
  "network.wifi" |
  "network.wifi.connect" |
  "network.wifi.disable" |
  "network.wifi.disconnect" |
  "network.wifi.enable" |
  "network.wifi.forget" |
  "network.wifi.monitor" |
  "network.wifi.profiles" |
  "network.wifi.reconnect" |
  "network.wifi.scan" |
  "network.wifi.signal" |
  "network.wifi.status" |
  "notifications" |
  "notifications.clear" |
  "notifications.dnd" |
  "notifications.history" |
  "notifications.restore" |
  "notifications.send" |
  "notifications.start" |
  "notifications.status" |
  "observability.health" |
  "observability.logs" |
  "observability.metrics" |
  "observability.status" |
  "observability.trace" |
  "operation.execute" |
  "operation.list" |
  "persistence.backup" |
  "persistence.retention" |
  "persistence.status" |
  "power" |
  "power.battery" |
  "power.doctor" |
  "power.previous" |
  "power.profiles" |
  "power.set" |
  "power.set_profile" |
  "power.status" |
  "power.suspend-status" |
  "providers.health" |
  "providers.list" |
  "restore" |
  "rpc.cancel" |
  "rpc.hello" |
  "rpc.methods" |
  "rpc.ping" |
  "screenshots" |
  "screenshots.capture" |
  "screenshots.clipboard" |
  "screenshots.full" |
  "screenshots.list" |
  "screenshots.monitor" |
  "screenshots.record" |
  "screenshots.record.start" |
  "screenshots.record.status" |
  "screenshots.record.stop" |
  "screenshots.region" |
  "screenshots.status" |
  "screenshots.window" |
  "security" |
  "security.audit" |
  "security.firewall" |
  "security.permissions" |
  "security.ports" |
  "security.services" |
  "security.ssh" |
  "security.status" |
  "services" |
  "services.audio" |
  "services.dbus" |
  "services.idle" |
  "services.lock" |
  "services.polkit" |
  "services.portals" |
  "services.status" |
  "state.get" |
  "state.get_context" |
  "state.get_desktop" |
  "state.get_hardware" |
  "state.get_media" |
  "state.get_network" |
  "state.get_power" |
  "state.get_security" |
  "state.get_services" |
  "state.get_system" |
  "state.get_terminal" |
  "status" |
  "system-health" |
  "system.capabilities" |
  "system.get_health" |
  "system.health" |
  "system.status" |
  "system.version" |
  "terminal" |
  "update" |
  "workflows.execute" |
  "workflows.get" |
  "workflows.history" |
  "workflows.list" |
  "workspace" |
  "workspace.list" |
  "workspace.monitors" |
  "workspace.move" |
  "workspace.previous" |
  "workspace.scratchpad" |
  "workspace.switch";

export type ErrorCode = "INVALID_REQUEST" | "INVALID_ARGUMENT" | "UNAUTHORIZED" | "FORBIDDEN" | "NOT_FOUND" | "NOT_AVAILABLE" | "NOT_CONFIGURED" | "CONFLICT" | "TIMEOUT" | "CANCELLED" | "RATE_LIMITED" | "PROVIDER_ERROR" | "INTERNAL_ERROR" | "CONFIRMATION_REQUIRED" | "INCOMPATIBLE_VERSION";
export type JobState = "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED" | "CANCEL_REQUESTED" | "CANCELLED" | "TIMED_OUT";
export type StateCategory = "system" | "hardware" | "network" | "media" | "desktop" | "terminal" | "power" | "services" | "security" | "context";

export interface ApiError {
  code: ErrorCode;
  message: string;
  context: Record<string, unknown>;
  recoverable: boolean;
}

export interface RiceEvent {
  id: string;
  sequence: number;
  name: string;
  schema_version: string;
  occurred_at: string;
  timestamp: string;
  source: string;
  correlation_id: string | null;
  payload: Record<string, unknown>;
}

export interface Job {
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
}

export interface StateSnapshot {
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
}

export interface OperationResult {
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
}

export interface OperationDescription {
  id: string;
  kind: string;
  capability: string;
  classification: string;
  confirmation: boolean;
  command: string[];
}

export const OPERATIONS: OperationDescription[] = [
  {
    "id": "audio",
    "kind": "query",
    "capability": "audio.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "audio"
    ]
  },
  {
    "id": "audio.mute",
    "kind": "command",
    "capability": "audio.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "audio",
      "mute"
    ]
  },
  {
    "id": "audio.set-default",
    "kind": "command",
    "capability": "audio.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "audio",
      "set-default"
    ]
  },
  {
    "id": "audio.status",
    "kind": "query",
    "capability": "audio.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "audio",
      "status"
    ]
  },
  {
    "id": "audio.volume",
    "kind": "command",
    "capability": "audio.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "audio",
      "volume"
    ]
  },
  {
    "id": "backup",
    "kind": "command",
    "capability": "backup.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "backup"
    ]
  },
  {
    "id": "clipboard",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard"
    ]
  },
  {
    "id": "clipboard.clear",
    "kind": "command",
    "capability": "clipboard.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "clipboard",
      "clear"
    ]
  },
  {
    "id": "clipboard.copy",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "copy"
    ]
  },
  {
    "id": "clipboard.decode",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "decode"
    ]
  },
  {
    "id": "clipboard.disable",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "disable"
    ]
  },
  {
    "id": "clipboard.enable",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "enable"
    ]
  },
  {
    "id": "clipboard.history",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard",
      "history"
    ]
  },
  {
    "id": "clipboard.paste",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard",
      "paste"
    ]
  },
  {
    "id": "clipboard.pause",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "pause"
    ]
  },
  {
    "id": "clipboard.resume",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "resume"
    ]
  },
  {
    "id": "clipboard.search",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard",
      "search"
    ]
  },
  {
    "id": "clipboard.selection",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard",
      "selection"
    ]
  },
  {
    "id": "clipboard.status",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard",
      "status"
    ]
  },
  {
    "id": "clipboard.types",
    "kind": "query",
    "capability": "clipboard.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "clipboard",
      "types"
    ]
  },
  {
    "id": "clipboard.watch",
    "kind": "command",
    "capability": "clipboard.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "clipboard",
      "watch"
    ]
  },
  {
    "id": "config.deploy",
    "kind": "command",
    "capability": "deployment.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "config",
      "deploy"
    ]
  },
  {
    "id": "config.diff",
    "kind": "query",
    "capability": "deployment.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "config",
      "diff"
    ]
  },
  {
    "id": "config.restore",
    "kind": "command",
    "capability": "deployment.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "config",
      "restore"
    ]
  },
  {
    "id": "config.validate",
    "kind": "query",
    "capability": "deployment.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "config",
      "validate"
    ]
  },
  {
    "id": "context",
    "kind": "query",
    "capability": "context.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "context"
    ]
  },
  {
    "id": "context.activate",
    "kind": "command",
    "capability": "context.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "context",
      "activate"
    ]
  },
  {
    "id": "context.list",
    "kind": "query",
    "capability": "context.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "context",
      "list"
    ]
  },
  {
    "id": "context.previous",
    "kind": "command",
    "capability": "context.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "context",
      "previous"
    ]
  },
  {
    "id": "context.show",
    "kind": "query",
    "capability": "context.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "context",
      "show"
    ]
  },
  {
    "id": "context.status",
    "kind": "query",
    "capability": "context.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "context",
      "status"
    ]
  },
  {
    "id": "defaults",
    "kind": "query",
    "capability": "defaults.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "defaults"
    ]
  },
  {
    "id": "defaults.candidates",
    "kind": "query",
    "capability": "defaults.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "defaults",
      "candidates"
    ]
  },
  {
    "id": "defaults.get",
    "kind": "query",
    "capability": "defaults.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "defaults",
      "get"
    ]
  },
  {
    "id": "defaults.history",
    "kind": "query",
    "capability": "defaults.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "defaults",
      "history"
    ]
  },
  {
    "id": "defaults.list",
    "kind": "query",
    "capability": "defaults.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "defaults",
      "list"
    ]
  },
  {
    "id": "defaults.restore",
    "kind": "command",
    "capability": "defaults.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "defaults",
      "restore"
    ]
  },
  {
    "id": "defaults.set",
    "kind": "command",
    "capability": "defaults.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "defaults",
      "set"
    ]
  },
  {
    "id": "defaults.status",
    "kind": "query",
    "capability": "defaults.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "defaults",
      "status"
    ]
  },
  {
    "id": "defaults.terminal",
    "kind": "command",
    "capability": "defaults.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "defaults",
      "terminal"
    ]
  },
  {
    "id": "deployment.status",
    "kind": "query",
    "capability": "deployment.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "deployment",
      "status"
    ]
  },
  {
    "id": "deployment.uninstall",
    "kind": "command",
    "capability": "deployment.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "deployment",
      "uninstall"
    ]
  },
  {
    "id": "deployment.verify",
    "kind": "query",
    "capability": "deployment.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "deployment",
      "verify"
    ]
  },
  {
    "id": "devices",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices"
    ]
  },
  {
    "id": "devices.audio",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "audio"
    ]
  },
  {
    "id": "devices.bluetooth",
    "kind": "command",
    "capability": "devices.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth"
    ]
  },
  {
    "id": "devices.bluetooth.connect",
    "kind": "command",
    "capability": "devices.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "connect"
    ]
  },
  {
    "id": "devices.bluetooth.devices",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "devices"
    ]
  },
  {
    "id": "devices.bluetooth.disconnect",
    "kind": "command",
    "capability": "devices.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "disconnect"
    ]
  },
  {
    "id": "devices.bluetooth.info",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "info"
    ]
  },
  {
    "id": "devices.bluetooth.pair",
    "kind": "command",
    "capability": "devices.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "devices",
      "bluetooth",
      "pair"
    ]
  },
  {
    "id": "devices.bluetooth.power",
    "kind": "command",
    "capability": "devices.manage",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "devices",
      "bluetooth",
      "power"
    ]
  },
  {
    "id": "devices.bluetooth.remove",
    "kind": "command",
    "capability": "devices.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "devices",
      "bluetooth",
      "remove"
    ]
  },
  {
    "id": "devices.bluetooth.scan",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "scan"
    ]
  },
  {
    "id": "devices.bluetooth.status",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "status"
    ]
  },
  {
    "id": "devices.bluetooth.trust",
    "kind": "command",
    "capability": "devices.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "devices",
      "bluetooth",
      "trust"
    ]
  },
  {
    "id": "devices.list",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "list"
    ]
  },
  {
    "id": "devices.usb",
    "kind": "query",
    "capability": "devices.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "devices",
      "usb"
    ]
  },
  {
    "id": "doctor",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "doctor"
    ]
  },
  {
    "id": "events",
    "kind": "query",
    "capability": "events.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "events"
    ]
  },
  {
    "id": "health",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health"
    ]
  },
  {
    "id": "health.battery",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "battery"
    ]
  },
  {
    "id": "health.cpu",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "cpu"
    ]
  },
  {
    "id": "health.gpu",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "gpu"
    ]
  },
  {
    "id": "health.memory",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "memory"
    ]
  },
  {
    "id": "health.report",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "report"
    ]
  },
  {
    "id": "health.storage",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "storage"
    ]
  },
  {
    "id": "health.temperatures",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "health",
      "temperatures"
    ]
  },
  {
    "id": "hyprland",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "hyprland"
    ]
  },
  {
    "id": "hyprland.binds",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "hyprland",
      "binds"
    ]
  },
  {
    "id": "hyprland.reload",
    "kind": "command",
    "capability": "desktop.window.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "hyprland",
      "reload"
    ]
  },
  {
    "id": "hyprland.status",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "hyprland",
      "status"
    ]
  },
  {
    "id": "hyprland.validate",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "hyprland",
      "validate"
    ]
  },
  {
    "id": "hyprland.windows",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "hyprland",
      "windows"
    ]
  },
  {
    "id": "install",
    "kind": "command",
    "capability": "deployment.manage",
    "classification": "privileged",
    "confirmation": true,
    "command": [
      "install"
    ]
  },
  {
    "id": "lock",
    "kind": "command",
    "capability": "system.power.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "lock"
    ]
  },
  {
    "id": "logs",
    "kind": "query",
    "capability": "observability.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "logs"
    ]
  },
  {
    "id": "media",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media"
    ]
  },
  {
    "id": "media.artwork",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "artwork"
    ]
  },
  {
    "id": "media.lyrics",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "lyrics"
    ]
  },
  {
    "id": "media.next",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "media",
      "next"
    ]
  },
  {
    "id": "media.pause",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "media",
      "pause"
    ]
  },
  {
    "id": "media.play",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "media",
      "play"
    ]
  },
  {
    "id": "media.play-pause",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "media",
      "play-pause"
    ]
  },
  {
    "id": "media.players",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "players"
    ]
  },
  {
    "id": "media.previous",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "media",
      "previous"
    ]
  },
  {
    "id": "media.seek",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "media",
      "seek"
    ]
  },
  {
    "id": "media.spotify",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "media",
      "spotify"
    ]
  },
  {
    "id": "media.spotify.control",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "media",
      "spotify",
      "control"
    ]
  },
  {
    "id": "media.spotify.current",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "spotify",
      "current"
    ]
  },
  {
    "id": "media.spotify.devices",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "spotify",
      "devices"
    ]
  },
  {
    "id": "media.spotify.login",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "media",
      "spotify",
      "login"
    ]
  },
  {
    "id": "media.spotify.logout",
    "kind": "command",
    "capability": "media.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "media",
      "spotify",
      "logout"
    ]
  },
  {
    "id": "media.spotify.status",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "spotify",
      "status"
    ]
  },
  {
    "id": "media.status",
    "kind": "query",
    "capability": "media.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "media",
      "status"
    ]
  },
  {
    "id": "media.stop",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "media",
      "stop"
    ]
  },
  {
    "id": "media.volume",
    "kind": "command",
    "capability": "media.playback.control",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "media",
      "volume"
    ]
  },
  {
    "id": "modules",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "modules"
    ]
  },
  {
    "id": "network",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network"
    ]
  },
  {
    "id": "network.benchmark",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "benchmark"
    ]
  },
  {
    "id": "network.compare",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "compare"
    ]
  },
  {
    "id": "network.diagnose",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "diagnose"
    ]
  },
  {
    "id": "network.dns",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "dns"
    ]
  },
  {
    "id": "network.ethernet",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "ethernet"
    ]
  },
  {
    "id": "network.ethernet.diagnostics",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "ethernet",
      "diagnostics"
    ]
  },
  {
    "id": "network.ethernet.interfaces",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "ethernet",
      "interfaces"
    ]
  },
  {
    "id": "network.ethernet.profiles",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "ethernet",
      "profiles"
    ]
  },
  {
    "id": "network.ethernet.set-dhcp",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "network",
      "ethernet",
      "set-dhcp"
    ]
  },
  {
    "id": "network.ethernet.set-dns",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "network",
      "ethernet",
      "set-dns"
    ]
  },
  {
    "id": "network.ethernet.set-static",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "network",
      "ethernet",
      "set-static"
    ]
  },
  {
    "id": "network.ethernet.status",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "ethernet",
      "status"
    ]
  },
  {
    "id": "network.history",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "history"
    ]
  },
  {
    "id": "network.ping",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "ping"
    ]
  },
  {
    "id": "network.public-ip",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "public-ip"
    ]
  },
  {
    "id": "network.report",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "report"
    ]
  },
  {
    "id": "network.routes",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "routes"
    ]
  },
  {
    "id": "network.status",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "status"
    ]
  },
  {
    "id": "network.traceroute",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "traceroute"
    ]
  },
  {
    "id": "network.wifi",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "wifi"
    ]
  },
  {
    "id": "network.wifi.connect",
    "kind": "command",
    "capability": "network.connect",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "connect"
    ]
  },
  {
    "id": "network.wifi.disable",
    "kind": "command",
    "capability": "network.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "network",
      "wifi",
      "disable"
    ]
  },
  {
    "id": "network.wifi.disconnect",
    "kind": "command",
    "capability": "network.connect",
    "classification": "state-changing",
    "confirmation": true,
    "command": [
      "network",
      "wifi",
      "disconnect"
    ]
  },
  {
    "id": "network.wifi.enable",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "enable"
    ]
  },
  {
    "id": "network.wifi.forget",
    "kind": "command",
    "capability": "network.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "network",
      "wifi",
      "forget"
    ]
  },
  {
    "id": "network.wifi.monitor",
    "kind": "command",
    "capability": "network.configure",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "monitor"
    ]
  },
  {
    "id": "network.wifi.profiles",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "profiles"
    ]
  },
  {
    "id": "network.wifi.reconnect",
    "kind": "command",
    "capability": "network.connect",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "reconnect"
    ]
  },
  {
    "id": "network.wifi.scan",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "scan"
    ]
  },
  {
    "id": "network.wifi.signal",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "signal"
    ]
  },
  {
    "id": "network.wifi.status",
    "kind": "query",
    "capability": "network.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "network",
      "wifi",
      "status"
    ]
  },
  {
    "id": "notifications",
    "kind": "query",
    "capability": "notifications.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "notifications"
    ]
  },
  {
    "id": "notifications.clear",
    "kind": "command",
    "capability": "notifications.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "notifications",
      "clear"
    ]
  },
  {
    "id": "notifications.dnd",
    "kind": "command",
    "capability": "notifications.manage",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "notifications",
      "dnd"
    ]
  },
  {
    "id": "notifications.history",
    "kind": "query",
    "capability": "notifications.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "notifications",
      "history"
    ]
  },
  {
    "id": "notifications.restore",
    "kind": "command",
    "capability": "notifications.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "notifications",
      "restore"
    ]
  },
  {
    "id": "notifications.send",
    "kind": "command",
    "capability": "notifications.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "notifications",
      "send"
    ]
  },
  {
    "id": "notifications.start",
    "kind": "command",
    "capability": "notifications.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "notifications",
      "start"
    ]
  },
  {
    "id": "notifications.status",
    "kind": "query",
    "capability": "notifications.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "notifications",
      "status"
    ]
  },
  {
    "id": "power",
    "kind": "query",
    "capability": "system.power.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "power"
    ]
  },
  {
    "id": "power.battery",
    "kind": "query",
    "capability": "system.power.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "power",
      "battery"
    ]
  },
  {
    "id": "power.doctor",
    "kind": "query",
    "capability": "system.power.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "power",
      "doctor"
    ]
  },
  {
    "id": "power.previous",
    "kind": "command",
    "capability": "system.power.manage",
    "classification": "reversible",
    "confirmation": true,
    "command": [
      "power",
      "previous"
    ]
  },
  {
    "id": "power.profiles",
    "kind": "query",
    "capability": "system.power.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "power",
      "profiles"
    ]
  },
  {
    "id": "power.set",
    "kind": "command",
    "capability": "system.power.manage",
    "classification": "reversible",
    "confirmation": true,
    "command": [
      "power",
      "set"
    ]
  },
  {
    "id": "power.status",
    "kind": "query",
    "capability": "system.power.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "power",
      "status"
    ]
  },
  {
    "id": "power.suspend-status",
    "kind": "query",
    "capability": "system.power.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "power",
      "suspend-status"
    ]
  },
  {
    "id": "restore",
    "kind": "command",
    "capability": "backup.destructive",
    "classification": "destructive",
    "confirmation": true,
    "command": [
      "restore"
    ]
  },
  {
    "id": "screenshots",
    "kind": "query",
    "capability": "screenshots.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "screenshots"
    ]
  },
  {
    "id": "screenshots.capture",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "capture"
    ]
  },
  {
    "id": "screenshots.clipboard",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "clipboard"
    ]
  },
  {
    "id": "screenshots.full",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "full"
    ]
  },
  {
    "id": "screenshots.list",
    "kind": "query",
    "capability": "screenshots.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "screenshots",
      "list"
    ]
  },
  {
    "id": "screenshots.monitor",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "monitor"
    ]
  },
  {
    "id": "screenshots.record",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "record"
    ]
  },
  {
    "id": "screenshots.record.start",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "record",
      "start"
    ]
  },
  {
    "id": "screenshots.record.status",
    "kind": "query",
    "capability": "screenshots.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "screenshots",
      "record",
      "status"
    ]
  },
  {
    "id": "screenshots.record.stop",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "record",
      "stop"
    ]
  },
  {
    "id": "screenshots.region",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "region"
    ]
  },
  {
    "id": "screenshots.status",
    "kind": "query",
    "capability": "screenshots.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "screenshots",
      "status"
    ]
  },
  {
    "id": "screenshots.window",
    "kind": "command",
    "capability": "screenshots.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "screenshots",
      "window"
    ]
  },
  {
    "id": "security",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security"
    ]
  },
  {
    "id": "security.audit",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "audit"
    ]
  },
  {
    "id": "security.firewall",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "firewall"
    ]
  },
  {
    "id": "security.permissions",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "permissions"
    ]
  },
  {
    "id": "security.ports",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "ports"
    ]
  },
  {
    "id": "security.services",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "services"
    ]
  },
  {
    "id": "security.ssh",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "ssh"
    ]
  },
  {
    "id": "security.status",
    "kind": "query",
    "capability": "security.audit",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "security",
      "status"
    ]
  },
  {
    "id": "services",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services"
    ]
  },
  {
    "id": "services.audio",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "audio"
    ]
  },
  {
    "id": "services.dbus",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "dbus"
    ]
  },
  {
    "id": "services.idle",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "idle"
    ]
  },
  {
    "id": "services.lock",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "lock"
    ]
  },
  {
    "id": "services.polkit",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "polkit"
    ]
  },
  {
    "id": "services.portals",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "portals"
    ]
  },
  {
    "id": "services.status",
    "kind": "query",
    "capability": "services.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "services",
      "status"
    ]
  },
  {
    "id": "status",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "status"
    ]
  },
  {
    "id": "system-health",
    "kind": "query",
    "capability": "system.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "system-health"
    ]
  },
  {
    "id": "terminal",
    "kind": "command",
    "capability": "terminal.execute",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "terminal"
    ]
  },
  {
    "id": "update",
    "kind": "command",
    "capability": "deployment.manage",
    "classification": "privileged",
    "confirmation": true,
    "command": [
      "update"
    ]
  },
  {
    "id": "workspace",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "workspace"
    ]
  },
  {
    "id": "workspace.list",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "workspace",
      "list"
    ]
  },
  {
    "id": "workspace.monitors",
    "kind": "query",
    "capability": "desktop.read",
    "classification": "read-only",
    "confirmation": false,
    "command": [
      "workspace",
      "monitors"
    ]
  },
  {
    "id": "workspace.move",
    "kind": "command",
    "capability": "desktop.window.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "workspace",
      "move"
    ]
  },
  {
    "id": "workspace.previous",
    "kind": "command",
    "capability": "desktop.window.manage",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "workspace",
      "previous"
    ]
  },
  {
    "id": "workspace.scratchpad",
    "kind": "command",
    "capability": "desktop.window.manage",
    "classification": "state-changing",
    "confirmation": false,
    "command": [
      "workspace",
      "scratchpad"
    ]
  },
  {
    "id": "workspace.switch",
    "kind": "command",
    "capability": "desktop.window.manage",
    "classification": "reversible",
    "confirmation": false,
    "command": [
      "workspace",
      "switch"
    ]
  }
];

.pragma library

// Política de prioridade e descarte da Fase 02.
// Valores maiores têm prioridade maior. A política pode ser substituída por
// configure(), sem alterar o coordenador.

var DEFAULT_POLICY = {
    ranks: {
        critical: 60,
        volume: 50,
        notificationImportant: 40,
        notificationNormal: 30,
        media: 20,
        informational: 10
    },
    durations: {
        volume: 2200,
        notificationNormal: 4200,
        notificationImportant: 6500,
        notificationCritical: 8000,
        media: 3500,
        system: 3200,
        informational: 3000
    },
    queueLimit: 16,
    historyLimit: 30,
    // Eventos recebidos com timestamp mais antigo que este limite são descartados.
    maxAgeMs: 15000,
    textLimit: 240
};

var policy = JSON.parse(JSON.stringify(DEFAULT_POLICY));

var LEGACY_TYPES = {
    "volume.changed": "audio.volume.changed",
    "volume.muted": "audio.mute.changed"
};

var TYPES = {
    "media.track.changed": { kind: "media", group: "media", present: true, rank: "media", duration: "media" },
    "media.playback.changed": { kind: "media", group: "media", present: true, rank: "media", duration: "media" },
    "media.metadata.updated": { kind: "media", group: "media", present: false, rank: "media", duration: "media" },
    "media.position.updated": { kind: "media", group: "", present: false, rank: "informational", duration: "informational" },
    "media.player.appeared": { kind: "service", group: "", present: false, rank: "informational", duration: "informational" },
    "media.player.disappeared": { kind: "service", group: "", present: false, rank: "informational", duration: "informational" },

    "audio.volume.changed": { kind: "volume", group: "volume", present: true, rank: "volume", duration: "volume" },
    "audio.mute.changed": { kind: "volume", group: "volume", present: true, rank: "volume", duration: "volume" },

    "notification.received": { kind: "notification", group: "", present: true, rank: "notificationNormal", duration: "notificationNormal" },
    "notification.updated": { kind: "notification", group: "", present: true, rank: "notificationNormal", duration: "notificationNormal" },
    "notification.closed": { kind: "notification", group: "", present: false, rank: "notificationNormal", duration: "notificationNormal" },

    "system.service.available": { kind: "service", group: "", present: false, rank: "informational", duration: "informational" },
    "system.service.unavailable": { kind: "service", group: "", present: false, rank: "informational", duration: "informational" },
    "system.service.failed": { kind: "system", group: "", present: true, rank: "notificationImportant", duration: "system" },

    "device.connected": { kind: "system", group: "", present: true, rank: "notificationNormal", duration: "system" },
    "device.disconnected": { kind: "system", group: "", present: true, rank: "notificationNormal", duration: "system" },
    "system.task.completed": { kind: "system", group: "", present: true, rank: "informational", duration: "informational" },
    "system.task.failed": { kind: "system", group: "", present: true, rank: "notificationImportant", duration: "system" },

    "session.locked": { kind: "service", group: "", present: false, rank: "critical", duration: "informational" },
    "session.unlocked": { kind: "service", group: "", present: false, rank: "critical", duration: "informational" },

    // Fase 03: conectividade, energia e atividade. Alterações de sinal e
    // progresso atualizam o estado sem ocupar a cápsula.
    "network.connected": { kind: "connectivity", group: "network", present: true, rank: "notificationNormal", duration: "system", context: "conectividade" },
    "network.disconnected": { kind: "connectivity", group: "network", present: true, rank: "notificationImportant", duration: "system", context: "conectividade" },
    "network.state.changed": { kind: "connectivity", group: "network-state", present: false, rank: "informational", duration: "informational", context: "conectividade" },
    "network.signal.changed": { kind: "connectivity", group: "network-signal", present: false, rank: "informational", duration: "informational", context: "conectividade" },
    "bluetooth.connected": { kind: "connectivity", group: "", present: true, rank: "notificationNormal", duration: "system", context: "conectividade" },
    "bluetooth.disconnected": { kind: "connectivity", group: "", present: true, rank: "notificationNormal", duration: "system", context: "conectividade" },
    "battery.low": { kind: "system", group: "battery", present: true, rank: "notificationImportant", duration: "system", context: "sistema" },
    "battery.critical": { kind: "system", group: "battery", present: true, rank: "critical", duration: "notificationCritical", context: "sistema" },
    "battery.charging": { kind: "system", group: "battery", present: false, rank: "informational", duration: "informational", context: "sistema" },
    "battery.changed": { kind: "system", group: "battery", present: false, rank: "informational", duration: "informational", context: "sistema" },
    "power.profile.changed": { kind: "system", group: "power-profile", present: false, rank: "informational", duration: "informational", context: "sistema" },
    "security.alert": { kind: "system", group: "", present: true, rank: "critical", duration: "notificationCritical", context: "atividade" },
    "operation.failed": { kind: "system", group: "", present: true, rank: "notificationImportant", duration: "system", context: "atividade" },
    "job.progress": { kind: "activity", group: "job", present: false, rank: "informational", duration: "informational", context: "atividade" },
    "job.completed": { kind: "activity", group: "job", present: true, rank: "informational", duration: "informational", context: "atividade" },
    "job.failed": { kind: "activity", group: "job", present: true, rank: "notificationImportant", duration: "system", context: "atividade" },
    "download.progress": { kind: "activity", group: "download", present: false, rank: "informational", duration: "informational", context: "atividade" },
    "benchmark.progress": { kind: "activity", group: "benchmark", present: false, rank: "informational", duration: "informational", context: "atividade" }
};

// Classes de prioridade da Fase 03. P0 é a mais alta.
var PRIORITY_CLASSES = {
    P0: { label: "Crítica", order: 0 },
    P1: { label: "Alta", order: 1 },
    P2: { label: "Normal", order: 2 },
    P3: { label: "Baixa", order: 3 }
};

var CONTEXT_BY_KIND = {
    media: "midia",
    volume: "sistema",
    notification: "atividade",
    connectivity: "conectividade",
    activity: "atividade",
    system: "atividade",
    service: "atividade"
};

// Tempo de espera a partir do qual um evento da fila recebe prioridade
// adicional na escolha do próximo evento, para evitar starvation.
var STARVATION_MS = 8000;
var ACTIVITY_LIMIT = 60;
var GROUP_LIMIT = 20;

var LEGACY_PRIORITY = { LOW: "informational", NORMAL: "notificationNormal", HIGH: "notificationImportant", CRITICAL: "critical" };

function configure(overrides) {
    policy = JSON.parse(JSON.stringify(DEFAULT_POLICY));
    if (!overrides)
        return snapshot();
    for (var key in overrides) {
        if (!policy.hasOwnProperty(key))
            continue;
        if (typeof policy[key] === "object" && policy[key] !== null && typeof overrides[key] === "object") {
            for (var inner in overrides[key])
                policy[key][inner] = overrides[key][inner];
        } else {
            policy[key] = overrides[key];
        }
    }
    return snapshot();
}

function snapshot() {
    return JSON.parse(JSON.stringify(policy));
}

function canonicalType(type) {
    var name = String(type || "");
    return LEGACY_TYPES.hasOwnProperty(name) ? LEGACY_TYPES[name] : name;
}

function knownType(type) {
    var name = String(type || "");
    if (name === "media.playback.started" || name === "media.playback.paused"
            || name === "media.playback.resumed" || name === "media.playback.stopped")
        return true;
    return TYPES.hasOwnProperty(canonicalType(name));
}

function definition(type) {
    var name = String(type || "");
    if (name === "media.playback.started" || name === "media.playback.paused"
            || name === "media.playback.resumed" || name === "media.playback.stopped")
        return TYPES["media.playback.changed"];
    return TYPES[canonicalType(name)] || null;
}

function rankOf(rankName) {
    return policy.ranks.hasOwnProperty(rankName) ? policy.ranks[rankName] : policy.ranks.notificationNormal;
}

function notificationRank(payload) {
    var urgency = Number(payload && payload.urgency);
    if (urgency === 2)
        return "notificationImportant";
    if (urgency === 0)
        return "informational";
    return "notificationNormal";
}

// Prioridade explícita em texto da Fase 01 continua aceita.
function resolveRank(type, payload, requested) {
    if (requested !== undefined && requested !== null && requested !== "") {
        var key = String(requested);
        if (LEGACY_PRIORITY.hasOwnProperty(key.toUpperCase()))
            return rankOf(LEGACY_PRIORITY[key.toUpperCase()]);
        if (policy.ranks.hasOwnProperty(key))
            return rankOf(key);
    }
    var def = definition(type);
    if (!def)
        return rankOf("informational");
    if (def.kind === "notification" && def.present)
        return rankOf(notificationRank(payload));
    if (def.kind === "system" && payload && payload.priority === "CRITICAL")
        return rankOf("critical");
    return rankOf(def.rank);
}

// Classe P0–P3 derivada da prioridade resolvida pela política central.
// Um provider pode pedir uma classe, mas ela não ultrapassa o limite do tipo.
function priorityClass(type, payload, rank) {
    var def = definition(type);
    var derived;
    if (rank >= policy.ranks.critical)
        derived = "P0";
    else if (def && def.kind === "volume")
        derived = "P2";
    else if (rank >= policy.ranks.notificationImportant)
        derived = "P1";
    else if (rank >= policy.ranks.media)
        derived = "P2";
    else
        derived = "P3";
    if (def && (def.kind === "notification") && def.present && Number(payload && payload.urgency) === 2 && derived !== "P0")
        derived = "P1";
    if (type === "battery.low" && payload && Number(payload.percentage) <= 5)
        derived = "P0";
    if (type === "media.position.updated" || type === "job.progress" || type === "download.progress"
            || type === "benchmark.progress" || type === "network.signal.changed" || type === "battery.changed")
        derived = "P3";
    return derived;
}

// Limita a classe pedida pelo provider à classe permitida para o tipo.
// A classe pedida pode reduzir a prioridade, mas não pode elevá-la acima
// do limite definido pela política, exceto quando o pedido usa os nomes
// legados da simulação.
function limitRequestedClass(type, payload, requestedClass, rank) {
    var allowed = priorityClass(type, payload, rank);
    if (!requestedClass || !PRIORITY_CLASSES.hasOwnProperty(String(requestedClass)))
        return allowed;
    var requested = String(requestedClass);
    return PRIORITY_CLASSES[requested].order >= PRIORITY_CLASSES[allowed].order ? requested : allowed;
}

function presentationContext(type, kind) {
    var def = definition(type);
    if (def && def.context)
        return def.context;
    return CONTEXT_BY_KIND[kind] || "inicio";
}

function dedupeKey(type, payload, groupKey, input) {
    if (input && input.dedupeKey)
        return String(input.dedupeKey);
    if (payload && payload.dedupeKey)
        return String(payload.dedupeKey);
    if (groupKey)
        return String(type).split(".")[0] + ":" + groupKey;
    if (payload && payload.notificationId !== undefined && payload.notificationId !== null)
        return "notification:" + payload.notificationId;
    if (String(type).indexOf("system.service.") === 0 && payload && payload.service)
        return "service:" + type + ":" + payload.service;
    return "";
}

// Chave de agrupamento de notificações semelhantes: mesma origem e mesmo título.
function similarityKey(type, payload, kind) {
    if (kind !== "notification")
        return "";
    var source = String((payload && (payload.source || payload.app_name)) || "");
    var title = String((payload && payload.title) || "");
    if (!source && !title)
        return "";
    return "similar:" + source.toLowerCase() + "|" + title.toLowerCase();
}

function priorityLabel(rank) {
    if (rank >= policy.ranks.critical)
        return "CRITICAL";
    if (rank >= policy.ranks.notificationImportant)
        return "HIGH";
    if (rank >= policy.ranks.media)
        return "NORMAL";
    return "LOW";
}

function resolveDuration(type, payload, requested) {
    var duration = Number(requested);
    if (isFinite(duration) && duration > 0)
        return duration;
    var def = definition(type);
    if (!def)
        return policy.durations.informational;
    if (def.kind === "notification" && def.present) {
        var urgency = Number(payload && payload.urgency);
        if (urgency === 2)
            return policy.durations.notificationCritical;
        if (notificationRank(payload) === "notificationImportant")
            return policy.durations.notificationImportant;
        var timeout = Number(payload && payload.timeout);
        if (isFinite(timeout) && timeout > 0)
            return Math.max(1500, Math.min(10000, timeout));
    }
    return policy.durations[def.duration] || policy.durations.informational;
}

function sanitizeText(value, limit) {
    if (value === undefined || value === null)
        return "";
    if (typeof value === "object")
        return "";
    var text = String(value);
    text = text.replace(/<[^>]*>/g, "");
    text = text.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&").replace(/&quot;/g, "\"").replace(/&#39;/g, "'");
    text = text.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "");
    text = text.replace(/\s+/g, " ").trim();
    var max = limit || policy.textLimit;
    if (text.length > max)
        text = text.slice(0, max - 1) + "…";
    return text;
}

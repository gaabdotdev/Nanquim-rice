.pragma library

// Modelo temporário de eventos simulados da Etapa 01.
// Não consulta Spotify, PipeWire, NetworkManager nem outros serviços reais.

var PRIORITIES = { LOW: 0, NORMAL: 1, HIGH: 2, CRITICAL: 3 };

var TYPES = {
    "volume.changed": { kind: "volume", priority: "NORMAL", duration: 2200, coalesce: "volume" },
    "volume.muted": { kind: "volume", priority: "NORMAL", duration: 2200, coalesce: "volume" },
    "notification.received": { kind: "notification", priority: "NORMAL", duration: 4200, coalesce: "" },
    "media.track.changed": { kind: "media", priority: "LOW", duration: 3500, coalesce: "media" },
    "media.playback.changed": { kind: "media", priority: "LOW", duration: 3000, coalesce: "media" },
    "device.connected": { kind: "system", priority: "NORMAL", duration: 3200, coalesce: "" },
    "device.disconnected": { kind: "system", priority: "NORMAL", duration: 3200, coalesce: "" },
    "system.task.completed": { kind: "system", priority: "LOW", duration: 3000, coalesce: "" },
    "system.task.failed": { kind: "system", priority: "HIGH", duration: 4500, coalesce: "" }
};

var FIXTURES = {
    "volume": {
        type: "volume.changed",
        payload: { volume: 42, muted: false, label: "Volume" }
    },
    "volume-muted": {
        type: "volume.muted",
        payload: { volume: 42, muted: true, label: "Volume" }
    },
    "notification": {
        type: "notification.received",
        payload: {
            title: "Backup concluído",
            body: "A cópia de segurança terminou sem erros.",
            source: "RICE"
        }
    },
    "media": {
        type: "media.track.changed",
        payload: {
            title: "Faixa de demonstração",
            artist: "Artista simulado",
            playing: true
        }
    },
    "device": {
        type: "device.connected",
        payload: {
            title: "Dispositivo conectado",
            body: "Fone de ouvido disponível",
            source: "Sistema"
        }
    },
    "task-completed": {
        type: "system.task.completed",
        payload: {
            title: "Tarefa concluída",
            body: "A verificação simulada terminou.",
            source: "Sistema"
        }
    },
    "task-failed": {
        type: "system.task.failed",
        payload: {
            title: "Tarefa interrompida",
            body: "A verificação simulada não terminou.",
            source: "Sistema"
        }
    }
};

function priorityRank(priority) {
    var key = String(priority || "NORMAL").toUpperCase();
    return PRIORITIES.hasOwnProperty(key) ? PRIORITIES[key] : PRIORITIES.NORMAL;
}

function knownType(type) {
    return TYPES.hasOwnProperty(type);
}

function createStore() {
    return {
        sequence: 0,
        active: null,
        queue: [],
        history: [],
        coalescedCount: 0,
        receivedCount: 0,
        cancelledCount: 0,
        expiredCount: 0
    };
}

function cloneEvent(event) {
    if (!event)
        return null;
    var copy = {};
    for (var key in event)
        copy[key] = event[key];
    var payload = {};
    for (var field in (event.payload || {}))
        payload[field] = event.payload[field];
    copy.payload = payload;
    return copy;
}

function buildEvent(store, type, payload, options, now) {
    options = options || {};
    var definition = TYPES[type];
    if (!definition)
        return null;
    store.sequence += 1;
    var priority = options.priority ? String(options.priority).toUpperCase() : definition.priority;
    if (!PRIORITIES.hasOwnProperty(priority))
        priority = definition.priority;
    var duration = Number(options.duration);
    if (!isFinite(duration) || duration <= 0)
        duration = definition.duration;
    var body = {};
    var source = payload || {};
    for (var key in source)
        body[key] = source[key];
    body.mock = true;
    return {
        id: options.id || ("island-event-" + store.sequence),
        type: type,
        kind: definition.kind,
        timestamp: new Date(now).toISOString(),
        priority: priority,
        payload: body,
        duration: duration,
        state: "pending",
        coalesce: definition.coalesce,
        updates: 1,
        expiresAt: now + duration
    };
}

function remember(store, event) {
    store.history.unshift(cloneEvent(event));
    if (store.history.length > 30)
        store.history = store.history.slice(0, 30);
}

function sortQueue(queue) {
    queue.sort(function (a, b) {
        var diff = priorityRank(b.priority) - priorityRank(a.priority);
        if (diff !== 0)
            return diff;
        return String(a.timestamp).localeCompare(String(b.timestamp));
    });
}

function activate(store, event, now) {
    event.state = "active";
    event.expiresAt = now + event.duration;
    store.active = event;
}

function promote(store, now) {
    if (store.queue.length === 0) {
        store.active = null;
        return null;
    }
    sortQueue(store.queue);
    var next = store.queue.shift();
    activate(store, next, now);
    return next;
}

// Recebe um evento. Eventos do mesmo grupo de coalescência atualizam o evento
// ativo. Eventos de prioridade inferior aguardam na fila.
function receive(store, type, payload, options, now) {
    var event = buildEvent(store, type, payload, options, now);
    if (!event)
        return { accepted: false, reason: "unknown-type", active: cloneEvent(store.active) };

    store.receivedCount += 1;

    if (store.active && event.coalesce !== "" && store.active.coalesce === event.coalesce) {
        var active = store.active;
        active.payload = event.payload;
        active.type = event.type;
        active.kind = event.kind;
        active.timestamp = event.timestamp;
        active.priority = priorityRank(event.priority) > priorityRank(active.priority) ? event.priority : active.priority;
        active.duration = event.duration;
        active.expiresAt = now + event.duration;
        active.updates += 1;
        active.state = "active";
        store.coalescedCount += 1;
        remember(store, active);
        return { accepted: true, reason: "coalesced", active: cloneEvent(active), presentationChanged: false };
    }

    if (!store.active) {
        activate(store, event, now);
        remember(store, event);
        return { accepted: true, reason: "activated", active: cloneEvent(event), presentationChanged: true };
    }

    if (event.coalesce !== "") {
        for (var i = 0; i < store.queue.length; i++) {
            var queued = store.queue[i];
            if (queued.coalesce === event.coalesce) {
                queued.payload = event.payload;
                queued.type = event.type;
                queued.timestamp = event.timestamp;
                queued.duration = event.duration;
                queued.updates += 1;
                store.coalescedCount += 1;
                return { accepted: true, reason: "coalesced-queued", active: cloneEvent(store.active), presentationChanged: false };
            }
        }
    }

    if (priorityRank(event.priority) >= priorityRank(store.active.priority)) {
        var previous = store.active;
        previous.state = "queued";
        store.queue.push(previous);
        sortQueue(store.queue);
        activate(store, event, now);
        remember(store, event);
        return { accepted: true, reason: "preempted", active: cloneEvent(event), presentationChanged: true };
    }

    event.state = "queued";
    store.queue.push(event);
    sortQueue(store.queue);
    remember(store, event);
    return { accepted: true, reason: "queued", active: cloneEvent(store.active), presentationChanged: false };
}

function expire(store, now) {
    if (!store.active)
        return { changed: false, active: null };
    if (now < store.active.expiresAt)
        return { changed: false, active: cloneEvent(store.active) };
    store.active.state = "expired";
    store.expiredCount += 1;
    remember(store, store.active);
    var next = promote(store, now);
    return { changed: true, active: cloneEvent(next) };
}

function cancel(store, id, now) {
    if (store.active && (!id || store.active.id === id)) {
        store.active.state = "cancelled";
        store.cancelledCount += 1;
        remember(store, store.active);
        var next = promote(store, now);
        return { changed: true, active: cloneEvent(next) };
    }
    for (var i = 0; i < store.queue.length; i++) {
        if (store.queue[i].id === id) {
            store.queue[i].state = "cancelled";
            store.cancelledCount += 1;
            remember(store, store.queue[i]);
            store.queue.splice(i, 1);
            return { changed: true, active: cloneEvent(store.active) };
        }
    }
    return { changed: false, active: cloneEvent(store.active) };
}

function extend(store, now) {
    if (store.active)
        store.active.expiresAt = now + store.active.duration;
}

function clear(store) {
    store.active = null;
    store.queue = [];
    store.history = [];
    store.coalescedCount = 0;
    store.receivedCount = 0;
    store.cancelledCount = 0;
    store.expiredCount = 0;
}

function fixture(name) {
    return FIXTURES[name] || null;
}

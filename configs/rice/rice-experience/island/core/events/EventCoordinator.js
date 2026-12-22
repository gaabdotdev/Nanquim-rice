.pragma library
.import "../policies/EventPolicy.js" as Policy

// Coordenador de eventos da ilha. Recebe eventos normalizados, reais ou
// simulados, e decide qual conteúdo ocupa a cápsula.

function createStore() {
    return {
        sequence: 0,
        active: null,
        queue: [],
        history: [],
        seenIds: [],
        receivedCount: 0,
        coalescedCount: 0,
        cancelledCount: 0,
        expiredCount: 0,
        discardedCount: 0,
        staleCount: 0,
        duplicateCount: 0,
        hiddenCount: 0,
        groupedCount: 0,
        deduplicatedCount: 0,
        agedPromotions: 0,
        // Evento de mídia que estava visível e foi interrompido por outro evento.
        suspendedMedia: null,
        // Registro da área Atividade, limitado e sem conteúdo ocultado por privacidade.
        activity: [],
        groups: {}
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

function remember(store, event) {
    var copy = cloneEvent(event);
    if (copy.kind === "notification") {
        // O histórico não guarda o conteúdo das notificações.
        copy.payload = { urgency: copy.payload.urgency, notificationId: copy.payload.notificationId, redacted: true };
    }
    store.history.unshift(copy);
    var limit = Policy.snapshot().historyLimit;
    if (store.history.length > limit)
        store.history = store.history.slice(0, limit);
}

function rememberId(store, id) {
    if (!id)
        return;
    store.seenIds.push(String(id));
    if (store.seenIds.length > 500)
        store.seenIds = store.seenIds.slice(store.seenIds.length - 500);
}

function normalizePlayback(type, payload) {
    if (type === "media.playback.started" || type === "media.playback.resumed")
        return { type: "media.playback.changed", playing: true, status: "playing" };
    if (type === "media.playback.paused")
        return { type: "media.playback.changed", playing: false, status: "paused" };
    if (type === "media.playback.stopped")
        return { type: "media.playback.changed", playing: false, status: "stopped" };
    return { type: Policy.canonicalType(type) };
}

function sanitizePayload(kind, payload) {
    var body = {};
    for (var key in payload)
        body[key] = payload[key];
    var fields = ["title", "body", "summary", "source", "artist", "album", "app_name", "label"];
    for (var i = 0; i < fields.length; i++) {
        if (body[fields[i]] !== undefined && body[fields[i]] !== null)
            body[fields[i]] = Policy.sanitizeText(body[fields[i]], kind === "notification" ? 180 : 240);
    }
    if (kind === "notification") {
        if (!body.title && body.summary)
            body.title = body.summary;
        if (!body.source && body.app_name)
            body.source = body.app_name;
        if (!body.title)
            body.title = "Notificação";
    }
    if (kind === "media" && !body.title)
        body.title = "Faixa sem título";
    return body;
}

var SERVICE_NAMES = {
    dbus: "Barramento D-Bus",
    notifications: "Notificações",
    "system-bus": "Barramento do sistema",
    media: "Mídia",
    audio: "Áudio",
    simulation: "Modo de simulação"
};

function eventTitle(type, payload) {
    if (type === "system.service.available" || type === "system.service.unavailable" || type === "system.service.failed") {
        var service = String(payload.service || "");
        var name = SERVICE_NAMES[service] || service || "Serviço";
        if (type === "system.service.available")
            return name + " disponível";
        if (type === "system.service.unavailable")
            return name + " indisponível";
        return "Falha em " + name;
    }
    if (type === "media.player.appeared")
        return "Player de mídia disponível";
    if (type === "media.player.disappeared")
        return "Player de mídia desconectado";
    if (type === "media.position.updated")
        return "Progresso da reprodução";
    if (type === "media.metadata.updated")
        return "Informações da faixa atualizadas";
    if (type === "session.locked")
        return "Sessão bloqueada";
    if (type === "session.unlocked")
        return "Sessão desbloqueada";
    return type;
}

function buildEvent(store, input, now) {
    var rawType = String(input.type || input.name || "");
    if (!Policy.knownType(rawType))
        return null;
    var playback = normalizePlayback(rawType, input.payload || {});
    var type = playback.type;
    var def = Policy.definition(type);
    var payload = {};
    var source = input.payload || {};
    for (var key in source)
        payload[key] = source[key];
    if (playback.playing !== undefined && payload.playing === undefined)
        payload.playing = playback.playing;
    if (playback.status && payload.status === undefined)
        payload.status = playback.status;
    payload = sanitizePayload(def.kind, payload);
    if (String(input.origin || "") === "mock")
        payload.mock = true;

    store.sequence += 1;
    var rank = Policy.resolveRank(type, payload, input.priority);
    var duration = Policy.resolveDuration(type, payload, input.duration);
    var group = input.groupKey !== undefined ? String(input.groupKey) : def.group;
    if (def.kind === "notification" && group === "" && payload.notificationId !== undefined && payload.notificationId !== null)
        group = "notification:" + payload.notificationId;
    // Progresso de uma mesma tarefa ou download é coalescido.
    if (group === "job" || group === "download" || group === "benchmark") {
        var activityId = payload.jobId || payload.job_id || payload.downloadId || payload.id || payload.name || "current";
        group = group + ":" + activityId;
    }

    var timestamp = input.timestamp;
    var timestampMs = now;
    if (typeof timestamp === "string" && timestamp) {
        var parsed = Date.parse(timestamp);
        if (isFinite(parsed))
            timestampMs = parsed;
    } else if (typeof timestamp === "number" && isFinite(timestamp)) {
        timestampMs = timestamp;
    }

    var context = input.context && ["inicio", "conectividade", "midia", "sistema", "atividade"].indexOf(String(input.context)) >= 0
        ? String(input.context)
        : Policy.presentationContext(type, def.kind);
    var actions = Array.isArray(input.actions) ? input.actions.filter(function (item) { return typeof item === "string"; }).slice(0, 8) : [];
    var capabilities = Array.isArray(input.capabilities) ? input.capabilities.filter(function (item) { return typeof item === "string"; }).slice(0, 8) : [];

    return {
        id: input.id ? String(input.id) : ("island-event-" + store.sequence),
        type: type,
        originalType: rawType,
        kind: def.kind,
        origin: String(input.origin || input.source || (payload.mock ? "mock" : "system")),
        timestamp: new Date(timestampMs).toISOString(),
        timestampMs: timestampMs,
        priority: Policy.priorityLabel(rank),
        priorityRank: rank,
        priorityClass: Policy.limitRequestedClass(type, payload, input.priorityClass, rank),
        title: Policy.sanitizeText(payload.title || payload.summary || payload.label || eventTitle(type, payload), 160),
        content: Policy.sanitizeText(payload.body || payload.detail || "", 240),
        context: context,
        dedupeKey: Policy.dedupeKey(type, payload, group, input),
        similarityKey: Policy.similarityKey(type, payload, def.kind),
        actions: actions,
        capabilities: capabilities,
        groupCount: 1,
        payload: payload,
        duration: duration,
        expiresAt: now + duration,
        groupKey: group,
        coalesce: group,
        correlationId: input.correlationId || input.correlation_id || null,
        state: "pending",
        presentationState: "pending",
        present: def.present !== false && input.present !== false,
        updates: 1,
        receivedAt: now
    };
}

function sortQueue(queue) {
    queue.sort(function (a, b) {
        var diff = b.priorityRank - a.priorityRank;
        if (diff !== 0)
            return diff;
        return a.receivedAt - b.receivedAt;
    });
}

function enforceQueueLimit(store) {
    var limit = Policy.snapshot().queueLimit;
    sortQueue(store.queue);
    while (store.queue.length > limit) {
        var dropped = store.queue.pop();
        dropped.state = "discarded";
        dropped.presentationState = "discarded";
        store.discardedCount += 1;
        remember(store, dropped);
        recordActivity(store, dropped, "discarded");
    }
}

function dropExpiredQueued(store, now) {
    var kept = [];
    for (var i = 0; i < store.queue.length; i++) {
        var item = store.queue[i];
        if (item.expiresAt <= now) {
            item.state = "expired";
            item.presentationState = "expired";
            store.expiredCount += 1;
            remember(store, item);
        } else {
            kept.push(item);
        }
    }
    store.queue = kept;
}

function activate(store, event) {
    event.state = "active";
    event.presentationState = "visible";
    store.active = event;
}

function sameGroup(a, b) {
    return a && b && a.groupKey !== "" && a.groupKey === b.groupKey;
}

function updateInPlace(target, event, now, refreshExpiry) {
    target.payload = event.payload;
    target.type = event.type;
    target.originalType = event.originalType;
    target.kind = event.kind;
    target.timestamp = event.timestamp;
    target.timestampMs = event.timestampMs;
    target.origin = event.origin;
    target.priorityRank = Math.max(target.priorityRank, event.priorityRank);
    target.priority = Policy.priorityLabel(target.priorityRank);
    target.duration = event.duration;
    target.correlationId = event.correlationId || target.correlationId;
    target.updates += 1;
    if (refreshExpiry)
        target.expiresAt = now + event.duration;
}

// Escolhe o próximo evento pela prioridade. Um evento que aguardou mais que
// o limite de starvation passa à frente de eventos de prioridade imediatamente
// superior, para que eventos menos prioritários também sejam apresentados.
function selectionRank(item, now) {
    var waited = now - item.receivedAt;
    if (waited < Policy.STARVATION_MS)
        return item.priorityRank;
    var steps = Math.floor(waited / Policy.STARVATION_MS);
    return item.priorityRank + steps * 10;
}

function chooseNextIndex(store, now) {
    var best = 0;
    var bestRank = selectionRank(store.queue[0], now);
    for (var i = 1; i < store.queue.length; i++) {
        var rank = selectionRank(store.queue[i], now);
        if (rank > bestRank || (rank === bestRank && store.queue[i].receivedAt < store.queue[best].receivedAt)) {
            best = i;
            bestRank = rank;
        }
    }
    return best;
}

function promote(store, now) {
    dropExpiredQueued(store, now);
    if (store.queue.length === 0) {
        store.active = null;
        return null;
    }
    sortQueue(store.queue);
    var index = chooseNextIndex(store, now);
    if (index !== 0)
        store.agedPromotions += 1;
    var next = store.queue.splice(index, 1)[0];
    // A expiração original é mantida: um evento que aguardou na fila não
    // ganha uma nova janela completa de exibição.
    activate(store, next);
    return next;
}

function result(store, accepted, reason, presentationChanged, extra) {
    var body = {
        accepted: accepted,
        reason: reason,
        active: cloneEvent(store.active),
        presentationChanged: presentationChanged === true,
        event: null
    };
    if (extra) {
        for (var key in extra)
            body[key] = extra[key];
    }
    return body;
}

function findQueuedNotification(store, notificationId) {
    for (var i = 0; i < store.queue.length; i++) {
        var item = store.queue[i];
        if (item.kind === "notification" && String(item.payload.notificationId) === String(notificationId))
            return i;
    }
    return -1;
}

function closeNotification(store, notificationId, now) {
    if (notificationId === undefined || notificationId === null)
        return result(store, true, "closed-unknown", false);
    if (store.active && store.active.kind === "notification"
            && String(store.active.payload.notificationId) === String(notificationId)) {
        store.active.state = "cancelled";
        store.active.presentationState = "closed";
        store.cancelledCount += 1;
        remember(store, store.active);
        promote(store, now);
        return result(store, true, "closed", true);
    }
    var index = findQueuedNotification(store, notificationId);
    if (index >= 0) {
        var queued = store.queue.splice(index, 1)[0];
        queued.state = "cancelled";
        queued.presentationState = "closed";
        store.cancelledCount += 1;
        remember(store, queued);
        return result(store, true, "closed-queued", false);
    }
    return result(store, true, "closed-unknown", false);
}

function recordActivity(store, event, status) {
    if (!store.activity)
        store.activity = [];
    var entry = {
        id: event.id,
        type: event.type,
        kind: event.kind,
        origin: event.origin,
        priorityClass: event.priorityClass,
        timestamp: event.timestamp,
        title: event.title,
        content: event.content,
        context: event.context,
        status: status,
        count: event.groupCount || 1,
        notificationId: event.payload ? event.payload.notificationId : undefined,
        mock: !!(event.payload && event.payload.mock)
    };
    if (event.kind === "notification" && status === "suppressed") {
        entry.title = "Notificação oculta";
        entry.content = "";
    }
    for (var i = 0; i < store.activity.length; i++) {
        var current = store.activity[i];
        var same = current.id === entry.id;
        if (!same && event.similarityKey && current.similarityKey === event.similarityKey && current.kind === "notification" && status !== "suppressed" && current.status !== "suppressed") {
            same = true;
            entry.count = (current.count || 1) + 1;
        }
        if (!same && event.dedupeKey && current.dedupeKey === event.dedupeKey && current.type === entry.type)
            same = true;
        if (same) {
            entry.count = Math.max(entry.count, (current.count || 1));
            entry.dedupeKey = event.dedupeKey;
            store.activity.splice(i, 1);
            break;
        }
    }
    entry.dedupeKey = event.dedupeKey;
    entry.similarityKey = event.similarityKey;
    // Atualizações frequentes de progresso substituem a entrada anterior da mesma chave.
    store.activity.unshift(entry);
    if (store.activity.length > Policy.ACTIVITY_LIMIT)
        store.activity = store.activity.slice(0, Policy.ACTIVITY_LIMIT);
}

function findByDedupe(store, event) {
    if (!event.dedupeKey)
        return null;
    if (store.active && store.active.dedupeKey === event.dedupeKey && store.active.type === event.type && store.active.id !== event.id)
        return { where: "active", item: store.active };
    for (var i = 0; i < store.queue.length; i++) {
        if (store.queue[i].dedupeKey === event.dedupeKey && store.queue[i].type === event.type && store.queue[i].id !== event.id)
            return { where: "queued", item: store.queue[i], index: i };
    }
    return null;
}

function findSimilar(store, event) {
    if (!event.similarityKey || event.kind !== "notification")
        return null;
    if (store.active && store.active.similarityKey === event.similarityKey && !sameGroup(store.active, event))
        return store.active;
    for (var i = 0; i < store.queue.length; i++) {
        if (store.queue[i].similarityKey === event.similarityKey && !sameGroup(store.queue[i], event))
            return store.queue[i];
    }
    return null;
}

// Descreve um evento recebido para a navegação contextual, sem alterar o armazenamento.
function normalizedPreview(input) {
    input = input || {};
    var rawType = String(input.type || input.name || "");
    if (!Policy.knownType(rawType))
        return null;
    var type = normalizePlayback(rawType, input.payload || {}).type;
    var def = Policy.definition(type);
    var payload = input.payload || {};
    var rank = Policy.resolveRank(type, payload, input.priority);
    var context = input.context && ["inicio", "conectividade", "midia", "sistema", "atividade"].indexOf(String(input.context)) >= 0
        ? String(input.context)
        : Policy.presentationContext(type, def.kind);
    return {
        id: input.id ? String(input.id) : "",
        type: type,
        originalType: rawType,
        kind: def.kind,
        priorityClass: Policy.limitRequestedClass(type, payload, input.priorityClass, rank),
        context: context,
        title: Policy.sanitizeText(payload.title || payload.summary || type, 160),
        suppressed: input.suppressed === true || payload.suppressed === true,
        present: def.present !== false && input.present !== false
    };
}

function receive(store, input, now) {
    input = input || {};
    if (typeof input === "string")
        input = { type: input };
    var type = String(input.type || input.name || "");

    if (input.id && store.seenIds.indexOf(String(input.id)) >= 0) {
        store.duplicateCount += 1;
        return result(store, false, "duplicate", false);
    }

    var event = buildEvent(store, input, now);
    if (!event)
        return result(store, false, "unknown-type", false);

    rememberId(store, input.id);
    store.receivedCount += 1;

    var maxAge = Policy.snapshot().maxAgeMs;
    if (now - event.timestampMs > maxAge && input.timestamp !== undefined) {
        event.state = "discarded";
        event.presentationState = "stale";
        store.staleCount += 1;
        remember(store, event);
        return result(store, false, "stale", false);
    }

    if (event.type === "notification.closed")
        return closeNotification(store, event.payload.notificationId !== undefined ? event.payload.notificationId : event.payload.id, now);

    if (input.suppressed === true || event.payload.suppressed === true) {
        event.state = "suppressed";
        event.presentationState = "suppressed";
        store.hiddenCount += 1;
        remember(store, event);
        recordActivity(store, event, "suppressed");
        return result(store, true, "suppressed", false);
    }

    if (!event.present) {
        event.state = "observed";
        event.presentationState = "not-presented";
        recordActivity(store, event, "observed");
        return result(store, true, "observed", false, { event: cloneEvent(event) });
    }

    var duplicate = findByDedupe(store, event);
    if (duplicate && !(event.type === "notification.updated")) {
        updateInPlace(duplicate.item, event, now, duplicate.where === "active");
        duplicate.item.dedupeKey = event.dedupeKey;
        store.deduplicatedCount += 1;
        store.coalescedCount += 1;
        recordActivity(store, duplicate.item, duplicate.where === "active" ? "active" : "queued");
        return result(store, true, duplicate.where === "active" ? "deduplicated" : "deduplicated-queued", false);
    }

    // Notificações semelhantes permanecem individualmente na fila da cápsula,
    // para respeitar o limite e a ordem existentes. O agrupamento aparece no
    // registro da área Atividade.
    if (event.similarityKey && event.type === "notification.received") {
        var group = store.groups[event.similarityKey];
        if (group && now - group.updatedAt < 60000) {
            group.count += 1;
            group.updatedAt = now;
            event.groupCount = group.count;
            store.groupedCount += 1;
        } else {
            store.groups[event.similarityKey] = { count: 1, updatedAt: now };
        }
        var keys = Object.keys(store.groups);
        if (keys.length > 100)
            delete store.groups[keys[0]];
    }

    // Atualização de notificação existente.
    if (event.type === "notification.updated" || (event.kind === "notification" && event.payload.replaces === true)) {
        if (store.active && sameGroup(store.active, event)) {
            updateInPlace(store.active, event, now, true);
            store.coalescedCount += 1;
            remember(store, store.active);
            return result(store, true, "updated", false);
        }
        for (var q = 0; q < store.queue.length; q++) {
            if (sameGroup(store.queue[q], event)) {
                updateInPlace(store.queue[q], event, now, false);
                store.coalescedCount += 1;
                return result(store, true, "updated-queued", false);
            }
        }
    }

    if (store.active && sameGroup(store.active, event)) {
        updateInPlace(store.active, event, now, true);
        store.active.state = "active";
        store.coalescedCount += 1;
        remember(store, store.active);
        return result(store, true, "coalesced", false);
    }

    if (!store.active) {
        activate(store, event);
        remember(store, event);
        recordActivity(store, event, "active");
        return result(store, true, "activated", true);
    }

    if (event.groupKey !== "") {
        for (var i = 0; i < store.queue.length; i++) {
            if (sameGroup(store.queue[i], event)) {
                updateInPlace(store.queue[i], event, now, false);
                store.coalescedCount += 1;
                return result(store, true, "coalesced-queued", false);
            }
        }
    }

    if (event.priorityRank >= store.active.priorityRank) {
        var previous = store.active;
        previous.state = "queued";
        previous.presentationState = "queued";
        if (previous.kind === "media")
            store.suspendedMedia = previous.id;
        store.queue.push(previous);
        enforceQueueLimit(store);
        activate(store, event);
        remember(store, event);
        recordActivity(store, event, "active");
        return result(store, true, "preempted", true);
    }

    event.state = "queued";
    event.presentationState = "queued";
    store.queue.push(event);
    enforceQueueLimit(store);
    remember(store, event);
    var stillQueued = store.queue.indexOf(event) >= 0;
    recordActivity(store, event, stillQueued ? "queued" : "discarded");
    return result(store, stillQueued, stillQueued ? "queued" : "discarded", false);
}

function expire(store, now) {
    dropExpiredQueued(store, now);
    if (!store.active)
        return { changed: false, active: null };
    if (now < store.active.expiresAt)
        return { changed: false, active: cloneEvent(store.active) };
    store.active.state = "expired";
    store.active.presentationState = "expired";
    store.expiredCount += 1;
    remember(store, store.active);
    var next = promote(store, now);
    return { changed: true, active: cloneEvent(next) };
}

function cancel(store, id, now) {
    if (store.active && (!id || store.active.id === id)) {
        store.active.state = "cancelled";
        store.active.presentationState = "cancelled";
        store.cancelledCount += 1;
        remember(store, store.active);
        var next = promote(store, now);
        return { changed: true, active: cloneEvent(next) };
    }
    for (var i = 0; i < store.queue.length; i++) {
        if (store.queue[i].id === id) {
            store.queue[i].state = "cancelled";
            store.queue[i].presentationState = "cancelled";
            store.cancelledCount += 1;
            remember(store, store.queue[i]);
            store.queue.splice(i, 1);
            return { changed: true, active: cloneEvent(store.active) };
        }
    }
    return { changed: false, active: cloneEvent(store.active) };
}

// Remove eventos de mídia quando o player desaparece.
function cancelKind(store, kind, now) {
    var changed = false;
    var kept = [];
    for (var i = 0; i < store.queue.length; i++) {
        if (store.queue[i].kind === kind) {
            store.queue[i].state = "cancelled";
            store.cancelledCount += 1;
            changed = true;
        } else {
            kept.push(store.queue[i]);
        }
    }
    store.queue = kept;
    if (store.active && store.active.kind === kind) {
        store.active.state = "cancelled";
        store.cancelledCount += 1;
        promote(store, now);
        changed = true;
    }
    return { changed: changed, active: cloneEvent(store.active) };
}

// Oculta notificações, por exemplo durante o bloqueio da sessão.
function suppressKind(store, kind, now) {
    return cancelKind(store, kind, now);
}

function extend(store, now) {
    if (store.active)
        store.active.expiresAt = now + store.active.duration;
    // Enquanto a ilha está em uso, os eventos que aguardam na fila conservam
    // a validade, para que possam ser apresentados depois.
    for (var i = 0; i < store.queue.length; i++) {
        if (store.queue[i].expiresAt < now + store.queue[i].duration)
            store.queue[i].expiresAt = now + store.queue[i].duration;
    }
}

function clear(store) {
    store.active = null;
    store.queue = [];
    store.history = [];
    store.seenIds = [];
    store.coalescedCount = 0;
    store.receivedCount = 0;
    store.cancelledCount = 0;
    store.expiredCount = 0;
    store.discardedCount = 0;
    store.staleCount = 0;
    store.duplicateCount = 0;
    store.hiddenCount = 0;
    store.groupedCount = 0;
    store.deduplicatedCount = 0;
    store.agedPromotions = 0;
    store.suspendedMedia = null;
    store.activity = [];
    store.groups = {};
}

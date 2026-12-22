"use strict";

const { loadLibrary, check, equal, summary } = require("../unit/load.js");
const C = loadLibrary("core/events/EventCoordinator.js");
const P = loadLibrary("core/policies/EventPolicy.js");

const required = [
    "media.track.changed",
    "media.playback.changed",
    "media.metadata.updated",
    "media.position.updated",
    "audio.volume.changed",
    "audio.mute.changed",
    "notification.received",
    "notification.updated",
    "notification.closed",
    "system.service.available",
    "system.service.unavailable",
];

for (const type of required) {
    const store = C.createStore();
    const result = C.receive(store, { type, origin: "test", payload: { title: "Título", notificationId: 7 } }, 1000);
    check(`${type}: reconhecido`, result.accepted, result);
}

{
    const store = C.createStore();
    C.receive(store, {
        id: "evt-1",
        type: "media.track.changed",
        origin: "mpris",
        correlationId: "cor-1",
        payload: { title: "Faixa" },
    }, 5000);
    const event = store.active;
    for (const field of ["id", "type", "origin", "timestamp", "priority", "payload", "duration", "expiresAt", "groupKey", "correlationId", "presentationState"])
        check(`modelo normalizado: ${field}`, event[field] !== undefined, event);
    equal("modelo normalizado: origem", event.origin, "mpris");
    equal("modelo normalizado: correlação", event.correlationId, "cor-1");
    equal("modelo normalizado: apresentação", event.presentationState, "visible");
}

{
    const store = C.createStore();
    const order = [
        ["media.track.changed", {}],
        ["notification.received", { urgency: 1 }],
        ["notification.received", { urgency: 2 }],
        ["audio.volume.changed", { volume: 20 }],
        ["system.task.failed", { priority: "CRITICAL" }],
    ].map(([type, payload]) => P.resolveRank(type, payload));
    check("prioridade: volume acima de notificação importante", order[3] > order[2], order);
    check("prioridade: notificação importante acima da normal", order[2] > order[1], order);
    check("prioridade: notificação normal acima de faixa", order[1] > order[0], order);
    check("prioridade: crítica acima de volume", order[4] > order[3], order);
    equal("prioridade: notificação normal não é crítica", P.priorityLabel(order[1]) === "CRITICAL", false);
    check("prioridade: notificação de baixa urgência abaixo da normal",
        P.resolveRank("notification.received", { urgency: 0 }) < order[1]);
}

{
    const store = C.createStore();
    for (let i = 1; i <= 15; i++)
        C.receive(store, { type: "audio.volume.changed", payload: { volume: i * 5, muted: false } }, 1000 + i * 10);
    equal("coalescing de volume: 15 atualizações", store.active.updates, 15);
    equal("coalescing de volume: último valor", store.active.payload.volume, 75);
    equal("coalescing de volume: 14 agrupamentos", store.coalescedCount, 14);
    equal("coalescing de volume: fila vazia", store.queue.length, 0);
    equal("coalescing de volume: expiração renovada", store.active.expiresAt, 1150 + store.active.duration);
    C.receive(store, { type: "audio.mute.changed", payload: { volume: 75, muted: true } }, 1200);
    equal("coalescing: mute usa o mesmo grupo", store.active.type, "audio.mute.changed");
    equal("coalescing: mute ativo", store.active.payload.muted, true);
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "A" } }, 0);
    C.receive(store, { type: "media.track.changed", payload: { title: "B" } }, 100);
    C.receive(store, { type: "media.playback.paused", payload: { title: "B" } }, 200);
    equal("coalescing de mídia: mesma apresentação", store.active.updates, 3);
    equal("coalescing de mídia: pausa normalizada", store.active.type, "media.playback.changed");
    equal("coalescing de mídia: estado pausado", store.active.payload.playing, false);
    equal("coalescing de mídia: título atualizado", store.active.payload.title, "B");
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "Música" } }, 0);
    const mediaExpiry = store.active.expiresAt;
    const volume = C.receive(store, { type: "audio.volume.changed", payload: { volume: 30 } }, 500);
    equal("volume durante música interrompe a apresentação", volume.reason, "preempted");
    equal("volume durante música fica ativo", store.active.kind, "volume");
    const expired = C.expire(store, 500 + store.active.duration);
    equal("após o volume, a música ainda relevante volta", expired.active && expired.active.kind, "media");
    equal("música retomada mantém a expiração original", store.active.expiresAt, mediaExpiry);
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "Música" } }, 0);
    C.receive(store, { type: "audio.volume.changed", payload: { volume: 30 }, duration: 5000 }, 500);
    C.expire(store, 5501);
    equal("música fora da janela de relevância não reaparece", store.active, null);
    equal("evento antigo na fila expira", store.expiredCount >= 2, true);
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "Música" } }, 0);
    C.receive(store, { type: "notification.received", payload: { title: "Aviso", urgency: 1, notificationId: 3 } }, 10);
    equal("notificação durante música é apresentada", store.active.kind, "notification");
    C.receive(store, { type: "audio.volume.changed", payload: { volume: 55 } }, 20);
    equal("volume durante notificação é apresentado", store.active.kind, "volume");
}

{
    const store = C.createStore();
    C.receive(store, { type: "notification.received", payload: { title: "Original", notificationId: 9, urgency: 1 } }, 0);
    const updated = C.receive(store, { type: "notification.updated", payload: { title: "Atualizada", notificationId: 9, urgency: 1, replaces: true } }, 100);
    equal("notificação substituída atualiza no lugar", updated.reason, "updated");
    equal("notificação substituída mostra novo título", store.active.payload.title, "Atualizada");
    equal("notificação substituída não cria fila", store.queue.length, 0);
    const closed = C.receive(store, { type: "notification.closed", payload: { notificationId: 9 } }, 200);
    equal("notificação encerrada sai da apresentação", closed.reason, "closed");
    equal("nenhum evento ativo após encerramento", store.active, null);
}

{
    const store = C.createStore();
    C.receive(store, { type: "notification.received", payload: { title: "<b>Título</b>\u0007", body: "Linha 1\nLinha 2", app_name: "App", notificationId: 1 } }, 0);
    equal("conteúdo sem marcação", store.active.payload.title, "Título");
    equal("quebras de linha normalizadas", store.active.payload.body, "Linha 1 Linha 2");
    equal("origem da notificação", store.active.payload.source, "App");
    equal("histórico não guarda conteúdo da notificação", store.history[0].payload.redacted, true);
    C.receive(store, { type: "notification.received", payload: { title: 42, body: { invalid: true }, notificationId: 2 } }, 10);
    check("conteúdo inválido vira texto seguro", typeof store.active.payload.title === "string" && store.active.payload.body === "");
    const long = "x".repeat(1000);
    C.receive(store, { type: "notification.received", payload: { title: long, notificationId: 3 } }, 20);
    check("texto longo limitado", store.active.payload.title.length <= 180);
}

{
    const store = C.createStore();
    C.receive(store, { type: "notification.received", payload: { title: "Privada", notificationId: 4 }, suppressed: true }, 0);
    equal("notificação suprimida não é apresentada", store.active, null);
    equal("supressão contabilizada", store.hiddenCount, 1);
}

{
    const store = C.createStore();
    const stale = C.receive(store, { type: "notification.received", timestamp: new Date(0).toISOString(), payload: { title: "Antiga" } }, 60000);
    equal("evento antigo descartado", stale.reason, "stale");
    equal("evento antigo não apresentado", store.active, null);
}

{
    const store = C.createStore();
    C.receive(store, { id: "same", type: "media.track.changed", payload: { title: "A" } }, 0);
    const duplicate = C.receive(store, { id: "same", type: "media.track.changed", payload: { title: "A" } }, 1);
    equal("identificador repetido ignorado", duplicate.reason, "duplicate");
}

{
    const store = C.createStore();
    for (let i = 0; i < 100; i++)
        C.receive(store, { type: "notification.received", payload: { title: "N" + i, notificationId: 1000 + i, urgency: 1 } }, i);
    const limit = P.snapshot().queueLimit;
    check("fila limitada", store.queue.length <= limit, store.queue.length);
    check("descarte contabilizado", store.discardedCount > 0, store.discardedCount);
}

{
    const store = C.createStore();
    for (let i = 0; i < 100; i++)
        C.receive(store, { type: "audio.volume.changed", payload: { volume: i % 101 } }, i);
    equal("cem alterações de volume agrupadas em um evento", store.active.updates, 100);
    equal("cem alterações de volume sem fila", store.queue.length, 0);
}

{
    const store = C.createStore();
    const position = C.receive(store, { type: "media.position.updated", payload: { position_ms: 1000 } }, 0);
    equal("posição não abre a cápsula", position.reason, "observed");
    const metadata = C.receive(store, { type: "media.metadata.updated", payload: { title: "A" } }, 0);
    equal("metadados não abrem a cápsula", metadata.reason, "observed");
    const service = C.receive(store, { type: "system.service.unavailable", payload: { service: "audio" } }, 0);
    equal("indisponibilidade de serviço não abre a cápsula", service.reason, "observed");
    equal("eventos não apresentados deixam a cápsula livre", store.active, null);
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "A" } }, 0);
    C.cancelKind(store, "media", 10);
    equal("encerramento do player remove a mídia", store.active, null);
}

{
    const store = C.createStore();
    C.receive(store, { type: "volume.changed", payload: { volume: 42, mock: true } }, 0);
    equal("tipo simulado da Fase 01 aceito", store.active.type, "audio.volume.changed");
    equal("evento simulado identificado", store.active.payload.mock, true);
    C.receive(store, { type: "notification.received", payload: { title: "Sim", mock: true }, priority: "CRITICAL" }, 1);
    equal("prioridade crítica da simulação preservada", store.active.priority, "CRITICAL");
}

{
    P.configure({ queueLimit: 2 });
    const store = C.createStore();
    for (let i = 0; i < 5; i++)
        C.receive(store, { type: "notification.received", payload: { title: "N", notificationId: i } }, i);
    equal("limite de fila configurável", store.queue.length, 2);
    P.configure(null);
}

{
    const store = C.createStore();
    equal("tipo desconhecido rejeitado", C.receive(store, { type: "unknown.event" }, 0).accepted, false);
}

summary("coordinator");

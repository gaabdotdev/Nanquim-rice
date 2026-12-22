"use strict";

const { loadLibrary, check, equal, summary } = require("../unit/load.js");
const E = loadLibrary("core/events/EventModel.js");

const types = [
    "volume.changed",
    "volume.muted",
    "notification.received",
    "media.track.changed",
    "media.playback.changed",
    "device.connected",
    "device.disconnected",
    "system.task.completed",
    "system.task.failed",
];

for (const type of types) {
    const store = E.createStore();
    const result = E.receive(store, type, { title: "teste" }, {}, 1000);
    check(`${type}: aceito`, result.accepted, result);
    const event = result.active;
    for (const field of ["id", "type", "timestamp", "priority", "payload", "duration", "state"])
        check(`${type}: campo ${field}`, event && event[field] !== undefined, event);
    equal(`${type}: estado ativo`, event.state, "active");
    check(`${type}: marcado como simulado`, event.payload.mock === true);
}

{
    const store = E.createStore();
    check("tipo desconhecido rejeitado", E.receive(store, "unknown.event", {}, {}, 0).accepted === false);
}

{
    const store = E.createStore();
    for (let i = 1; i <= 10; i++)
        E.receive(store, "volume.changed", { volume: i * 10 }, {}, 1000 + i);
    equal("coalescência: um evento ativo", store.active.updates, 10);
    equal("coalescência: último volume", store.active.payload.volume, 100);
    equal("coalescência: contador", store.coalescedCount, 9);
    equal("coalescência: fila vazia", store.queue.length, 0);
    equal("coalescência: temporizador reiniciado", store.active.expiresAt, 1010 + store.active.duration);

    E.receive(store, "volume.muted", { volume: 100, muted: true }, {}, 1100);
    equal("coalescência: mute atualiza o mesmo evento", store.active.type, "volume.muted");
    equal("coalescência: estado mudo", store.active.payload.muted, true);
}

{
    const store = E.createStore();
    E.receive(store, "notification.received", { title: "A" }, { priority: "NORMAL" }, 0);
    const low = E.receive(store, "media.track.changed", {}, { priority: "LOW" }, 1);
    equal("prioridade inferior entra na fila", low.reason, "queued");
    equal("prioridade inferior não substitui o ativo", store.active.type, "notification.received");
    const high = E.receive(store, "system.task.failed", {}, { priority: "HIGH" }, 2);
    equal("prioridade superior substitui o ativo", high.reason, "preempted");
    equal("prioridade superior ativa", store.active.type, "system.task.failed");
    equal("eventos anteriores aguardam", store.queue.length, 2);
    const critical = E.receive(store, "device.connected", {}, { priority: "CRITICAL" }, 3);
    equal("prioridade crítica substitui alta", critical.active.type, "device.connected");
}

{
    const store = E.createStore();
    E.receive(store, "notification.received", {}, { duration: 1000 }, 0);
    equal("antes do prazo não expira", E.expire(store, 999).changed, false);
    const expired = E.expire(store, 1000);
    check("no prazo expira", expired.changed && expired.active === null);
    equal("expiração contabilizada", store.expiredCount, 1);
}

{
    const store = E.createStore();
    E.receive(store, "notification.received", {}, { priority: "NORMAL", duration: 1000 }, 0);
    E.receive(store, "media.track.changed", {}, { priority: "LOW", duration: 1000 }, 0);
    const result = E.expire(store, 1000);
    equal("após expirar, o próximo evento da fila é exibido", result.active.type, "media.track.changed");
}

{
    const store = E.createStore();
    E.receive(store, "device.connected", {}, { id: "dev-1" }, 0);
    const cancelled = E.cancel(store, "dev-1", 10);
    check("cancelamento remove o evento", cancelled.changed && store.active === null);
    equal("cancelamento contabilizado", store.cancelledCount, 1);
    check("cancelamento sem evento não altera", E.cancel(store, "", 20).changed === false);
}

{
    const store = E.createStore();
    E.receive(store, "notification.received", {}, { duration: 500 }, 0);
    E.extend(store, 400);
    equal("extensão adia o término", store.active.expiresAt, 900);
    E.clear(store);
    check("limpeza remove eventos", store.active === null && store.queue.length === 0 && store.receivedCount === 0);
}

for (const name of ["volume", "volume-muted", "notification", "media", "device", "task-completed", "task-failed"])
    check(`fixture ${name}`, E.fixture(name) !== null);
check("fixture desconhecida", E.fixture("inexistente") === null);

summary("events");

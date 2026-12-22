"use strict";

const { loadLibrary, check, equal, summary } = require("./load.js");
const N = loadLibrary("core/navigation/NavigationModel.js");
const P = loadLibrary("core/policies/EventPolicy.js");
const C = loadLibrary("core/events/EventCoordinator.js");

equal("tabs oficiais", N.TABS.map(tab => tab.id), ["inicio", "conectividade", "midia", "sistema", "atividade"]);
equal("rótulos das tabs", N.TABS.map(tab => tab.label), ["Início", "Conectividade", "Mídia", "Sistema", "Atividade"]);

equal("clique em IDLE abre Início", N.tabForExpansion({ fromState: "IDLE", activeEvent: { type: "media.track.changed", kind: "media" } }), "inicio");
equal("cápsula de mídia abre Mídia", N.tabForExpansion({ fromState: "COMPACT", activeEvent: { type: "media.track.changed", kind: "media" } }), "midia");
equal("cápsula de volume abre Sistema", N.tabForExpansion({ fromState: "COMPACT", activeEvent: { type: "audio.volume.changed", kind: "volume" } }), "sistema");
equal("cápsula de notificação abre Atividade", N.tabForExpansion({ fromState: "COMPACT", activeEvent: { type: "notification.received", kind: "notification" } }), "atividade");
equal("evento de rede abre Conectividade", N.tabForExpansion({ fromState: "COMPACT", activeEvent: { type: "network.disconnected", kind: "connectivity" } }), "conectividade");
equal("contexto solicitado tem precedência", N.tabForExpansion({ fromState: "IDLE", requestedTab: "midia" }), "midia");
equal("contexto solicitado inválido é ignorado", N.tabForExpansion({ fromState: "IDLE", requestedTab: "launcher" }), "inicio");
equal("contexto explícito do evento", N.tabForEvent({ type: "notification.received", kind: "notification", context: "sistema" }), "sistema");
equal("bateria leva a Sistema", N.tabForType("battery.critical", "system"), "sistema");
equal("job leva a Atividade", N.tabForType("job.failed", "activity"), "atividade");

equal("próxima tab", N.nextTab("inicio", 1), "conectividade");
equal("tab anterior a partir da primeira", N.nextTab("inicio", -1), "atividade");
equal("próxima tab a partir da última", N.nextTab("atividade", 1), "inicio");

for (const type of ["notification.received", "audio.volume.changed", "battery.critical", "network.disconnected"]) {
    const decision = N.onEventWhileExpanded("midia", { type, kind: type.split(".")[0], context: N.tabForType(type, "") , priorityClass: type === "battery.critical" ? "P0" : "P2" }, true);
    equal(`evento ${type} durante a navegação mantém a tab`, decision.tab, "midia");
    equal(`evento ${type} durante a navegação não troca a tab`, decision.changed, false);
}
const pending = N.onEventWhileExpanded("midia", { type: "notification.received", kind: "notification" }, false);
equal("evento de outra área fica pendente", pending.pending, true);
equal("área pendente da notificação", pending.relatedTab, "atividade");
const same = N.onEventWhileExpanded("atividade", { type: "notification.received", kind: "notification" }, false);
equal("evento da área atual não fica pendente", same.pending, false);
const critical = N.onEventWhileExpanded("inicio", { type: "battery.critical", kind: "system", priorityClass: "P0" }, true);
equal("evento crítico não troca a tab", critical.changed, false);
equal("evento crítico é identificado", critical.critical, true);

equal("contexto legado da mídia", N.legacyContext("midia"), "media");
equal("contexto legado da visão geral", N.legacyContext("inicio"), "overview");
equal("contexto legado das outras tabs", N.legacyContext("sistema"), "overview");

// Classes de prioridade
function cls(type, payload = {}, priority) {
    return P.priorityClass(type, payload, P.resolveRank(type, payload, priority));
}
equal("bateria crítica é P0", cls("battery.critical", { percentage: 3 }), "P0");
equal("alerta de segurança é P0", cls("security.alert"), "P0");
equal("bateria fraca com 5% é P0", cls("battery.low", { percentage: 5 }), "P0");
equal("bateria fraca é P1", cls("battery.low", { percentage: 12 }), "P1");
equal("falha de operação é P1", cls("operation.failed"), "P1");
equal("perda de conexão é P1", cls("network.disconnected"), "P1");
equal("notificação urgente é P1", cls("notification.received", { urgency: 2 }), "P1");
equal("notificação comum é P2", cls("notification.received", { urgency: 1 }), "P2");
equal("mídia é P2", cls("media.track.changed"), "P2");
equal("volume é P2", cls("audio.volume.changed", { volume: 30 }), "P2");
equal("progresso de job é P3", cls("job.progress", { progress: 40 }), "P3");
equal("progresso de benchmark é P3", cls("benchmark.progress"), "P3");
equal("provider pode reduzir a classe", P.limitRequestedClass("notification.received", { urgency: 1 }, "P3", P.resolveRank("notification.received", { urgency: 1 })), "P3");
equal("provider não eleva a classe acima da política", P.limitRequestedClass("job.progress", {}, "P0", P.resolveRank("job.progress", {})), "P3");

{
    const store = C.createStore();
    C.receive(store, { type: "battery.critical", origin: "upower", payload: { title: "Bateria crítica", percentage: 3 } }, 1000);
    const event = store.active;
    for (const field of ["id", "origin", "type", "priorityClass", "timestamp", "title", "content", "context", "dedupeKey", "expiresAt", "actions", "capabilities"])
        check(`contrato da Fase 03: ${field}`, event[field] !== undefined, event);
    equal("contrato: classe", event.priorityClass, "P0");
    equal("contrato: contexto", event.context, "sistema");
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "Faixa" }, duration: 20000 }, 1000);
    for (let i = 0; i < 10; i++)
        C.receive(store, { type: "job.progress", payload: { jobId: "job-1", progress: i * 10, title: "Job" } }, 1100 + i);
    const progress = store.activity.filter(item => item.type === "job.progress");
    equal("progresso frequente ocupa uma entrada de atividade", progress.length, 1);
    equal("progresso não entra na fila visual", store.queue.filter(item => item.type === "job.progress").length, 0);
}

{
    const store = C.createStore();
    C.receive(store, { type: "media.track.changed", payload: { title: "Faixa" }, duration: 30000 }, 1000);
    for (let i = 0; i < 4; i++)
        C.receive(store, { type: "notification.received", payload: { title: "Mesmo aviso", source: "App", notificationId: 100 + i, urgency: 0 }, duration: 30000 }, 1100 + i);
    equal("notificações semelhantes são agrupadas na atividade", store.groupedCount, 3);
    const grouped = store.activity.find(item => item.title === "Mesmo aviso");
    equal("atividade registra as ocorrências agrupadas", grouped && grouped.count, 4);
}

{
    const store = C.createStore();
    C.receive(store, { type: "audio.volume.changed", payload: { volume: 20 }, duration: 30000 }, 1000);
    for (let i = 0; i < 20; i++)
        C.receive(store, { type: "audio.volume.changed", payload: { volume: 21 + i }, duration: 30000 }, 1010 + i);
    equal("alterações contínuas de volume são coalescidas", store.active.payload.volume, 40);
    equal("alterações contínuas de volume não criam fila", store.queue.length, 0);
    check("coalescência contabilizada", store.coalescedCount >= 20, store.coalescedCount);
}

{
    const store = C.createStore();
    C.receive(store, { type: "battery.critical", payload: { title: "Bateria crítica" }, duration: 30000 }, 1000);
    C.receive(store, { type: "notification.received", payload: { title: "Recente", notificationId: 5 }, duration: 30000 }, 1100);
    equal("evento recente não substitui evento crítico", store.active.type, "battery.critical");
    equal("evento recente aguarda na fila", store.queue.length, 1);
}

{
    const store = C.createStore();
    C.receive(store, { type: "notification.received", payload: { title: "Ativa", notificationId: 1, urgency: 1 }, duration: 60000 }, 0);
    C.receive(store, { type: "media.track.changed", payload: { title: "Antiga na fila" }, duration: 60000 }, 100);
    C.receive(store, { type: "notification.received", payload: { title: "Importante", notificationId: 2, urgency: 2 }, duration: 60000 }, 200);
    C.expire(store, 100 + P.STARVATION_MS + 10);
    check("evento que aguardou além do limite pode ser promovido", store.active !== null, store.active);
}

{
    const store = C.createStore();
    C.receive(store, { type: "battery.critical", payload: { title: "Bateria crítica" }, duration: 30000 }, 0);
    C.receive(store, { type: "media.track.changed", payload: { title: "Mídia aguardando" }, duration: 60000 }, 100);
    C.receive(store, { type: "notification.received", payload: { title: "Importante", notificationId: 2, urgency: 2 }, duration: 60000 }, 25000);
    C.expire(store, 30000);
    equal("evento de menor prioridade que aguardou além do limite passa à frente", store.active && store.active.type, "media.track.changed");
    check("promoção por espera registrada", store.agedPromotions >= 1, store.agedPromotions);
    equal("evento importante continua na fila", store.queue.some(item => item.payload && item.payload.title === "Importante"), true);
}

{
    const store = C.createStore();
    C.receive(store, { type: "system.service.available", origin: "dbus", payload: { service: "dbus" } }, 1000);
    C.receive(store, { type: "system.service.available", origin: "dbus", payload: { service: "dbus" } }, 1100);
    const services = store.activity.filter(item => item.type === "system.service.available");
    equal("estado repetido de serviço ocupa uma entrada", services.length, 1);
    equal("título legível do serviço", services[0].title, "Barramento D-Bus disponível");
}

{
    const store = C.createStore();
    C.receive(store, { type: "notification.received", payload: { title: "Ativa", notificationId: 1 }, duration: 60000 }, 1000);
    for (let i = 0; i < 40; i++)
        C.receive(store, { type: "notification.received", payload: { title: `Fila ${i}`, notificationId: 200 + i }, duration: 60000 }, 1100 + i);
    check("fila permanece limitada", store.queue.length <= P.snapshot().queueLimit, store.queue.length);
    check("descartes por limite são registrados", store.discardedCount > 0, store.discardedCount);
    check("descartes aparecem no registro de atividade", store.activity.some(item => item.status === "discarded"), store.activity.map(item => item.status));
}

summary("phase03-navigation-events");

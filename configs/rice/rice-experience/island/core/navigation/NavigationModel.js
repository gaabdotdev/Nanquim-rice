.pragma library

// Navegação do estado expandido da Fase 03.
// A tab inicial depende da origem da expansão. Enquanto o painel está aberto,
// eventos recebidos não trocam a tab ativa.

var TABS = [
    { id: "inicio", label: "Início" },
    { id: "conectividade", label: "Conectividade" },
    { id: "midia", label: "Mídia" },
    { id: "sistema", label: "Sistema" },
    { id: "atividade", label: "Atividade" }
];

function isTab(id) {
    for (var i = 0; i < TABS.length; i++) {
        if (TABS[i].id === id)
            return true;
    }
    return false;
}

function indexOf(id) {
    for (var i = 0; i < TABS.length; i++) {
        if (TABS[i].id === id)
            return i;
    }
    return -1;
}

function labelOf(id) {
    var index = indexOf(id);
    return index >= 0 ? TABS[index].label : "Início";
}

function tabForType(type, kind) {
    var name = String(type || "");
    var group = String(kind || "");
    if (group === "media" || name.indexOf("media.") === 0)
        return "midia";
    if (group === "volume" || name.indexOf("audio.") === 0 || name.indexOf("volume.") === 0)
        return "sistema";
    if (name.indexOf("battery.") === 0 || name.indexOf("power.") === 0 || name.indexOf("brightness.") === 0)
        return "sistema";
    if (group === "notification" || name.indexOf("notification.") === 0)
        return "atividade";
    if (name.indexOf("system.task.") === 0 || name.indexOf("job.") === 0 || name.indexOf("jobs.") === 0)
        return "atividade";
    if (name.indexOf("network.") === 0 || name.indexOf("device.") === 0 || name.indexOf("bluetooth.") === 0 || name.indexOf("wifi.") === 0)
        return "conectividade";
    return "";
}

function tabForEvent(event) {
    if (!event)
        return "";
    if (event.context && isTab(String(event.context)))
        return String(event.context);
    return tabForType(event.type || event.originalType, event.kind);
}

// Origem da expansão:
// - clique ou rolagem a partir de IDLE abre Início;
// - contexto solicitado explicitamente tem precedência;
// - evento compacto ativo abre a área correspondente;
// - desenvolvimento sem contexto abre Início.
function tabForExpansion(options) {
    options = options || {};
    if (options.requestedTab && isTab(String(options.requestedTab)))
        return String(options.requestedTab);
    if (options.fromState === "IDLE")
        return "inicio";
    var contextual = tabForEvent(options.activeEvent);
    if (contextual !== "")
        return contextual;
    if (options.mediaAvailable && options.preferMedia)
        return "midia";
    return "inicio";
}

function nextTab(current, direction) {
    var index = indexOf(current);
    if (index < 0)
        index = 0;
    var count = TABS.length;
    var next = (index + (direction < 0 ? -1 : 1) + count) % count;
    return TABS[next].id;
}

// Um evento recebido com o painel aberto não altera a tab escolhida.
// O retorno indica se o evento deve aparecer como pendente.
function onEventWhileExpanded(currentTab, event, userInteracting) {
    var related = tabForEvent(event);
    var critical = event && event.priorityClass === "P0";
    return {
        tab: isTab(currentTab) ? currentTab : "inicio",
        changed: false,
        pending: related !== "" && related !== currentTab,
        relatedTab: related,
        critical: critical === true,
        userInteracting: userInteracting === true
    };
}

// Identificador de contexto compatível com a Fase 02.
function legacyContext(tab) {
    return tab === "midia" ? "media" : "overview";
}

.pragma library

// Estados públicos da RICE Island. Estados de animação ficam em propriedades
// internas e não entram nesta lista.
var IDLE = "IDLE";
var COMPACT = "COMPACT";
var EXPANDED = "EXPANDED";
var STATES = [IDLE, COMPACT, EXPANDED];

function normalize(value) {
    if (typeof value !== "string")
        return "";
    return value.trim().toUpperCase();
}

function isState(value) {
    return STATES.indexOf(normalize(value)) !== -1;
}

function createModel(initial) {
    var state = isState(initial) ? normalize(initial) : IDLE;
    return {
        currentState: state,
        targetState: state,
        previousStableState: state,
        isAnimating: false,
        activeTransition: "",
        expandedOrigin: state === EXPANDED ? IDLE : "",
        transitionCount: 0,
        interruptionCount: 0,
        ignoredRequests: 0,
        rejectedRequests: 0,
        lastRequest: "",
        lastResult: ""
    };
}

function copyModel(model) {
    var copy = {};
    for (var key in model)
        copy[key] = model[key];
    return copy;
}

// Solicita um estado público. Uma solicitação repetida do destino atual é
// idempotente. Uma solicitação feita durante uma animação troca o destino
// sem esperar o término da transição anterior.
function request(model, requested) {
    var next = normalize(requested);
    model.lastRequest = next;

    if (!isState(next)) {
        model.rejectedRequests += 1;
        model.lastResult = "rejected";
        return {
            accepted: false,
            changed: false,
            reason: "invalid-state",
            target: model.targetState
        };
    }

    if (next === model.targetState) {
        model.ignoredRequests += 1;
        model.lastResult = "idempotent";
        return {
            accepted: true,
            changed: false,
            reason: "idempotent",
            target: next
        };
    }

    var from = model.targetState;
    var interrupted = model.isAnimating === true;
    if (interrupted)
        model.interruptionCount += 1;

    if (next === EXPANDED) {
        if (from === COMPACT || from === IDLE)
            model.expandedOrigin = from;
        else if (model.expandedOrigin === "")
            model.expandedOrigin = IDLE;
    }

    model.activeTransition = from + "->" + next;
    model.targetState = next;
    model.isAnimating = true;
    model.transitionCount += 1;
    model.lastResult = interrupted ? "retargeted" : "transition";

    return {
        accepted: true,
        changed: true,
        reason: model.lastResult,
        from: from,
        to: next,
        transition: model.activeTransition,
        interrupted: interrupted
    };
}

// Conclui a transição quando a geometria alcança o destino.
function settle(model) {
    if (!model.isAnimating && model.currentState === model.targetState)
        return false;
    if (model.currentState !== model.targetState)
        model.previousStableState = model.currentState;
    model.currentState = model.targetState;
    model.isAnimating = false;
    model.activeTransition = "";
    return true;
}

// Destino ao recolher o estado expandido ou compacto.
// Se houver evento compacto ativo, o retorno é COMPACT.
// Se não houver atividade compacta, o retorno é IDLE.
function collapseTarget(model, eventActive) {
    if (model.targetState === IDLE)
        return IDLE;
    if (model.targetState === COMPACT)
        return IDLE;
    return eventActive ? COMPACT : IDLE;
}

function transitionName(from, to) {
    return normalize(from) + "->" + normalize(to);
}

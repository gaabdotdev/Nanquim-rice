"use strict";

const { loadLibrary, check, equal, summary } = require("../unit/load.js");
const S = loadLibrary("core/statemachine/IslandState.js");

const directions = [
    ["IDLE", "COMPACT"],
    ["COMPACT", "IDLE"],
    ["COMPACT", "EXPANDED"],
    ["EXPANDED", "COMPACT"],
    ["IDLE", "EXPANDED"],
    ["EXPANDED", "IDLE"],
];

for (const [from, to] of directions) {
    const model = S.createModel(from);
    const result = S.request(model, to);
    check(`${from} -> ${to}: solicitação aceita`, result.accepted && result.changed, result);
    equal(`${from} -> ${to}: destino`, model.targetState, to);
    equal(`${from} -> ${to}: transição ativa`, model.activeTransition, `${from}->${to}`);
    check(`${from} -> ${to}: animação em andamento`, model.isAnimating === true);
    equal(`${from} -> ${to}: estado atual antes da conclusão`, model.currentState, from);
    S.settle(model);
    equal(`${from} -> ${to}: estado final`, model.currentState, to);
    equal(`${from} -> ${to}: estado anterior`, model.previousStableState, from);
    check(`${from} -> ${to}: animação concluída`, model.isAnimating === false && model.activeTransition === "");
}

{
    const model = S.createModel("IDLE");
    S.request(model, "COMPACT");
    const result = S.request(model, "compact");
    equal("idempotência: solicitação repetida não muda destino", result.reason, "idempotent");
    equal("idempotência: contador de transições", model.transitionCount, 1);
    equal("idempotência: solicitações ignoradas", model.ignoredRequests, 1);
}

{
    const model = S.createModel("IDLE");
    S.request(model, "COMPACT");
    const result = S.request(model, "EXPANDED");
    equal("interrupção: resultado", result.reason, "retargeted");
    check("interrupção: marcada como interrompida", result.interrupted === true);
    equal("interrupção: contador", model.interruptionCount, 1);
    equal("interrupção: novo destino", model.targetState, "EXPANDED");
    S.settle(model);
    equal("interrupção: estado final", model.currentState, "EXPANDED");
}

{
    const model = S.createModel("COMPACT");
    S.request(model, "EXPANDED");
    equal("origem da expansão a partir de COMPACT", model.expandedOrigin, "COMPACT");
    const other = S.createModel("IDLE");
    S.request(other, "EXPANDED");
    equal("origem da expansão a partir de IDLE", other.expandedOrigin, "IDLE");
}

{
    const expanded = S.createModel("EXPANDED");
    equal("recolhimento com evento ativo", S.collapseTarget(expanded, true), "COMPACT");
    equal("recolhimento sem evento ativo", S.collapseTarget(expanded, false), "IDLE");
    const compact = S.createModel("COMPACT");
    equal("recolhimento do estado compacto", S.collapseTarget(compact, true), "IDLE");
    const idle = S.createModel("IDLE");
    equal("recolhimento do estado ocioso", S.collapseTarget(idle, false), "IDLE");
}

{
    const model = S.createModel("IDLE");
    const result = S.request(model, "HIDDEN");
    check("estado inválido rejeitado", result.accepted === false && result.reason === "invalid-state");
    equal("estado inválido não altera destino", model.targetState, "IDLE");
    equal("estado inválido contabilizado", model.rejectedRequests, 1);
    const empty = S.request(model, null);
    check("solicitação sem texto rejeitada", empty.accepted === false);
}

{
    const model = S.createModel("DESCONHECIDO");
    equal("estado inicial inválido usa IDLE", model.currentState, "IDLE");
}

{
    const model = S.createModel("IDLE");
    const sequence = ["COMPACT", "EXPANDED", "IDLE", "EXPANDED", "COMPACT", "IDLE"];
    for (let i = 0; i < 100; i++) {
        S.request(model, sequence[i % sequence.length]);
        if (i % 3 === 0)
            S.settle(model);
    }
    S.settle(model);
    equal("100 solicitações: estado estável ao final", model.currentState, model.targetState);
    check("100 solicitações: sem animação pendente", model.isAnimating === false);
    check("100 solicitações: estado público válido", S.isState(model.currentState));
}

summary("state-machine");

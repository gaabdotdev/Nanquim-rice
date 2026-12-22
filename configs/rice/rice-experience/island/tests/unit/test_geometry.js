"use strict";

const { loadLibrary, check, equal, summary } = require("./load.js");
const G = loadLibrary("core/geometry/IslandGeometry.js");

const idle = G.sizeFor("IDLE", 1920, 1080, 400);
equal("IDLE: largura", idle.width, 30);
equal("IDLE: altura", idle.height, 30);
equal("IDLE: raio", idle.radius, 15);

const compact = G.sizeFor("COMPACT", 1920, 1080, 400);
equal("COMPACT: largura máxima", compact.width, 420);
equal("COMPACT: altura", compact.height, 36);
equal("COMPACT: raio", compact.radius, 18);
equal("COMPACT: largura acompanha o conteúdo", G.sizeFor("COMPACT", 1920, 1080, 400, 248).width, 248);
equal("COMPACT: largura do conteúdo limitada a 420", G.sizeFor("COMPACT", 1920, 1080, 400, 700).width, 420);

const expanded = G.sizeFor("EXPANDED", 1920, 1080, 400);
equal("EXPANDED 1920: largura", expanded.width, 600);
equal("EXPANDED: altura do conteúdo", expanded.height, 400);
equal("EXPANDED: raio", expanded.radius, 26);

const screens = [
    [1366, 768],
    [1920, 1080],
    [2560, 1440],
    [1280, 720],
    [800, 600],
    [500, 400],
];

for (const [width, height] of screens) {
    for (const state of ["IDLE", "COMPACT", "EXPANDED"]) {
        const size = G.sizeFor(state, width, height, 2000);
        const place = G.placement(width, size.width, size.height);
        const label = `${state} em ${width}x${height}`;
        check(`${label}: centralização`, Math.abs(place.x + size.width / 2 - width / 2) < 0.001, place);
        equal(`${label}: margem superior`, place.y, 15);
        check(`${label}: dentro da tela`, G.withinScreen(width, height, size.width, size.height), { size, place });
        check(`${label}: margem inferior`, place.bottom <= height - 15 + 0.001, place);
    }
    equal(`EXPANDED em ${width}: largura = min(600, largura - 30)`, G.expandedWidth(width), Math.min(600, Math.max(30, width - 30)));
    equal(`EXPANDED em ${height}: altura máxima`, G.maxExpandedHeight(height), height - 30);
}

equal("tela estreita de 500: largura expandida", G.expandedWidth(500), 470);
equal("tela estreita de 500: largura compacta", G.compactWidth(500), 420);
equal("conteúdo alto limitado pela altura disponível", G.expandedHeight(768, 2000), 738);
equal("dimensão inválida usa valor padrão", G.expandedWidth(0), 600);
equal("dimensão não numérica usa valor padrão", G.expandedWidth("abc"), 600);

{
    const place = G.placement(1920, 30, 30);
    const hit = G.hitbox("IDLE", place.x, place.y, 30, 30);
    equal("hitbox IDLE: largura", hit.width, 44);
    equal("hitbox IDLE: altura", hit.height, 44);
    check("hitbox IDLE: centralizada sobre o círculo", Math.abs(hit.x + hit.width / 2 - (place.x + 15)) < 0.001, hit);
    check("hitbox IDLE: não sai da tela", hit.y >= 0, hit);
    const compactHit = G.hitbox("COMPACT", 690, 15, 540, 30);
    equal("hitbox COMPACT acompanha a superfície", compactHit.width, 540);
}

equal("smoothstep abaixo do início", G.smoothstep(10, 20, 5), 0);
equal("smoothstep acima do fim", G.smoothstep(10, 20, 25), 1);
check("smoothstep no meio", Math.abs(G.smoothstep(10, 20, 15) - 0.5) < 0.001);

summary("geometry");

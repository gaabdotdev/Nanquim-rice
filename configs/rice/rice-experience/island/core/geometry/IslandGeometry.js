.pragma library

var IDLE_SIZE = 30;
var COMPACT_WIDTH = 420;
var COMPACT_HEIGHT = 36;
var COMPACT_MIN_WIDTH = 112;
var EXPANDED_MAX_WIDTH = 600;
var TOP_MARGIN = 15;
var BOTTOM_MARGIN = 15;
var SIDE_MARGIN = 15;
var IDLE_RADIUS = 15;
var COMPACT_RADIUS = 18;
var EXPANDED_RADIUS = 26;
var IDLE_HITBOX = 44;

function finiteNumber(value, fallback) {
    var number = Number(value);
    return isFinite(number) && number > 0 ? number : fallback;
}

function expandedWidth(screenWidth) {
    var width = finiteNumber(screenWidth, 1920);
    return Math.min(EXPANDED_MAX_WIDTH, Math.max(IDLE_SIZE, width - SIDE_MARGIN * 2));
}

// A cápsula acompanha o conteúdo e não ultrapassa 420 px.
// Sem largura de conteúdo informada, usa o limite máximo.
function compactWidth(screenWidth, desiredWidth) {
    var width = finiteNumber(screenWidth, 1920);
    var limit = Math.min(COMPACT_WIDTH, Math.max(IDLE_SIZE, width - SIDE_MARGIN * 2));
    var desired = Number(desiredWidth);
    if (!isFinite(desired) || desired <= 0)
        return limit;
    return Math.min(limit, Math.max(Math.min(COMPACT_MIN_WIDTH, limit), Math.ceil(desired)));
}

function maxExpandedHeight(screenHeight) {
    var height = finiteNumber(screenHeight, 1080);
    return Math.max(IDLE_SIZE, height - TOP_MARGIN - BOTTOM_MARGIN);
}

function expandedHeight(screenHeight, contentHeight) {
    var limit = maxExpandedHeight(screenHeight);
    var desired = finiteNumber(contentHeight, 360);
    return Math.min(limit, Math.max(COMPACT_HEIGHT, desired));
}

function sizeFor(state, screenWidth, screenHeight, contentHeight, compactDesiredWidth) {
    if (state === "EXPANDED") {
        return {
            width: expandedWidth(screenWidth),
            height: expandedHeight(screenHeight, contentHeight),
            radius: EXPANDED_RADIUS
        };
    }
    if (state === "COMPACT") {
        return {
            width: compactWidth(screenWidth, compactDesiredWidth),
            height: COMPACT_HEIGHT,
            radius: COMPACT_RADIUS
        };
    }
    return {
        width: IDLE_SIZE,
        height: IDLE_SIZE,
        radius: IDLE_RADIUS
    };
}

// Posição relativa à tela. O topo permanece em TOP_MARGIN e o centro
// horizontal coincide com o centro da tela.
function placement(screenWidth, width, height) {
    var screen = finiteNumber(screenWidth, 1920);
    return {
        x: (screen - width) / 2,
        y: TOP_MARGIN,
        centerX: screen / 2,
        bottom: TOP_MARGIN + height
    };
}

function withinScreen(screenWidth, screenHeight, width, height) {
    var place = placement(screenWidth, width, height);
    return place.x >= 0
        && place.x + width <= screenWidth + 0.001
        && place.y >= TOP_MARGIN - 0.001
        && place.bottom <= screenHeight - BOTTOM_MARGIN + 0.001;
}

// Hitbox do estado ocioso: 44 × 44, centralizada sobre o círculo de 30 × 30.
// Nos outros estados, a área interativa acompanha a superfície visível.
function hitbox(state, x, y, width, height) {
    if (state === "IDLE" && width <= IDLE_SIZE + 1 && height <= IDLE_SIZE + 1) {
        var growX = (IDLE_HITBOX - width) / 2;
        var growY = (IDLE_HITBOX - height) / 2;
        return {
            x: x - growX,
            y: Math.max(0, y - growY),
            width: IDLE_HITBOX,
            height: IDLE_HITBOX
        };
    }
    return { x: x, y: y, width: width, height: height };
}

function clamp01(value) {
    return Math.max(0, Math.min(1, value));
}

function smoothstep(edge0, edge1, value) {
    if (edge1 <= edge0)
        return value >= edge1 ? 1 : 0;
    var t = clamp01((value - edge0) / (edge1 - edge0));
    return t * t * (3 - 2 * t);
}

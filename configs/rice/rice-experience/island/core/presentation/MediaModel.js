.pragma library

// Regras de apresentação de mídia: progresso interpolado, formatação de tempo,
// linha atual da letra sincronizada e estado dos controles.

function formatTime(milliseconds) {
    if (milliseconds === null || milliseconds === undefined || milliseconds === "")
        return "--:--";
    var value = Number(milliseconds);
    if (!isFinite(value) || value < 0)
        return "--:--";
    var total = Math.floor(value / 1000);
    var hours = Math.floor(total / 3600);
    var minutes = Math.floor((total % 3600) / 60);
    var seconds = total % 60;
    var pad = function (n) { return (n < 10 ? "0" : "") + n; };
    if (hours > 0)
        return hours + ":" + pad(minutes) + ":" + pad(seconds);
    return pad(minutes) + ":" + pad(seconds);
}

// anchor: { positionMs, at, playing, rate, durationMs }
function interpolate(anchor, now) {
    if (!anchor || anchor.positionMs === null || anchor.positionMs === undefined)
        return null;
    var position = Number(anchor.positionMs);
    if (!anchor.playing)
        return clamp(position, anchor.durationMs);
    var rate = Number(anchor.rate);
    if (!isFinite(rate) || rate <= 0)
        rate = 1;
    var elapsed = Math.max(0, now - Number(anchor.at || now));
    return clamp(position + elapsed * rate, anchor.durationMs);
}

function clamp(position, durationMs) {
    var value = Math.max(0, position);
    var duration = Number(durationMs);
    if (isFinite(duration) && duration > 0)
        value = Math.min(value, duration);
    return value;
}

function progressFraction(position, durationMs) {
    var duration = Number(durationMs);
    if (position === null || !isFinite(duration) || duration <= 0)
        return 0;
    return Math.max(0, Math.min(1, position / duration));
}

function currentLine(lines, positionMs) {
    if (!lines || lines.length === 0 || positionMs === null || positionMs === undefined)
        return -1;
    var index = -1;
    var low = 0;
    var high = lines.length - 1;
    while (low <= high) {
        var middle = (low + high) >> 1;
        if (Number(lines[middle].time_ms) <= positionMs) {
            index = middle;
            low = middle + 1;
        } else {
            high = middle - 1;
        }
    }
    return index;
}

function trackKey(media) {
    if (!media)
        return "";
    return [media.player || "", media.track_id || "", media.track || "", media.artist || ""].join("|");
}

function controlState(media) {
    var available = !!(media && media.available);
    var canControl = available && media.can_control !== false;
    return {
        playPause: canControl && (media.status === "playing" ? media.can_pause !== false : media.can_play !== false),
        next: canControl && media.can_go_next === true,
        previous: canControl && media.can_go_previous === true,
        seek: canControl && media.can_seek === true && Number(media.duration_ms) > 0
    };
}

var LYRICS_STATES = ["loading", "available", "synchronized", "static", "not_found", "unavailable", "error"];

function lyricsState(result) {
    if (!result)
        return "unavailable";
    if (LYRICS_STATES.indexOf(result.state) >= 0)
        return result.state;
    return "unavailable";
}

function lyricsMessage(state) {
    switch (state) {
    case "loading": return "Buscando a letra";
    case "not_found": return "Letra não encontrada";
    case "unavailable": return "Letra indisponível";
    case "error": return "Não foi possível carregar a letra";
    default: return "";
    }
}

"use strict";

const { loadLibrary, check, equal, summary } = require("./load.js");

const M = loadLibrary("core/presentation/MediaModel.js");

equal("tempo em minutos e segundos", M.formatTime(92000), "01:32");
equal("duração em minutos e segundos", M.formatTime(216000), "03:36");
equal("tempo com horas", M.formatTime(3723000), "1:02:03");
equal("tempo desconhecido", M.formatTime(null), "--:--");
equal("tempo negativo", M.formatTime(-5), "--:--");

const playing = { positionMs: 10000, at: 1000, playing: true, rate: 1, durationMs: 200000 };
equal("progresso interpolado durante a reprodução", M.interpolate(playing, 3500), 12500);
equal("progresso parado durante a pausa", M.interpolate({ ...playing, playing: false }, 3500), 10000);
equal("velocidade de reprodução aplicada", M.interpolate({ ...playing, rate: 2 }, 2000), 12000);
equal("velocidade inválida usa 1", M.interpolate({ ...playing, rate: 0 }, 2000), 11000);
equal("progresso limitado à duração", M.interpolate({ ...playing, durationMs: 11000 }, 9000), 11000);
equal("posição desconhecida", M.interpolate({ positionMs: null }, 1000), null);

equal("fração do progresso", M.progressFraction(50000, 200000), 0.25);
equal("fração sem duração", M.progressFraction(50000, 0), 0);
equal("fração limitada", M.progressFraction(300000, 200000), 1);

const lines = [{ time_ms: 0, text: "a" }, { time_ms: 1000, text: "b" }, { time_ms: 2500, text: "c" }, { time_ms: 9000, text: "d" }];
equal("linha antes do início", M.currentLine([{ time_ms: 500, text: "x" }], 100), -1);
equal("primeira linha", M.currentLine(lines, 0), 0);
equal("linha intermediária", M.currentLine(lines, 2400), 1);
equal("linha no instante exato", M.currentLine(lines, 2500), 2);
equal("última linha", M.currentLine(lines, 50000), 3);
equal("linha após seek para trás", M.currentLine(lines, 1200), 1);
equal("sem linhas", M.currentLine([], 1000), -1);

const media = {
    available: true, status: "playing", can_control: true, can_play: true, can_pause: true,
    can_go_next: false, can_go_previous: true, can_seek: true, duration_ms: 1000
};
equal("controles conforme capacidades", M.controlState(media), { playPause: true, next: false, previous: true, seek: true });
equal("player indisponível desativa controles", M.controlState({ available: false }), { playPause: false, next: false, previous: false, seek: false });
equal("player sem controle", M.controlState({ ...media, can_control: false }).playPause, false);
equal("seek sem duração", M.controlState({ ...media, duration_ms: null }).seek, false);
equal("pausa indisponível durante reprodução", M.controlState({ ...media, can_pause: false }).playPause, false);
equal("reprodução indisponível durante pausa", M.controlState({ ...media, status: "paused", can_play: false }).playPause, false);

for (const state of ["loading", "available", "synchronized", "static", "not_found", "unavailable", "error"])
    equal(`estado de letras ${state}`, M.lyricsState({ state }), state);
equal("estado de letras desconhecido", M.lyricsState({ state: "outro" }), "unavailable");
equal("mensagem sem letra", M.lyricsMessage("not_found"), "Letra não encontrada");
equal("mensagem de carregamento", M.lyricsMessage("loading"), "Buscando a letra");
equal("mensagem de indisponibilidade", M.lyricsMessage("unavailable"), "Letra indisponível");
equal("mensagem de erro", M.lyricsMessage("error"), "Não foi possível carregar a letra");

check("chave da faixa muda com o título", M.trackKey({ player: "a", track_id: "1", track: "A" }) !== M.trackKey({ player: "a", track_id: "1", track: "B" }));

summary("media-model");

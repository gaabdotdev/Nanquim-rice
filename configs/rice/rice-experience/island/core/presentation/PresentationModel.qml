import QtQuick
import Quickshell
import "MediaModel.js" as Media

// Modelo de apresentação da ilha. Guarda o estado recebido do adaptador da
// plataforma e prepara os dados que os componentes exibem.
// Não executa comandos de shell e não decide a geometria da superfície.
Item {
    id: model
    visible: false
    width: 0
    height: 0

    property var bridge: null
    property var media: ({ available: false, players: [], status: "stopped" })
    property var artworkByKey: ({})
    property var lyrics: ({ state: "unavailable", key: "", lines: [] })
    property var audio: ({ available: false })
    property var services: ({})
    property bool sessionLocked: false
    property bool doNotDisturb: false
    property var lastCommand: null
    property var pending: ({})
    property int commandSequence: 0
    property string expandedContext: "overview"
    property bool lyricsOpen: false
    property bool simulation: Quickshell.env("RICE_ISLAND_SIMULATION") === "1"
    property int mediaMessages: 0
    property int artworkMessages: 0
    property int discardedArtwork: 0
    property int lyricsMessages: 0
    property real clock: Date.now()
    property bool progressActive: false

    readonly property string artworkKey: media && media.available
        ? [media.player || "", media.track_id || "", media.track || ""].join("|")
        : ""
    readonly property var artwork: {
        var item = artworkByKey[artworkKey]
        if (item)
            return item
        if (media && media.artwork)
            return media.artwork
        return { available: false, local_path: null }
    }
    readonly property string artworkSource: artwork && artwork.available && artwork.local_path
        ? "file://" + encodeURI(String(artwork.local_path)).replace(/#/g, "%23").replace(/\?/g, "%3F")
        : ""
    readonly property bool playing: !!(media && media.available && media.status === "playing")
    readonly property var controls: Media.controlState(media)
    readonly property string lyricsState: Media.lyricsState(lyrics)
    readonly property real positionMs: Media.interpolate({
        positionMs: media ? media.position_ms : null,
        at: media ? media.position_at : clock,
        playing: playing,
        rate: media ? media.rate : 1,
        durationMs: media ? media.duration_ms : null
    }, clock)
    readonly property real progress: Media.progressFraction(positionMs, media ? media.duration_ms : 0)
    readonly property string elapsedText: Media.formatTime(positionMs)
    readonly property string durationText: Media.formatTime(media ? media.duration_ms : null)
    readonly property int lyricLine: lyricsState === "synchronized" ? Media.currentLine(lyrics.lines || [], positionMs) : -1

    signal commandFinished(var result)
    signal notificationPrivacyChanged(bool suppressed)

    function handleMessage(message) {
        if (!message || !message.kind)
            return
        switch (message.kind) {
        case "media":
            if (message.state) {
                media = message.state
                mediaMessages += 1
                if (message.state.artwork && message.state.artwork.available && message.state.artwork.local_path)
                    rememberArtwork(artworkKey, message.state.artwork)
            }
            break
        case "artwork":
            artworkMessages += 1
            if (message.key)
                rememberArtwork(String(message.key), {
                    available: message.available === true,
                    local_path: message.local_path || null,
                    loading: false,
                    reason: message.reason || ""
                })
            break
        case "artwork-discarded":
            discardedArtwork += 1
            break
        case "lyrics":
        case "lyrics-discarded":
            if (message.kind === "lyrics") {
                var next = {}
                for (var key in message)
                    next[key] = message[key]
                if (!next.lines)
                    next.lines = []
                lyrics = next
                lyricsMessages += 1
            }
            break
        case "audio":
            if (message.state)
                audio = message.state
            break
        case "service":
            var known = {}
            for (var name in services)
                known[name] = services[name]
            known[String(message.service)] = { available: message.available === true, detail: message.detail || "" }
            services = known
            break
        case "privacy":
            sessionLocked = message.locked === true
            doNotDisturb = message.do_not_disturb === true
            notificationPrivacyChanged(sessionLocked || doNotDisturb)
            break
        case "command-result":
            lastCommand = message
            var remaining = {}
            for (var pendingKey in pending) {
                if (pendingKey !== String(message.request || ""))
                    remaining[pendingKey] = pending[pendingKey]
            }
            pending = remaining
            commandFinished(message)
            break
        }
    }

    function rememberArtwork(key, value) {
        if (!key)
            return
        var copy = {}
        var keys = Object.keys(artworkByKey)
        for (var i = 0; i < keys.length; i++)
            copy[keys[i]] = artworkByKey[keys[i]]
        copy[key] = value
        var all = Object.keys(copy)
        while (all.length > 32) {
            delete copy[all.shift()]
        }
        artworkByKey = copy
    }

    function isPending(command) {
        for (var key in pending) {
            if (pending[key] === command)
                return true
        }
        return false
    }

    function sendCommand(command, extra, allowMock) {
        if (simulation && !allowMock) {
            lastCommand = { command: command, ok: false, simulated: true, message: "Modo de simulação: o comando não foi enviado ao player." }
            return ""
        }
        if (!bridge)
            return ""
        var body = extra || {}
        var request = bridge.command(command, body)
        var tracked = ["play", "pause", "play-pause", "next", "previous", "seek"].indexOf(command) >= 0
        if (request !== "" && tracked) {
            var next = {}
            for (var key in pending)
                next[key] = pending[key]
            next[request] = command
            pending = next
        }
        return request
    }

    function playback(command) {
        if (command === "play-pause" && !controls.playPause)
            return ""
        if (command === "next" && !controls.next)
            return ""
        if (command === "previous" && !controls.previous)
            return ""
        if (isPending(command))
            return ""
        return sendCommand(command)
    }

    function seek(positionMs) {
        if (!controls.seek || isPending("seek"))
            return ""
        return sendCommand("seek", { position_ms: Math.max(0, Math.round(positionMs)) })
    }

    function showMedia() {
        return sendCommand("show-media")
    }

    function refresh() {
        return sendCommand("refresh")
    }

    function snapshot() {
        return {
            media: {
                available: !!(media && media.available),
                player: media ? media.player || "" : "",
                identity: media ? media.identity || "" : "",
                status: media ? media.status || "" : "",
                title: media ? media.track || "" : "",
                artist: media ? media.artist || "" : "",
                album: media ? media.album || "" : "",
                durationMs: media ? media.duration_ms : null,
                positionMs: positionMs === null ? null : Math.round(positionMs),
                positionAnchorMs: media ? media.position_ms : null,
                rate: media ? media.rate : null,
                trackId: media ? media.track_id || "" : "",
                players: media && media.players ? media.players.map(function (item) {
                    return { player: item.player, status: item.status, identity: item.identity }
                }) : [],
                manualPlayer: media ? media.manual_player || null : null,
                capabilities: {
                    control: media ? media.can_control !== false : false,
                    seek: !!(media && media.can_seek),
                    next: !!(media && media.can_go_next),
                    previous: !!(media && media.can_go_previous),
                    play: media ? media.can_play !== false : false,
                    pause: media ? media.can_pause !== false : false
                },
                controls: controls
            },
            artwork: {
                key: artworkKey,
                available: !!(artwork && artwork.available),
                localPath: artwork ? artwork.local_path || null : null,
                loading: !!(artwork && artwork.loading),
                source: artworkSource,
                received: artworkMessages,
                discarded: discardedArtwork
            },
            lyrics: {
                state: lyricsState,
                provider: lyrics.provider || "",
                lines: lyrics.lines ? lyrics.lines.length : 0,
                currentLine: lyricLine,
                cached: lyrics.cached === true,
                open: lyricsOpen,
                message: Media.lyricsMessage(lyricsState)
            },
            audio: audio,
            services: services,
            privacy: { locked: sessionLocked, doNotDisturb: doNotDisturb },
            expandedContext: expandedContext,
            lastCommand: lastCommand,
            pendingCommands: Object.keys(pending).length,
            simulation: simulation,
            mediaMessages: mediaMessages
        }
    }

    // Atualiza o relógio usado pela interpolação somente enquanto o progresso
    // precisa acompanhar a reprodução.
    Timer {
        interval: 250
        repeat: true
        running: model.progressActive && model.playing
        onTriggered: model.clock = Date.now()
    }

    onPlayingChanged: clock = Date.now()
    onMediaChanged: clock = Date.now()

    // Ressincronização espaçada da posição enquanto o player expandido está
    // visível e a reprodução está em andamento.
    Timer {
        interval: 5000
        repeat: true
        running: model.progressActive && model.playing && !model.simulation
        onTriggered: model.refresh()
    }
}

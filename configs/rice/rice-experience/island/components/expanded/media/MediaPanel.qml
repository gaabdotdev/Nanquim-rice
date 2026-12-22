import QtQuick
import "../../../design/tokens"
import "../../../core/presentation/MediaModel.js" as Media

// Painel de mídia do estado expandido.
// Organização: capa à esquerda, nome e artista à direita, progresso,
// controles e seção de letras.
Item {
    id: panel

    property var presentation: null
    property var event: null
    property bool reducedMotion: false
    property real artworkSize: 112
    property real reveal: 1

    readonly property var media: presentation ? presentation.media : ({})
    readonly property var payload: event && event.payload ? event.payload : ({})
    readonly property bool mock: payload.mock === true && event && event.kind === "media"
    readonly property bool available: mock || !!(media && media.available)
    readonly property string title: mock ? String(payload.title || "Faixa de demonstração") : String(media.track || "")
    readonly property string artist: mock ? String(payload.artist || "") : String(media.artist || "")
    readonly property bool playing: mock ? payload.playing !== false : !!(media && media.status === "playing")
    readonly property string statusText: {
        if (!available)
            return "Nenhum player disponível"
        if (mock)
            return playing ? "" : "Pausado"
        if (media.status === "paused")
            return "Pausado"
        if (media.status === "stopped")
            return "Parado"
        return ""
    }
    readonly property var controls: presentation ? presentation.controls : ({})
    readonly property bool commandsAllowed: available && !mock && !(presentation && presentation.simulation)
    readonly property bool pending: presentation ? presentation.pendingCommands > 0 : false

    implicitHeight: content.implicitHeight

    signal commandRequested(string command)
    signal seekRequested(real positionMs)
    signal lyricsToggleRequested()

    Column {
        id: content
        width: parent.width
        spacing: 0

        Item { width: parent.width; height: 44 }

        Item {
            width: parent.width - Dimensions.expandedPadding * 2
            x: Dimensions.expandedPadding
            height: panel.artworkSize

            // Espaço reservado para a capa, desenhada pela camada compartilhada.
            Item {
                width: panel.artworkSize
                height: panel.artworkSize
            }

            TrackMetadata {
                x: panel.artworkSize + 20
                width: Math.max(80, parent.width - panel.artworkSize - 20)
                anchors.verticalCenter: parent.verticalCenter
                title: panel.title
                artist: panel.artist
                statusText: panel.statusText
            }
        }

        Item { width: parent.width; height: 16 }

        PlaybackProgress {
            width: parent.width - Dimensions.expandedPadding * 2
            x: Dimensions.expandedPadding
            fraction: panel.mock ? 0 : (panel.presentation ? panel.presentation.progress : 0)
            elapsedText: panel.mock ? "--:--" : (panel.presentation ? panel.presentation.elapsedText : "--:--")
            durationText: panel.mock ? "--:--" : (panel.presentation ? panel.presentation.durationText : "--:--")
            durationMs: panel.media && panel.media.duration_ms ? Number(panel.media.duration_ms) : 0
            seekEnabled: panel.commandsAllowed && panel.controls.seek === true
            pending: panel.presentation ? panel.presentation.isPending("seek") : false
            onSeekRequested: function (positionMs) { panel.seekRequested(positionMs) }
        }

        Item { width: parent.width; height: 8 }

        PlaybackControls {
            width: parent.width - Dimensions.expandedPadding * 2
            x: Dimensions.expandedPadding
            playing: panel.playing
            playPauseEnabled: panel.commandsAllowed && panel.controls.playPause === true
            nextEnabled: panel.commandsAllowed && panel.controls.next === true
            previousEnabled: panel.commandsAllowed && panel.controls.previous === true
            pending: panel.pending
            onPreviousRequested: panel.commandRequested("previous")
            onPlayPauseRequested: panel.commandRequested("play-pause")
            onNextRequested: panel.commandRequested("next")
        }

        Item { width: parent.width; height: lyrics.visible ? 12 : 0 }

        LyricsPanel {
            id: lyrics
            width: parent.width - Dimensions.expandedPadding * 2
            x: Dimensions.expandedPadding
            presentation: panel.mock ? null : panel.presentation
            open: panel.presentation ? panel.presentation.lyricsOpen : false
            reducedMotion: panel.reducedMotion
            onToggleRequested: panel.lyricsToggleRequested()
        }

        Item { width: parent.width; height: 12 }
    }

    // Informa se um ponto, em coordenadas do painel, está sobre um controle.
    function controlAt(px, py) {
        return findControl(panel, px, py)
    }

    function findControl(item, x, y) {
        if (!item.visible || item.opacity <= 0.01)
            return false
        var children = item.children
        for (var i = children.length - 1; i >= 0; i--) {
            var child = children[i]
            var local = item.mapToItem(child, x, y)
            if (child.objectName === "island-control" && child.enabled !== false && child.visible
                    && local.x >= 0 && local.y >= 0 && local.x <= child.width && local.y <= child.height)
                return true
            if (findControl(child, local.x, local.y))
                return true
        }
        return false
    }
}

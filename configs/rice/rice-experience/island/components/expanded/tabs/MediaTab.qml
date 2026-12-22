import QtQuick
import "../../../design/tokens"
import "../controls"
import "../media"

// Tab Mídia: reutiliza o painel de mídia da Fase 02 e acrescenta a
// alternância entre players quando há mais de um player ativo.
Item {
    id: mediaTab

    property var presentation: null
    property var event: null
    property bool reducedMotion: false

    signal commandRequested(string command)
    signal seekRequested(real positionMs)
    signal lyricsToggleRequested()
    signal playerRequested(string player)

    readonly property var players: presentation && presentation.media && presentation.media.players ? presentation.media.players : []
    readonly property bool multiplePlayers: players.length > 1
    readonly property real selectorHeight: multiplePlayers ? 52 : 0

    implicitHeight: selectorHeight + panel.implicitHeight

    Flow {
        id: selector
        visible: mediaTab.multiplePlayers
        x: Dimensions.expandedPadding
        y: 8
        width: parent.width - Dimensions.expandedPadding * 2
        height: 44
        spacing: 8

        Repeater {
            model: mediaTab.multiplePlayers ? mediaTab.players : []
            ActionButton {
                required property var modelData
                label: String(modelData.identity || modelData.player) + (modelData.status === "playing" ? " · reproduzindo" : "")
                selected: mediaTab.presentation && mediaTab.presentation.media && modelData.player === mediaTab.presentation.media.player
                onActivated: mediaTab.playerRequested(String(modelData.player))
            }
        }
    }

    MediaPanel {
        id: panel
        y: mediaTab.selectorHeight
        width: parent.width
        presentation: mediaTab.presentation
        event: mediaTab.event
        reducedMotion: mediaTab.reducedMotion
        onCommandRequested: function (command) { mediaTab.commandRequested(command) }
        onSeekRequested: function (positionMs) { mediaTab.seekRequested(positionMs) }
        onLyricsToggleRequested: mediaTab.lyricsToggleRequested()
    }

    function controlAt(px, py) {
        return panel.controlAt(px, py)
    }
}

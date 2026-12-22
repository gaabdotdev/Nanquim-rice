import QtQuick
import "../../design/tokens"
import "../shared"

// Conteúdo musical da cápsula: espaço da capa à esquerda, nome da faixa
// e barras do cava à direita.
// A capa é desenhada pela camada compartilhada, que acompanha a expansão.
Item {
    id: compact

    property var event: null
    property var presentation: null
    property real artworkSize: 22
    property bool barsActive: true

    readonly property var payload: event && event.payload ? event.payload : ({})
    readonly property bool mock: payload.mock === true
    readonly property bool live: !mock && presentation && presentation.media && presentation.media.available
    readonly property string title: {
        if (live && presentation.media.track)
            return String(presentation.media.track)
        return String(payload.title || "Faixa sem título")
    }
    readonly property bool paused: {
        if (live)
            return presentation.media.status === "paused"
        if (payload.status)
            return payload.status === "paused"
        return payload.playing === false
    }

    readonly property real barsWidth: 60
    readonly property real desiredWidth: Dimensions.compactPadding * 2
        + artworkSize + 10
        + titleMetrics.advanceWidth
        + 12
        + (paused ? pauseMetrics.advanceWidth + 12 : 0)
        + barsWidth

    TextMetrics {
        id: titleMetrics
        font.family: Colors.fontFamily
        font.pixelSize: 12
        font.weight: Font.Medium
        text: compact.title
    }
    TextMetrics {
        id: pauseMetrics
        font.family: Colors.fontFamily
        font.pixelSize: 10
        text: "Pausado"
    }

    Item {
        width: compact.artworkSize
        height: parent.height
        x: Dimensions.compactPadding
    }

    Text {
        id: titleText
        x: Dimensions.compactPadding + compact.artworkSize + 10
        width: Math.max(40, bars.x - x - 12 - (pauseLabel.visible ? pauseLabel.width + 12 : 0))
        height: parent.height
        text: compact.title
        color: Colors.textPrimary
        font.family: Colors.fontFamily
        font.pixelSize: 12
        font.weight: Font.Medium
        elide: Text.ElideRight
        maximumLineCount: 1
        verticalAlignment: Text.AlignVCenter
    }

    Text {
        id: pauseLabel
        visible: compact.paused
        anchors.right: bars.left
        anchors.rightMargin: 12
        height: parent.height
        text: "Pausado"
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 10
        verticalAlignment: Text.AlignVCenter
    }

    CavaBars {
        id: bars
        anchors.right: parent.right
        anchors.rightMargin: Dimensions.compactPadding
        anchors.verticalCenter: parent.verticalCenter
        width: compact.barsWidth
        height: 16
        active: compact.barsActive && compact.visible
        playing: !compact.paused
        barColor: Colors.textPrimary
    }

    Accessible.role: Accessible.StaticText
    Accessible.name: title + (paused ? ". Pausado" : "")
}

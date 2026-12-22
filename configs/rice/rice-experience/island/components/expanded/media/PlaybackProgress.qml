import QtQuick
import "../../../design/tokens"
import "../../../core/presentation/MediaModel.js" as Media

// Barra de progresso com tempo decorrido e duração.
// O arraste altera apenas a prévia local. A posição é enviada ao player
// quando o arraste termina, e o valor exibido volta a seguir o serviço.
Item {
    id: progress

    property real fraction: 0
    property string elapsedText: "--:--"
    property string durationText: "--:--"
    property real durationMs: 0
    property bool seekEnabled: false
    property bool pending: false
    property bool dragging: false
    property real dragFraction: 0

    signal seekRequested(real positionMs)

    implicitHeight: 44
    readonly property real shownFraction: dragging ? dragFraction : fraction
    readonly property string shownElapsed: dragging ? Media.formatTime(dragFraction * durationMs) : elapsedText

    function fractionAt(x) {
        return Math.max(0, Math.min(1, (x - track.x) / Math.max(1, track.width)))
    }

    Item {
        id: trackArea
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 28

        Rectangle {
            id: track
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            height: 4
            radius: 2
            color: Colors.islandSurface

            Rectangle {
                width: parent.width * progress.shownFraction
                height: parent.height
                radius: 2
                color: progress.seekEnabled ? Colors.textPrimary : Colors.textSecondary
            }
        }

        Rectangle {
            visible: progress.seekEnabled
            width: 12
            height: 12
            radius: 6
            color: Colors.textPrimary
            x: track.x + track.width * progress.shownFraction - width / 2
            anchors.verticalCenter: track.verticalCenter
            scale: progress.dragging ? 1.15 : 1
        }

        MouseArea {
            id: seekArea
            objectName: "island-control"
            anchors.fill: parent
            enabled: progress.seekEnabled && !progress.pending
            hoverEnabled: true
            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            preventStealing: true

            onPressed: function (mouse) {
                progress.dragging = true
                progress.dragFraction = progress.fractionAt(mouse.x)
            }
            onPositionChanged: function (mouse) {
                if (progress.dragging)
                    progress.dragFraction = progress.fractionAt(mouse.x)
            }
            onReleased: function (mouse) {
                if (!progress.dragging)
                    return
                progress.dragFraction = progress.fractionAt(mouse.x)
                progress.dragging = false
                progress.seekRequested(progress.dragFraction * progress.durationMs)
            }
            onCanceled: progress.dragging = false
        }
    }

    Text {
        anchors.left: parent.left
        anchors.top: trackArea.bottom
        text: progress.shownElapsed
        color: Colors.textSecondary
        font.family: Colors.fontFamily
        font.pixelSize: 11
        font.features: ({ "tnum": 1 })
    }

    Text {
        anchors.right: parent.right
        anchors.top: trackArea.bottom
        text: progress.durationText
        color: Colors.textSecondary
        font.family: Colors.fontFamily
        font.pixelSize: 11
        font.features: ({ "tnum": 1 })
    }

    Keys.onLeftPressed: if (seekEnabled) seekRequested(Math.max(0, fraction * durationMs - 5000))
    Keys.onRightPressed: if (seekEnabled) seekRequested(Math.min(durationMs, fraction * durationMs + 5000))
    activeFocusOnTab: seekEnabled
    focus: true

    Rectangle {
        anchors.fill: parent
        radius: 6
        color: "transparent"
        border.width: progress.activeFocus ? 1 : 0
        border.color: Colors.textSecondary
    }

    Accessible.role: Accessible.Slider
    Accessible.name: "Progresso da reprodução, " + shownElapsed + " de " + durationText
    Accessible.focusable: seekEnabled
}

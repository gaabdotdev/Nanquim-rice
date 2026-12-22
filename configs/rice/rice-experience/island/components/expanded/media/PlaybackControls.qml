import QtQuick
import QtQuick.Shapes
import "../../../design/tokens"

// Controles de reprodução. Ações que o player não oferece ficam desativadas.
Item {
    id: controls

    property bool playing: false
    property bool playPauseEnabled: false
    property bool nextEnabled: false
    property bool previousEnabled: false
    property bool pending: false

    signal previousRequested()
    signal playPauseRequested()
    signal nextRequested()

    implicitHeight: 44

    component ControlButton: Item {
        id: button
        property string action: ""
        property string label: ""
        property bool available: true
        property bool primary: false
        signal activated()

        width: 44
        height: 44
        opacity: available && !controls.pending ? 1 : 0.35
        activeFocusOnTab: available
        focus: true

        Rectangle {
            anchors.centerIn: parent
            width: button.primary ? 44 : 40
            height: width
            radius: width / 2
            color: area.pressed && button.available ? Colors.selection
                : (button.activeFocus ? Colors.selection : (button.primary ? Colors.islandSurface : "transparent"))
            border.width: button.activeFocus ? 1 : 0
            border.color: Colors.textSecondary
        }

        Shape {
            anchors.centerIn: parent
            width: 18
            height: 18
            preferredRendererType: Shape.CurveRenderer
            antialiasing: true

            ShapePath {
                strokeWidth: 0
                fillColor: Colors.textPrimary
                strokeColor: "transparent"
                startX: button.action === "play" ? 5 : (button.action === "pause" ? 4 : (button.action === "next" ? 2 : 16))
                startY: button.action === "pause" ? 2 : 2

                // Reproduzir
                PathLine { x: button.action === "play" ? 16 : (button.action === "pause" ? 7 : (button.action === "next" ? 12 : 6)); y: button.action === "pause" ? 2 : 9 }
                PathLine { x: button.action === "play" ? 5 : (button.action === "pause" ? 7 : (button.action === "next" ? 2 : 16)); y: button.action === "pause" ? 16 : 16 }
                PathLine { x: button.action === "play" ? 5 : (button.action === "pause" ? 4 : (button.action === "next" ? 2 : 16)); y: button.action === "pause" ? 16 : 2 }
            }
            ShapePath {
                strokeWidth: 0
                fillColor: button.action === "pause" || button.action === "next" || button.action === "previous" ? Colors.textPrimary : "transparent"
                strokeColor: "transparent"
                startX: button.action === "pause" ? 11 : (button.action === "next" ? 13 : 2)
                startY: 2
                PathLine { x: button.action === "pause" ? 14 : (button.action === "next" ? 15 : 4); y: 2 }
                PathLine { x: button.action === "pause" ? 14 : (button.action === "next" ? 15 : 4); y: 16 }
                PathLine { x: button.action === "pause" ? 11 : (button.action === "next" ? 13 : 2); y: 16 }
                PathLine { x: button.action === "pause" ? 11 : (button.action === "next" ? 13 : 2); y: 2 }
            }
        }

        MouseArea {
            id: area
            objectName: "island-control"
            anchors.fill: parent
            enabled: button.available && !controls.pending
            hoverEnabled: true
            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: button.activated()
        }

        Keys.onReturnPressed: if (available && !controls.pending) activated()
        Keys.onEnterPressed: if (available && !controls.pending) activated()
        Keys.onSpacePressed: if (available && !controls.pending) activated()

        Accessible.role: Accessible.Button
        Accessible.name: label + (available ? "" : ", indisponível")
        Accessible.focusable: available
        Accessible.onPressAction: if (available && !controls.pending) activated()
    }

    Row {
        anchors.centerIn: parent
        spacing: 24

        ControlButton {
            action: "previous"
            label: "Faixa anterior"
            available: controls.previousEnabled
            onActivated: controls.previousRequested()
        }
        ControlButton {
            action: controls.playing ? "pause" : "play"
            label: controls.playing ? "Pausar" : "Reproduzir"
            available: controls.playPauseEnabled
            primary: true
            onActivated: controls.playPauseRequested()
        }
        ControlButton {
            action: "next"
            label: "Próxima faixa"
            available: controls.nextEnabled
            onActivated: controls.nextRequested()
        }
    }
}

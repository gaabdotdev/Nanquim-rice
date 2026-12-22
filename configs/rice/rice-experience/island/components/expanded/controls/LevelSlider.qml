import QtQuick
import "../../../design/tokens"

// Controle deslizante de nível, usado por volume e brilho.
// O arraste mostra uma prévia local e o valor é enviado ao soltar.
Item {
    id: slider

    property string label: ""
    property int value: 0
    property bool available: true
    property bool pending: false
    property bool muted: false
    property bool dragging: false
    property int dragValue: 0
    property int step: 5

    signal changeRequested(int value)

    implicitHeight: 44
    readonly property int shown: dragging ? dragValue : Math.max(0, Math.min(100, value))
    activeFocusOnTab: available
    focus: true
    opacity: available ? 1 : 0.4

    function valueAt(x) {
        return Math.round(Math.max(0, Math.min(1, (x - track.x) / Math.max(1, track.width))) * 100)
    }

    Rectangle {
        id: track
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: 52
        anchors.verticalCenter: parent.verticalCenter
        height: 8
        radius: 4
        color: Colors.islandSurface
        border.width: 1
        border.color: Colors.border

        Rectangle {
            width: parent.width * slider.shown / 100
            height: parent.height
            radius: 4
            color: slider.muted ? Colors.textMuted : (slider.available ? Colors.textPrimary : Colors.textMuted)
        }
    }

    Rectangle {
        visible: slider.available
        width: 14
        height: 14
        radius: 7
        color: slider.muted ? Colors.textSecondary : Colors.textPrimary
        x: track.x + track.width * slider.shown / 100 - width / 2
        anchors.verticalCenter: parent.verticalCenter
    }

    Text {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 44
        horizontalAlignment: Text.AlignRight
        text: !slider.available ? "—" : (slider.muted ? "Mudo" : slider.shown + "%")
        color: Colors.textPrimary
        font.family: Colors.fontFamily
        font.pixelSize: 12
        font.features: ({ "tnum": 1 })
    }

    MouseArea {
        objectName: "island-control"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: 44
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        enabled: slider.available && !slider.pending
        hoverEnabled: true
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        preventStealing: true
        onPressed: function (mouse) {
            slider.dragging = true
            slider.dragValue = slider.valueAt(mouse.x)
        }
        onPositionChanged: function (mouse) {
            if (slider.dragging)
                slider.dragValue = slider.valueAt(mouse.x)
        }
        onReleased: function (mouse) {
            if (!slider.dragging)
                return
            slider.dragValue = slider.valueAt(mouse.x)
            slider.dragging = false
            slider.changeRequested(slider.dragValue)
        }
        onCanceled: slider.dragging = false
    }

    Rectangle {
        anchors.fill: parent
        radius: 6
        color: "transparent"
        border.width: slider.activeFocus ? 1 : 0
        border.color: Colors.textSecondary
    }

    Keys.onLeftPressed: if (available) changeRequested(Math.max(0, value - step))
    Keys.onRightPressed: if (available) changeRequested(Math.min(100, value + step))
    Keys.onDownPressed: if (available) changeRequested(Math.max(0, value - step))
    Keys.onUpPressed: if (available) changeRequested(Math.min(100, value + step))

    Accessible.role: Accessible.Slider
    Accessible.name: label + ", " + (muted ? "mudo" : shown + "%") + (available ? "" : ", indisponível")
    Accessible.focusable: available
}

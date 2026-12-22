import QtQuick
import "../../../design/tokens"
import "../../shared"

// Slider grosso de volume. O texto permanece legível quando o preenchimento
// passa por baixo dele, por meio de uma segunda cópia recortada e invertida.
Item {
    id: slider

    property int value: 0
    property bool muted: false
    property bool available: true
    property bool pending: false
    property bool dragging: false
    property int dragValue: 0
    property int step: 5

    signal changeRequested(int value)

    implicitHeight: 72
    readonly property int shown: dragging ? dragValue : Math.max(0, Math.min(100, Math.round(value)))
    readonly property real fraction: muted ? 0 : shown / 100
    readonly property string valueText: !available ? "—" : (muted ? "Mudo" : shown + "%")
    activeFocusOnTab: available
    focus: true
    opacity: available ? 1 : 0.45

    function valueAt(x) {
        return Math.round(Math.max(0, Math.min(1, x / Math.max(1, width))) * 100)
    }

    Rectangle {
        id: track
        anchors.fill: parent
        radius: Dimensions.cardRadius
        color: area.containsMouse && slider.available ? Colors.surfaceHover : Colors.islandSurface
        border.width: 1
        border.color: slider.activeFocus || area.containsMouse ? Colors.borderHover : Colors.border
        clip: true

        Rectangle {
            id: fill
            width: parent.width * slider.fraction
            height: parent.height
            color: Colors.invertedBackground
        }
    }

    Item {
        id: content
        anchors.fill: parent

        ControlIcons {
            anchors.left: parent.left
            anchors.leftMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            width: 18
            height: 18
            kind: "volume"
            muted: slider.muted
            color: Colors.textPrimary
        }

        Text {
            anchors.right: parent.right
            anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            text: slider.valueText
            color: Colors.textPrimary
            font.family: Colors.fontFamily
            font.pixelSize: 14
            font.weight: Font.Medium
            font.features: ({ "tnum": 1 })
        }
    }

    // Cópia invertida, visível apenas sobre a parte preenchida.
    Item {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        clip: true
        width: parent.width * slider.fraction

        Item {
            width: slider.width
            height: slider.height

            ControlIcons {
                anchors.left: parent.left
                anchors.leftMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                kind: "volume"
                muted: slider.muted
                color: Colors.invertedText
            }

            Text {
                anchors.right: parent.right
                anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: slider.valueText
                color: Colors.invertedText
                font.family: Colors.fontFamily
                font.pixelSize: 14
                font.weight: Font.Medium
                font.features: ({ "tnum": 1 })
            }
        }
    }

    MouseArea {
        id: area
        objectName: "island-control"
        anchors.fill: parent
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

    Keys.onLeftPressed: if (available) changeRequested(Math.max(0, value - step))
    Keys.onRightPressed: if (available) changeRequested(Math.min(100, value + step))
    Keys.onDownPressed: if (available) changeRequested(Math.max(0, value - step))
    Keys.onUpPressed: if (available) changeRequested(Math.min(100, value + step))

    Accessible.role: Accessible.Slider
    Accessible.name: "Volume, " + (muted ? "mudo" : shown + "%") + (available ? "" : ", indisponível")
    Accessible.focusable: available
}

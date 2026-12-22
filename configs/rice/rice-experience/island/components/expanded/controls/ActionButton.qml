import QtQuick
import "../../../design/tokens"

// Botão de ação das subtelas. A área interativa tem pelo menos 44 px de altura.
Item {
    id: button

    property string label: ""
    property bool available: true
    property bool selected: false
    property bool pending: false
    property bool confirm: false
    property real minimumWidth: 44

    signal activated()

    implicitWidth: Math.max(minimumWidth, caption.implicitWidth + 24)
    implicitHeight: 44
    opacity: (available || selected) && !pending ? 1 : 0.4
    activeFocusOnTab: available && !pending
    focus: true

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        height: 32
        radius: Dimensions.controlRadius
        color: button.selected ? Colors.invertedBackground
            : (area.pressed && button.available ? Colors.border : (area.containsMouse && button.available ? Colors.surfaceHover : Colors.islandSurface))
        border.width: 1
        border.color: button.selected ? Colors.invertedBackground
            : (button.activeFocus || button.confirm || (area.containsMouse && button.available) ? Colors.borderHover : Colors.border)

        Behavior on color {
            enabled: !button.reduced
            ColorAnimation { duration: button.reduced ? 0 : 120 }
        }
    }

    property bool reduced: true

    Text {
        id: caption
        anchors.centerIn: parent
        text: button.pending ? "Aguarde…" : button.label
        color: button.selected ? Colors.invertedText : (button.confirm ? Colors.textPrimary : Colors.textPrimary)
        font.family: Colors.fontFamily
        font.pixelSize: 12
        font.weight: button.selected ? Font.Medium : Font.Normal
        elide: Text.ElideRight
        width: Math.min(implicitWidth, parent.width - 16)
        horizontalAlignment: Text.AlignHCenter
    }

    MouseArea {
        id: area
        objectName: "island-control"
        anchors.fill: parent
        enabled: button.available && !button.pending
        hoverEnabled: true
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: button.activated()
    }

    Keys.onReturnPressed: if (available && !pending) activated()
    Keys.onEnterPressed: if (available && !pending) activated()
    Keys.onSpacePressed: if (available && !pending) activated()

    Accessible.role: Accessible.Button
    Accessible.name: label + (available ? "" : ", indisponível") + (selected ? ", selecionado" : "")
    Accessible.focusable: available
    Accessible.onPressAction: if (available && !pending) activated()
}

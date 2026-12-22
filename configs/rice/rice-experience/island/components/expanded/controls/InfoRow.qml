import QtQuick
import "../../../design/tokens"

// Linha de informação com rótulo, valor e, quando houver, uma ação.
Item {
    id: row

    property string label: ""
    property string value: ""
    property string detail: ""
    property bool unavailable: false
    property bool actionable: false
    property string target: ""

    signal activated(string target)

    implicitHeight: detail !== "" ? 60 : 48

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: 2
        anchors.bottomMargin: 2
        radius: Dimensions.controlRadius
        color: row.activeFocus ? Colors.surfaceHover : (area.containsMouse && row.actionable ? Colors.surfaceHover : Colors.islandSurface)
        border.width: 1
        border.color: row.activeFocus || (area.containsMouse && row.actionable) ? Colors.borderHover : Colors.border
    }

    Column {
        anchors.left: parent.left
        anchors.leftMargin: 12
        anchors.right: parent.right
        anchors.rightMargin: row.actionable ? 28 : 12
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2

        Row {
            width: parent.width
            spacing: 12
            Text {
                width: Math.min(implicitWidth, parent.width * 0.55)
                text: row.label
                color: Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 13
                elide: Text.ElideRight
            }
            Text {
                width: parent.width - x
                text: row.value
                color: row.unavailable ? Colors.textMuted : Colors.textSecondary
                font.family: Colors.fontFamily
                font.pixelSize: 12
                horizontalAlignment: Text.AlignRight
                elide: Text.ElideRight
                font.features: ({ "tnum": 1 })
            }
        }
        Text {
            visible: row.detail !== ""
            width: parent.width
            text: row.detail
            color: Colors.textMuted
            font.family: Colors.fontFamily
            font.pixelSize: 11
            elide: Text.ElideRight
        }
    }

    Text {
        visible: row.actionable
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: "›"
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 16
    }

    MouseArea {
        id: area
        objectName: row.actionable ? "island-control" : ""
        anchors.fill: parent
        enabled: row.actionable
        hoverEnabled: true
        cursorShape: row.actionable ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: row.activated(row.target)
    }

    activeFocusOnTab: actionable
    focus: true
    Keys.onReturnPressed: if (actionable) activated(target)
    Keys.onEnterPressed: if (actionable) activated(target)
    Keys.onSpacePressed: if (actionable) activated(target)

    Accessible.role: actionable ? Accessible.Button : Accessible.StaticText
    Accessible.name: label + ", " + value + (detail !== "" ? ", " + detail : "")
    Accessible.focusable: actionable
}

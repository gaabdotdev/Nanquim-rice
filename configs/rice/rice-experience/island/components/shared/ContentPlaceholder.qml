import QtQuick
import "../../design/tokens"

// Área demonstrativa do painel expandido. Não executa ações do sistema.
Rectangle {
    id: area

    property string title: ""
    property string status: ""
    property string detail: ""
    property string meta: ""
    property real reveal: 1
    property bool highlighted: false

    radius: 14
    color: highlighted ? Colors.selection : Colors.islandBackgroundAlt
    border.width: 1
    border.color: highlighted ? Colors.selection : Colors.border
    opacity: reveal
    clip: true

    transform: Translate {
        y: (1 - area.reveal) * 8
    }
    scale: 0.985 + area.reveal * 0.015

    Column {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 6

        Row {
            width: parent.width
            spacing: 8

            Text {
                width: parent.width - statusText.implicitWidth - 8
                text: area.title
                color: Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 13
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
            Text {
                id: statusText
                text: area.status
                color: Colors.textSecondary
                font.family: Colors.fontFamily
                font.pixelSize: 11
            }
        }

        Text {
            width: parent.width
            text: area.detail
            color: Colors.textSecondary
            font.family: Colors.fontFamily
            font.pixelSize: 12
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }

        Item { width: 1; height: Math.max(0, parent.height - 14 - 6 - 16 - 6 - metaText.implicitHeight - 28) }

        Text {
            id: metaText
            width: parent.width
            text: area.meta
            color: Colors.textMuted
            font.family: Colors.fontFamily
            font.pixelSize: 10
            elide: Text.ElideRight
        }
    }

    Accessible.role: Accessible.Pane
    Accessible.name: title + ". " + status + ". " + detail
}

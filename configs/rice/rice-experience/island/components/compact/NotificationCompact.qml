import QtQuick
import "../../design/tokens"
import "../shared"

// Notificação na cápsula: ícone, título, resumo e origem.
// Tarefas com falha recebem o acento crítico no ícone.
Item {
    id: compact

    property var event: null

    readonly property var payload: event && event.payload ? event.payload : ({})
    readonly property string title: String(payload.title || "Notificação")
    readonly property string detail: String(payload.body || payload.summary || "")
    readonly property string source: String(payload.source || (event && event.kind === "system" ? "Simulado" : ""))
    readonly property bool urgent: Number(payload.urgency) === 2
    readonly property string iconPath: payload.icon ? String(payload.icon) : ""
    readonly property string trailing: urgent ? "Urgente" : source
    readonly property string eventType: event ? String(event.type || event.originalType || "") : ""
    readonly property bool failed: eventType.indexOf("failed") >= 0
        || eventType.indexOf("interrupted") >= 0
        || (event && String(event.status || "") === "failed")
    readonly property bool notificationIcon: !(event && event.kind === "system")

    readonly property real desiredWidth: Dimensions.compactPadding * 2
        + 20 + 8
        + Math.max(titleMetrics.advanceWidth, detail !== "" ? detailMetrics.advanceWidth : 0)
        + (trailing !== "" ? 12 + Math.min(trailingMetrics.advanceWidth, 140) : 0)

    TextMetrics {
        id: titleMetrics
        font.family: Colors.fontFamily
        font.pixelSize: 12
        font.weight: Font.Medium
        text: compact.title
    }
    TextMetrics {
        id: detailMetrics
        font.family: Colors.fontFamily
        font.pixelSize: 10
        text: compact.detail
    }
    TextMetrics {
        id: trailingMetrics
        font.family: Colors.fontFamily
        font.pixelSize: 10
        text: compact.trailing
    }

    Row {
        anchors.fill: parent
        anchors.leftMargin: Dimensions.compactPadding
        anchors.rightMargin: Dimensions.compactPadding
        spacing: 8

        Item {
            width: 20
            height: parent.height

            IslandIcons {
                visible: iconImage.status !== Image.Ready
                anchors.centerIn: parent
                width: 16
                height: 16
                kind: compact.notificationIcon ? "notification" : "system"
                color: compact.failed ? Colors.critical : Colors.textPrimary
            }

            Image {
                id: iconImage
                anchors.centerIn: parent
                width: 18
                height: 18
                source: compact.iconPath !== "" && !compact.failed ? "file://" + encodeURI(compact.iconPath) : ""
                asynchronous: true
                cache: true
                fillMode: Image.PreserveAspectFit
                visible: status === Image.Ready
                sourceSize.width: 36
                sourceSize.height: 36
            }
        }

        Column {
            width: Math.max(40, parent.width - 20 - 8 - (trailingText.visible ? trailingBox.width + 12 : 0))
            anchors.verticalCenter: parent.verticalCenter
            spacing: 0

            Text {
                width: parent.width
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
                width: parent.width
                text: compact.detail
                color: Colors.textSecondary
                font.family: Colors.fontFamily
                font.pixelSize: 10
                elide: Text.ElideRight
                maximumLineCount: 1
                visible: compact.detail !== ""
            }
        }

        Item {
            id: trailingBox
            visible: compact.trailing !== ""
            width: visible ? trailingText.width : 0
            height: parent.height

            Text {
                id: trailingText
                visible: compact.trailing !== ""
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                text: compact.trailing
                color: compact.failed ? Colors.critical : Colors.textMuted
                font.family: Colors.fontFamily
                font.pixelSize: 10
                elide: Text.ElideRight
                width: Math.min(implicitWidth, 140)
            }
        }
    }

    Accessible.role: Accessible.StaticText
    Accessible.name: (source ? source + ". " : "") + title + (detail ? ". " + detail : "") + (urgent ? ". Urgente" : "") + (failed ? ". Falhou" : "")
}

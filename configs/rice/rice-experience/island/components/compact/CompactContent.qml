import QtQuick
import "../../design/tokens"
import "../shared"

// Conteúdo da cápsula. Apenas um conteúdo principal ocupa a cápsula por vez.
Item {
    id: compact

    property var event: null
    property real reveal: 1
    property var presentation: null
    property bool reducedMotion: false

    clip: true
    opacity: reveal

    readonly property string kind: event ? String(event.kind || "notification") : "notification"
    readonly property var payload: event && event.payload ? event.payload : ({})

    readonly property string title: String(payload.title || "Notificação")
    readonly property string detail: String(payload.body || "")
    readonly property string source: String(payload.source || "Simulado")

    readonly property real desiredWidth: kind === "media" ? mediaContent.desiredWidth
        : kind === "volume" ? volumeContent.desiredWidth
        : notificationContent.desiredWidth

    transform: Translate {
        y: (1 - compact.reveal) * 3
    }

    MediaCompact {
        id: mediaContent
        anchors.fill: parent
        visible: compact.kind === "media"
        event: compact.event
        presentation: compact.presentation
        barsActive: compact.visible && compact.reveal > 0.05
    }

    VolumeCompact {
        id: volumeContent
        anchors.fill: parent
        visible: compact.kind === "volume"
        event: compact.event
        reducedMotion: compact.reducedMotion
    }

    NotificationCompact {
        id: notificationContent
        anchors.fill: parent
        visible: compact.kind === "notification" || compact.kind === "system"
        event: compact.event
    }

    Accessible.role: Accessible.StaticText
    Accessible.name: compact.kind === "media" ? String(payload.title || "Música")
        : compact.kind === "volume" ? (payload.muted === true ? "Silenciado" : "Volume")
        : title + (detail ? ". " + detail : "")
}

pragma Singleton
import QtQuick

// Tokens do Control Center industrial da RICE Island.
QtObject {
    readonly property color islandBackground: "#050505"
    readonly property color islandBackgroundAlt: "#141414"
    readonly property color islandSurface: "#141414"
    readonly property color surfaceHover: "#1A1A1A"

    readonly property color textPrimary: "#F4F2EC"
    readonly property color textSecondary: "#71717A"
    readonly property color textMuted: "#71717A"

    readonly property color border: "#27272A"
    readonly property color borderHover: "#3F3F46"
    readonly property color idleBorder: "#3F3F46"
    readonly property color selection: "#1A1A1A"

    readonly property color invertedBackground: "#F4F2EC"
    readonly property color invertedText: "#050505"
    readonly property color critical: "#EF4444"

    readonly property string fontFamily: "JetBrains Mono"
}

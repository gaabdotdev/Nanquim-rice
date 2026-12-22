import QtQuick
import "../../design/tokens"
import "../shared"

// Indicador de volume da cápsula: ícone, barra proporcional e percentual.
Item {
    id: compact

    property var event: null
    property bool reducedMotion: false

    readonly property var payload: event && event.payload ? event.payload : ({})
    readonly property bool muted: payload.muted === true
    readonly property int volume: Math.max(0, Math.min(100, Math.round(Number(payload.volume !== undefined ? payload.volume : 0))))
    readonly property real fraction: Math.max(0, Math.min(1, volume / 100))
    readonly property real desiredWidth: 248

    Row {
        anchors.fill: parent
        anchors.leftMargin: Dimensions.compactPadding
        anchors.rightMargin: Dimensions.compactPadding
        spacing: 10

        Item {
            width: 20
            height: parent.height

            IslandIcons {
                anchors.centerIn: parent
                width: 16
                height: 16
                kind: "volume"
                muted: compact.muted
                color: Colors.textPrimary
            }
        }

        Item {
            width: Math.max(40, parent.width - 20 - 10 - trailing.width - 10)
            height: parent.height

            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                height: 6
                radius: 3
                color: Colors.islandSurface
                border.width: 1
                border.color: Colors.border

                Rectangle {
                    width: compact.muted ? 0 : parent.width * compact.fraction
                    height: parent.height
                    radius: 3
                    color: Colors.textPrimary
                    Behavior on width {
                        enabled: !compact.reducedMotion
                        NumberAnimation {
                            duration: 140
                            easing.type: Easing.OutCubic
                        }
                    }
                }
            }
        }

        Item {
            id: trailing
            width: 44
            height: parent.height

            Text {
                anchors.fill: parent
                horizontalAlignment: Text.AlignRight
                verticalAlignment: Text.AlignVCenter
                text: compact.muted ? "Mudo" : compact.volume + "%"
                color: Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 12
                font.weight: Font.Medium
                font.features: ({ "tnum": 1 })
            }
        }
    }

    Accessible.role: Accessible.StaticText
    Accessible.name: muted ? "Silenciado" : ("Volume " + volume + "%")
}

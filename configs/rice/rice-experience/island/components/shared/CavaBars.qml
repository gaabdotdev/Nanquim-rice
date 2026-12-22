import QtQuick
import Quickshell
import Quickshell.Io
import "../../design/tokens"

// Barras leves alimentadas pela saída bruta do cava.
// O processo só permanece ativo enquanto as barras estão visíveis.
Item {
    id: bars

    property bool active: true
    property bool playing: true
    property color barColor: Colors.textSecondary
    property int barCount: 12
    property var levels: []

    implicitWidth: 64
    implicitHeight: 16

    readonly property string configPath: {
        var url = Qt.resolvedUrl("../../design/cava.conf").toString()
        return url.indexOf("file://") === 0 ? decodeURIComponent(url.substring(7)) : url
    }

    function levelAt(index) {
        if (!playing || index >= levels.length)
            return 0
        var value = Number(levels[index])
        if (!isFinite(value))
            return 0
        return Math.max(0, Math.min(100, value)) / 100
    }

    Process {
        id: cava
        running: bars.active && bars.visible && bars.playing
        command: ["cava", "-p", bars.configPath]

        stdout: SplitParser {
            splitMarker: "\n"
            onRead: function (line) {
                if (!line)
                    return
                var parts = String(line).split(";")
                var next = []
                for (var i = 0; i < parts.length; i++) {
                    if (parts[i] === "")
                        continue
                    next.push(Number(parts[i]))
                }
                if (next.length > 0)
                    bars.levels = next
            }
        }
    }

    Row {
        anchors.fill: parent
        spacing: 2

        Repeater {
            model: bars.barCount
            Item {
                required property int index
                width: Math.max(2, (bars.width - (bars.barCount - 1) * 2) / bars.barCount)
                height: bars.height

                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    width: parent.width
                    radius: 1
                    color: bars.barColor
                    height: Math.max(2, parent.height * Math.max(0.08, bars.levelAt(index)))
                    opacity: bars.playing ? 1 : 0.45

                    Behavior on height {
                        enabled: bars.playing
                        NumberAnimation { duration: 60 }
                    }
                }
            }
        }
    }
}

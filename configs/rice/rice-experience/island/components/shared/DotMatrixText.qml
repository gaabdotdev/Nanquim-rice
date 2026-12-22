import QtQuick
import "../../design/tokens"

// Texto em matriz de pontos, usado no relógio do Control Center.
Item {
    id: matrix

    property string text: ""
    property color color: Colors.textPrimary
    property real dotSize: 4
    property real dotGap: 2

    readonly property var glyphs: ({
        "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
        "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
        "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
        "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
        "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
        "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
        "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
        "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
        "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
        "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
        ":": ["0", "0", "1", "0", "1", "0", "0"]
    })

    readonly property real cell: dotSize + dotGap
    readonly property real glyphWidth: 5 * cell - dotGap
    readonly property real colonWidth: cell - dotGap

    implicitHeight: 7 * cell - dotGap
    implicitWidth: {
        var total = 0
        for (var i = 0; i < text.length; i++) {
            total += text.charAt(i) === ":" ? colonWidth : glyphWidth
            if (i < text.length - 1)
                total += cell
        }
        return total
    }

    Row {
        spacing: matrix.cell
        Repeater {
            model: matrix.text.length
            Item {
                required property int index
                readonly property string character: matrix.text.charAt(index)
                readonly property var rows: matrix.glyphs[character] || matrix.glyphs["0"]
                readonly property int columns: character === ":" ? 1 : 5
                width: columns * matrix.cell - matrix.dotGap
                height: matrix.implicitHeight

                Repeater {
                    model: 7 * parent.columns
                    Rectangle {
                        required property int index
                        readonly property int row: Math.floor(index / parent.columns)
                        readonly property int column: index % parent.columns
                        x: column * matrix.cell
                        y: row * matrix.cell
                        width: matrix.dotSize
                        height: matrix.dotSize
                        radius: 1
                        color: matrix.color
                        visible: parent.rows[row].charAt(column) === "1"
                    }
                }
            }
        }
    }

    Accessible.role: Accessible.StaticText
    Accessible.name: text
}

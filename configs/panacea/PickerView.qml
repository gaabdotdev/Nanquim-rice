import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

FocusScope {
    id: view
    property var sys

    implicitHeight: col.implicitHeight
    focus: true

    property string tab: "color"
    property string query: ""
    property string picked: ""
    property string toast: ""

    readonly property var glyphs: [
        "󰈹", "󰆍", "󰉋", "󰒓", "󰖟", "󰂯", "󰕾", "󰃠", "󰐥", "󰌾",
        "󰅖", "󰄬", "󰅂", "󰁍", "󰅀", "󰁔", "󰐊", "󰏤", "󰒮", "󰒭",
        "󰎆", "󰕧", "󰋊", "󰍛", "󰻠", "󰍹", "󰌌", "󰌪", "󰈔", "󰈙"
    ]

    readonly property var shown: {
        var q = view.query.trim()
        if (!q.length) return view.glyphs
        return view.glyphs.filter(function (g) { return g.indexOf(q) >= 0 })
    }

    function goBack() { view.sys.page = "main"; return true }
    Keys.onEscapePressed: view.goBack()

    Process {
        id: pPick
        stdout: StdioCollector {
            onStreamFinished: {
                var hex = String(text).trim()
                if (hex.length) {
                    view.picked = hex
                    pCopy.command = ["wl-copy", hex]
                    pCopy.running = false
                    pCopy.running = true
                    view.toast = "copied " + hex
                } else {
                    view.toast = "picker cancelled"
                }
            }
        }
    }
    Process { id: pCopy }

    ColumnLayout {
        id: col
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Text {
                text: "PICKER"
                color: view.sys.colMuted
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4; bold: true; letterSpacing: 1 }
            }
            Item { Layout.fillWidth: true }
            Repeater {
                model: [{ id: "color", label: "COLOR" }, { id: "nerd", label: "NERD" }]
                delegate: Rectangle {
                    required property var modelData
                    height: 24; radius: 8
                    width: tabLbl.implicitWidth + 14
                    color: view.tab === modelData.id ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.04)
                    Text {
                        id: tabLbl
                        anchors.centerIn: parent
                        text: modelData.label
                        color: view.tab === modelData.id ? view.sys.colFg : view.sys.colMuted
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: view.tab = modelData.id
                    }
                }
            }
        }

        ColumnLayout {
            visible: view.tab === "color"
            Layout.fillWidth: true
            spacing: 8
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                radius: 12
                color: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.20)
                Text {
                    anchors.centerIn: parent
                    text: "PICK FROM SCREEN"
                    color: view.sys.colFg
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2; letterSpacing: 0.6 }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        view.sys.collapse()
                        pPick.command = ["hyprpicker", "-a", "-f", "hex"]
                        pPick.running = false
                        pPick.running = true
                    }
                }
            }
            RowLayout {
                visible: view.picked.length > 0
                spacing: 8
                Rectangle {
                    width: 28; height: 28; radius: 8
                    color: view.picked
                    border.color: view.sys.colLine
                    border.width: 1
                }
                Text {
                    text: view.picked
                    color: view.sys.colFg
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize }
                }
            }
        }

        ColumnLayout {
            visible: view.tab === "nerd"
            Layout.fillWidth: true
            spacing: 8
            Text {
                Layout.fillWidth: true
                text: "Click a glyph to copy it. These are Nerd Font marks already used by the rice."
                color: view.sys.colMuted
                wrapMode: Text.WordWrap
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: view.shown
                    delegate: Rectangle {
                        required property string modelData
                        width: 36; height: 36; radius: 10
                        color: Qt.rgba(1, 1, 1, 0.05)
                        border.color: view.sys.colLine
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: modelData
                            color: view.sys.colFg
                            font { family: view.sys.fontFam; pixelSize: 16 }
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                pCopy.command = ["wl-copy", modelData]
                                pCopy.running = false
                                pCopy.running = true
                                view.toast = "copied glyph"
                            }
                        }
                    }
                }
            }
        }

        Text {
            visible: view.toast.length > 0
            text: view.toast
            color: view.sys.colOk
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }
    }
}

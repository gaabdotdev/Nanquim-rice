import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

FocusScope {
    id: view
    property var sys

    implicitHeight: col.implicitHeight
    focus: true

    property string query: "tar"
    property string description: ""
    property string source: ""
    property string errorText: ""
    property var examples: []
    property string toast: ""

    function goBack() { view.sys.page = "main"; return true }
    Keys.onEscapePressed: view.goBack()

    function search() {
        view.errorText = ""
        pCheat.command = ["python3", view.sys.scriptDir + "/cheat_worker.py", view.query]
        pCheat.running = false
        pCheat.running = true
    }

    Component.onCompleted: search()

    Process {
        id: pCheat
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    if (data.ok) {
                        view.description = data.description || ""
                        view.source = data.source || ""
                        view.examples = data.examples || []
                        view.errorText = ""
                    } else {
                        view.examples = []
                        view.errorText = data.error || "no examples"
                    }
                } catch (e) {
                    view.errorText = "lookup failed"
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
            Text {
                text: "CHEAT"
                color: view.sys.colMuted
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4; bold: true; letterSpacing: 1 }
            }
            Item { Layout.fillWidth: true }
            Text {
                text: view.source
                color: view.sys.colMuted
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 36
            radius: 11
            color: Qt.rgba(1, 1, 1, 0.06)
            border.color: input.activeFocus ? view.sys.colOn : view.sys.colLine
            border.width: 1
            TextInput {
                id: input
                anchors.fill: parent
                anchors.margins: 10
                verticalAlignment: TextInput.AlignVCenter
                text: view.query
                color: view.sys.colFg
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 1 }
                onTextEdited: view.query = text
                onAccepted: view.search()
            }
        }

        Text {
            Layout.fillWidth: true
            visible: view.description.length > 0
            text: view.description
            color: view.sys.colFg
            wrapMode: Text.WordWrap
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
        }
        Text {
            visible: view.errorText.length > 0
            text: view.errorText
            color: view.sys.colCrit
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
        }
        Text {
            visible: view.toast.length > 0
            text: view.toast
            color: view.sys.colOk
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }

        Repeater {
            model: view.examples
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: exCol.implicitHeight + 16
                radius: 12
                color: Qt.rgba(1, 1, 1, 0.04)
                border.color: view.sys.colLine
                border.width: 1
                ColumnLayout {
                    id: exCol
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 2
                    Text {
                        Layout.fillWidth: true
                        visible: String(modelData.desc || "").length > 0
                        text: modelData.desc
                        color: view.sys.colMuted
                        wrapMode: Text.WordWrap
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: modelData.cmd
                        color: view.sys.colFg
                        wrapMode: Text.WrapAnywhere
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        pCopy.command = ["wl-copy", String(modelData.cmd || "")]
                        pCopy.running = false
                        pCopy.running = true
                        view.toast = "copied"
                    }
                }
            }
        }
    }
}

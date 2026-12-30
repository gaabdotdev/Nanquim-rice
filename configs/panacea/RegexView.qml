import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

FocusScope {
    id: view
    property var sys

    implicitHeight: col.implicitHeight
    focus: true

    property string prompt: ""
    property string sample: ""
    property string regex: ""
    property string status: ""
    property bool busy: false

    function goBack() { view.sys.page = "main"; return true }
    Keys.onEscapePressed: view.goBack()

    Process {
        id: pGen
        stdout: StdioCollector {
            onStreamFinished: {
                view.busy = false
                try {
                    var data = JSON.parse(text)
                    if (data.ok) {
                        view.regex = data.regex || ""
                        view.status = (data.model || "local model") + (data.matched === true ? "  ·  sample matched" : (data.matched === false ? "  ·  sample did not match" : ""))
                        pCopy.command = ["wl-copy", view.regex]
                        pCopy.running = false
                        pCopy.running = true
                    } else {
                        view.status = data.error || "generation failed"
                    }
                } catch (e) {
                    view.status = "generation failed"
                }
            }
        }
    }
    Process { id: pCopy }

    component Box: Rectangle {
        property alias text: field.text
        property string hint: ""
        Layout.fillWidth: true
        Layout.preferredHeight: 36
        radius: 11
        color: Qt.rgba(1, 1, 1, 0.06)
        border.color: field.activeFocus ? view.sys.colOn : view.sys.colLine
        border.width: 1
        TextInput {
            id: field
            anchors.fill: parent
            anchors.margins: 10
            verticalAlignment: TextInput.AlignVCenter
            color: view.sys.colFg
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: field.text.length === 0
                text: hint
                color: Qt.rgba(1, 1, 1, 0.28)
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
            }
        }
    }

    ColumnLayout {
        id: col
        width: parent.width
        spacing: 10

        Text {
            text: "REGEX"
            color: view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4; bold: true; letterSpacing: 1 }
        }
        Text {
            Layout.fillWidth: true
            text: "Uses a model already installed in Ollama. Nothing is downloaded."
            color: view.sys.colMuted
            wrapMode: Text.WordWrap
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }
        Box { id: promptBox; hint: "what should the regex match" }
        Box { id: sampleBox; hint: "optional sample text" }

        Rectangle {
            Layout.preferredHeight: 32
            Layout.preferredWidth: 96
            radius: 10
            color: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.22)
            opacity: view.busy ? 0.6 : 1
            Text {
                anchors.centerIn: parent
                text: view.busy ? "WORKING" : "GENERATE"
                color: view.sys.colFg
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (view.busy) return
                    view.busy = true
                    view.status = ""
                    pGen.command = ["python3", view.sys.scriptDir + "/regex_worker.py", promptBox.text, sampleBox.text]
                    pGen.running = false
                    pGen.running = true
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: view.regex.length > 0
            text: view.regex
            color: view.sys.colOn
            wrapMode: Text.WrapAnywhere
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 1 }
        }
        Text {
            Layout.fillWidth: true
            visible: view.status.length > 0
            text: view.status
            color: view.sys.colMuted
            wrapMode: Text.WordWrap
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }
    }
}

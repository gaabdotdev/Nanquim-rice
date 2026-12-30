import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

FocusScope {
    id: view
    property var sys

    implicitHeight: col.implicitHeight
    focus: true

    property var profile: ({})
    property string status: ""
    property string loginDraft: ""

    function goBack() { view.sys.page = "main"; return true }
    Keys.onEscapePressed: view.goBack()

    function refresh() {
        view.status = "loading"
        pProfile.command = ["python3", view.sys.scriptDir + "/github_profile.py"]
        pProfile.running = false
        pProfile.running = true
    }

    Component.onCompleted: refresh()

    Process {
        id: pProfile
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    if (data.ok) {
                        view.profile = data
                        view.status = data.stale ? "showing cached profile" : ""
                    } else {
                        view.profile = ({})
                        view.status = data.error || "unavailable"
                    }
                } catch (e) {
                    view.status = "unavailable"
                }
            }
        }
    }
    Process {
        id: pSave
        onExited: view.refresh()
    }

    ColumnLayout {
        id: col
        width: parent.width
        spacing: 10

        Text {
            text: "GITHUB"
            color: view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4; bold: true; letterSpacing: 1 }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 34
                radius: 10
                color: Qt.rgba(1, 1, 1, 0.06)
                border.color: view.sys.colLine
                border.width: 1
                TextInput {
                    id: loginField
                    anchors.fill: parent
                    anchors.margins: 8
                    verticalAlignment: TextInput.AlignVCenter
                    text: view.profile.login || ""
                    color: view.sys.colFg
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
                    onAccepted: {
                        pSave.command = ["python3", view.sys.scriptDir + "/github_profile.py", "--save", text]
                        pSave.running = false
                        pSave.running = true
                    }
                }
            }
            Rectangle {
                Layout.preferredWidth: 64
                Layout.preferredHeight: 34
                radius: 10
                color: Qt.rgba(1, 1, 1, 0.06)
                Text { anchors.centerIn: parent; text: "SAVE"; color: view.sys.colFg; font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 } }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        pSave.command = ["python3", view.sys.scriptDir + "/github_profile.py", "--save", loginField.text]
                        pSave.running = false
                        pSave.running = true
                    }
                }
            }
        }

        Text {
            visible: view.status.length > 0
            text: view.status
            color: view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }

        Text {
            visible: !!view.profile.login
            text: (view.profile.name || "") + "  ·  " + (view.profile.login || "")
            color: view.sys.colFg
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize; bold: true }
        }
        Text {
            Layout.fillWidth: true
            visible: String(view.profile.bio || "").length > 0
            text: String(view.profile.bio || "")
            color: view.sys.colMuted
            wrapMode: Text.WordWrap
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
        }
        Text {
            visible: !!view.profile.login
            text: "REPOS " + (view.profile.public_repos || 0) + "    FOLLOWERS " + (view.profile.followers || 0) + "    FOLLOWING " + (view.profile.following || 0)
            color: view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }

        Repeater {
            model: view.profile.repos || []
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: 44
                radius: 12
                color: Qt.rgba(1, 1, 1, 0.04)
                border.color: view.sys.colLine
                border.width: 1
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 1
                    Text {
                        Layout.fillWidth: true
                        text: modelData.name + "   ★ " + modelData.stars
                        color: view.sys.colFg
                        elide: Text.ElideRight
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: modelData.desc || " "
                        color: view.sys.colMuted
                        elide: Text.ElideRight
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
                    }
                }
            }
        }
    }
}

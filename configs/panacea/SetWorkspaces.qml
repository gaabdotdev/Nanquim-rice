import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

// Workspaces — Snapshots & Presets (~/.config/panacea/workspaces.json).
ColumnLayout {
    id: page

    property var sys
    property var presets: []
    property string statusMsg: ""
    property bool busy: false

    readonly property string wsPresetBin: Quickshell.env("HOME") + "/.config/panacea/scripts/ws-preset"
    readonly property string wsConfigPath: Quickshell.env("HOME") + "/.config/panacea/workspaces.json"

    Layout.fillWidth: true
    spacing: 12

    function refresh() {
        if (!pList.running) pList.running = true;
    }

    function slugify(s) {
        return String(s || "")
            .trim()
            .toLowerCase()
            .replace(/[^a-z0-9_-]+/g, "-")
            .replace(/^[-_]+|[-_]+$/g, "");
    }

    function captureActive() {
        var label = String(captureInput.text || "").trim();
        if (!label.length || page.busy) return;
        var pid = page.slugify(label);
        if (!pid.length) {
            page.statusMsg = "Invalid preset name.";
            return;
        }
        page.busy = true;
        page.statusMsg = "Capturing active workspace…";
        pAct.command = [page.wsPresetBin, "capture", "active", pid, label];
        pAct.running = true;
    }

    function loadPreset(id) {
        if (!id) return;
        page.statusMsg = "Loading preset '" + id + "'…";
        Quickshell.execDetached([page.wsPresetBin, "load", String(id)]);
    }

    function deletePreset(id) {
        if (!id || page.busy) return;
        page.busy = true;
        page.statusMsg = "Deleting preset '" + id + "'…";
        pAct.command = [page.wsPresetBin, "delete", String(id)];
        pAct.running = true;
    }

    function openConfig() {
        Quickshell.execDetached(["xdg-open", page.wsConfigPath]);
    }

    Process {
        id: pList
        command: [page.wsPresetBin, "list"]
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var d = JSON.parse(text);
                    page.presets = Array.isArray(d) ? d : [];
                } catch (e) {
                    page.presets = [];
                }
            }
        }
    }

    Process {
        id: pAct
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                page.busy = false;
                try {
                    var res = JSON.parse(text);
                    if (res && res.deleted) {
                        page.statusMsg = "Deleted preset '" + res.deleted + "'.";
                    } else if (res && res.id) {
                        captureInput.text = "";
                        var cnt = (res.preset && res.preset.apps) ? res.preset.apps.length : 0;
                        page.statusMsg = "Captured '" + res.id + "' (" + cnt + " apps).";
                    } else {
                        page.statusMsg = "Done.";
                    }
                } catch (e) {
                    page.statusMsg = "Updated.";
                }
                page.refresh();
            }
        }
        stderr: StdioCollector {
            onStreamFinished: {
                if (text && text.trim().length > 0) {
                    page.busy = false;
                    page.statusMsg = text.trim();
                }
            }
        }
    }

    Component.onCompleted: page.refresh()

    // --------------------------------------------------- Capture & Config
    SetCard {
        sys: page.sys

        SetLabel { sys: page.sys; text: "CAPTURE ACTIVE WORKSPACE" }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 34
                radius: 10
                color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                               captureInput.activeFocus ? 0.11 : 0.06)
                border.width: 1
                border.color: captureInput.activeFocus ? page.sys.colOn : page.sys.colLine
                Behavior on color { ColorAnimation { duration: page.sys.animFade } }

                TextInput {
                    id: captureInput
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    verticalAlignment: TextInput.AlignVCenter
                    color: page.sys.colFg
                    clip: true
                    selectByMouse: true
                    selectionColor: Qt.rgba(page.sys.colOn.r, page.sys.colOn.g, page.sys.colOn.b, 0.4)
                    font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
                    onAccepted: page.captureActive()

                    Text {
                        anchors.fill: parent
                        verticalAlignment: Text.AlignVCenter
                        visible: captureInput.text.length === 0
                        text: "Preset name (e.g. Research)"
                        color: page.sys.colMuted
                        font: captureInput.font
                    }
                }
            }

            SetButton {
                sys: page.sys
                text: "+ Capture active workspace"
                primary: true
                enabled: !page.busy && captureInput.text.trim().length > 0
                onClicked: page.captureActive()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            SetButton {
                sys: page.sys
                text: "Open workspaces.json"
                onClicked: page.openConfig()
            }

            SetButton {
                sys: page.sys
                text: "Refresh"
                onClicked: { page.statusMsg = ""; page.refresh(); }
            }

            Item { Layout.fillWidth: true }

            Text {
                visible: page.statusMsg.length > 0
                text: page.statusMsg
                color: page.sys.colMuted
                elide: Text.ElideRight
                Layout.maximumWidth: 280
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 3 }
            }
        }
    }

    // --------------------------------------------------- Preset List
    SetCard {
        sys: page.sys

        SetLabel {
            sys: page.sys
            text: "PRESETS (" + page.presets.length + ")"
        }

        Text {
            visible: page.presets.length === 0
            text: "No workspace presets found in ~/.config/panacea/workspaces.json."
            color: page.sys.colMuted
            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
        }

        Repeater {
            model: page.presets

            Rectangle {
                id: row
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: rowInner.implicitHeight + 20
                radius: 12
                color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.04)
                border.width: 1
                border.color: page.sys.colLine

                RowLayout {
                    id: rowInner
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 14
                    anchors.rightMargin: 12
                    spacing: 12

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Text {
                                visible: String(row.modelData.icon || "").length > 0
                                text: String(row.modelData.icon || "")
                                color: page.sys.colOn
                                font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 1 }
                            }

                            Text {
                                text: String(row.modelData.label || row.modelData.id)
                                color: page.sys.colFg
                                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 1; bold: true }
                            }

                            Text {
                                text: "WS " + row.modelData.workspace
                                color: page.sys.colMuted
                                font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 4 }
                            }

                            Text {
                                visible: !!row.modelData.audio_preset
                                text: "· EQ: " + String(row.modelData.audio_preset || "")
                                color: page.sys.colMuted
                                font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 4 }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            color: page.sys.colMuted
                            font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 4 }
                            text: {
                                var apps = row.modelData.apps || [];
                                if (!apps.length) return "No apps configured";
                                var names = [];
                                for (var i = 0; i < apps.length; i++) {
                                    names.push(String(apps[i].match || apps[i].cmd || "?"));
                                }
                                return names.join(" · ");
                            }
                        }
                    }

                    SetButton {
                        sys: page.sys
                        text: "Load"
                        primary: true
                        onClicked: page.loadPreset(row.modelData.id)
                    }

                    SetButton {
                        sys: page.sys
                        text: "Delete"
                        enabled: !page.busy
                        onClicked: page.deletePreset(row.modelData.id)
                    }
                }
            }
        }
    }
}

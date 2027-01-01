import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

// Workspaces — visual manager for snapshots & presets
// (~/.config/panacea/workspaces.json).
ColumnLayout {
    id: page

    property var sys
    property var presets: []
    property string statusMsg: ""
    property bool statusError: false
    property bool busy: false
    property string pendingDeleteId: ""

    // Draft preset being edited/created.
    property string editingId: ""
    property string editLabel: ""
    property string editIcon: ""
    property string editWorkspace: "1"
    property string editAudio: ""
    property bool editSwitch: true

    readonly property bool editingExisting: page.editingId.length > 0
    readonly property string wsPresetBin: Quickshell.env("HOME") + "/.config/panacea/scripts/ws-preset"
    readonly property string wsConfigPath: Quickshell.env("HOME") + "/.config/panacea/workspaces.json"

    Layout.fillWidth: true
    spacing: 12

    ListModel { id: editAppsModel }
    Timer {
        id: deleteConfirmTimer
        interval: 3500
        onTriggered: {
            if (page.pendingDeleteId.length > 0) {
                page.pendingDeleteId = "";
                page.setStatus("", false);
            }
        }
    }

    // ------------------------------------------------------------ helpers
    // StdioCollector can retain earlier runs; parse the last top-level JSON.
    function parseJsonPayload(raw) {
        var s = String(raw || "").trim();
        if (!s.length) return null;
        try { return JSON.parse(s); } catch (e) {}
        var boundary = Math.max(s.lastIndexOf("]\n["), s.lastIndexOf("}\n{"));
        if (boundary >= 0) {
            try { return JSON.parse(s.slice(boundary + 2)); } catch (e2) {}
        }
        return null;
    }

    function errorText(raw) {
        var lines = String(raw || "").split("\n")
            .map(function (x) { return x.trim(); })
            .filter(function (x) { return x.length > 0; });
        var solid = lines.filter(function (x) {
            return x.indexOf("ws-preset: warning:") !== 0;
        });
        if (!solid.length) return "";
        return solid.slice(-2).join(" ");
    }

    function setStatus(msg, isError) {
        page.statusMsg = String(msg || "");
        page.statusError = !!isError;
    }

    function slugify(s) {
        return String(s || "")
            .trim()
            .toLowerCase()
            .replace(/[^a-z0-9_-]+/g, "-")
            .replace(/^[-_]+|[-_]+$/g, "");
    }

    function refresh() {
        pList.running = false;
        pList.running = true;
    }

    function clearEditor() {
        page.pendingDeleteId = "";
        page.editingId = "";
        page.editLabel = "";
        page.editIcon = "";
        page.editWorkspace = String(page.sys && page.sys.wsId ? page.sys.wsId : 1);
        page.editAudio = "";
        page.editSwitch = true;
        editAppsModel.clear();
    }

    function newPreset() {
        if (page.busy) return;
        page.clearEditor();
        page.setStatus("", false);
    }

    function editPreset(p) {
        if (!p || !p.id || page.busy) return;
        page.pendingDeleteId = "";
        page.editingId = String(p.id);
        page.editLabel = String(p.label || p.id);
        page.editIcon = String(p.icon || "");
        page.editWorkspace = String(p.workspace || 1);
        page.editAudio = p.audio_preset ? String(p.audio_preset) : "";
        page.editSwitch = p.switch_on_load !== false;
        editAppsModel.clear();
        var apps = p.apps || [];
        for (var i = 0; i < apps.length; i++) {
            var a = apps[i] || {};
            editAppsModel.append({
                matchText: String(a.match || ""),
                cmd: String(a.cmd || "")
            });
        }
        page.setStatus("Editing '" + String(p.id) + "'.", false);
    }

    function addAppRow() {
        if (page.busy) return;
        editAppsModel.append({ matchText: "", cmd: "" });
    }

    function removeAppRow(i) {
        if (page.busy) return;
        if (i < 0 || i >= editAppsModel.count) return;
        editAppsModel.remove(i);
    }

    function draftApps() {
        var out = [];
        for (var i = 0; i < editAppsModel.count; i++) {
            var row = editAppsModel.get(i);
            var match = String(row.matchText || "").trim();
            var cmd = String(row.cmd || "").trim();
            if (!cmd.length && !match.length) continue;
            out.push({ match: match, cmd: cmd });
        }
        return out;
    }

    function savePreset() {
        if (page.busy) return;
        var label = String(page.editLabel || "").trim();
        if (!label.length) {
            page.setStatus("Preset name is required.", true);
            return;
        }
        var wsRaw = String(page.editWorkspace || "").trim();
        var ws = wsRaw.length
            ? parseInt(wsRaw, 10)
            : (page.sys && page.sys.wsId ? page.sys.wsId : 1);
        if (!isFinite(ws) || ws < 1) {
            page.setStatus("Workspace must be a positive number (or leave it empty).", true);
            return;
        }
        var apps = page.draftApps();
        if (!apps.length) {
            page.setStatus("Add at least one app command (or capture the current workspace).", true);
            return;
        }
        for (var i = 0; i < apps.length; i++) {
            if (!apps[i].cmd.length) {
                page.setStatus("App #" + (i + 1) + " is missing a command.", true);
                return;
            }
        }
        var baseId = page.editingExisting ? page.editingId : page.slugify(label);
        if (!baseId.length) {
            page.setStatus("Preset name needs letters or numbers.", true);
            return;
        }
        if (!page.editingExisting) {
            for (var j = 0; j < page.presets.length; j++) {
                if (String(page.presets[j].id) === baseId) {
                    page.setStatus("Preset '" + baseId + "' already exists — edit it from the list.", true);
                    return;
                }
            }
        }
        var payload = {
            id: baseId,
            label: label,
            icon: String(page.editIcon || ""),
            workspace: ws,
            audio_preset: String(page.editAudio || "").trim().length
                ? String(page.editAudio).trim() : null,
            switch_on_load: !!page.editSwitch,
            apps: apps
        };
        page.busy = true;
        page.setStatus("Saving preset…", false);
        pSave.running = false;
        pSave.command = [page.wsPresetBin, "save", JSON.stringify(payload)];
        pSave.running = true;
    }

    function requestDelete(id) {
        if (!id || page.busy) return;
        if (page.pendingDeleteId === String(id)) {
            page.pendingDeleteId = "";
            deleteConfirmTimer.stop();
            page.deletePreset(String(id));
            return;
        }
        page.pendingDeleteId = String(id);
        page.setStatus("Click Delete again to remove '" + String(id) + "'.", false);
        deleteConfirmTimer.restart();
    }

    function deletePreset(id) {
        if (!id || page.busy) return;
        page.busy = true;
        page.pendingDeleteId = "";
        deleteConfirmTimer.stop();
        page.setStatus("Deleting preset '" + id + "'…", false);
        pDelete.running = false;
        pDelete.command = [page.wsPresetBin, "delete", String(id)];
        pDelete.running = true;
    }

    function launchPreset(id) {
        if (!id || page.busy) return;
        page.busy = true;
        page.setStatus("Launching preset '" + id + "'…", false);
        pLoad.running = false;
        pLoad.command = [page.wsPresetBin, "load", String(id)];
        pLoad.running = true;
    }

    function captureActiveWorkspace() {
        if (page.busy) return;
        page.busy = true;
        page.setStatus("Capturing current workspace…", false);
        pInspect.running = false;
        pInspect.command = [page.wsPresetBin, "inspect", "active"];
        pInspect.running = true;
    }

    function openConfig() {
        Quickshell.execDetached(["xdg-open", page.wsConfigPath]);
    }

    Component.onCompleted: {
        page.clearEditor();
        page.refresh();
    }

    // ----------------------------------------------------------- processes
    Process {
        id: pList
        command: [page.wsPresetBin, "list"]
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                var d = page.parseJsonPayload(text);
                page.presets = Array.isArray(d) ? d : [];
            }
        }
    }

    Process {
        id: pSave
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                var res = page.parseJsonPayload(text);
                if (res && res.ok) {
                    page.busy = false;
                    page.editingId = String(res.id || page.editingId);
                    if (res.preset && res.preset.label)
                        page.editLabel = String(res.preset.label);
                    page.pendingDeleteId = "";
                    page.setStatus("Saved preset '" + page.editingId + "'.", false);
                    page.refresh();
                }
            }
        }
        stderr: StdioCollector {
            onStreamFinished: {
                var err = page.errorText(text);
                if (err.length) {
                    page.busy = false;
                    page.setStatus(err, true);
                }
            }
        }
        onExited: code => {
            if (code !== 0 && page.busy) {
                page.busy = false;
                page.setStatus("Save failed (exit " + code + ").", true);
            }
        }
    }

    Process {
        id: pInspect
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                var res = page.parseJsonPayload(text);
                if (!res || !res.ok) return;
                page.busy = false;
                editAppsModel.clear();
                var apps = Array.isArray(res.apps) ? res.apps : [];
                for (var i = 0; i < apps.length; i++) {
                    var a = apps[i] || {};
                    editAppsModel.append({
                        matchText: String(a.match || ""),
                        cmd: String(a.cmd || "")
                    });
                }
                if (res.workspace) page.editWorkspace = String(res.workspace);
                if (apps.length) {
                    page.setStatus("Captured " + apps.length + " app(s) from workspace "
                                   + res.workspace + ".", false);
                } else {
                    page.setStatus("No windows found on workspace " + res.workspace + ".", false);
                }
            }
        }
        stderr: StdioCollector {
            onStreamFinished: {
                var err = page.errorText(text);
                if (err.length) {
                    page.busy = false;
                    page.setStatus(err, true);
                }
            }
        }
        onExited: code => {
            if (code !== 0 && page.busy) {
                page.busy = false;
                page.setStatus("Capture failed (exit " + code + ").", true);
            }
        }
    }

    Process {
        id: pDelete
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                var res = page.parseJsonPayload(text);
                if (res && res.ok) {
                    page.busy = false;
                    var deleted = String(res.deleted || "");
                    if (deleted.length && deleted === page.editingId)
                        page.clearEditor();
                    page.setStatus("Deleted preset '" + deleted + "'.", false);
                    page.refresh();
                }
            }
        }
        stderr: StdioCollector {
            onStreamFinished: {
                var err = page.errorText(text);
                if (err.length) {
                    page.busy = false;
                    page.setStatus(err, true);
                }
            }
        }
        onExited: code => {
            if (code !== 0 && page.busy) {
                page.busy = false;
                page.setStatus("Delete failed (exit " + code + ").", true);
            }
        }
    }

    Process {
        id: pLoad
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                var res = page.parseJsonPayload(text);
                if (!res) return;
                page.busy = false;
                if (res.ok) {
                    page.setStatus("Launched '" + String(res.id || "") + "' on workspace "
                                   + String(res.workspace || "") + ".", false);
                } else {
                    var errs = Array.isArray(res.errors) ? res.errors : [];
                    page.setStatus(errs.length ? ("Launch failed: " + errs.join("; "))
                                               : "Launch failed.", true);
                }
            }
        }
        stderr: StdioCollector {
            onStreamFinished: {
                var err = page.errorText(text);
                if (err.length) {
                    page.busy = false;
                    page.setStatus(err, true);
                }
            }
        }
        onExited: code => {
            if (code !== 0 && page.busy) {
                page.busy = false;
                page.setStatus("Launch failed (exit " + code + ").", true);
            }
        }
    }

    // ------------------------------------------------------- editor card
    SetCard {
        sys: page.sys

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            SetLabel {
                sys: page.sys
                Layout.fillWidth: true
                text: page.editingExisting ? "EDIT PRESET" : "NEW PRESET"
            }

            Text {
                visible: page.editingExisting
                Layout.maximumWidth: 260
                text: "id: " + page.editingId
                elide: Text.ElideRight
                color: page.sys.colMuted
                font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 4 }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4

                Text {
                    text: "NAME"
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.35)
                    font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 5; bold: true; letterSpacing: 1.2 }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34
                    radius: 10
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                                   labelInput.activeFocus ? 0.11 : 0.06)
                    border.width: 1
                    border.color: labelInput.activeFocus ? page.sys.colOn : page.sys.colLine
                    Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                    Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

                    TextInput {
                        id: labelInput
                        anchors.fill: parent
                        anchors.leftMargin: 11
                        anchors.rightMargin: 11
                        verticalAlignment: TextInput.AlignVCenter
                        color: page.sys.colFg
                        enabled: !page.busy
                        clip: true
                        selectByMouse: true
                        selectionColor: Qt.rgba(page.sys.colOn.r, page.sys.colOn.g, page.sys.colOn.b, 0.4)
                        text: page.editLabel
                        font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
                        onTextEdited: page.editLabel = text

                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            visible: labelInput.text.length === 0
                            text: "Preset name (e.g. Research)"
                            color: page.sys.colMuted
                            font: labelInput.font
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 86
                spacing: 4

                Text {
                    text: "WORKSPACE"
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.35)
                    font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 5; bold: true; letterSpacing: 1.2 }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34
                    radius: 10
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                                   wsInput.activeFocus ? 0.11 : 0.06)
                    border.width: 1
                    border.color: wsInput.activeFocus ? page.sys.colOn : page.sys.colLine
                    Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                    Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

                    TextInput {
                        id: wsInput
                        anchors.fill: parent
                        anchors.leftMargin: 11
                        anchors.rightMargin: 11
                        verticalAlignment: TextInput.AlignVCenter
                        color: page.sys.colFg
                        enabled: !page.busy
                        clip: true
                        selectByMouse: true
                        inputMethodHints: Qt.ImhDigitsOnly
                        text: page.editWorkspace
                        font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
                        onTextEdited: page.editWorkspace = text

                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            visible: wsInput.text.length === 0
                            text: "current"
                            color: page.sys.colMuted
                            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 4 }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 74
                spacing: 4

                Text {
                    text: "ICON"
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.35)
                    font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 5; bold: true; letterSpacing: 1.2 }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34
                    radius: 10
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                                   iconInput.activeFocus ? 0.11 : 0.06)
                    border.width: 1
                    border.color: iconInput.activeFocus ? page.sys.colOn : page.sys.colLine
                    Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                    Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

                    TextInput {
                        id: iconInput
                        anchors.fill: parent
                        anchors.leftMargin: 9
                        anchors.rightMargin: 9
                        verticalAlignment: TextInput.AlignVCenter
                        color: page.sys.colFg
                        enabled: !page.busy
                        clip: true
                        selectByMouse: true
                        text: page.editIcon
                        font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 2 }
                        onTextEdited: page.editIcon = text

                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            visible: iconInput.text.length === 0
                            text: "glyph"
                            color: page.sys.colMuted
                            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 4 }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 154
                spacing: 4

                Text {
                    text: "AUDIO PRESET"
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.35)
                    font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 5; bold: true; letterSpacing: 1.2 }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34
                    radius: 10
                    color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                                   audioInput.activeFocus ? 0.11 : 0.06)
                    border.width: 1
                    border.color: audioInput.activeFocus ? page.sys.colOn : page.sys.colLine
                    Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                    Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

                    TextInput {
                        id: audioInput
                        anchors.fill: parent
                        anchors.leftMargin: 11
                        anchors.rightMargin: 11
                        verticalAlignment: TextInput.AlignVCenter
                        color: page.sys.colFg
                        enabled: !page.busy
                        clip: true
                        selectByMouse: true
                        text: page.editAudio
                        font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
                        onTextEdited: page.editAudio = text

                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            visible: audioInput.text.length === 0
                            text: "optional"
                            color: page.sys.colMuted
                            font: audioInput.font
                        }
                    }
                }
            }
        }

        SetToggle {
            sys: page.sys
            label: "Switch to workspace on load"
            sub: "Focus the target workspace when the preset is launched."
            on: page.editSwitch
            onToggled: value => page.editSwitch = value
        }

        SetLabel {
            sys: page.sys
            text: "APPS (" + editAppsModel.count + ")"
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 5
            Layout.rightMargin: 5
            spacing: 6

            Text {
                Layout.preferredWidth: 170
                text: "MATCH (TITLE / CLASS)"
                color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.35)
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 5; bold: true; letterSpacing: 1.0 }
            }

            Text {
                Layout.fillWidth: true
                text: "COMMAND"
                color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.35)
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 5; bold: true; letterSpacing: 1.0 }
            }

            Item { Layout.preferredWidth: 76 }
        }

        Repeater {
            model: editAppsModel

            delegate: Rectangle {
                id: appRow
                required property var modelData
                required property int index

                Layout.fillWidth: true
                implicitHeight: 42
                radius: 10
                color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.035)
                border.width: 1
                border.color: page.sys.colLine

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 5
                    spacing: 6

                    Rectangle {
                        Layout.preferredWidth: 170
                        Layout.fillHeight: true
                        radius: 8
                        color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                                       matchInput.activeFocus ? 0.10 : 0.05)
                        border.width: 1
                        border.color: matchInput.activeFocus ? page.sys.colOn : page.sys.colLine
                        Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                        Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

                        TextInput {
                            id: matchInput
                            anchors.fill: parent
                            anchors.leftMargin: 9
                            anchors.rightMargin: 9
                            verticalAlignment: TextInput.AlignVCenter
                            color: page.sys.colFg
                            enabled: !page.busy
                            clip: true
                            selectByMouse: true
                            selectionColor: Qt.rgba(page.sys.colOn.r, page.sys.colOn.g, page.sys.colOn.b, 0.4)
                            text: appRow.modelData.matchText
                            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 3 }
                            onTextEdited: {
                                page.editAppsModel.setProperty(appRow.index, "matchText", text);
                            }

                            Text {
                                anchors.fill: parent
                                verticalAlignment: Text.AlignVCenter
                                visible: matchInput.text.length === 0
                                text: "match (title/class)"
                                color: page.sys.colMuted
                                font: matchInput.font
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 8
                        color: Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b,
                                       cmdInput.activeFocus ? 0.10 : 0.05)
                        border.width: 1
                        border.color: cmdInput.activeFocus ? page.sys.colOn : page.sys.colLine
                        Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                        Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

                        TextInput {
                            id: cmdInput
                            anchors.fill: parent
                            anchors.leftMargin: 9
                            anchors.rightMargin: 9
                            verticalAlignment: TextInput.AlignVCenter
                            color: page.sys.colFg
                            enabled: !page.busy
                            clip: true
                            selectByMouse: true
                            selectionColor: Qt.rgba(page.sys.colOn.r, page.sys.colOn.g, page.sys.colOn.b, 0.4)
                            text: appRow.modelData.cmd
                            font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 3 }
                            onTextEdited: {
                                page.editAppsModel.setProperty(appRow.index, "cmd", text);
                            }

                            Text {
                                anchors.fill: parent
                                verticalAlignment: Text.AlignVCenter
                                visible: cmdInput.text.length === 0
                                text: "command (e.g. kitty --title dev-term)"
                                color: page.sys.colMuted
                                font: cmdInput.font
                            }
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: 76
                        Layout.fillHeight: true
                        radius: 8
                        color: removeMa.containsMouse
                               ? Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.10)
                               : "transparent"
                        border.width: 1
                        border.color: page.sys.colLine
                        opacity: page.busy ? 0.45 : 1
                        Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                        scale: removeMa.pressed ? 0.96 : 1.0
                        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                        Text {
                            anchors.centerIn: parent
                            text: "Remove"
                            color: page.sys.colMuted
                            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 3 }
                        }

                        MouseArea {
                            id: removeMa
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: !page.busy
                            cursorShape: Qt.PointingHandCursor
                            onClicked: page.removeAppRow(appRow.index)
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            SetButton {
                sys: page.sys
                text: "+ Add app"
                enabled: !page.busy
                onClicked: page.addAppRow()
            }

            SetButton {
                sys: page.sys
                text: "Capture current workspace"
                enabled: !page.busy
                onClicked: page.captureActiveWorkspace()
            }

            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            SetButton {
                sys: page.sys
                text: "Save preset"
                primary: true
                enabled: !page.busy && page.editLabel.trim().length > 0
                onClicked: page.savePreset()
            }

            SetButton {
                sys: page.sys
                text: "Test / Launch"
                enabled: !page.busy && page.editingExisting
                onClicked: page.launchPreset(page.editingId)
            }

            SetButton {
                sys: page.sys
                text: page.editingExisting && page.pendingDeleteId === page.editingId
                      ? "Confirm delete" : "Delete"
                enabled: !page.busy && page.editingExisting
                onClicked: page.requestDelete(page.editingId)
            }

            SetButton {
                sys: page.sys
                text: "New"
                enabled: !page.busy
                onClicked: page.newPreset()
            }
        }

        Item {
            id: statusEditorWrap
            Layout.fillWidth: true
            property real reveal: page.statusMsg.length > 0 ? statusEditorText.implicitHeight : 0
            Layout.preferredHeight: reveal
            implicitHeight: reveal
            opacity: page.statusMsg.length > 0 ? 1 : 0
            visible: opacity > 0
            clip: true
            Behavior on reveal { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Behavior on opacity { NumberAnimation { duration: 140 } }

            Text {
                id: statusEditorText
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                text: page.statusMsg
                color: page.statusError ? page.sys.colCrit : page.sys.colMuted
                wrapMode: Text.WordWrap
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 3 }
            }
        }
    }

    // --------------------------------------------------------- list card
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

            delegate: Rectangle {
                id: row
                required property var modelData
                readonly property bool active: String(row.modelData.id) === page.editingId

                Layout.fillWidth: true
                implicitHeight: rowInner.implicitHeight + 20
                radius: 12
                color: row.active
                       ? Qt.rgba(page.sys.colOn.r, page.sys.colOn.g, page.sys.colOn.b, 0.10)
                       : Qt.rgba(page.sys.colFg.r, page.sys.colFg.g, page.sys.colFg.b, 0.04)
                border.width: 1
                border.color: row.active ? page.sys.colOn : page.sys.colLine
                Behavior on color { ColorAnimation { duration: page.sys.animFade } }
                Behavior on border.color { ColorAnimation { duration: page.sys.animFade } }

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
                                Layout.fillWidth: true
                                text: String(row.modelData.label || row.modelData.id)
                                elide: Text.ElideRight
                                color: page.sys.colFg
                                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 1; bold: true }
                            }

                            Text {
                                text: "WS " + row.modelData.workspace
                                color: page.sys.colMuted
                                font { family: page.sys.fontFam; pixelSize: page.sys.fontSize - 4 }
                            }

                            Text {
                                text: "id: " + String(row.modelData.id)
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
                                var desc = String(row.modelData.description || "").trim();
                                var names = [];
                                for (var i = 0; i < apps.length; i++) {
                                    names.push(String(apps[i].match || apps[i].cmd || "?"));
                                }
                                var appText = names.length ? names.join(" · ") : "No apps configured";
                                return desc.length ? desc + " — " + appText : appText;
                            }
                        }
                    }

                    SetButton {
                        sys: page.sys
                        text: "Edit"
                        enabled: !page.busy
                        onClicked: page.editPreset(row.modelData)
                    }

                    SetButton {
                        sys: page.sys
                        text: "Launch"
                        primary: true
                        enabled: !page.busy
                        onClicked: page.launchPreset(row.modelData.id)
                    }

                    SetButton {
                        sys: page.sys
                        text: page.pendingDeleteId === String(row.modelData.id)
                              ? "Confirm" : "Delete"
                        enabled: !page.busy
                        onClicked: page.requestDelete(row.modelData.id)
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            SetButton {
                sys: page.sys
                text: "Refresh"
                enabled: !page.busy
                onClicked: { page.refresh(); }
            }

            SetButton {
                sys: page.sys
                text: "Open workspaces.json"
                onClicked: page.openConfig()
            }

            Item { Layout.fillWidth: true }

            Rectangle {
                visible: page.busy
                Layout.preferredWidth: 22
                Layout.preferredHeight: 2
                radius: 1
                color: page.sys.colOn
                SequentialAnimation on opacity {
                    running: page.busy
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.25; to: 1.0; duration: 480; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.25; duration: 480; easing.type: Easing.InOutSine }
                }
            }
        }

        Item {
            id: statusListWrap
            Layout.fillWidth: true
            property real reveal: page.statusMsg.length > 0 ? statusListText.implicitHeight : 0
            Layout.preferredHeight: reveal
            implicitHeight: reveal
            opacity: page.statusMsg.length > 0 ? 1 : 0
            visible: opacity > 0
            clip: true
            Behavior on reveal { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Behavior on opacity { NumberAnimation { duration: 140 } }

            Text {
                id: statusListText
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                text: page.statusMsg
                color: page.statusError ? page.sys.colCrit : page.sys.colMuted
                wrapMode: Text.WordWrap
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 3 }
            }
        }
    }
}

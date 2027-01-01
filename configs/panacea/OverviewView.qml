import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland

// Обзор рабочих столов (Super+Tab).
//
// Превью не рисованные: каждое окно показывается живым кадром через
// ScreencopyView, поэтому в карточках продолжают идти видео и анимации.
// Геометрию окон берём из lastIpcObject — того же JSON, что отдаёт
// hyprctl clients, — и просто ужимаем её до размера карточки.
FocusScope {
    id: view
    property var sys

    // Без focus: true клавиатура остаётся у корня окна, и Enter в оверлее
    // просто никуда не приходил — стол не переключался.
    focus: true

    // Выбор храним по номеру стола, а не по индексу в списке: список
    // приходит асинхронно и на первом кадре ещё пустой, поэтому индекс,
    // посчитанный в onCompleted, указывал не туда — оверлей открывался
    // с выделенным вторым столом вместо текущего.
    property int currentWs: 0
    property var presets: []
    property int presetMenuWs: -1
    property string loadingPresetId: ""
    property string toastMsg: ""
    property bool toastError: false

    // Save-current modal state.
    property bool saveModalOpen: false
    property int saveWsId: 0
    property string saveName: ""
    property string saveError: ""
    property bool saving: false

    // Process output buffers. StdioCollector signals finish before onExited,
    // and we defer result handling to the next tick for safety.
    property string loadOut: ""
    property string loadErr: ""
    property string captureOut: ""
    property string captureErr: ""

    readonly property string wsPresetBin: Quickshell.env("HOME") + "/.config/panacea/scripts/ws-preset"

    Process {
        id: pOverviewPresets
        command: [view.wsPresetBin, "list"]
        running: false
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var list = JSON.parse(text);
                    view.presets = Array.isArray(list) ? list : [];
                } catch (e) {
                    view.presets = [];
                }
            }
        }
    }

    Process {
        id: pLoadPreset
        running: false
        stdout: StdioCollector {
            onStreamFinished: view.loadOut = text
        }
        stderr: StdioCollector {
            onStreamFinished: view.loadErr = text
        }
        onExited: code => {
            Qt.callLater(() => view.finishLoad(code));
        }
    }

    Process {
        id: pCapturePreset
        running: false
        stdout: StdioCollector {
            onStreamFinished: view.captureOut = text
        }
        stderr: StdioCollector {
            onStreamFinished: view.captureErr = text
        }
        onExited: code => {
            Qt.callLater(() => view.finishCapture(code));
        }
    }

    Timer {
        id: toastTimer
        interval: 3800
        onTriggered: view.toastMsg = ""
    }

    function refreshPresets() {
        pOverviewPresets.running = false;
        pOverviewPresets.running = true;
    }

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

    function errorSummary(raw) {
        var lines = String(raw || "").split("\n")
            .map(function (x) { return x.trim(); })
            .filter(function (x) { return x.length > 0; });
        var solid = lines.filter(function (x) {
            return x.indexOf("ws-preset: warning:") !== 0;
        });
        if (!solid.length) solid = lines;
        if (!solid.length) return "";
        return solid.slice(-2).join(" ");
    }

    function showToast(msg, isError) {
        view.toastMsg = String(msg || "");
        view.toastError = !!isError;
        if (view.toastMsg.length > 0) toastTimer.restart();
    }

    function slugify(s) {
        return String(s || "")
            .trim()
            .toLowerCase()
            .replace(/[^a-z0-9_-]+/g, "-")
            .replace(/^[-_]+|[-_]+$/g, "");
    }

    function presetColor(preset) {
        return (preset && preset.color && String(preset.color).length > 0)
            ? String(preset.color)
            : view.sys.colOn;
    }

    function appName(app) {
        var m = String(app && app.match || "").trim();
        if (m.length > 0) return m;
        var cmd = String(app && app.cmd || "").trim();
        var first = cmd.split(/\s+/)[0] || "";
        return first.split("/").pop() || "app";
    }

    function presetAppNames(preset) {
        var apps = preset && Array.isArray(preset.apps) ? preset.apps : [];
        if (!apps.length) return "No apps";
        var out = [];
        for (var i = 0; i < apps.length; i++) out.push(view.appName(apps[i]));
        return out.join(" · ");
    }

    function presetAppCommands(preset) {
        var apps = preset && Array.isArray(preset.apps) ? preset.apps : [];
        if (!apps.length) return "Nothing to launch";
        var out = [];
        for (var i = 0; i < apps.length; i++) {
            var cmd = String(apps[i] && apps[i].cmd || "").trim();
            out.push(cmd.length > 0 ? cmd : view.appName(apps[i]));
        }
        return out.join(" · ");
    }

    function workspaceClasses(wsId) {
        var list = view.sys.overviewToplevels || [];
        var seen = {};
        var out = [];
        for (var i = 0; i < list.length; i++) {
            var t = list[i];
            var g = t ? t.geo : null;
            if (!g || g.ws !== wsId) continue;
            var cls = String(g.cls || "").trim() || "window";
            if (seen[cls]) continue;
            seen[cls] = true;
            out.push(cls);
        }
        return out.length ? out.join(" · ") : "No open windows";
    }

    function loadPresetInto(presetId, wsId) {
        if (!presetId || view.loadingPresetId.length > 0) return;
        view.presetMenuWs = -1;
        view.loadingPresetId = String(presetId);
        view.loadOut = "";
        view.loadErr = "";
        pLoadPreset.command = [view.wsPresetBin, "load", String(presetId),
                               "--workspace", String(wsId)];
        pLoadPreset.running = false;
        pLoadPreset.running = true;
    }

    function finishLoad(code) {
        var res = view.parseJsonPayload(view.loadOut);
        view.loadingPresetId = "";
        view.loadOut = "";
        var errText = view.loadErr;
        view.loadErr = "";
        if (code === 0 && res && res.ok) {
            view.sys.closeOverview();
            return;
        }
        var msg = "";
        if (res && Array.isArray(res.errors) && res.errors.length > 0)
            msg = res.errors.join("; ");
        if (!msg.length) msg = view.errorSummary(errText);
        if (!msg.length) msg = "Could not launch the preset (exit " + code + ").";
        view.showToast(msg, true);
    }

    function openSaveModal(wsId) {
        if (view.loadingPresetId.length > 0) return;
        view.presetMenuWs = -1;
        view.saveWsId = wsId;
        view.saveName = "";
        view.saveError = "";
        view.saving = false;
        view.saveModalOpen = true;
        Qt.callLater(function () { saveNameInput.forceActiveFocus(); });
    }

    function closeSaveModal() {
        if (view.saving) return;
        view.saveModalOpen = false;
        view.saveError = "";
        view.forceActiveFocus();
    }

    function saveCurrent() {
        if (view.saving) return;
        var name = String(view.saveName || "").trim();
        if (!name.length) {
            view.saveError = "Give the preset a name first.";
            return;
        }
        var id = view.slugify(name);
        if (!id.length) {
            view.saveError = "The preset name needs letters or numbers.";
            return;
        }
        for (var i = 0; i < view.presets.length; i++) {
            if (String(view.presets[i].id) === id) {
                view.saveError = "Preset '" + id + "' already exists — use Manage to edit it.";
                return;
            }
        }
        view.saving = true;
        view.saveError = "";
        view.captureOut = "";
        view.captureErr = "";
        pCapturePreset.command = [view.wsPresetBin, "capture", id,
                                  String(view.saveWsId), "--label", name];
        pCapturePreset.running = false;
        pCapturePreset.running = true;
    }

    function finishCapture(code) {
        var res = view.parseJsonPayload(view.captureOut);
        view.saving = false;
        view.captureOut = "";
        var errText = view.captureErr;
        view.captureErr = "";
        if (code === 0 && res && res.ok) {
            view.saveModalOpen = false;
            view.saveError = "";
            view.showToast("Saved preset '" + String(res.id || view.slugify(view.saveName)) + "'.", false);
            view.refreshPresets();
            view.forceActiveFocus();
            return;
        }
        var msg = "";
        if (res && res.error) msg = String(res.error);
        if (!msg.length) msg = view.errorSummary(errText);
        if (!msg.length) msg = "Could not save the preset (exit " + code + ").";
        view.saveError = msg;
    }

    function openManage() {
        view.presetMenuWs = -1;
        view.saveModalOpen = false;
        view.sys.closeOverview();
        view.sys.openSettingsAt("workspaces");
    }

    Connections {
        target: view.sys
        function onOverviewOpenChanged() {
            if (!view.sys.overviewOpen) return;
            view.currentWs = view.sys.wsId;
            view.presetMenuWs = -1;
            view.saveModalOpen = false;
            view.saveError = "";
            view.loadingPresetId = "";
            view.refreshPresets();
        }
    }

    readonly property int current: {
        for (var i = 0; i < wsList.length; i++)
            if (wsList[i].id === view.currentWs) return i;
        return 0;
    }

    readonly property var mon: Hyprland.focusedMonitor
    readonly property real monW: mon ? mon.width : 1920
    readonly property real monH: mon ? mon.height : 1080

    // Столы по порядку номеров. Пустые тоже показываем: на них переходят
    // не реже, чем на занятые.
    readonly property var wsList: {
        var out = [];
        var all = Hyprland.workspaces ? Hyprland.workspaces.values : [];
        for (var i = 0; i < all.length; i++) {
            var w = all[i];
            if (!w || w.id < 0) continue;      // спецстолы не показываем
            out.push(w);
        }
        out.sort(function (a, b) { return a.id - b.id; });
        return out;
    }

    Component.onCompleted: {
        Hyprland.refreshWorkspaces();
        Hyprland.refreshToplevels();
        if (!pOverviewPresets.running) pOverviewPresets.running = true;
        // Стол, с которого открыли: пилюля знает его точно и без опроса —
        // она слушает события Hyprland постоянно.
        view.currentWs = view.sys.wsId;
        view.forceActiveFocus();
    }
    FocusGrabber { target: view }

    // ------------------------------------------------------------ клавиши
    function move(d) {
        if (wsList.length === 0) return;
        var i = Math.max(0, Math.min(wsList.length - 1, view.current + d));
        view.currentWs = wsList[i].id;
    }
    Keys.onLeftPressed:  if (!view.saveModalOpen) view.move(-1)
    Keys.onRightPressed: if (!view.saveModalOpen) view.move(1)
    Keys.onUpPressed:    if (!view.saveModalOpen) view.move(-view.columns)
    Keys.onDownPressed:  if (!view.saveModalOpen) view.move(view.columns)
    Keys.onEscapePressed: {
        if (view.saveModalOpen) {
            view.closeSaveModal();
        } else if (view.presetMenuWs !== -1) {
            view.presetMenuWs = -1;
        } else {
            view.sys.closeOverview();
        }
    }
    Keys.onReturnPressed: if (!view.saveModalOpen) view.pick(view.current)
    Keys.onEnterPressed:  if (!view.saveModalOpen) view.pick(view.current)
    Keys.onSpacePressed:  if (!view.saveModalOpen) view.pick(view.current)
    Keys.onTabPressed:    if (!view.saveModalOpen) view.move(1)
    Keys.onBacktabPressed: if (!view.saveModalOpen) view.move(-1)
    Keys.onPressed: event => {
        if (view.saveModalOpen) return;
        // цифрой — сразу на нужный стол
        if (event.key >= Qt.Key_1 && event.key <= Qt.Key_9) {
            var n = event.key - Qt.Key_0;
            for (var i = 0; i < view.wsList.length; i++) {
                if (view.wsList[i].id !== n) continue;
                view.pick(i);
                event.accepted = true;
                return;
            }
        }
    }

    // ------------------------------------------------------------- выбор
    // Своей анимации перехода тут нет: оверлей просто уходит, а стол
    // сменяется штатной прокруткой Hyprland — той же, что по Super+1 и жестам.
    function pick(i) {
        if (i < 0 || i >= wsList.length) return;
        if (view.loadingPresetId.length > 0) return;
        view.currentWs = wsList[i].id;
        view.sys.gotoWorkspace(wsList[i].id);
        view.sys.closeOverview();
    }

    // ------------------------------------------------------------ раскладка
    readonly property int columns: Math.min(3, Math.max(1, wsList.length))
    // Карточка занимает столько, сколько влезает: и по ширине, и по высоте —
    // иначе на трёх столбцах нижний ряд уезжал за экран.
    readonly property real cardW: Math.min(
        (view.width - 140) / columns - 20,
        ((view.height - 210) / Math.max(1, Math.ceil(wsList.length / columns)) - 20)
            * (monW / monH))
    readonly property real cardH: cardW * (monH / monW)

    MouseArea {
        anchors.fill: parent
        onClicked: {
            if (view.saveModalOpen) {
                view.closeSaveModal();
            } else if (view.presetMenuWs !== -1) {
                view.presetMenuWs = -1;
            } else {
                view.sys.closeOverview();
            }
        }
    }

    ColumnLayout {
        anchors.centerIn: parent
        spacing: 22

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: view.sys.tr("Рабочие столы")
            color: Qt.rgba(1, 1, 1, 0.55)
            font {
                family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2
                bold: true; capitalization: Font.AllUppercase; letterSpacing: 2
            }
        }

        GridLayout {
            id: grid
            Layout.alignment: Qt.AlignHCenter
            columns: view.columns
            rowSpacing: 20
            columnSpacing: 20

            Repeater {
                model: view.wsList

                Rectangle {
                    id: card
                    required property int index
                    required property var modelData

                    readonly property bool picked: view.current === card.index
                    readonly property bool live: view.sys.wsId === card.modelData.id
                    readonly property bool isEmpty: {
                        var list = view.sys.overviewToplevels || [];
                        for (var i = 0; i < list.length; i++) {
                            if (list[i] && list[i].geo && list[i].geo.ws === card.modelData.id)
                                return false;
                        }
                        return true;
                    }

                    Layout.preferredWidth: view.cardW
                    Layout.preferredHeight: view.cardH
                    radius: 16
                    color: Qt.rgba(0.06, 0.06, 0.07, 0.92)
                    border.color: card.picked ? view.sys.colOn
                                : card.live ? Qt.rgba(1, 1, 1, 0.35)
                                            : Qt.rgba(1, 1, 1, 0.12)
                    border.width: card.picked ? 2 : 1
                    clip: true
                    Behavior on border.color { ColorAnimation { duration: 150 } }

                    scale: card.picked ? 1.04 : 1.0
                    Behavior on scale {
                        NumberAnimation { duration: 170; easing.type: Easing.OutBack }
                    }

                    // ---------------------------------------- окна стола
                    // Отдельный слой с отступом: у карточки скруглённые углы,
                    // и окно, лежащее вплотную к краю, срезалось ими.
                    Item {
                        id: winLayer
                        anchors.fill: parent
                        anchors.margins: 7

                    Repeater {
                        model: view.sys.overviewToplevels

                        Item {
                            id: win
                            required property var modelData
                            readonly property var geo: modelData.geo

                            visible: win.geo.ws === card.modelData.id
                            // Координаты окна в системе монитора ужимаем до
                            // карточки. Заголовок и рамки Hyprland сюда не
                            // входят — берём чистую геометрию клиента.
                            x: (win.geo.x - (view.mon ? view.mon.x : 0)) * winLayer.width / view.monW
                            y: (win.geo.y - (view.mon ? view.mon.y : 0)) * winLayer.height / view.monH
                            width:  win.geo.w * winLayer.width / view.monW
                            height: win.geo.h * winLayer.height / view.monH

                            Rectangle {
                                anchors.fill: parent
                                radius: 6
                                color: Qt.rgba(1, 1, 1, 0.05)
                                border.color: Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1
                                clip: true

                                // Живой кадр окна: видео и анимации в превью
                                // продолжают идти, потому что это тот же
                                // буфер, а не снимок.
                                ScreencopyView {
                                    anchors.fill: parent
                                    anchors.margins: 1
                                    captureSource: win.modelData.wayland
                                    live: card.picked || card.live
                                    paintCursor: false
                                    visible: hasContent
                                    // Кадр окна ужимается в разы, и без
                                    // сглаживания края текста рассыпались
                                    // в пиксельную кашу.
                                    smooth: true
                                    antialiasing: true
                                    layer.enabled: true
                                    layer.smooth: true
                                    layer.mipmap: true
                                }

                                // пока кадра нет — класс приложения текстом
                                Text {
                                    anchors.centerIn: parent
                                    visible: parent.children.length > 0
                                             && !parent.children[0].hasContent
                                    text: String(win.geo.cls || "")
                                    color: Qt.rgba(1, 1, 1, 0.45)
                                    elide: Text.ElideRight
                                    width: parent.width - 12
                                    horizontalAlignment: Text.AlignHCenter
                                    font { family: view.sys.fontFam; pixelSize: 11 }
                                }
                            }
                        }
                    }

                    }

                    // ------------------------------------------ подпись
                    Rectangle {
                        anchors.left: parent.left
                        anchors.bottom: parent.bottom
                        anchors.margins: 8
                        width: wsNum.implicitWidth + 18
                        height: 24
                        radius: 12
                        color: card.picked
                               ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g,
                                         view.sys.colOn.b, 0.85)
                               : Qt.rgba(0, 0, 0, 0.6)
                        Behavior on color { ColorAnimation { duration: 150 } }

                        Text {
                            id: wsNum
                            anchors.centerIn: parent
                            text: card.modelData.name
                            color: "#ffffff"
                            font {
                                family: view.sys.fontFam; pixelSize: 12
                                bold: card.picked || card.live
                            }
                        }
                    }

                    // точка «здесь вы сейчас»
                    Rectangle {
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        anchors.margins: 10
                        width: 8; height: 8; radius: 4
                        visible: card.live
                        color: view.sys.colOk
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: view.currentWs = card.modelData.id
                        onClicked: {
                            if (view.saveModalOpen) return;
                            if (view.presetMenuWs !== -1) {
                                view.presetMenuWs = -1;
                                return;
                            }
                            view.pick(card.index);
                        }
                    }

                    // --------------------------------- save current preset
                    Rectangle {
                        visible: !card.isEmpty
                        anchors.top: parent.top
                        anchors.right: parent.right
                        anchors.margins: 9
                        width: saveHintTxt.implicitWidth + 22
                        height: 26
                        radius: 9
                        z: 5
                        color: saveHintMa.containsMouse
                               ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.35)
                               : Qt.rgba(0, 0, 0, 0.55)
                        border.width: 1
                        border.color: saveHintMa.containsMouse
                                      ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.8)
                                      : Qt.rgba(1, 1, 1, 0.18)
                        opacity: view.loadingPresetId.length > 0 ? 0.45 : 1
                        Behavior on color { ColorAnimation { duration: 120 } }
                        Behavior on border.color { ColorAnimation { duration: 120 } }
                        scale: saveHintMa.pressed ? 0.96 : 1.0
                        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                        Text {
                            id: saveHintTxt
                            anchors.centerIn: parent
                            text: "+ Save current"
                            color: saveHintMa.containsMouse ? view.sys.colFg : view.sys.colMuted
                            font { family: view.sys.fontFam; pixelSize: 9; letterSpacing: 0.2 }
                        }

                        MouseArea {
                            id: saveHintMa
                            anchors.fill: parent
                            anchors.margins: -3
                            hoverEnabled: true
                            enabled: view.loadingPresetId.length === 0 && !view.saveModalOpen
                            cursorShape: Qt.PointingHandCursor
                            onClicked: mouse => {
                                mouse.accepted = true;
                                view.openSaveModal(card.modelData.id);
                            }
                        }
                    }

                    // --------------------------------- empty workspace preset hint
                    Rectangle {
                        visible: card.isEmpty && view.presets.length > 0 && view.presetMenuWs !== card.modelData.id
                        anchors.centerIn: parent
                        width: loadHintTxt.implicitWidth + 30
                        height: 30
                        radius: 10
                        color: loadHintMa.containsMouse
                               ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.20)
                               : Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.06)
                        border.color: loadHintMa.containsMouse
                                      ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.65)
                                      : Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.16)
                        border.width: 1
                        Behavior on color { ColorAnimation { duration: 120 } }
                        Behavior on border.color { ColorAnimation { duration: 120 } }
                        scale: loadHintMa.pressed ? 0.96 : 1.0
                        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                        RowLayout {
                            anchors.centerIn: parent
                            spacing: 6

                            Text {
                                text: "󰅩"
                                color: loadHintMa.containsMouse ? view.sys.colOn : view.sys.colMuted
                                font { family: view.sys.fontFam; pixelSize: 12 }
                            }

                            Text {
                                id: loadHintTxt
                                text: "Load preset"
                                color: loadHintMa.containsMouse ? view.sys.colFg : view.sys.colMuted
                                font { family: view.sys.fontFam; pixelSize: 11; letterSpacing: 0.3 }
                            }
                        }

                        MouseArea {
                            id: loadHintMa
                            anchors.fill: parent
                            anchors.margins: -2
                            hoverEnabled: true
                            enabled: view.loadingPresetId.length === 0 && !view.saveModalOpen
                            cursorShape: Qt.PointingHandCursor
                            onClicked: mouse => {
                                mouse.accepted = true;
                                view.presetMenuWs = card.modelData.id;
                            }
                        }
                    }

                    // inline preset picker for empty workspace
                    Rectangle {
                        id: presetPicker
                        readonly property bool opened: view.presetMenuWs === card.modelData.id
                        visible: opacity > 0
                        enabled: presetPicker.opened
                        opacity: presetPicker.opened ? 1 : 0
                        scale: presetPicker.opened ? 1 : 0.96
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 24, 260)
                        height: Math.min(parent.height - 30, presetPickerCol.implicitHeight + 18)
                        radius: 13
                        z: 10
                        color: Qt.rgba(view.sys.colBg.r, view.sys.colBg.g, view.sys.colBg.b, 0.97)
                        border.color: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.35)
                        border.width: 1
                        clip: true
                        Behavior on opacity { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

                        ColumnLayout {
                            id: presetPickerCol
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.margins: 9
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                Text {
                                    Layout.fillWidth: true
                                    text: "LOAD PRESET"
                                    color: view.sys.colMuted
                                    font { family: view.sys.fontFam; pixelSize: 9; bold: true; letterSpacing: 1.0 }
                                }

                                Rectangle {
                                    visible: view.loadingPresetId.length > 0
                                    Layout.preferredWidth: 18
                                    Layout.preferredHeight: 2
                                    radius: 1
                                    color: view.sys.colOn
                                    SequentialAnimation on opacity {
                                        running: view.loadingPresetId.length > 0
                                        loops: Animation.Infinite
                                        NumberAnimation { from: 0.25; to: 1.0; duration: 480; easing.type: Easing.InOutSine }
                                        NumberAnimation { from: 1.0; to: 0.25; duration: 480; easing.type: Easing.InOutSine }
                                    }
                                }

                                Rectangle {
                                    width: 18
                                    height: 18
                                    radius: 6
                                    color: closeMa.containsMouse
                                           ? Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.14)
                                           : "transparent"
                                    scale: closeMa.pressed ? 0.92 : 1.0
                                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                                    Text {
                                        anchors.centerIn: parent
                                        text: "×"
                                        color: view.sys.colMuted
                                        font { family: view.sys.fontFam; pixelSize: 12; bold: true }
                                    }

                                    MouseArea {
                                        id: closeMa
                                        anchors.fill: parent
                                        anchors.margins: -7
                                        hoverEnabled: true
                                        enabled: view.loadingPresetId.length === 0
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: mouse => {
                                            mouse.accepted = true;
                                            view.presetMenuWs = -1;
                                        }
                                    }
                                }
                            }

                            ListView {
                                id: presetList
                                Layout.fillWidth: true
                                Layout.preferredHeight: Math.min(contentHeight, 210)
                                clip: true
                                spacing: 5
                                boundsBehavior: Flickable.StopAtBounds
                                model: view.presets

                                delegate: Rectangle {
                                    id: pRow
                                    required property var modelData
                                    readonly property color accent: view.presetColor(pRow.modelData)
                                    readonly property bool loading: view.loadingPresetId === String(pRow.modelData.id)

                                    width: ListView.view.width
                                    height: 62
                                    radius: 9
                                    color: pRowMa.containsMouse || pRow.loading
                                           ? Qt.rgba(pRow.accent.r, pRow.accent.g, pRow.accent.b, 0.16)
                                           : Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.04)
                                    border.color: pRowMa.containsMouse || pRow.loading
                                                  ? Qt.rgba(pRow.accent.r, pRow.accent.g, pRow.accent.b, 0.45)
                                                  : "transparent"
                                    border.width: 1
                                    opacity: view.loadingPresetId.length > 0 && !pRow.loading ? 0.45 : 1
                                    Behavior on color { ColorAnimation { duration: 120 } }
                                    Behavior on border.color { ColorAnimation { duration: 120 } }
                                    Behavior on opacity { NumberAnimation { duration: 120 } }
                                    scale: pRowMa.pressed ? 0.96 : 1.0
                                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                                    Rectangle {
                                        visible: pRow.loading
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.bottom: parent.bottom
                                        anchors.leftMargin: 7
                                        anchors.rightMargin: 8
                                        anchors.bottomMargin: 1
                                        height: 1
                                        color: pRow.accent
                                        SequentialAnimation on opacity {
                                            running: pRow.loading
                                            loops: Animation.Infinite
                                            NumberAnimation { from: 0.25; to: 1.0; duration: 480; easing.type: Easing.InOutSine }
                                            NumberAnimation { from: 1.0; to: 0.25; duration: 480; easing.type: Easing.InOutSine }
                                        }
                                    }

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 7
                                        anchors.rightMargin: 8
                                        spacing: 8

                                        Rectangle {
                                            Layout.preferredWidth: 30
                                            Layout.preferredHeight: 30
                                            radius: 8
                                            color: Qt.rgba(pRow.accent.r, pRow.accent.g, pRow.accent.b, 0.18)
                                            border.width: 1
                                            border.color: Qt.rgba(pRow.accent.r, pRow.accent.g, pRow.accent.b, 0.4)

                                            Text {
                                                anchors.centerIn: parent
                                                text: {
                                                    var ic = String(pRow.modelData.icon || "");
                                                    if (ic.length > 0) return ic;
                                                    return String(pRow.modelData.label || pRow.modelData.id || "?").slice(0, 1).toUpperCase();
                                                }
                                                color: pRow.accent
                                                font { family: view.sys.fontFam; pixelSize: 13 }
                                            }
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 0

                                            Text {
                                                Layout.fillWidth: true
                                                text: String(pRow.modelData.label || pRow.modelData.id)
                                                elide: Text.ElideRight
                                                color: view.sys.colFg
                                                font { family: view.sys.fontFam; pixelSize: 11; bold: true }
                                            }

                                            Text {
                                                Layout.fillWidth: true
                                                elide: Text.ElideRight
                                                text: pRow.loading
                                                      ? "Launching preset…"
                                                      : "WS " + pRow.modelData.workspace
                                                        + " · " + view.presetAppNames(pRow.modelData)
                                                color: pRow.loading ? pRow.accent : view.sys.colMuted
                                                font { family: view.sys.fontFam; pixelSize: 9 }
                                            }

                                            Text {
                                                Layout.fillWidth: true
                                                elide: Text.ElideRight
                                                visible: !pRow.loading
                                                text: view.presetAppCommands(pRow.modelData)
                                                color: Qt.rgba(view.sys.colFg.r, view.sys.colFg.g,
                                                               view.sys.colFg.b, 0.34)
                                                font { family: view.sys.fontFam; pixelSize: 8 }
                                            }
                                        }
                                    }

                                    MouseArea {
                                        id: pRowMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        enabled: view.loadingPresetId.length === 0
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: mouse => {
                                            mouse.accepted = true;
                                            view.loadPresetInto(pRow.modelData.id, card.modelData.id);
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: view.sys.tr("Стрелки — выбрать · Enter — перейти · Esc — закрыть")
            color: Qt.rgba(1, 1, 1, 0.30)
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
        }
    }

    // ------------------------------------------------------ manage button
    Rectangle {
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: 24
        width: manageTxt.implicitWidth + 26
        height: 30
        radius: 10
        z: 20
        color: manageMa.containsMouse
               ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.28)
               : Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.07)
        border.width: 1
        border.color: manageMa.containsMouse
                      ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.7)
                      : Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.18)
        opacity: view.saveModalOpen ? 0.4 : 1
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }
        scale: manageMa.pressed ? 0.96 : 1.0
        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

        Text {
            id: manageTxt
            anchors.centerIn: parent
            text: "Manage presets"
            color: manageMa.containsMouse ? view.sys.colFg : view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: 10 }
        }

        MouseArea {
            id: manageMa
            anchors.fill: parent
            hoverEnabled: true
            enabled: !view.saveModalOpen
            cursorShape: Qt.PointingHandCursor
            onClicked: view.openManage()
        }
    }

    // ------------------------------------------------------ save modal
    Rectangle {
        id: saveOverlay
        anchors.fill: parent
        z: 100
        visible: opacity > 0
        opacity: view.saveModalOpen ? 1 : 0
        color: Qt.rgba(0, 0, 0, 0.48)
        Behavior on opacity { NumberAnimation { duration: 140 } }

        MouseArea {
            anchors.fill: parent
            enabled: view.saveModalOpen
            onClicked: view.closeSaveModal()
        }

        Rectangle {
            id: saveDialog
            anchors.centerIn: parent
            width: Math.min(view.width - 72, 430)
            height: saveCol.implicitHeight + 34
            radius: 16
            color: Qt.rgba(view.sys.colBg.r, view.sys.colBg.g, view.sys.colBg.b, 0.98)
            border.width: 1
            border.color: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.35)
            scale: view.saveModalOpen ? 1 : 0.95
            Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

            MouseArea {
                anchors.fill: parent
            }

            ColumnLayout {
                id: saveCol
                anchors.fill: parent
                anchors.margins: 17
                spacing: 11

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        text: "SAVE CURRENT WORKSPACE"
                        color: view.sys.colMuted
                        font { family: view.sys.fontFam; pixelSize: 10; bold: true; letterSpacing: 1.2 }
                    }

                    Rectangle {
                        width: 20
                        height: 20
                        radius: 6
                        color: modalCloseMa.containsMouse
                               ? Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.14)
                               : "transparent"
                        opacity: view.saving ? 0.4 : 1
                        scale: modalCloseMa.pressed ? 0.92 : 1.0
                        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                        Text {
                            anchors.centerIn: parent
                            text: "×"
                            color: view.sys.colMuted
                            font { family: view.sys.fontFam; pixelSize: 13; bold: true }
                        }

                        MouseArea {
                            id: modalCloseMa
                            anchors.fill: parent
                            anchors.margins: -6
                            hoverEnabled: true
                            enabled: !view.saving
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.closeSaveModal()
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: "Workspace " + view.saveWsId + " · " + view.workspaceClasses(view.saveWsId)
                    color: view.sys.colFg
                    opacity: 0.72
                    wrapMode: Text.WordWrap
                    font { family: view.sys.fontFam; pixelSize: 10 }
                }

                Text {
                    text: "PRESET NAME"
                    color: Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.35)
                    font { family: view.sys.fontBody; pixelSize: view.sys.fontSize - 5; bold: true; letterSpacing: 1.2 }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 36
                    radius: 10
                    color: Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b,
                                   saveNameInput.activeFocus ? 0.11 : 0.06)
                    border.width: 1
                    border.color: saveNameInput.activeFocus ? view.sys.colOn : view.sys.colLine
                    Behavior on color { ColorAnimation { duration: view.sys.animFade } }
                    Behavior on border.color { ColorAnimation { duration: view.sys.animFade } }

                    TextInput {
                        id: saveNameInput
                        anchors.fill: parent
                        anchors.leftMargin: 11
                        anchors.rightMargin: 11
                        verticalAlignment: TextInput.AlignVCenter
                        color: view.sys.colFg
                        clip: true
                        selectByMouse: true
                        selectionColor: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.4)
                        text: view.saveName
                        enabled: !view.saving
                        font { family: view.sys.fontBody; pixelSize: view.sys.fontSize - 2 }
                        onTextEdited: {
                            view.saveName = text;
                            view.saveError = "";
                        }
                        onAccepted: view.saveCurrent()

                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            visible: saveNameInput.text.length === 0
                            text: "e.g. Research"
                            color: view.sys.colMuted
                            font: saveNameInput.font
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: view.saveError.length > 0
                    text: view.saveError
                    color: view.sys.colCrit
                    wrapMode: Text.WordWrap
                    font { family: view.sys.fontBody; pixelSize: view.sys.fontSize - 3 }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Item { Layout.fillWidth: true }

                    Rectangle {
                        Layout.preferredWidth: 92
                        Layout.preferredHeight: 32
                        radius: 10
                        opacity: view.saving ? 0.45 : 1
                        color: cancelMa.containsMouse
                               ? Qt.rgba(view.sys.colFg.r, view.sys.colFg.g, view.sys.colFg.b, 0.10)
                               : "transparent"
                        border.width: 1
                        border.color: view.sys.colLine
                        scale: cancelMa.pressed ? 0.96 : 1.0
                        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }
                        Behavior on color { ColorAnimation { duration: 150 } }

                        Text {
                            anchors.centerIn: parent
                            text: "Cancel"
                            color: view.sys.colMuted
                            font { family: view.sys.fontBody; pixelSize: view.sys.fontSize - 3 }
                        }

                        MouseArea {
                            id: cancelMa
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: !view.saving
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.closeSaveModal()
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: Math.max(112, saveBtnTxt.implicitWidth + 26)
                        Layout.preferredHeight: 32
                        radius: 10
                        opacity: view.saving || view.saveName.trim().length === 0 ? 0.45 : 1
                        color: saveMa.containsMouse
                               ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.34)
                               : Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.22)
                        border.width: 1
                        border.color: view.sys.colOn
                        Behavior on color { ColorAnimation { duration: view.sys.animFade } }
                        scale: saveMa.pressed ? 0.96 : 1.0
                        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                        Rectangle {
                            visible: view.saving
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            anchors.bottomMargin: 2
                            height: 1
                            color: view.sys.colOn
                            SequentialAnimation on opacity {
                                running: view.saving
                                loops: Animation.Infinite
                                NumberAnimation { from: 0.25; to: 1.0; duration: 480; easing.type: Easing.InOutSine }
                                NumberAnimation { from: 1.0; to: 0.25; duration: 480; easing.type: Easing.InOutSine }
                            }
                        }

                        Text {
                            id: saveBtnTxt
                            anchors.centerIn: parent
                            text: "Save preset"
                            color: view.sys.colFg
                            font { family: view.sys.fontBody; pixelSize: view.sys.fontSize - 3; bold: true }
                        }

                        MouseArea {
                            id: saveMa
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: !view.saving && view.saveName.trim().length > 0
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.saveCurrent()
                        }
                    }
                }
            }
        }
    }

    // -------------------------------------------------------------- toast
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 44
        z: 200
        visible: opacity > 0
        opacity: view.toastMsg.length > 0 ? 1 : 0
        width: Math.min(view.width - 80, toastText.implicitWidth + 36)
        height: 36
        radius: 12
        color: Qt.rgba(view.sys.colBg.r, view.sys.colBg.g, view.sys.colBg.b, 0.96)
        border.width: 1
        border.color: view.toastError
                      ? Qt.rgba(view.sys.colCrit.r, view.sys.colCrit.g, view.sys.colCrit.b, 0.75)
                      : Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.55)
        Behavior on opacity { NumberAnimation { duration: 150 } }
        Behavior on border.color { ColorAnimation { duration: 150 } }

        Text {
            id: toastText
            anchors.centerIn: parent
            width: Math.min(implicitWidth, view.width - 112)
            text: view.toastMsg
            color: view.toastError ? view.sys.colCrit : view.sys.colFg
            elide: Text.ElideRight
            horizontalAlignment: Text.AlignHCenter
            font { family: view.sys.fontFam; pixelSize: 11 }
        }
    }
}

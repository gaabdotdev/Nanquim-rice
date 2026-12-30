import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

PanelWindow {
    id: root
    property var sys
    property bool opened: false
    property var files: []
    property string dest: ""
    property var targets: []
    property string status: ""
    property int progress: -1
    property bool busy: false
    property bool advanced: false
    property int quality: 85
    property string outDir: ""
    property bool ocr: false
    property bool stripMeta: false
    property bool keepAlpha: true
    property bool keepRatio: true
    property string widthText: ""
    property string heightText: ""
    property string background: "#ffffff"
    property var warnings: []
    property var history: []
    property string lastOutput: ""

    visible: opened
    color: "transparent"
    WlrLayershell.namespace: "panacea-converter"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    focusable: true
    anchors { top: true; bottom: true; left: true; right: true }

    readonly property string util: sys ? (sys.scriptDir + "/utilities.sh") : ""

    function openWith(paths) {
        var items = []
        if (paths) {
            for (var i = 0; i < paths.length; i++) items.push(String(paths[i]))
        }
        root.files = items
        root.dest = ""
        root.targets = []
        root.status = items.length ? "" : "Arraste ficheiros ou indique um caminho."
        root.progress = -1
        root.busy = false
        root.warnings = []
        root.lastOutput = ""
        root.opened = true
        if (items.length) root.refreshTargets()
        root.loadHistory()
    }

    function loadHistory() {
        histProc.running = false
        histProc.command = ["bash", root.util, "history", "--limit", "6"]
        histProc.running = true
    }

    function pickFiles() {
        pickProc.running = false
        pickProc.command = ["zenity", "--file-selection", "--multiple", "--separator=\n", "--title=Converter"]
        pickProc.running = true
    }

    function closeConv() {
        if (root.busy) return
        root.opened = false
    }

    function addPath(path) {
        var p = String(path || "").replace(/^file:\/\//, "")
        if (!p.length) return
        var next = root.files.slice()
        if (next.indexOf(p) < 0) next.push(p)
        root.files = next
        root.refreshTargets()
    }

    function refreshTargets() {
        if (!root.files.length) { root.targets = []; return }
        capsProc.running = false
        var cmd = ["bash", root.util, "capabilities"]
        for (var i = 0; i < root.files.length; i++) cmd.push(root.files[i])
        capsProc.command = cmd
        capsProc.running = true
    }

    function start() {
        if (root.busy || !root.files.length || !root.dest.length) return
        root.busy = true
        root.progress = 0
        root.status = "A converter…"
        root.warnings = []
        var cmd = ["bash", root.util, "convert"]
        for (var i = 0; i < root.files.length; i++) cmd.push(root.files[i])
        cmd.push("--to", root.dest)
        cmd.push("--quality", String(root.quality))
        if (root.outDir.length) { cmd.push("--out-dir"); cmd.push(root.outDir) }
        if (root.ocr) cmd.push("--ocr")
        if (root.stripMeta) cmd.push("--strip-metadata")
        if (!root.keepAlpha) cmd.push("--no-transparency")
        if (root.background.length) { cmd.push("--background"); cmd.push(root.background) }
        if (root.widthText.length) { cmd.push("--width"); cmd.push(root.widthText) }
        if (root.heightText.length) { cmd.push("--height"); cmd.push(root.heightText) }
        if (!root.keepRatio) cmd.push("--no-keep-ratio")
        convProc.command = cmd
        convProc.running = true
    }

    function cancel() {
        if (!root.busy) return
        convProc.running = false
        root.busy = false
        root.status = "Conversão cancelada."
        root.progress = -1
    }

    Process {
        id: histProc
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    root.history = data.items || []
                } catch (e) {
                    root.history = []
                }
            }
        }
    }

    Process {
        id: pickProc
        stdout: StdioCollector {
            onStreamFinished: {
                var lines = String(text || "").split("\n")
                for (var i = 0; i < lines.length; i++) {
                    if (lines[i].trim().length) root.addPath(lines[i].trim())
                }
            }
        }
    }

    Process {
        id: capsProc
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    root.targets = data.targets || []
                    if (root.targets.length && root.targets.indexOf(root.dest) < 0)
                        root.dest = root.targets[0]
                    if (!root.targets.length)
                        root.status = root.files.length > 1
                            ? "A seleção não tem um destino comum. Converta formatos iguais em conjunto."
                            : "Não há conversão local disponível para este ficheiro."
                    else if (data.approximate)
                        root.status = "Algumas conversões deste tipo são aproximadas."
                    else
                        root.status = (data.format || "") + " → escolha o destino"
                } catch (e) {
                    root.status = "Não foi possível identificar o formato."
                }
            }
        }
    }

    Process {
        id: convProc
        stdout: SplitParser {
            onRead: line => {
                var m = /^PROGRESS (\d+)$/.exec(String(line).trim())
                if (m) { root.progress = parseInt(m[1], 10); return }
                if (!String(line).trim().startsWith("{")) return
                try {
                    var data = JSON.parse(line)
                    root.busy = false
                    if (data.results) {
                        root.status = data.converted + " convertido(s), " + data.failed + " falha(s)"
                        if (data.results.length) root.lastOutput = data.results[data.results.length - 1].path
                        var warns = []
                        for (var i = 0; i < data.results.length; i++)
                            warns = warns.concat(data.results[i].warnings || [])
                        root.warnings = warns
                        root.loadHistory()
                    } else if (data.ok) {
                        root.status = "Guardado em " + data.path
                        root.lastOutput = data.path
                        root.warnings = data.warnings || []
                        root.progress = 100
                        root.loadHistory()
                    } else {
                        root.status = data.error || "A conversão falhou."
                    }
                } catch (e) {
                    root.busy = false
                    root.status = "Resposta inválida da conversão."
                }
            }
        }
        onRunningChanged: {
            if (!running && root.busy) {
                root.busy = false
                if (root.status === "A converter…") root.status = "A conversão terminou sem resultado válido."
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.55)
        MouseArea { anchors.fill: parent; onClicked: root.closeConv() }
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 760)
        height: Math.min(parent.height - 80, 640)
        radius: 18
        color: root.sys ? root.sys.colBg : "#000000"
        border.color: root.sys ? root.sys.colLine : Qt.rgba(1, 1, 1, 0.10)
        border.width: 1
        focus: root.opened
        Keys.onEscapePressed: root.closeConv()
        Component.onCompleted: if (root.opened) forceActiveFocus()
        onVisibleChanged: if (visible) forceActiveFocus()

        DropArea {
            anchors.fill: parent
            onDropped: drop => {
                if (!drop.urls) return
                for (var i = 0; i < drop.urls.length; i++) root.addPath(String(drop.urls[i]))
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10

            Text {
                text: "Conversor"
                color: root.sys ? root.sys.colFg : "#ffffff"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 16; bold: true }
            }
            Text {
                Layout.fillWidth: true
                text: "Conversão local. O original não é alterado."
                color: root.sys ? root.sys.colMuted : "#888888"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 10
                color: Qt.rgba(1, 1, 1, 0.05)
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 6
                    TextField {
                        id: pathField
                        Layout.fillWidth: true
                        placeholderText: "Caminho do ficheiro"
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"
                        background: Item {}
                        onAccepted: { root.addPath(text); text = "" }
                    }
                    Text {
                        text: "Adicionar"
                        color: root.sys ? root.sys.colOn : "#3b82f6"
                        font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 12 }
                        MouseArea { anchors.fill: parent; onClicked: { root.addPath(pathField.text); pathField.text = "" } }
                    }
                    Text {
                        text: "Escolher"
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 12 }
                        MouseArea { anchors.fill: parent; onClicked: root.pickFiles() }
                    }
                }
            }

            Flickable {
                Layout.fillWidth: true
                Layout.preferredHeight: 90
                contentHeight: fileCol.implicitHeight
                clip: true
                Column {
                    id: fileCol
                    width: parent.width
                    spacing: 2
                    Repeater {
                        model: root.files
                        Text {
                            required property string modelData
                            width: parent.width
                            text: modelData
                            elide: Text.ElideMiddle
                            color: root.sys ? root.sys.colFg : "#ffffff"
                            font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                        }
                    }
                }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: root.targets
                    Rectangle {
                        required property string modelData
                        width: chip.implicitWidth + 16
                        height: 28
                        radius: 14
                        color: root.dest === modelData ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(1, 1, 1, 0.05)
                        border.color: root.sys ? root.sys.colLine : "#333"
                        Text {
                            id: chip
                            anchors.centerIn: parent
                            text: modelData.toUpperCase()
                            color: root.sys ? root.sys.colFg : "#ffffff"
                            font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11; bold: root.dest === modelData }
                        }
                        MouseArea { anchors.fill: parent; onClicked: root.dest = modelData }
                    }
                }
            }

            Text {
                text: root.advanced ? "Ocultar opções" : "Opções"
                color: root.sys ? root.sys.colMuted : "#888888"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                MouseArea { anchors.fill: parent; onClicked: root.advanced = !root.advanced }
            }

            ColumnLayout {
                visible: root.advanced
                Layout.fillWidth: true
                spacing: 6
                RowLayout {
                    Text { text: "Qualidade " + root.quality; color: root.sys ? root.sys.colFg : "#fff"; font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; font.pixelSize: 11 }
                    Slider { Layout.fillWidth: true; from: 40; to: 100; value: root.quality; onMoved: root.quality = Math.round(value) }
                }
                TextField {
                    Layout.fillWidth: true
                    placeholderText: "Pasta de destino (vazio = ao lado do original)"
                    text: root.outDir
                    color: root.sys ? root.sys.colFg : "#ffffff"
                    font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"
                    onTextChanged: root.outDir = text
                    background: Rectangle { radius: 8; color: Qt.rgba(1, 1, 1, 0.05) }
                }
                Text {
                    text: root.ocr ? "OCR ligado" : "OCR desligado"
                    color: root.sys ? root.sys.colFg : "#ffffff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    MouseArea { anchors.fill: parent; onClicked: root.ocr = !root.ocr }
                }
                Text {
                    text: root.stripMeta ? "Metadados serão removidos" : "Metadados preservados quando o motor permitir"
                    color: root.sys ? root.sys.colFg : "#ffffff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    MouseArea { anchors.fill: parent; onClicked: root.stripMeta = !root.stripMeta }
                }
                Text {
                    text: root.keepAlpha ? "Transparência preservada quando o destino permitir" : "Transparência removida"
                    color: root.sys ? root.sys.colFg : "#ffffff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    MouseArea { anchors.fill: parent; onClicked: root.keepAlpha = !root.keepAlpha }
                }
                Text {
                    text: root.keepRatio ? "Proporção preservada ao redimensionar" : "Largura e altura livres"
                    color: root.sys ? root.sys.colFg : "#ffffff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    MouseArea { anchors.fill: parent; onClicked: root.keepRatio = !root.keepRatio }
                }
                RowLayout {
                    TextField {
                        Layout.fillWidth: true
                        placeholderText: "Largura"
                        text: root.widthText
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"
                        onTextChanged: root.widthText = text.replace(/[^0-9]/g, "")
                        background: Rectangle { radius: 8; color: Qt.rgba(1, 1, 1, 0.05) }
                    }
                    TextField {
                        Layout.fillWidth: true
                        placeholderText: "Altura"
                        text: root.heightText
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"
                        onTextChanged: root.heightText = text.replace(/[^0-9]/g, "")
                        background: Rectangle { radius: 8; color: Qt.rgba(1, 1, 1, 0.05) }
                    }
                    TextField {
                        Layout.preferredWidth: 110
                        placeholderText: "#ffffff"
                        text: root.background
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"
                        onTextChanged: root.background = text
                        background: Rectangle { radius: 8; color: Qt.rgba(1, 1, 1, 0.05) }
                    }
                }
            }

            Text {
                visible: root.history.length > 0
                Layout.fillWidth: true
                text: {
                    var bits = []
                    for (var i = 0; i < root.history.length; i++) {
                        var item = root.history[i]
                        if (item.kind === "convert" && item.path)
                            bits.push(String(item.path).split("/").pop())
                    }
                    return bits.length ? ("Histórico: " + bits.join(" · ")) : ""
                }
                elide: Text.ElideRight
                color: root.sys ? root.sys.colMuted : "#888888"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 6
                radius: 3
                visible: root.progress >= 0
                color: Qt.rgba(1, 1, 1, 0.08)
                Rectangle {
                    width: parent.width * Math.max(0, root.progress) / 100
                    height: parent.height
                    radius: 3
                    color: root.sys ? root.sys.colOn : "#3b82f6"
                }
            }

            Text {
                Layout.fillWidth: true
                text: root.status
                wrapMode: Text.Wrap
                color: root.sys ? root.sys.colMuted : "#888888"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }
            Text {
                Layout.fillWidth: true
                visible: root.warnings.length > 0
                text: root.warnings.join(" · ")
                wrapMode: Text.Wrap
                color: root.sys ? root.sys.colFg : "#ffffff"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }

            RowLayout {
                spacing: 8
                Rectangle {
                    Layout.preferredHeight: 32
                    Layout.preferredWidth: 110
                    radius: 10
                    color: Qt.rgba(1, 1, 1, 0.10)
                    Text { anchors.centerIn: parent; text: root.busy ? "Cancelar" : "Converter"; color: root.sys ? root.sys.colFg : "#fff"; font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font" }
                    MouseArea { anchors.fill: parent; onClicked: root.busy ? root.cancel() : root.start() }
                }
                Rectangle {
                    visible: root.lastOutput.length > 0
                    Layout.preferredHeight: 32
                    Layout.preferredWidth: 120
                    radius: 10
                    color: Qt.rgba(1, 1, 1, 0.06)
                    Text { anchors.centerIn: parent; text: "Ver resultado"; color: root.sys ? root.sys.colFg : "#fff"; font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; font.pixelSize: 12 }
                    MouseArea { anchors.fill: parent; onClicked: if (root.sys && root.sys.openQuickLook) root.sys.openQuickLook(root.lastOutput, [root.lastOutput]) }
                }
                Rectangle {
                    visible: root.lastOutput.length > 0
                    Layout.preferredHeight: 32
                    Layout.preferredWidth: 110
                    radius: 10
                    color: Qt.rgba(1, 1, 1, 0.06)
                    Text { anchors.centerIn: parent; text: "Abrir pasta"; color: root.sys ? root.sys.colFg : "#fff"; font.family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; font.pixelSize: 12 }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            var folder = root.lastOutput.split("/").slice(0, -1).join("/")
                            Quickshell.execDetached(["xdg-open", folder])
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: "Esc"
                    color: root.sys ? root.sys.colMuted : "#666"
                    font.pixelSize: 10
                    MouseArea { anchors.fill: parent; onClicked: root.closeConv() }
                }
            }
        }
    }
}

import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtMultimedia
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

// Visualização instantânea. Não executa HTML, SVG nem scripts.
PanelWindow {
    id: root
    property var sys
    property bool opened: false
    property var paths: []
    property int index: 0
    property var info: ({})
    property string errorText: ""
    property real zoom: 1
    property bool fit: true
    property int page: 1

    visible: opened
    color: "transparent"
    WlrLayershell.namespace: "panacea-quicklook"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    focusable: true
    anchors { top: true; bottom: true; left: true; right: true }

    readonly property string currentPath: (paths && index >= 0 && index < paths.length) ? String(paths[index]) : ""
    readonly property string util: sys ? (sys.scriptDir + "/utilities.sh") : ""

    function openWith(path, list) {
        var items = []
        if (list && list.length) {
            for (var i = 0; i < list.length; i++) items.push(String(list[i]))
        } else if (path) {
            items.push(String(path))
        }
        root.paths = items
        root.index = 0
        for (var j = 0; j < items.length; j++) {
            if (items[j] === String(path)) { root.index = j; break }
        }
        root.opened = items.length > 0
        root.zoom = 1
        root.fit = true
        root.page = 1
        root.reload()
    }

    function closeLook() {
        player.stop()
        root.opened = false
        root.info = ({})
        root.errorText = ""
    }

    function step(delta) {
        if (!root.paths.length) return
        var next = root.index + delta
        if (next < 0) next = root.paths.length - 1
        if (next >= root.paths.length) next = 0
        root.index = next
        root.zoom = 1
        root.fit = true
        root.page = 1
        root.reload()
    }

    function reload() {
        root.info = ({})
        root.errorText = ""
        player.stop()
        if (!root.currentPath.length) return
        previewProc.running = false
        previewProc.command = ["bash", root.util, "preview", root.currentPath, "--page", String(root.page)]
        previewProc.running = true
    }

    function turnPage(delta) {
        if (root.info.view !== "pdf") return
        var pages = (root.info.meta && root.info.meta.pages) ? root.info.meta.pages : 1
        var next = Math.max(1, Math.min(pages, root.page + delta))
        if (next === root.page) return
        root.page = next
        root.reload()
    }

    function openExternal() {
        if (!root.currentPath.length) return
        Quickshell.execDetached(["xdg-open", root.currentPath])
    }

    function copyText() {
        var text = root.info.text || ""
        if (!text.length) return
        clipProc.pending = text
        clipProc.running = false
        clipProc.stdinEnabled = true
        clipProc.command = ["wl-copy"]
        clipProc.running = true
        clipProc.write(text)
        clipProc.stdinEnabled = false
    }

    Process {
        id: clipProc
        property string pending: ""
        stdinEnabled: true
    }

    Process {
        id: previewProc
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.info = JSON.parse(text)
                    if (root.info.error) root.errorText = root.info.error
                    if (root.info.view === "video" || root.info.view === "audio") {
                        player.source = "file://" + root.currentPath
                    }
                } catch (e) {
                    root.errorText = "pré-visualização inválida"
                }
            }
        }
        stderr: StdioCollector {
            onStreamFinished: {
                if (!root.info.view && text.trim().length)
                    root.errorText = text.trim()
            }
        }
    }

    MediaPlayer {
        id: player
        audioOutput: AudioOutput { volume: 0.9 }
        videoOutput: videoOut
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.55)
        MouseArea { anchors.fill: parent; onClicked: root.closeLook() }
    }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 980)
        height: Math.min(parent.height - 80, 720)
        radius: 18
        color: root.sys ? root.sys.colBg : "#000000"
        border.color: root.sys ? root.sys.colLine : Qt.rgba(1, 1, 1, 0.10)
        border.width: 1
        focus: root.opened

        Keys.onEscapePressed: root.closeLook()
        Keys.onLeftPressed: root.step(-1)
        Keys.onRightPressed: root.step(1)
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Space) { root.closeLook(); event.accepted = true }
            if (event.key === Qt.Key_Plus || event.key === Qt.Key_Equal) { root.fit = false; root.zoom = Math.min(6, root.zoom + 0.15); event.accepted = true }
            if (event.key === Qt.Key_Minus) { root.fit = false; root.zoom = Math.max(0.2, root.zoom - 0.15); event.accepted = true }
            if (event.key === Qt.Key_0) { root.fit = true; root.zoom = 1; event.accepted = true }
            if (event.key === Qt.Key_PageDown || event.key === Qt.Key_BracketRight) { root.turnPage(1); event.accepted = true }
            if (event.key === Qt.Key_PageUp || event.key === Qt.Key_BracketLeft) { root.turnPage(-1); event.accepted = true }
        }
        Component.onCompleted: if (root.opened) forceActiveFocus()
        onVisibleChanged: if (visible) forceActiveFocus()

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: root.currentPath.split("/").pop()
                    elide: Text.ElideMiddle
                    color: root.sys ? root.sys.colFg : "#ffffff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 14; bold: true }
                }
                Text {
                    text: (root.index + 1) + " / " + root.paths.length
                    color: root.sys ? root.sys.colMuted : "#888888"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                }
            }

            Text {
                Layout.fillWidth: true
                text: {
                    var bits = []
                    if (root.info.mime) bits.push(root.info.mime)
                    if (root.info.size_human) bits.push(root.info.size_human)
                    if (root.info.meta && root.info.meta.resolution) bits.push(root.info.meta.resolution)
                    if (root.info.meta && root.info.meta.pages) bits.push("pág. " + root.info.meta.page + "/" + root.info.meta.pages)
                    if (root.info.meta && root.info.meta.duration) bits.push(root.info.meta.duration + "s")
                    if (root.info.warning) bits.push(root.info.warning)
                    return bits.join("  ·  ")
                }
                color: root.sys ? root.sys.colMuted : "#888888"
                elide: Text.ElideRight
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Flickable {
                    anchors.fill: parent
                    visible: root.info.view === "image" || root.info.view === "svg" || root.info.view === "pdf"
                    contentWidth: Math.max(width, img.paintedWidth * (root.fit ? 1 : root.zoom))
                    contentHeight: Math.max(height, img.paintedHeight * (root.fit ? 1 : root.zoom))
                    clip: true
                    Image {
                        id: img
                        anchors.centerIn: parent
                        width: root.fit ? parent.width : implicitWidth * root.zoom
                        height: root.fit ? parent.height : implicitHeight * root.zoom
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        source: {
                            var p = root.info.image || ""
                            return p.length ? ("file://" + p) : ""
                        }
                    }
                    WheelHandler {
                        onWheel: ev => {
                            root.fit = false
                            root.zoom = Math.max(0.2, Math.min(6, root.zoom + (ev.angleDelta.y > 0 ? 0.1 : -0.1)))
                        }
                    }
                }

                Flickable {
                    anchors.fill: parent
                    visible: root.info.view === "text" || root.info.view === "archive"
                    contentWidth: width
                    contentHeight: body.implicitHeight
                    clip: true
                    Text {
                        id: body
                        width: parent.width
                        text: root.info.text || ""
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        wrapMode: Text.WrapAnywhere
                        font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 12 }
                    }
                }

                VideoOutput {
                    id: videoOut
                    anchors.fill: parent
                    visible: root.info.view === "video"
                    fillMode: VideoOutput.PreserveAspectFit
                }

                Column {
                    anchors.centerIn: parent
                    visible: root.info.view === "audio"
                    spacing: 10
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: player.playbackState === MediaPlayer.PlayingState ? "A reproduzir" : "Áudio"
                        color: root.sys ? root.sys.colFg : "#ffffff"
                        font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 14 }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Enter reproduz ou pausa"
                        color: root.sys ? root.sys.colMuted : "#888888"
                        font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    }
                }

                Text {
                    anchors.centerIn: parent
                    width: parent.width - 24
                    visible: root.info.view === "none" || root.info.view === "too_large" || root.errorText.length
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    text: root.errorText.length ? root.errorText
                          : (root.info.view === "too_large" ? "Ficheiro demasiado grande para carregar por inteiro."
                             : "Sem pré-visualização direta. Pode abrir no aplicativo padrão.")
                    color: root.sys ? root.sys.colMuted : "#888888"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 13 }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: [
                        { id: "fit", label: "Ajustar" },
                        { id: "copy", label: "Copiar texto" },
                        { id: "open", label: "Abrir" },
                        { id: "close", label: "Fechar" }
                    ]
                    Rectangle {
                        required property var modelData
                        Layout.preferredHeight: 30
                        Layout.preferredWidth: labelItem.implicitWidth + 18
                        radius: 10
                        color: Qt.rgba(1, 1, 1, 0.06)
                        visible: modelData.id !== "copy" || ((root.info.view === "text" || root.info.view === "archive" || root.info.view === "pdf") && (root.info.text || "").length)
                        Text {
                            id: labelItem
                            anchors.centerIn: parent
                            text: modelData.label
                            color: root.sys ? root.sys.colFg : "#ffffff"
                            font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (modelData.id === "fit") { root.fit = true; root.zoom = 1 }
                                else if (modelData.id === "copy") root.copyText()
                                else if (modelData.id === "open") root.openExternal()
                                else root.closeLook()
                            }
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: root.info.view === "pdf" ? "← →  ·  PgUp PgDn  ·  Esc" : "← →  ·  Esc"
                    color: root.sys ? root.sys.colMuted : "#666666"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 10 }
                }
            }
        }

        Keys.onReturnPressed: {
            if (root.info.view === "audio" || root.info.view === "video") {
                if (player.playbackState === MediaPlayer.PlayingState) player.pause()
                else player.play()
            }
        }
    }
}

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

// Camada sobre a captura já feita. Não substitui o mecanismo de screenshot.
PanelWindow {
    id: root
    property var sys
    property bool opened: false
    property string imagePath: ""
    property string status: ""
    property string extracted: ""
    property string colorHex: ""
    property bool maskMode: false
    property bool confirmOpen: false
    property string pendingUrl: ""
    property real dragX: 0
    property real dragY: 0
    property bool dragging: false

    visible: opened
    color: "transparent"
    WlrLayershell.namespace: "panacea-screenshot-lens"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    focusable: true
    anchors { top: true; bottom: true; left: true; right: true }

    readonly property string util: sys ? (sys.scriptDir + "/utilities.sh") : ""

    function openLens(path) {
        root.imagePath = String(path || "")
        root.status = ""
        root.extracted = ""
        root.colorHex = ""
        root.maskMode = false
        root.confirmOpen = false
        root.pendingUrl = ""
        root.opened = root.imagePath.length > 0
    }

    function imagePoint(mx, my) {
        if (!shot.paintedWidth || !shot.paintedHeight) return null
        var ox = (shot.width - shot.paintedWidth) / 2
        var oy = (shot.height - shot.paintedHeight) / 2
        var px = Math.round((mx - ox) * shot.sourceSize.width / shot.paintedWidth)
        var py = Math.round((my - oy) * shot.sourceSize.height / shot.paintedHeight)
        if (px < 0 || py < 0 || px >= shot.sourceSize.width || py >= shot.sourceSize.height) return null
        return { x: px, y: py }
    }

    function copyText(text) {
        if (!text || !String(text).length) return
        lensClip.stdinEnabled = true
        lensClip.running = false
        lensClip.command = ["wl-copy"]
        lensClip.running = true
        lensClip.write(String(text))
        lensClip.stdinEnabled = false
    }

    function firstUrl(text) {
        var m = String(text || "").match(/https?:\/\/[^\s]+/)
        return m ? m[0] : ""
    }

    function closeLens() { root.opened = false }

    function runUtil(args, onOk) {
        lensProc.done = onOk
        lensProc.running = false
        lensProc.command = ["bash", root.util].concat(args)
        lensProc.running = true
    }

    Process {
        id: lensClip
        stdinEnabled: true
    }

    Process {
        id: lensProc
        property var done: null
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    if (!data.ok) { root.status = data.error || "falhou"; return }
                    if (lensProc.done) lensProc.done(data)
                } catch (e) {
                    root.status = "resposta inválida"
                }
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.62)
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 1040)
        height: Math.min(parent.height - 64, 740)
        radius: 18
        color: root.sys ? root.sys.colBg : "#000000"
        border.color: root.sys ? root.sys.colLine : Qt.rgba(1, 1, 1, 0.1)
        focus: root.opened
        Keys.onEscapePressed: root.closeLens()
        Component.onCompleted: if (root.opened) forceActiveFocus()
        onVisibleChanged: if (visible) forceActiveFocus()

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 8

            Text {
                text: "Captura"
                color: root.sys ? root.sys.colFg : "#fff"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 15; bold: true }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Image {
                    id: shot
                    anchors.fill: parent
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    source: root.imagePath.length ? ("file://" + root.imagePath + "?t=" + Date.now()) : ""
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.CrossCursor
                    onPressed: mouse => {
                        var pt = root.imagePoint(mouse.x, mouse.y)
                        if (!pt) return
                        root.dragX = pt.x
                        root.dragY = pt.y
                        root.dragging = true
                    }
                    onReleased: mouse => {
                        if (!root.dragging) return
                        root.dragging = false
                        var pt = root.imagePoint(mouse.x, mouse.y)
                        if (!pt) return
                        if (root.maskMode) {
                            var x = Math.min(root.dragX, pt.x)
                            var y = Math.min(root.dragY, pt.y)
                            var w = Math.max(8, Math.abs(pt.x - root.dragX))
                            var h = Math.max(8, Math.abs(pt.y - root.dragY))
                            root.runUtil(["mask", root.imagePath, String(x), String(y), String(w), String(h)], function (data) {
                                root.imagePath = data.path
                                root.status = "Região mascarada em " + data.path
                                root.maskMode = false
                            })
                            return
                        }
                        root.runUtil(["color", root.imagePath, String(pt.x), String(pt.y)], function (data) {
                            root.colorHex = data.hex
                            root.status = data.hex + "  rgb(" + data.rgb.join(", ") + ")  hsl(" + data.hsl.join(", ") + ")"
                            root.copyText(data.hex)
                        })
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                visible: root.extracted.length > 0
                text: root.extracted
                wrapMode: Text.Wrap
                maximumLineCount: 6
                elide: Text.ElideRight
                color: root.sys ? root.sys.colFg : "#fff"
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 12 }
            }
            Text {
                Layout.fillWidth: true
                text: root.status
                color: root.sys ? root.sys.colMuted : "#888"
                elide: Text.ElideRight
                font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: [
                        { id: "ocr", label: "OCR" },
                        { id: "qr", label: "QR / código" },
                        { id: "copyimg", label: "Copiar imagem" },
                        { id: "copytxt", label: "Copiar texto" },
                        { id: "webp", label: "Exportar WebP" },
                        { id: "jpg", label: "Exportar JPG" },
                        { id: "save", label: "Salvar cópia" },
                        { id: "mask", label: "Mascarar" },
                        { id: "link", label: "Abrir link" },
                        { id: "open", label: "Abrir" },
                        { id: "close", label: "Fechar" }
                    ]
                    Rectangle {
                        required property var modelData
                        width: lab.implicitWidth + 16
                        height: 28
                        radius: 10
                        color: Qt.rgba(1, 1, 1, 0.06)
                        Text {
                            id: lab
                            anchors.centerIn: parent
                            text: modelData.label
                            color: root.sys ? root.sys.colFg : "#fff"
                            font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: {
                                var id = modelData.id
                                if (id === "ocr") root.runUtil(["ocr", root.imagePath], function (data) {
                                    root.extracted = data.text
                                    root.status = "OCR " + data.lang
                                })
                                else if (id === "qr") root.runUtil(["codes", root.imagePath], function (data) {
                                    if (!data.count) { root.status = "Nenhum código encontrado."; root.extracted = ""; return }
                                    root.extracted = data.codes.map(function (c) { return c.type + ": " + c.data }).join("\n")
                                    root.status = data.count + " código(s). Use Abrir link para confirmar."
                                })
                                else if (id === "copyimg") Quickshell.execDetached(["bash", "-c", "wl-copy --type image/png < \"$1\"", "_", root.imagePath])
                                else if (id === "copytxt" && root.extracted.length) root.copyText(root.extracted)
                                else if (id === "webp" || id === "jpg") root.runUtil(["export", root.imagePath, "--to", id], function (data) {
                                    root.status = "Exportado: " + data.path
                                })
                                else if (id === "save") {
                                    var dest = root.imagePath.replace(/(\.[^.]+)$/, "-copia$1")
                                    Quickshell.execDetached(["cp", "-n", root.imagePath, dest])
                                    root.status = "Cópia pedida ao lado do original. Se o nome já existir, o ficheiro não é substituído."
                                }
                                else if (id === "link") {
                                    var url = root.firstUrl(root.extracted)
                                    if (!url.length) { root.status = "Nenhum link http para abrir."; return }
                                    root.pendingUrl = url
                                    root.confirmOpen = true
                                    root.status = "Confirmar abertura de " + url
                                }
                                else if (id === "mask") { root.maskMode = true; root.status = "Arraste sobre a região a mascarar." }
                                else if (id === "open") Quickshell.execDetached(["xdg-open", root.imagePath])
                                else root.closeLens()
                            }
                        }
                    }
                }
            }

            RowLayout {
                visible: root.confirmOpen
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: "Abrir " + root.pendingUrl + "?"
                    elide: Text.ElideMiddle
                    color: root.sys ? root.sys.colFg : "#fff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                }
                Text {
                    text: "Confirmar"
                    color: root.sys ? root.sys.colOn : "#fff"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            Quickshell.execDetached(["xdg-open", root.pendingUrl])
                            root.confirmOpen = false
                            root.status = "Link aberto."
                        }
                    }
                }
                Text {
                    text: "Cancelar"
                    color: root.sys ? root.sys.colMuted : "#888"
                    font { family: root.sys ? root.sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
                    MouseArea { anchors.fill: parent; onClicked: { root.confirmOpen = false; root.pendingUrl = "" } }
                }
            }
        }
    }
}

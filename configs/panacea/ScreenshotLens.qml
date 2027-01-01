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
    property string imageVersion: ""
    property string status: ""
    property string statusKind: "info"
    property bool busy: false
    property string extracted: ""
    property string colorHex: ""
    property bool maskMode: false
    property bool showExtracted: false
    property bool linkConfirm: false
    property string pendingUrl: ""
    property bool menuOpen: false
    property var caps: ({})
    property bool hasQr: false
    property string qrData: ""
    property bool hasUrl: false
    property string detectedUrl: ""
    property string scannedUrl: ""
    property real dragStartX: 0
    property real dragStartY: 0
    property bool dragging: false
    property bool maskVisible: false
    property real maskX: 0
    property real maskY: 0
    property real maskW: 0
    property real maskH: 0

    visible: opened
    color: "transparent"
    WlrLayershell.namespace: "panacea-screenshot-lens"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    focusable: true
    anchors { top: true; bottom: true; left: true; right: true }

    readonly property string util: sys ? (sys.scriptDir + "/utilities.sh") : ""
    readonly property string fontFam: sys ? sys.fontFam : "JetBrainsMono Nerd Font"
    readonly property color cBg: sys ? sys.colBg : "#11111b"
    readonly property color cFg: sys ? sys.colFg : "#cdd6f4"
    readonly property color cMuted: sys ? sys.colMuted : "#7f849c"
    readonly property color cLine: sys ? sys.colLine : Qt.rgba(1, 1, 1, 0.10)
    readonly property color cHover: sys ? sys.colHover : Qt.rgba(1, 1, 1, 0.08)
    readonly property color cOn: sys ? sys.colOn : "#89b4fa"
    readonly property color cOk: sys ? sys.colOk : "#a6e3a1"
    readonly property color cCrit: sys ? sys.colCrit : "#f38ba8"
    readonly property color cSurface: Qt.rgba(cFg.r, cFg.g, cFg.b, 0.06)

    function tool(name) {
        return root.caps && root.caps[name] === true
    }

    function missingPackages() {
        var out = []
        if (!root.tool("tesseract")) out.push("tesseract-ocr")
        if (!root.tool("zbarimg")) out.push("zbar-tools")
        if (!root.tool("wl-copy")) out.push("wl-clipboard")
        if (!root.tool("magick")) out.push("imagemagick")
        if (!root.tool("xdg-open")) out.push("xdg-utils")
        return out
    }

    function setStatus(message, kind) {
        root.status = String(message || "")
        root.statusKind = kind || "info"
        if (root.status.length) statusTimer.restart()
    }

    function openLens(path) {
        utilProc.running = false
        utilProc.onOk = null
        utilProc.onErr = null
        root.imagePath = String(path || "")
        root.imageVersion = String(Date.now())
        root.status = ""
        root.statusKind = "info"
        root.busy = false
        root.extracted = ""
        root.colorHex = ""
        root.maskMode = false
        root.showExtracted = false
        root.linkConfirm = false
        root.pendingUrl = ""
        root.menuOpen = false
        root.caps = ({})
        root.hasQr = false
        root.qrData = ""
        root.hasUrl = false
        root.detectedUrl = ""
        root.scannedUrl = ""
        root.maskVisible = false
        root.opened = root.imagePath.length > 0
        if (root.opened) Qt.callLater(function () { root.refreshInspect() })
    }

    function refreshInspect() {
        if (!root.opened || root.imagePath.length === 0) return
        root.runUtil(["inspect", root.imagePath], function (data) {
            root.caps = data.tools || ({})
            root.hasQr = (data.count || 0) > 0
            root.qrData = (data.codes || []).map(function (c) { return c.data }).filter(function (v) { return v && v.length }).join("\n")
            root.hasUrl = (data.urls || []).length > 0
            root.detectedUrl = root.hasUrl ? data.urls[0] : ""
            root.scannedUrl = root.detectedUrl
            var body = String(data.text || "").trim()
            if (!body.length && root.qrData.length) body = root.qrData
            root.extracted = body
            var missing = root.missingPackages()
            if (missing.length) root.setStatus("Faltam: " + missing.join(", "), "err")
        }, function (msg) {
            root.setStatus("Não foi possível analisar a captura: " + msg, "err")
        })
    }

    function closeLens() {
        root.opened = false
        root.menuOpen = false
        root.linkConfirm = false
        root.maskMode = false
        root.maskVisible = false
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

    function runUtil(args, onOk, onErr) {
        if (utilProc.running) return false
        utilProc.outBuf = ""
        utilProc.errBuf = ""
        utilProc.onOk = onOk || null
        utilProc.onErr = onErr || null
        root.busy = true
        utilProc.command = ["bash", root.util].concat(args)
        utilProc.running = true
        return true
    }

    function finishUtil(code, out, err, onOk, onErr) {
        var raw = String(out || "").trim()
        var data = null
        try { data = JSON.parse(raw) } catch (e) {}
        if (data && data.ok) {
            try {
                if (onOk) onOk(data)
            } catch (e) {
                root.setStatus("Erro interno: " + e, "err")
            }
            return
        }
        var msg = (data && data.error) ? data.error : (String(err || "").trim() || raw || ("falhou (código " + code + ")"))
        if (onErr) {
            try { onErr(msg) } catch (e) { root.setStatus(msg, "err") }
        } else {
            root.setStatus(msg, "err")
        }
    }

    function copyText(text, okMessage) {
        var value = String(text || "")
        if (!value.trim().length) {
            root.setStatus("Nada para copiar.", "err")
            return
        }
        root.runUtil(["copy-text", "--text", value], function () {
            root.setStatus(okMessage || "Texto copiado", "ok")
        })
    }

    function copyHex(hex) {
        root.copyText(hex, hex + " copiado")
    }

    function doOcr() {
        if (!root.tool("tesseract")) {
            root.setStatus("tesseract não está instalado (tesseract-ocr).", "err")
            return
        }
        root.runUtil(["ocr", root.imagePath], function (data) {
            var body = String(data.text || "").trim()
            root.extracted = body
            root.showExtracted = true
            if (!body.length) {
                root.setStatus("Nenhum texto reconhecido.", "err")
                return
            }
            if (!root.tool("wl-copy")) {
                root.setStatus("Texto extraído, mas wl-clipboard não está instalado.", "err")
                return
            }
            root.runUtil(["copy-text", "--text", body], function () {
                root.setStatus("Texto copiado", "ok")
            }, function (msg) {
                root.setStatus("OCR ok, falha ao copiar: " + msg, "err")
            })
        })
    }

    function doExport(fmt) {
        if (!root.tool("magick")) {
            root.setStatus("ImageMagick não está instalado (imagemagick).", "err")
            return
        }
        root.runUtil(["export", root.imagePath, "--to", fmt], function (data) {
            root.setStatus("Exportado: " + data.path, "ok")
        })
    }

    function doOpen(target) {
        if (!root.tool("xdg-open")) {
            root.setStatus("xdg-open não está instalado (xdg-utils).", "err")
            return
        }
        root.runUtil(["open", target], function () {
            root.setStatus("Aberto.", "ok")
        })
    }

    Timer {
        id: statusTimer
        interval: 6000
        repeat: false
        onTriggered: {
            if (!(root.maskMode && root.status.indexOf("Arraste") >= 0)) root.status = ""
        }
    }

    Process {
        id: utilProc
        property string outBuf: ""
        property string errBuf: ""
        property var onOk: null
        property var onErr: null
        stdout: StdioCollector {
            onStreamFinished: utilProc.outBuf = text
        }
        stderr: StdioCollector {
            onStreamFinished: utilProc.errBuf = text
        }
        onExited: code => {
            var out = utilProc.outBuf
            var err = utilProc.errBuf
            var okCb = utilProc.onOk
            var errCb = utilProc.onErr
            utilProc.onOk = null
            utilProc.onErr = null
            root.busy = false
            Qt.callLater(function () { root.finishUtil(code, out, err, okCb, errCb) })
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.62)
    }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 1040)
        height: Math.min(parent.height - 64, 740)
        radius: 16
        color: root.cBg
        border.color: root.cLine
        border.width: 1
        focus: root.opened
        Keys.onEscapePressed: {
            if (root.linkConfirm) {
                root.linkConfirm = false
                root.pendingUrl = ""
            } else if (root.menuOpen) root.menuOpen = false
            else if (root.maskMode) { root.maskMode = false; root.maskVisible = false }
            else root.closeLens()
        }
        Component.onCompleted: if (root.opened) forceActiveFocus()
        onVisibleChanged: if (visible) forceActiveFocus()

        component ActionBtn: Rectangle {
            id: ab
            property string label: ""
            property bool primary: false
            property bool active: false
            property bool compact: false
            property bool enabled: true
            signal clicked()

            implicitWidth: txt.implicitWidth + (compact ? 22 : 28)
            implicitHeight: compact ? 28 : 32
            Layout.preferredWidth: implicitWidth
            Layout.preferredHeight: implicitHeight
            radius: compact ? 9 : 10
            opacity: enabled ? 1.0 : 0.42
            color: ab.primary
                   ? Qt.rgba(root.cOn.r, root.cOn.g, root.cOn.b, (ma.containsMouse && enabled) ? 0.24 : 0.14)
                   : (active ? Qt.rgba(root.cOn.r, root.cOn.g, root.cOn.b, 0.16)
                             : (ma.containsMouse && enabled ? root.cHover : root.cSurface))
            border.width: 1
            border.color: ab.primary
                          ? Qt.rgba(root.cOn.r, root.cOn.g, root.cOn.b, 0.55)
                          : (active ? root.cOn : root.cLine)
            Behavior on color { ColorAnimation { duration: 150 } }
            Behavior on border.color { ColorAnimation { duration: 150 } }
            scale: ma.pressed ? 0.96 : 1.0
            Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

            Text {
                id: txt
                anchors.centerIn: parent
                text: ab.label
                font.family: root.fontFam
                font.pixelSize: ab.compact ? 11 : 12
                font.weight: ab.primary ? Font.DemiBold : Font.Normal
                color: ab.primary ? root.cOn : root.cFg
            }
            MouseArea {
                id: ma
                anchors.fill: parent
                anchors.margins: ab.compact ? -2 : 0
                hoverEnabled: true
                enabled: ab.enabled
                cursorShape: ab.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: ab.clicked()
            }
        }

        component MenuRow: Rectangle {
            id: row
            property string label: ""
            property bool enabled: true
            signal clicked()

            Layout.fillWidth: true
            Layout.preferredHeight: 32
            implicitHeight: 32
            implicitWidth: 160
            radius: 8
            opacity: enabled ? 1.0 : 0.4
            color: maRow.containsMouse && enabled ? root.cHover : "transparent"
            Behavior on color { ColorAnimation { duration: 150 } }
            scale: maRow.pressed ? 0.96 : 1.0
            Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: 10
                text: row.label
                font.family: root.fontFam
                font.pixelSize: 12
                color: root.cFg
            }
            MouseArea {
                id: maRow
                anchors.fill: parent
                hoverEnabled: true
                enabled: row.enabled
                cursorShape: row.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: row.clicked()
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    text: "Captura"
                    color: root.cFg
                    font { family: root.fontFam; pixelSize: 15; bold: true }
                }
                Rectangle {
                    visible: root.busy
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 2
                    radius: 1
                    color: root.cOn
                    SequentialAnimation on opacity {
                        running: root.busy
                        loops: Animation.Infinite
                        NumberAnimation { from: 0.25; to: 1.0; duration: 480; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.0; to: 0.25; duration: 480; easing.type: Easing.InOutSine }
                    }
                }
                Item { Layout.fillWidth: true }

                Rectangle {
                    implicitWidth: 28
                    implicitHeight: 28
                    Layout.preferredWidth: 28
                    Layout.preferredHeight: 28
                    radius: 10
                    color: closeMa.containsMouse ? root.cHover : "transparent"
                    border.color: root.cLine
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: "×"
                        color: root.cFg
                        font { family: root.fontFam; pixelSize: 18 }
                    }
                    MouseArea {
                        id: closeMa
                        anchors.fill: parent
                        anchors.margins: -4
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.closeLens()
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 14
                color: Qt.rgba(root.cFg.r, root.cFg.g, root.cFg.b, 0.025)
                border.color: root.cLine
                border.width: 1
                clip: true

                Item {
                    id: imageArea
                    anchors.fill: parent
                    anchors.margins: 10

                Image {
                    id: shot
                    anchors.fill: parent
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    cache: false
                    source: root.imagePath.length ? ("file://" + root.imagePath + "?t=" + root.imageVersion) : ""
                }

                Rectangle {
                    visible: root.maskVisible
                    x: root.maskX
                    y: root.maskY
                    width: root.maskW
                    height: root.maskH
                    color: Qt.rgba(root.cOn.r, root.cOn.g, root.cOn.b, 0.18)
                    border.color: root.cOn
                    border.width: 2
                    radius: 4
                    z: 5
                }

                MouseArea {
                    anchors.fill: parent
                    z: 6
                    cursorShape: root.maskMode ? Qt.CrossCursor : Qt.PointingHandCursor
                    onPressed: mouse => {
                        if (root.maskMode) {
                            root.dragging = true
                            root.dragStartX = mouse.x
                            root.dragStartY = mouse.y
                            root.maskX = mouse.x
                            root.maskY = mouse.y
                            root.maskW = 0
                            root.maskH = 0
                            root.maskVisible = true
                        }
                    }
                    onPositionChanged: mouse => {
                        if (!root.maskMode || !root.dragging) return
                        root.maskX = Math.min(root.dragStartX, mouse.x)
                        root.maskY = Math.min(root.dragStartY, mouse.y)
                        root.maskW = Math.abs(mouse.x - root.dragStartX)
                        root.maskH = Math.abs(mouse.y - root.dragStartY)
                    }
                    onReleased: mouse => {
                        if (root.maskMode) {
                            if (!root.dragging) return
                            root.dragging = false
                            var sx = root.maskX
                            var sy = root.maskY
                            var sw = root.maskW
                            var sh = root.maskH
                            root.maskVisible = false
                            var p1 = root.imagePoint(sx, sy)
                            var p2 = root.imagePoint(sx + sw, sy + sh)
                            if (!p1 || !p2) {
                                root.setStatus("Seleção fora da imagem.", "err")
                                return
                            }
                            if (!root.tool("magick")) {
                                root.setStatus("ImageMagick não está instalado (imagemagick).", "err")
                                return
                            }
                            var x = Math.max(0, Math.min(p1.x, p2.x))
                            var y = Math.max(0, Math.min(p1.y, p2.y))
                            var w = Math.max(8, Math.abs(p2.x - p1.x))
                            var h = Math.max(8, Math.abs(p2.y - p1.y))
                            root.runUtil(["mask", root.imagePath, String(x), String(y), String(w), String(h)], function (data) {
                                root.imagePath = data.path
                                root.imageVersion = String(Date.now())
                                root.maskMode = false
                                root.setStatus("Região mascarada em " + data.path, "ok")
                                Qt.callLater(function () { root.refreshInspect() })
                            })
                            return
                        }
                        var pt = root.imagePoint(mouse.x, mouse.y)
                        if (!pt) return
                        root.runUtil(["color", root.imagePath, String(pt.x), String(pt.y)], function (data) {
                            root.colorHex = data.hex
                            if (!root.tool("wl-copy")) {
                                root.setStatus(data.hex + " (wl-clipboard não instalado)", "info")
                                return
                            }
                            root.copyHex(data.hex)
                        })
                    }
                }
                }
            }

            // Uma única faixa contextual: chips à esquerda, status à direita.
            // A confirmação de link substitui temporariamente os chips.
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: visible ? 28 : 0
                spacing: 6
                visible: root.linkConfirm || root.hasQr || root.hasUrl || root.extracted.length > 0 || root.status.length > 0

                RowLayout {
                    visible: root.linkConfirm && root.pendingUrl.length > 0
                    spacing: 6
                    Text {
                        text: "Abrir " + root.pendingUrl + " ?"
                        elide: Text.ElideMiddle
                        color: root.cFg
                        font { family: root.fontFam; pixelSize: 11 }
                        Layout.maximumWidth: 420
                    }
                    ActionBtn {
                        label: "Confirmar"
                        compact: true
                        primary: true
                        enabled: !root.busy
                        onClicked: {
                            var url = root.pendingUrl
                            root.linkConfirm = false
                            root.pendingUrl = ""
                            root.doOpen(url)
                        }
                    }
                    ActionBtn {
                        label: "Cancelar"
                        compact: true
                        enabled: !root.busy
                        onClicked: {
                            root.linkConfirm = false
                            root.pendingUrl = ""
                        }
                    }
                }

                ActionBtn {
                    label: "QR / código"
                    compact: true
                    visible: !root.linkConfirm && root.hasQr
                    enabled: !root.busy
                    onClicked: {
                        if (!root.qrData.length) {
                            root.setStatus("Nenhum conteúdo de QR encontrado.", "err")
                            return
                        }
                        if (!root.tool("wl-copy")) {
                            root.setStatus("wl-clipboard não está instalado.", "err")
                            return
                        }
                        root.copyText(root.qrData, "Código copiado")
                    }
                }
                ActionBtn {
                    label: "Abrir link"
                    compact: true
                    visible: !root.linkConfirm && root.hasUrl
                    active: root.linkConfirm
                    enabled: !root.busy
                    onClicked: {
                        root.pendingUrl = root.detectedUrl
                        root.linkConfirm = true
                    }
                }
                ActionBtn {
                    label: root.showExtracted ? "Ocultar texto" : "Ver texto"
                    compact: true
                    visible: !root.linkConfirm && root.extracted.length > 0
                    enabled: !root.busy
                    onClicked: root.showExtracted = !root.showExtracted
                }

                Item { Layout.fillWidth: true }

                RowLayout {
                    visible: root.status.length > 0
                    spacing: 6
                    Rectangle {
                        implicitWidth: 5
                        implicitHeight: 5
                        Layout.preferredWidth: 5
                        Layout.preferredHeight: 5
                        Layout.alignment: Qt.AlignVCenter
                        radius: 3
                        color: root.statusKind === "ok" ? root.cOk : (root.statusKind === "err" ? root.cCrit : root.cMuted)
                    }
                    Text {
                        Layout.maximumWidth: 380
                        text: root.status
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap
                        color: root.statusKind === "ok" ? root.cOk : (root.statusKind === "err" ? root.cCrit : root.cMuted)
                        font { family: root.fontFam; pixelSize: 11 }
                    }
                }
            }

            // OCR só aparece quando pedido (botão OCR ou "Ver texto").
            Rectangle {
                Layout.fillWidth: true
                visible: root.showExtracted && root.extracted.length > 0
                Layout.preferredHeight: visible ? Math.min(extractedText.implicitHeight + 16, 76) : 0
                radius: 10
                color: root.cSurface
                border.color: root.cLine
                border.width: 1
                clip: true

                Text {
                    id: extractedText
                    anchors.fill: parent
                    anchors.margins: 8
                    text: root.extracted
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    color: root.cMuted
                    font { family: root.fontFam; pixelSize: 11 }
                }
            }

            // Barra principal única: ações agrupadas, sem ilha à direita.
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 8

                ActionBtn {
                    label: "Copiar"
                    primary: true
                    enabled: !root.busy && root.tool("wl-copy")
                    onClicked: {
                        if (!root.tool("wl-copy")) {
                            root.setStatus("wl-clipboard não está instalado (wl-clipboard).", "err")
                            return
                        }
                        root.runUtil(["copy-image", root.imagePath], function () {
                            root.setStatus("Imagem copiada", "ok")
                        })
                    }
                }
                ActionBtn {
                    label: "Salvar"
                    enabled: !root.busy
                    onClicked: {
                        root.runUtil(["save-copy", root.imagePath], function (data) {
                            root.setStatus("Salvo em " + data.path, "ok")
                        })
                    }
                }
                ActionBtn {
                    label: "OCR"
                    enabled: !root.busy && root.tool("tesseract")
                    onClicked: root.doOcr()
                }
                ActionBtn {
                    label: "Mascarar"
                    active: root.maskMode
                    enabled: !root.busy && root.tool("magick")
                    onClicked: {
                        if (root.maskMode) {
                            root.maskMode = false
                            root.maskVisible = false
                            root.setStatus("Máscara cancelada.", "info")
                        } else {
                            root.maskMode = true
                            root.linkConfirm = false
                            root.menuOpen = false
                            root.setStatus("Arraste sobre a região a mascarar.", "info")
                        }
                    }
                }
                ActionBtn {
                    label: "···"
                    compact: true
                    enabled: !root.busy
                    onClicked: root.menuOpen = !root.menuOpen
                }
            }
        }

        // Fecha o menu ao clicar fora dele, sem bloquear o próprio menu.
        Item {
            anchors.fill: parent
            z: 55
            visible: root.menuOpen
            MouseArea {
                anchors.fill: parent
                onClicked: root.menuOpen = false
            }
        }

        Rectangle {
            id: menuBox
            visible: root.menuOpen
            z: 60
            width: 180
            height: menuCol.height + 12
            anchors.right: parent.right
            anchors.rightMargin: 16
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 62
            radius: 12
            color: root.cBg
            border.color: root.cLine
            border.width: 1

            ColumnLayout {
                id: menuCol
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 6
                spacing: 2

                MenuRow {
                    label: "Exportar JPG"
                    enabled: root.tool("magick") && !root.busy
                    onClicked: {
                        root.menuOpen = false
                        root.doExport("jpg")
                    }
                }
                MenuRow {
                    label: "Exportar WebP"
                    enabled: root.tool("magick") && !root.busy
                    onClicked: {
                        root.menuOpen = false
                        root.doExport("webp")
                    }
                }
                MenuRow {
                    label: "Abrir"
                    enabled: root.tool("xdg-open") && !root.busy
                    onClicked: {
                        root.menuOpen = false
                        root.doOpen(root.imagePath)
                    }
                }
            }
        }
    }
}

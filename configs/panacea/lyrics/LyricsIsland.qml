import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import Quickshell
import Quickshell.Io

// Ilha recolhida durante a reprodução: relógio pontilhado à esquerda,
// uma barra vertical, a capa e, ao lado, somente a linha atual da letra
// sincronizada. Sem letra sincronizada, este item fica oculto e a ilha
// mantém o conteúdo normal.
// A linha nova entra por baixo, e a linha que já passou sobe.
// Com a música pausada e a letra visível, a ilha volta ao estado normal
// depois de 6 segundos. Ao retomar a reprodução, a letra volta na hora.
Item {
    id: lyrics

    property var sys

    readonly property var player: sys ? sys.player : null
    readonly property string trackTitle: player ? String(player.trackTitle || "").trim() : ""
    readonly property string trackArtist: player ? String(player.trackArtist || "").trim() : ""
    readonly property string trackAlbum: player ? String(player.trackAlbum || "").trim() : ""
    // No Quickshell, a duração e a posição do MPRIS chegam em segundos.
    readonly property real trackLength: player ? Number(player.length) || 0 : 0
    readonly property bool lengthInMilliseconds: trackLength > 10000
    readonly property int durationSec: trackLength > 0
        ? Math.round(lengthInMilliseconds ? trackLength / 1000 : trackLength)
        : 0
    readonly property real durationMs: durationSec * 1000
    readonly property string trackKey: [trackTitle, trackArtist, trackAlbum, durationSec].join("\u001f")

    property string loadedKey: ""
    property string requestedKey: ""
    property var lines: []
    property bool hasSyncedLyrics: false
    property real positionMs: 0
    property int failedAttempts: 0
    property bool motionReady: false
    property bool pauseHoldExpired: false

    readonly property bool playing: player !== null && player.isPlaying === true

    readonly property bool lyricsReady: sys !== null
        && sys.mediaActive
        && hasSyncedLyrics
        && lines.length > 0
        && loadedKey === trackKey
        && !sys.pillSide
        && (!sys.expanded || (sys.cfg.pillKeepVisible && !sys.settingsMode))
        && !sys.osdActive && !sys.toastActive
        && !sys.btToastActive && !sys.acToastActive
        && !sys.recPickActive && !sys.voxActive

    readonly property bool active: lyricsReady && (playing || !pauseHoldExpired)

    // Linhas vazias marcam trechos instrumentais e não entram na rolagem.
    readonly property var timedLines: {
        var result = [];
        for (var i = 0; i < lines.length; i++) {
            var text = String(lines[i].text || "").trim();
            if (text.length > 0)
                result.push({ time_ms: Number(lines[i].time_ms) || 0, text: text });
        }
        return result;
    }

    readonly property int currentIndex: {
        var index = -1;
        for (var i = 0; i < timedLines.length; i++) {
            if (timedLines[i].time_ms <= positionMs)
                index = i;
            else
                break;
        }
        return index;
    }

    // Antes da primeira linha, a primeira linha da letra já ocupa o lugar
    // principal, para a área ao lado da capa não ficar vazia.
    readonly property bool beforeFirstLine: currentIndex < 0
    readonly property int displayIndex: beforeFirstLine ? 0 : currentIndex

    // Largura máxima da linha. O que não couber termina com reticências.
    // 350 px deixa a ilha um pouco acima do mínimo de 420 px do tema Nothing.
    readonly property real lyricWidth: 350
    readonly property real lineStep: 16
    implicitWidth: row.implicitWidth
    implicitHeight: sys ? sys.pillH : 38

    visible: active
    opacity: active ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: sys ? sys.animFast : 120 } }

    readonly property real progress: durationMs > 0
        ? Math.max(0, Math.min(1, positionMs / durationMs))
        : 0

    function updatePauseHold() {
        if (playing || !lyricsReady) {
            pauseHold.stop();
            pauseHoldExpired = false;
            return;
        }
        if (!pauseHoldExpired && !pauseHold.running)
            pauseHold.start();
    }

    function readPosition() {
        if (!player)
            return;
        if (typeof player.positionChanged === "function")
            player.positionChanged();
        var value = Number(player.position);
        if (isFinite(value) && value >= 0)
            positionMs = lengthInMilliseconds ? value : value * 1000;
    }

    function requestLyrics() {
        if (!sys || !sys.mediaActive || trackTitle.length === 0 || trackArtist.length === 0) {
            hasSyncedLyrics = false;
            lines = [];
            loadedKey = "";
            return;
        }
        if (loadedKey === trackKey && hasSyncedLyrics)
            return;
        if (lookup.running)
            return;
        requestedKey = trackKey;
        lookup.command = [
            "python3",
            Qt.resolvedUrl("scripts/lyrics.py").toString().replace(/^file:\/\//, ""),
            trackTitle,
            trackArtist,
            trackAlbum,
            String(durationSec)
        ];
        lookup.running = true;
    }

    function applyResult(raw) {
        var key = requestedKey;
        var data = null;
        try {
            data = JSON.parse(String(raw || "").trim());
        } catch (error) {
            data = null;
        }
        if (key !== trackKey) {
            Qt.callLater(requestLyrics);
            return;
        }
        if (data && data.state === "synchronized" && data.lines && data.lines.length > 0) {
            motionReady = false;
            lines = data.lines;
            hasSyncedLyrics = true;
            loadedKey = key;
            failedAttempts = 0;
            readPosition();
            motionDelay.restart();
            updatePauseHold();
            return;
        }
        lines = [];
        hasSyncedLyrics = false;
        loadedKey = key;
        if (data && (data.state === "unavailable" || data.state === "error") && failedAttempts < 2) {
            failedAttempts += 1;
            retry.restart();
        }
    }

    onTrackKeyChanged: {
        motionReady = false;
        hasSyncedLyrics = false;
        lines = [];
        loadedKey = "";
        failedAttempts = 0;
        positionMs = 0;
        pauseHold.stop();
        pauseHoldExpired = false;
        retry.stop();
        if (!lookup.running)
            requestLyrics();
    }

    onPlayingChanged: updatePauseHold()
    onLyricsReadyChanged: updatePauseHold()
    onActiveChanged: if (active) readPosition()

    Component.onCompleted: {
        requestLyrics();
        updatePauseHold();
    }

    Connections {
        target: lyrics.sys
        function onMediaActiveChanged() { lyrics.requestLyrics(); }
    }

    Connections {
        target: lyrics.player
        function onIsPlayingChanged() { lyrics.updatePauseHold(); }
    }

    Process {
        id: lookup
        stdout: StdioCollector {
            onStreamFinished: lyrics.applyResult(text)
        }
        onRunningChanged: {
            if (!running && lyrics.requestedKey !== lyrics.trackKey && !lyrics.hasSyncedLyrics)
                Qt.callLater(lyrics.requestLyrics);
        }
    }

    Timer {
        id: retry
        interval: 30000
        repeat: false
        onTriggered: {
            lyrics.loadedKey = "";
            lyrics.requestLyrics();
        }
    }

    Timer {
        id: motionDelay
        interval: 80
        repeat: false
        onTriggered: lyrics.motionReady = true
    }

    Timer {
        id: pauseHold
        interval: 6000
        repeat: false
        onTriggered: {
            if (!lyrics.playing)
                lyrics.pauseHoldExpired = true;
        }
    }

    // O MPRIS só entrega a posição quando ela é pedida.
    Timer {
        interval: 200
        repeat: true
        running: lyrics.active || (lyrics.hasSyncedLyrics && lyrics.sys && lyrics.sys.mediaActive)
        triggeredOnStart: true
        onTriggered: lyrics.readPosition()
    }

    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: 10

        // Relógio pontilhado da ilha do tema Nothing.
        DotText {
            Layout.alignment: Qt.AlignVCenter
            value: sys ? sys.timeText : ""
            size: sys ? sys.dotHClock : 14
            gapRatio: 0.1
            color: sys ? sys.colFg : "#ffffff"
        }

        // Barra em pé entre o relógio e a capa.
        Rectangle {
            Layout.preferredWidth: 1
            Layout.preferredHeight: 16
            Layout.alignment: Qt.AlignVCenter
            Layout.leftMargin: 6
            Layout.rightMargin: 6
            color: Qt.rgba(1, 1, 1, 0.28)
        }

        Rectangle {
            Layout.preferredWidth: 22
            Layout.preferredHeight: 22
            Layout.alignment: Qt.AlignVCenter
            radius: 6
            color: Qt.rgba(1, 1, 1, 0.08)

            Image {
                id: lyricArt
                anchors.fill: parent
                source: sys ? sys.mediaArt : ""
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: true
                sourceSize.width: 64
                visible: false
                layer.enabled: true
            }
            Item {
                id: lyricArtMask
                anchors.fill: parent
                visible: false
                layer.enabled: true
                Rectangle { anchors.fill: parent; radius: 6; color: "#ffffff" }
            }
            MultiEffect {
                anchors.fill: parent
                source: lyricArt
                maskEnabled: true
                maskSource: lyricArtMask
                visible: lyricArt.status === Image.Ready
            }
            Text {
                anchors.centerIn: parent
                visible: lyricArt.status !== Image.Ready
                text: "󰝚"
                color: sys ? sys.colMuted : "#888888"
                font { family: sys ? sys.fontFam : "JetBrainsMono Nerd Font"; pixelSize: 11 }
            }
        }

        Item {
            id: lyricViewport
            Layout.preferredWidth: lyrics.lyricWidth
            Layout.maximumWidth: lyrics.lyricWidth
            // A área acompanha a altura da ilha para a linha atual ficar
            // centralizada e para a transição ter espaço acima e abaixo.
            Layout.preferredHeight: lyrics.implicitHeight
            Layout.alignment: Qt.AlignVCenter
            clip: true

            Column {
                id: lyricColumn
                width: parent.width
                y: (lyricViewport.height - lyrics.lineStep) / 2 - lyrics.displayIndex * lyrics.lineStep

                Behavior on y {
                    enabled: lyrics.motionReady
                    NumberAnimation {
                        duration: 260
                        easing.type: Easing.OutCubic
                    }
                }

                Repeater {
                    model: lyrics.timedLines

                    Item {
                        required property var modelData
                        required property int index
                        width: lyricViewport.width
                        height: lyrics.lineStep

                        readonly property bool isCurrent: index === lyrics.displayIndex

                        Text {
                            anchors.fill: parent
                            text: modelData.text
                            color: isCurrent && !lyrics.beforeFirstLine
                                   ? (sys ? sys.colFg : "#ffffff")
                                   : (sys ? sys.colMuted : "#999999")
                            // Em repouso, só a linha atual fica visível.
                            // A linha anterior desaparece enquanto sobe.
                            opacity: isCurrent ? (lyrics.beforeFirstLine ? 0.72 : 1) : 0
                            elide: Text.ElideRight
                            horizontalAlignment: Text.AlignLeft
                            verticalAlignment: Text.AlignVCenter
                            font {
                                family: sys ? sys.fontFam : "JetBrainsMono Nerd Font"
                                pixelSize: sys ? sys.fontSize - 2 : 13
                                bold: isCurrent
                            }
                            Behavior on opacity {
                                enabled: lyrics.motionReady
                                NumberAnimation { duration: 220 }
                            }
                            Behavior on color {
                                enabled: lyrics.motionReady
                                ColorAnimation { duration: 220 }
                            }
                        }
                    }
                }
            }
        }
    }

    // Progresso da faixa na base da ilha.
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 1
        height: 2
        radius: 1
        color: Qt.rgba(1, 1, 1, 0.10)

        Rectangle {
            width: parent.width * lyrics.progress
            height: parent.height
            radius: parent.radius
            color: sys ? sys.colFg : "#ffffff"
            opacity: 0.85
            Behavior on width {
                NumberAnimation { duration: 200; easing.type: Easing.Linear }
            }
        }
    }
}

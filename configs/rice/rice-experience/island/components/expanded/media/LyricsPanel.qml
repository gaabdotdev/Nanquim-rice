import QtQuick
import "../../../design/tokens"
import "../../../core/presentation/MediaModel.js" as Media

// Seção de letras, recolhida por padrão, seguindo a organização indicada
// na especificação. A apresentação visual definitiva depende de aprovação.
Item {
    id: lyrics

    property var presentation: null
    property bool open: false
    property bool reducedMotion: false
    property bool manualScroll: false

    signal toggleRequested()

    readonly property string state: presentation ? presentation.lyricsState : "unavailable"
    readonly property var lines: presentation && presentation.lyrics && presentation.lyrics.lines ? presentation.lyrics.lines : []
    readonly property int currentLine: presentation ? presentation.lyricLine : -1
    readonly property bool hasLines: (state === "synchronized" || state === "static") && lines.length > 0
    readonly property string message: {
        if (presentation && presentation.lyrics && presentation.lyrics.instrumental)
            return "Faixa instrumental"
        return Media.lyricsMessage(state)
    }
    readonly property real bodyHeight: open && hasLines ? 168 : 0
    implicitHeight: visible ? header.height + bodyHeight : 0
    visible: hasLines || (presentation && presentation.lyrics && presentation.lyrics.instrumental === true)

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 1
        color: Colors.border
    }

    Item {
        id: header
        anchors.left: parent.left
        anchors.right: parent.right
        y: 1
        height: 44
        activeFocusOnTab: true
        focus: true

        Text {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            text: "Letra da música"
            color: Colors.textPrimary
            font.family: Colors.fontFamily
            font.pixelSize: 13
            font.weight: Font.Medium
        }

        Text {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            text: lyrics.open ? "▴" : "▾"
            color: Colors.textSecondary
            font.family: Colors.fontFamily
            font.pixelSize: 13
        }

        Rectangle {
            anchors.fill: parent
            color: "transparent"
            border.width: header.activeFocus ? 1 : 0
            border.color: Colors.textSecondary
            radius: 6
        }

        MouseArea {
            objectName: "island-control"
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: lyrics.toggleRequested()
        }

        Keys.onReturnPressed: lyrics.toggleRequested()
        Keys.onEnterPressed: lyrics.toggleRequested()
        Keys.onSpacePressed: lyrics.toggleRequested()

        Accessible.role: Accessible.Button
        Accessible.name: "Letra da música, " + (lyrics.open ? "aberta" : "fechada")
    }

    Item {
        id: body
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: header.bottom
        height: lyrics.bodyHeight
        clip: true
        visible: height > 0

        Text {
            visible: !lyrics.hasLines
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.topMargin: 6
            width: parent.width
            text: lyrics.message
            color: Colors.textMuted
            font.family: Colors.fontFamily
            font.pixelSize: 12
            elide: Text.ElideRight
        }

        ListView {
            id: list
            visible: lyrics.hasLines
            anchors.fill: parent
            anchors.topMargin: 4
            clip: true
            model: lyrics.lines
            spacing: 8
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: lyrics.reducedMotion ? 0 : 240
            currentIndex: lyrics.state === "synchronized" ? Math.max(0, lyrics.currentLine) : -1
            preferredHighlightBegin: height * 0.3
            preferredHighlightEnd: height * 0.7
            highlightRangeMode: ListView.ApplyRange

            onMovementStarted: lyrics.manualScroll = true
            onFlickStarted: lyrics.manualScroll = true

            delegate: Text {
                required property var modelData
                required property int index
                width: list.width
                text: String(modelData.text || "")
                color: lyrics.state === "synchronized" && index === lyrics.currentLine ? Colors.textPrimary : Colors.textSecondary
                font.family: Colors.fontFamily
                font.pixelSize: lyrics.state === "synchronized" && index === lyrics.currentLine ? 14 : 13
                font.weight: lyrics.state === "synchronized" && index === lyrics.currentLine ? Font.Medium : Font.Normal
                wrapMode: Text.Wrap
                opacity: lyrics.state === "synchronized" && lyrics.currentLine >= 0 && index < lyrics.currentLine ? 0.6 : 1
            }
        }
    }

    onCurrentLineChanged: {
        if (open && state === "synchronized" && !manualScroll && currentLine >= 0)
            list.positionViewAtIndex(currentLine, ListView.Contain)
    }

    onOpenChanged: {
        manualScroll = false
        if (open && state === "synchronized" && currentLine >= 0)
            Qt.callLater(function () { list.positionViewAtIndex(lyrics.currentLine, ListView.Contain) })
    }

    Connections {
        target: lyrics.presentation
        function onLyricsChanged() { lyrics.manualScroll = false }
    }

    // Depois de uma leitura manual, o acompanhamento volta quando a linha
    // atual muda algumas vezes. O temporizador limita a disputa pelo scroll.
    Timer {
        interval: 6000
        running: lyrics.manualScroll
        onTriggered: lyrics.manualScroll = false
    }
}

import QtQuick
import "../../../design/tokens"
import "../../shared"
import "../controls"
import "../media"

// Tela principal do Control Center.
Column {
    id: home

    property var presentation: null
    property var system: null
    property var events: null
    property int pendingEvents: 0
    property bool pendingCritical: false
    property var pendingByTab: ({})
    property real contentOffset: 0

    signal openTab(string tab)
    signal mediaCommand(string command)
    signal seekRequested(real positionMs)
    signal muteRequested()

    spacing: 12

    readonly property var media: presentation ? presentation.media : null
    readonly property var audioState: presentation ? presentation.audio : null
    readonly property bool mediaAvailable: !!(media && media.available)
    readonly property var controls: presentation ? presentation.controls : ({})
    readonly property bool commandsAllowed: mediaAvailable && !(presentation && presentation.simulation)
    readonly property date now: clock.now
    readonly property real artworkSize: 64
    readonly property real artworkLeft: Dimensions.expandedPadding + 12
    readonly property real artworkTop: contentTop + mediaCard.y + 12

    // Posição vertical do card de mídia dentro da coluna, somada ao início do conteúdo.
    property real contentTop: 0

    Timer {
        id: clock
        interval: 1000
        running: true
        repeat: true
        property date now: new Date()
        onTriggered: now = new Date()
    }

    readonly property string networkLabel: {
        if (!home.system)
            return "Rede indisponível"
        var connectivity = home.system.connectivity
        if (connectivity.loading)
            return "Carregando"
        if (connectivity.available === false)
            return "Rede indisponível"
        var wifi = connectivity.wifi || ({})
        if (wifi.connected)
            return "Wi-Fi · " + String(wifi.connected.network || "conectado")
        var interfaces = connectivity.ethernet && connectivity.ethernet.interfaces ? connectivity.ethernet.interfaces : []
        for (var i = 0; i < interfaces.length; i++) {
            if (interfaces[i].connected) {
                var speed = interfaces[i].speedMbps ? " · " + interfaces[i].speedMbps + " Mb/s" : ""
                return "Ethernet" + speed
            }
        }
        return connectivity.state === "connected" ? "Conectado" : "Desconectado"
    }
    readonly property bool networkConnected: !!(home.system && home.system.connectivity && home.system.connectivity.state === "connected")

    readonly property string profileLabel: {
        if (!home.system || !home.system.power)
            return "Indisponível"
        var profiles = home.system.power.profiles
        if (!profiles || !profiles.available)
            return "Indisponível"
        return ({ "performance": "Desempenho", "balanced": "Equilibrado", "power-saver": "Economia", "battery-saver": "Economia" })[profiles.active] || String(profiles.active || "Indisponível")
    }

    readonly property int notificationBadge: {
        var pending = Number(home.pendingByTab["atividade"] || 0)
        if (pending > 0)
            return pending
        return 0
    }

    // Cabeçalho: relógio, data e evento crítico pendente.
    Item {
        width: parent.width
        height: 76

        DotMatrixText {
            id: clockText
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.topMargin: 8
            text: Qt.formatTime(home.now, "HH:mm")
            dotSize: 4
            dotGap: 2
            color: Colors.textPrimary
        }

        Text {
            anchors.left: parent.left
            anchors.top: clockText.bottom
            anchors.topMargin: 8
            text: {
                var days = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"]
                var months = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
                return days[home.now.getDay()] + ", " + home.now.getDate() + " de " + months[home.now.getMonth()]
            }
            color: Colors.textSecondary
            font.family: Colors.fontFamily
            font.pixelSize: 12
        }

        Rectangle {
            id: criticalBadge
            visible: home.pendingCritical
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.topMargin: 8
            width: badgeText.implicitWidth + 24
            height: 32
            radius: Dimensions.controlRadius
            color: Colors.critical
            border.width: 1
            border.color: badgeArea.containsMouse ? Colors.textPrimary : Colors.critical

            Text {
                id: badgeText
                anchors.centerIn: parent
                text: "Evento crítico"
                color: Colors.invertedBackground
                font.family: Colors.fontFamily
                font.pixelSize: 12
                font.weight: Font.Medium
            }

            MouseArea {
                id: badgeArea
                objectName: "island-control"
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: home.openTab("atividade")
            }

            Accessible.role: Accessible.Button
            Accessible.name: "Evento crítico pendente, abrir Atividade"
        }
    }

    // Controles rápidos.
    Row {
        width: parent.width
        height: 72
        spacing: 8

        Rectangle {
            id: networkCard
            width: 204
            height: parent.height
            radius: Dimensions.cardRadius
            color: home.networkConnected ? (networkArea.containsMouse ? "#E4E1D8" : Colors.invertedBackground) : (networkArea.containsMouse ? Colors.surfaceHover : Colors.islandSurface)
            border.width: 1
            border.color: home.networkConnected ? Colors.invertedBackground : (networkArea.containsMouse ? Colors.borderHover : Colors.border)

            ControlIcons {
                anchors.left: parent.left
                anchors.leftMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                kind: "network"
                color: home.networkConnected ? Colors.invertedText : Colors.textPrimary
            }
            Text {
                anchors.left: parent.left
                anchors.leftMargin: 44
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: home.networkLabel
                color: home.networkConnected ? Colors.invertedText : Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 12
                font.weight: Font.Medium
                elide: Text.ElideRight
                font.features: ({ "tnum": 1 })
            }
            MouseArea {
                id: networkArea
                objectName: "island-control"
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: home.openTab("conectividade")
            }
            Accessible.role: Accessible.Button
            Accessible.name: home.networkLabel + ", abrir Conectividade"
        }

        Rectangle {
            width: 140
            height: parent.height
            radius: Dimensions.cardRadius
            color: energyArea.containsMouse ? Colors.surfaceHover : Colors.islandSurface
            border.width: 1
            border.color: energyArea.containsMouse || energyArea.activeFocus ? Colors.borderHover : Colors.border

            ControlIcons {
                anchors.left: parent.left
                anchors.leftMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                kind: "energy"
                color: Colors.textPrimary
            }
            Column {
                anchors.left: parent.left
                anchors.leftMargin: 40
                anchors.right: parent.right
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Text {
                    width: parent.width
                    text: "Energia"
                    color: Colors.textSecondary
                    font.family: Colors.fontFamily
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: home.profileLabel
                    color: Colors.textPrimary
                    font.family: Colors.fontFamily
                    font.pixelSize: 12
                    font.weight: Font.Medium
                    elide: Text.ElideRight
                }
            }
            MouseArea {
                id: energyArea
                objectName: "island-control"
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: home.openTab("sistema")
            }
            Accessible.role: Accessible.Button
            Accessible.name: "Energia, " + home.profileLabel + ", abrir Sistema"
        }

        ThickSlider {
            width: parent.width - 204 - 140 - 16
            height: parent.height
            value: home.audioState && home.audioState.available ? Number(home.audioState.volume || 0) : 0
            muted: !!(home.audioState && home.audioState.muted)
            available: !!(home.audioState && home.audioState.available)
            pending: home.system ? home.system.isPending("audio.volume") : false
            onChangeRequested: function (value) {
                if (home.system)
                    home.system.act("audio.volume", { value: value }, false)
            }
        }
    }

    // Mídia.
    Rectangle {
        id: mediaCard
        width: parent.width
        height: 116
        radius: Dimensions.cardRadius
        color: mediaArea.containsMouse ? Colors.surfaceHover : Colors.islandSurface
        border.width: 1
        border.color: mediaArea.containsMouse ? Colors.borderHover : Colors.border

        // Espaço reservado à capa compartilhada.
        Item {
            x: 12
            y: 12
            width: home.artworkSize
            height: home.artworkSize
        }

        Column {
            x: 12 + home.artworkSize + 12
            y: 14
            width: Math.max(40, transport.x - x - 12)
            spacing: 4

            Text {
                width: parent.width
                text: home.mediaAvailable ? String(home.media.track || "Faixa sem título") : "Nenhum player disponível"
                color: Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 13
                font.weight: Font.Medium
                elide: Text.ElideRight
                maximumLineCount: 1
            }
            Text {
                width: parent.width
                text: home.mediaAvailable ? (String(home.media.artist || "") + (home.media.status === "paused" ? (home.media.artist ? " · Pausado" : "Pausado") : "")) : ""
                visible: text !== ""
                color: Colors.textSecondary
                font.family: Colors.fontFamily
                font.pixelSize: 12
                elide: Text.ElideRight
                maximumLineCount: 1
            }
        }

        Row {
            id: transport
            z: 2
            anchors.right: parent.right
            anchors.rightMargin: 8
            y: 10
            spacing: 0

            component TransportButton: Item {
                id: transportButton
                property string action: "play"
                property string label: ""
                property bool available: true
                signal activated()

                width: 36
                height: 36
                opacity: available ? 1 : 0.35
                activeFocusOnTab: available

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 2
                    radius: Dimensions.controlRadius
                    color: transportArea.pressed ? Colors.border : (transportArea.containsMouse && transportButton.available ? Colors.surfaceHover : "transparent")
                    border.width: transportButton.activeFocus ? 1 : 0
                    border.color: Colors.borderHover
                }

                Canvas {
                    anchors.centerIn: parent
                    width: 16
                    height: 16
                    property string drawnAction: transportButton.action
                    onDrawnActionChanged: requestPaint()
                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.reset()
                        ctx.fillStyle = Colors.textPrimary
                        if (transportButton.action === "play") {
                            ctx.beginPath()
                            ctx.moveTo(4, 2)
                            ctx.lineTo(14, 8)
                            ctx.lineTo(4, 14)
                            ctx.closePath()
                            ctx.fill()
                        } else if (transportButton.action === "pause") {
                            ctx.fillRect(3, 2, 3.5, 12)
                            ctx.fillRect(9.5, 2, 3.5, 12)
                        } else if (transportButton.action === "next") {
                            ctx.beginPath()
                            ctx.moveTo(2, 2)
                            ctx.lineTo(11, 8)
                            ctx.lineTo(2, 14)
                            ctx.closePath()
                            ctx.fill()
                            ctx.fillRect(12, 2, 2, 12)
                        } else {
                            ctx.fillRect(2, 2, 2, 12)
                            ctx.beginPath()
                            ctx.moveTo(14, 2)
                            ctx.lineTo(5, 8)
                            ctx.lineTo(14, 14)
                            ctx.closePath()
                            ctx.fill()
                        }
                    }
                }

                MouseArea {
                    id: transportArea
                    objectName: "island-control"
                    anchors.fill: parent
                    enabled: transportButton.available
                    hoverEnabled: true
                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: transportButton.activated()
                }
                Keys.onReturnPressed: if (available) activated()
                Keys.onSpacePressed: if (available) activated()
                Accessible.role: Accessible.Button
                Accessible.name: label + (available ? "" : ", indisponível")
            }

            TransportButton {
                action: "previous"
                label: "Faixa anterior"
                available: home.commandsAllowed && home.controls.previous === true
                onActivated: home.mediaCommand("previous")
            }
            TransportButton {
                action: home.mediaAvailable && home.media.status === "playing" ? "pause" : "play"
                label: home.mediaAvailable && home.media.status === "playing" ? "Pausar" : "Reproduzir"
                available: home.commandsAllowed && home.controls.playPause === true
                onActivated: home.mediaCommand("play-pause")
            }
            TransportButton {
                action: "next"
                label: "Próxima faixa"
                available: home.commandsAllowed && home.controls.next === true
                onActivated: home.mediaCommand("next")
            }
        }

        PlaybackProgress {
            x: 12
            y: 76
            width: parent.width - 24
            height: 36
            fraction: home.presentation ? home.presentation.progress : 0
            elapsedText: home.presentation ? home.presentation.elapsedText : "--:--"
            durationText: home.presentation ? home.presentation.durationText : "--:--"
            durationMs: home.media && home.media.duration_ms ? Number(home.media.duration_ms) : 0
            seekEnabled: home.commandsAllowed && home.controls.seek === true
            pending: home.presentation ? home.presentation.isPending("seek") : false
            onSeekRequested: function (positionMs) { home.seekRequested(positionMs) }
        }

        MouseArea {
            id: mediaArea
            objectName: "island-control"
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 76
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: home.openTab("midia")
        }
    }

    // Rodapé.
    Row {
        width: parent.width
        height: 48
        spacing: 8

        component FooterButton: Rectangle {
            id: footerButton
            property string label: ""
            property string icon: "activity"
            property bool active: false
            property int badge: 0
            property bool iconMuted: false
            signal activated()

            width: (parent.width - parent.spacing * 4) / 5
            height: 48
            radius: Dimensions.cardRadius
            color: footerButton.active ? Colors.invertedBackground : (footerArea.containsMouse ? Colors.surfaceHover : Colors.islandSurface)
            border.width: 1
            border.color: footerButton.active ? Colors.invertedBackground : (footerArea.containsMouse || footerButton.activeFocus ? Colors.borderHover : Colors.border)
            activeFocusOnTab: true

            Row {
                anchors.centerIn: parent
                spacing: 6
                ControlIcons {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16
                    height: 16
                    kind: footerButton.icon
                    muted: footerButton.iconMuted
                    color: footerButton.active ? Colors.invertedText : Colors.textPrimary
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: footerButton.label
                    color: footerButton.active ? Colors.invertedText : Colors.textPrimary
                    font.family: Colors.fontFamily
                    font.pixelSize: 11
                    font.weight: Font.Medium
                }
            }

            Rectangle {
                visible: footerButton.badge > 0
                anchors.right: parent.right
                anchors.rightMargin: 6
                anchors.top: parent.top
                anchors.topMargin: 6
                width: Math.max(16, badgeLabel.implicitWidth + 8)
                height: 16
                radius: 8
                color: Colors.invertedBackground
                border.width: 1
                border.color: Colors.borderHover
                Text {
                    id: badgeLabel
                    anchors.centerIn: parent
                    text: footerButton.badge > 99 ? "99+" : String(footerButton.badge)
                    color: Colors.invertedText
                    font.family: Colors.fontFamily
                    font.pixelSize: 10
                    font.features: ({ "tnum": 1 })
                }
            }

            MouseArea {
                id: footerArea
                objectName: "island-control"
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: footerButton.activated()
            }
            Keys.onReturnPressed: activated()
            Keys.onSpacePressed: activated()
            Accessible.role: Accessible.Button
            Accessible.name: label + (badge > 0 ? ", " + badge + " pendente" : "")
        }

        FooterButton {
            label: home.audioState && home.audioState.muted ? "Ativar som" : "Silenciar"
            icon: "volume"
            iconMuted: !!(home.audioState && home.audioState.muted)
            active: !!(home.audioState && home.audioState.muted)
            enabled: !!(home.audioState && home.audioState.available)
            onActivated: home.muteRequested()
        }
        FooterButton {
            label: "Notificações"
            icon: "notification"
            badge: home.notificationBadge
            onActivated: home.openTab("atividade")
        }
        FooterButton {
            label: "Atividade"
            icon: "activity"
            onActivated: home.openTab("atividade")
        }
        FooterButton {
            label: "Sistema"
            icon: "system"
            onActivated: home.openTab("sistema")
        }
        FooterButton {
            label: "Power"
            icon: "shutdown"
            onActivated: home.openTab("sistema")
        }
    }
}

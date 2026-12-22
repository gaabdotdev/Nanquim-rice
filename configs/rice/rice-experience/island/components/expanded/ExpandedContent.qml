import QtQuick
import "../../design/tokens"
import "../shared"
import "media"
import "controls"
import "tabs"
import "../../core/navigation/NavigationModel.js" as Navigation

// Conteúdo do estado expandido.
// Estrutura: Control Center na tela principal, subtelas com botão de voltar
// e feedback das ações. Os identificadores das áreas continuam os mesmos.
Item {
    id: expanded

    property real reveal: 1
    property real stagger: 1
    property bool tall: false
    property int focusedArea: -1
    property var presentation: null
    property var event: null
    property bool reducedMotion: false
    property bool mediaContext: false
    property string activeTab: "inicio"
    property var system: null
    property var events: null
    property int pendingEvents: 0
    property string pendingTab: ""
    property bool pendingCritical: false
    property string detailEventId: ""
    property var pendingByTab: ({})

    onDetailEventIdChanged: {
        if (detailEventId !== "") {
            activityTab.selectedNotification = null
            activityTab.selectedId = detailEventId
        }
    }
    property var scrollPositions: ({})

    signal mediaCommand(string command)
    signal seekRequested(real positionMs)
    signal lyricsToggleRequested()
    signal tabRequested(string tab)
    signal playerRequested(string player)

    clip: true
    opacity: reveal

    readonly property bool homeMedia: activeTab === "inicio" && !tall && homeTab.mediaAvailable
    readonly property bool showMedia: !tall && ((activeTab === "midia") || homeMedia)
    readonly property bool secondary: activeTab !== "inicio"
    readonly property real headerHeight: secondary ? 56 : 0
    readonly property real tabsHeight: 0
    readonly property real chromeHeight: headerHeight
    readonly property real feedbackHeight: feedbackVisible ? 28 : 0
    readonly property bool feedbackVisible: system && system.feedback && system.feedback.message !== "" && Date.now() - system.feedback.at < 6000
    readonly property real mediaArtworkTop: activeTab === "inicio"
        ? homeTab.artworkTop
        : chromeHeight + (mediaTab.multiplePlayers ? 52 : 0) + 44
    readonly property real artworkDisplaySize: activeTab === "inicio" ? homeTab.artworkSize : 112
    readonly property real artworkLeft: activeTab === "inicio" ? homeTab.artworkLeft : Dimensions.expandedPadding
    readonly property real artworkCornerRadius: activeTab === "inicio" ? 10 : 8

    readonly property real activeContentHeight: {
        if (tall)
            return content.implicitHeight
        if (activeTab === "midia")
            return mediaTab.implicitHeight
        if (activeTab === "conectividade")
            return connectivityTab.implicitHeight + Dimensions.expandedPadding
        if (activeTab === "sistema")
            return systemTab.implicitHeight + Dimensions.expandedPadding
        if (activeTab === "atividade")
            return activityTab.implicitHeight + Dimensions.expandedPadding
        return homeTab.implicitHeight + Dimensions.expandedPadding
    }
    readonly property real naturalHeight: tall ? header.height + content.implicitHeight : chromeHeight + activeContentHeight + feedbackHeight + (activeTab === "inicio" ? Dimensions.expandedPadding : 8)
    readonly property real contentHeight: tall ? viewport.contentHeight : pageViewport.contentHeight
    readonly property real viewportHeight: tall ? viewport.height : pageViewport.height
    readonly property bool canScrollUp: tall ? viewport.contentY > 1 : pageViewport.contentY > 1
    property real contentY: 0

    onContentYChanged: {
        if (tall)
            viewport.contentY = contentY
        else
            pageViewport.contentY = contentY
    }

    function controlAt(windowX, windowY) {
        if (tall)
            return false
        var local = mapFromItem(null, windowX, windowY)
        return findControl(expanded, local.x, local.y)
    }

    function findControl(item, x, y) {
        if (!item.visible || item.opacity <= 0.01)
            return false
        var children = item.children
        for (var i = children.length - 1; i >= 0; i--) {
            var child = children[i]
            var local = item.mapToItem(child, x, y)
            if (child.objectName === "island-control" && child.enabled !== false && child.visible
                    && local.x >= 0 && local.y >= 0 && local.x <= child.width && local.y <= child.height)
                return true
            if (findControl(child, local.x, local.y))
                return true
        }
        return false
    }

    onActiveTabChanged: {
        var positions = scrollPositions
        pageViewport.contentY = Number(positions[activeTab] || 0)
        contentFade.restart()
    }

    NumberAnimation {
        id: contentFade
        target: pageContent
        property: "opacity"
        from: expanded.reducedMotion ? 1 : 0.35
        to: 1
        duration: expanded.reducedMotion ? 1 : 160
        easing.type: Easing.OutCubic
    }

    transform: Translate {
        y: (1 - expanded.reveal) * 6
    }

    // Cabeçalho das subtelas, com retorno à tela principal.
    Item {
        id: contextHeader
        visible: !expanded.tall && expanded.secondary
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 56
        z: 2

        Rectangle {
            id: backButton
            x: Dimensions.expandedPadding
            anchors.verticalCenter: parent.verticalCenter
            width: 36
            height: 36
            radius: Dimensions.controlRadius
            color: backArea.containsMouse ? Colors.surfaceHover : Colors.islandSurface
            border.width: 1
            border.color: backArea.containsMouse || backButton.activeFocus ? Colors.borderHover : Colors.border
            activeFocusOnTab: true

            ControlIcons {
                anchors.centerIn: parent
                width: 16
                height: 16
                kind: "back"
                color: Colors.textPrimary
            }
            MouseArea {
                id: backArea
                objectName: "island-control"
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: expanded.tabRequested("inicio")
            }
            Keys.onReturnPressed: expanded.tabRequested("inicio")
            Keys.onSpacePressed: expanded.tabRequested("inicio")
            Accessible.role: Accessible.Button
            Accessible.name: "Voltar ao início"
        }

        Text {
            anchors.left: backButton.right
            anchors.leftMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            text: Navigation.labelOf(expanded.activeTab)
            color: Colors.textPrimary
            font.family: Colors.fontFamily
            font.pixelSize: 14
            font.weight: Font.Medium
        }

        Text {
            visible: expanded.pendingEvents > 0
            anchors.right: parent.right
            anchors.rightMargin: Dimensions.expandedPadding
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, parent.width * 0.45)
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
            text: expanded.pendingCritical ? "Evento crítico pendente" : expanded.pendingEvents + (expanded.pendingEvents === 1 ? " evento pendente" : " eventos pendentes")
            color: expanded.pendingCritical ? Colors.critical : Colors.textSecondary
            font.family: Colors.fontFamily
            font.pixelSize: 11
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: Dimensions.expandedPadding
            anchors.rightMargin: Dimensions.expandedPadding
            height: 1
            color: Colors.border
        }
    }

    Flickable {
        id: pageViewport
        visible: !expanded.tall
        anchors.left: parent.left
        anchors.right: parent.right
        y: expanded.chromeHeight + (expanded.activeTab === "inicio" ? Dimensions.expandedPadding : 0)
        height: Math.max(0, parent.height - expanded.chromeHeight - expanded.feedbackHeight)
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.VerticalFlick
        interactive: contentHeight > height + 1
        contentWidth: width
        contentHeight: pageContent.height
        onContentYChanged: {
            if (expanded.tall)
                return
            expanded.contentY = contentY
            var positions = {}
            for (var key in expanded.scrollPositions)
                positions[key] = expanded.scrollPositions[key]
            positions[expanded.activeTab] = contentY
            expanded.scrollPositions = positions
        }

        Item {
            id: pageContent
            width: pageViewport.width
            height: expanded.activeContentHeight

            HomeTab {
                id: homeTab
                visible: expanded.activeTab === "inicio"
                x: Dimensions.expandedPadding
                width: parent.width - Dimensions.expandedPadding * 2
                presentation: expanded.presentation
                system: expanded.system
                events: expanded.events
                pendingEvents: expanded.pendingEvents
                pendingCritical: expanded.pendingCritical
                pendingByTab: expanded.pendingByTab
                contentTop: pageViewport.y
                contentOffset: pageViewport.contentY
                onOpenTab: function (tab) { expanded.tabRequested(tab) }
                onMediaCommand: function (command) { expanded.mediaCommand(command) }
                onSeekRequested: function (positionMs) { expanded.seekRequested(positionMs) }
                onMuteRequested: {
                    if (expanded.system)
                        expanded.system.act("audio.mute", { state: "toggle" }, false)
                }
            }

            ConnectivityTab {
                id: connectivityTab
                visible: expanded.activeTab === "conectividade"
                x: Dimensions.expandedPadding
                width: parent.width - Dimensions.expandedPadding * 2
                system: expanded.system
            }

            MediaTab {
                id: mediaTab
                visible: expanded.activeTab === "midia"
                width: parent.width
                presentation: expanded.presentation
                event: expanded.event
                reducedMotion: expanded.reducedMotion
                onCommandRequested: function (command) { expanded.mediaCommand(command) }
                onSeekRequested: function (positionMs) { expanded.seekRequested(positionMs) }
                onLyricsToggleRequested: expanded.lyricsToggleRequested()
                onPlayerRequested: function (player) { expanded.playerRequested(player) }
            }

            SystemTab {
                id: systemTab
                visible: expanded.activeTab === "sistema"
                x: Dimensions.expandedPadding
                width: parent.width - Dimensions.expandedPadding * 2
                presentation: expanded.presentation
                system: expanded.system
            }

            ActivityTab {
                id: activityTab
                visible: expanded.activeTab === "atividade"
                x: Dimensions.expandedPadding
                width: parent.width - Dimensions.expandedPadding * 2
                system: expanded.system
                events: expanded.events
            }
        }
    }

    // Feedback de execução, sucesso e falha das ações.
    Item {
        visible: !expanded.tall && expanded.feedbackVisible
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Dimensions.expandedPadding
        anchors.rightMargin: Dimensions.expandedPadding
        height: 28
        z: 2

        Text {
            anchors.fill: parent
            verticalAlignment: Text.AlignVCenter
            text: expanded.system ? ((expanded.system.feedback.pending ? "" : (expanded.system.feedback.ok ? "Concluído · " : "Falhou · ")) + expanded.system.feedback.message) : ""
            color: expanded.system && !expanded.system.feedback.ok ? Colors.textPrimary : Colors.textSecondary
            font.family: Colors.fontFamily
            font.pixelSize: 12
            elide: Text.ElideRight
            Accessible.role: Accessible.StaticText
            Accessible.name: text
        }
    }

    Timer {
        interval: 6000
        running: expanded.feedbackVisible
        onTriggered: if (expanded.system) expanded.system.feedback = { action: "", ok: true, message: "", at: 0 }
    }

    Shortcut {
        sequences: ["Ctrl+Tab"]
        enabled: !expanded.tall
        onActivated: expanded.tabRequested(Navigation.nextTab(expanded.activeTab, 1))
    }
    Shortcut {
        sequences: ["Ctrl+Shift+Tab", "Ctrl+Backtab"]
        enabled: !expanded.tall
        onActivated: expanded.tabRequested(Navigation.nextTab(expanded.activeTab, -1))
    }
    Shortcut {
        sequence: "Alt+1"
        enabled: !expanded.tall
        onActivated: expanded.tabRequested("inicio")
    }
    Shortcut {
        sequence: "Alt+2"
        enabled: !expanded.tall
        onActivated: expanded.tabRequested("conectividade")
    }
    Shortcut {
        sequence: "Alt+3"
        enabled: !expanded.tall
        onActivated: expanded.tabRequested("midia")
    }
    Shortcut {
        sequence: "Alt+4"
        enabled: !expanded.tall
        onActivated: expanded.tabRequested("sistema")
    }
    Shortcut {
        sequence: "Alt+5"
        enabled: !expanded.tall
        onActivated: expanded.tabRequested("atividade")
    }

    function areaReveal(index) {
        var start = 0.08 * index
        var value = (expanded.stagger - start) / Math.max(0.01, 1 - start)
        return Math.max(0, Math.min(1, value))
    }

    // Conteúdo alto de desenvolvimento da Fase 01, usado para validar a rolagem.
    Flickable {
        id: viewport
        visible: expanded.tall
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: header.bottom
        anchors.bottom: parent.bottom
        onContentYChanged: if (expanded.tall) expanded.contentY = contentY
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.VerticalFlick
        interactive: contentHeight > height + 1
        contentWidth: width
        contentHeight: content.implicitHeight

        Column {
            id: content
            width: viewport.width
            spacing: Dimensions.expandedGap

            Item {
                width: parent.width
                height: Dimensions.expandedGap
            }

            Grid {
                width: parent.width - Dimensions.expandedPadding * 2
                x: Dimensions.expandedPadding
                columns: width < 420 ? 1 : 2
                columnSpacing: Dimensions.expandedGap
                rowSpacing: Dimensions.expandedGap

                readonly property real cellWidth: columns === 1 ? width : (width - columnSpacing) / 2
                readonly property real cellHeight: 210

                Repeater {
                    model: expanded.tall ? 10 : 0
                    ContentPlaceholder {
                        width: parent.cellWidth
                        height: parent.cellHeight
                        title: "Activity " + (index + 1)
                        status: "Simulado"
                        detail: "Item adicional para validar a rolagem interna do painel."
                        meta: "Fixture de rolagem"
                        reveal: expanded.areaReveal(Math.min(index, 4))
                    }
                }
            }

            Item {
                width: parent.width
                height: Dimensions.expandedPadding
            }
        }
    }

    Rectangle {
        id: header
        visible: expanded.tall
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 44 + Dimensions.expandedPadding
        color: Colors.islandBackground
        z: 2

        Column {
            anchors.left: parent.left
            anchors.leftMargin: Dimensions.expandedPadding
            anchors.right: parent.right
            anchors.rightMargin: Dimensions.expandedPadding
            y: 18
            spacing: 3

            Text {
                text: "RICE Island"
                color: Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            Text {
                text: "Prévia demonstrativa · dados simulados"
                color: Colors.textMuted
                font.family: Colors.fontFamily
                font.pixelSize: 11
            }
        }
    }
}

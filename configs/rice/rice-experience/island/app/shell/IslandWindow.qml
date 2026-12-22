import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import "../../core/statemachine"
import "../../core/transitions"
import "../../core/geometry"
import "../../core/events"
import "../../core/interaction"
import "../../core/presentation"
import "../../integrations/platform"
import "../../core/geometry/IslandGeometry.js" as Geometry
import "../../core/navigation/NavigationModel.js" as Navigation
import "../../components"
import "../../design/tokens"

// Uma única superfície Layer Shell por tela-alvo. A janela permanece com
// tamanho fixo; a forma da ilha muda dentro dela.
PanelWindow {
    id: window

    required property var controller
    property ShellScreen targetScreen: null

    screen: targetScreen
    anchors.top: true
    anchors.left: true
    anchors.right: true
    implicitHeight: screen ? screen.height : 1080
    color: "transparent"

    exclusionMode: ExclusionMode.Ignore
    aboveWindows: true
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "rice-island"
    WlrLayershell.keyboardFocus: controller.keyboardFocusMode === "exclusive"
        ? WlrKeyboardFocus.Exclusive
        : (controller.keyboardFocusMode === "ondemand" ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None)

    readonly property real screenWidthLogical: controller.screenWidthOverride > 0
        ? controller.screenWidthOverride
        : (screen ? screen.width : width)
    readonly property real screenHeightLogical: controller.screenHeightOverride > 0
        ? controller.screenHeightOverride
        : (screen ? screen.height : height)

    IslandGeometry {
        id: geometry
        screenWidth: window.screenWidthLogical
        screenHeight: window.screenHeightLogical
        expandedContentHeight: controller.tallContent ? 1100 : expandedContent.naturalHeight
        compactDesiredWidth: surface.compactDesiredWidth
    }

    Connections {
        target: geometry
        function onCompactWidthChanged() {
            if (states.targetState === "COMPACT")
                window.retargetGeometry()
        }
    }

    StateController {
        id: states
        onTransitionRequested: function (transition, from, to, interrupted) {
            window.applyTarget(transition, interrupted)
        }
    }

    TransitionController {
        id: motion
        reducedMotion: controller.reducedMotion
        onFinished: {
            if (Math.abs(surfaceWidth - targetWidth) < 0.6
                    && Math.abs(surfaceHeight - targetHeight) < 0.6
                    && Math.abs(surfaceRadius - targetRadius) < 0.6) {
                states.settle()
            }
        }
    }

    PlatformBridge {
        id: bridge
        scriptPath: {
            var url = Qt.resolvedUrl("../../integrations/platform/bridge.py").toString()
            return url.indexOf("file://") === 0 ? decodeURIComponent(url.substring(7)) : url
        }
        enabled: controller.platformEnabled
        onMessageReceived: function (message) { window.handlePlatformMessage(message) }
        onConnectionChanged: function (connected) {
            if (connected) {
                Qt.callLater(function () { bridge.command("refresh") })
                systemModel.markConnected()
                systemModel.setExpanded(states.targetState === "EXPANDED")
                systemModel.setPrivate(presentation.sessionLocked || presentation.doNotDisturb)
            } else {
                systemModel.markDisconnected()
            }
        }
    }

    PresentationModel {
        id: presentation
        bridge: bridge
        progressActive: states.targetState === "EXPANDED" && presentation.expandedContext === "media"
        onNotificationPrivacyChanged: function (suppressed) {
            events.suppressNotifications(suppressed)
            systemModel.setPrivate(suppressed)
        }
    }

    SystemModel {
        id: systemModel
        bridge: bridge
        simulation: presentation.simulation
    }

    property string activeTab: "inicio"
    property string expansionOrigin: ""
    property int pendingEvents: 0
    property string pendingTab: ""
    property bool pendingCritical: false
    property string detailEventId: ""
    property var pendingKeys: ({})

    function selectTab(tab, source) {
        if (!Navigation.isTab(tab))
            return false
        activeTab = tab
        presentation.expandedContext = Navigation.legacyContext(tab)
        var remaining = {}
        for (var key in pendingKeys) {
            if (pendingKeys[key].tab !== tab)
                remaining[key] = pendingKeys[key]
        }
        pendingKeys = remaining
        updatePending()
        return true
    }

    function clearPending() {
        pendingEvents = 0
        pendingTab = ""
        pendingCritical = false
        pendingKeys = ({})
        pendingByTab = ({})
    }

    property var pendingByTab: ({})

    function updatePending() {
        var counts = {}
        var total = 0
        var critical = false
        var criticalTab = ""
        var latestTab = ""
        for (var key in pendingKeys) {
            var item = pendingKeys[key]
            counts[item.tab] = (counts[item.tab] || 0) + 1
            total += 1
            latestTab = item.tab
            if (item.critical) {
                critical = true
                criticalTab = item.tab
            }
        }
        pendingByTab = counts
        pendingEvents = total
        pendingCritical = critical
        pendingTab = critical ? criticalTab : latestTab
    }

    IslandEventController {
        id: events
        // Enquanto o painel expandido está aberto, o evento compacto permanece
        // disponível para o retorno a COMPACT.
        expandedOpen: states.targetState === "EXPANDED"
        onEventPresented: function (presentationChanged) {
            if (states.targetState === "EXPANDED")
                return
            if (controller.forcedState !== "")
                return
            if (states.targetState !== "COMPACT")
                states.request("COMPACT")
        }
        onEventEnded: {
            if (controller.forcedState !== "")
                return
            if (states.targetState === "COMPACT")
                states.request("IDLE")
        }
        onEventReceived: function (event) {
            if (states.targetState !== "EXPANDED" || !event)
                return
            if (event.suppressed || event.present === false)
                return
            var decision = Navigation.onEventWhileExpanded(window.activeTab, event, events.interactionActive)
            if (!decision.pending)
                return
            // Eventos recebidos com o painel aberto ficam indicados de forma discreta
            // e não trocam a tab ativa.
            var key = String(event.type || "") + ":" + String(event.id || event.title || "")
            if (event.kind === "volume" || event.kind === "media")
                key = String(event.kind)
            var keys = {}
            for (var existing in window.pendingKeys)
                keys[existing] = window.pendingKeys[existing]
            keys[key] = { tab: decision.relatedTab, critical: decision.critical }
            window.pendingKeys = keys
            window.updatePending()
        }
        onEventObserved: function (event) {
            if (event.type === "media.player.disappeared" && presentation.media && presentation.media.available === false)
                events.cancelKind("media")
            if (event.type === "session.locked")
                events.suppressNotifications(true)
            if (event.type === "session.unlocked")
                events.suppressNotifications(presentation.doNotDisturb)
        }
    }

    function handlePlatformMessage(message) {
        presentation.handleMessage(message)
        systemModel.handleMessage(message)
        if (message.kind === "event" && message.event)
            events.publishEvent(message.event)
        if (message.kind === "media" && message.state && message.state.available === false)
            events.cancelKind("media")
    }

    // Define o conteúdo do painel no momento em que ele é aberto.
    function chooseExpandedContext(fromState) {
        window.clearPending()
        var requested = String(controller.requestedContext || "")
        var requestedTab = requested === "media" ? "midia" : (requested === "overview" ? "inicio" : requested)
        var tab = "inicio"
        if (controller.tallContent) {
            tab = "inicio"
        } else {
            tab = Navigation.tabForExpansion({
                requestedTab: requestedTab,
                fromState: fromState || window.expansionOrigin,
                activeEvent: events.activeEvent
            })
        }
        window.detailEventId = ""
        if (tab === "atividade" && events.activeEvent && events.activeEvent.kind === "notification")
            window.detailEventId = String(events.activeEvent.id)
        window.activeTab = tab
        presentation.expandedContext = Navigation.legacyContext(tab)
        systemModel.setExpanded(true)
    }

    InteractionController {
        id: interaction
        onExpandRequested: {
            window.expansionOrigin = states.targetState
            window.chooseExpandedContext(states.targetState)
            states.request("EXPANDED")
        }
        onCollapseRequested: function (source) { window.collapse(source) }
    }

    Connections {
        target: states
        function onTransitionRequested(transition, from, to, interrupted) {
            if (to === "EXPANDED" && from !== "EXPANDED") {
                window.expansionOrigin = from
                window.chooseExpandedContext(from)
            }
            if (to !== "EXPANDED") {
                controller.requestedContext = ""
                window.expansionOrigin = ""
                window.clearPending()
                systemModel.setExpanded(false)
            }
        }
    }

    function applyTarget(transition, interrupted) {
        var size = geometry.sizeFor(states.targetState)
        var name = transition
        if (!name || name.indexOf("->") < 0)
            name = states.currentState + "->" + states.targetState
        motion.animateTo(size.width, size.height, size.radius, name, interrupted === true)
        controller.recordTransition(name)
    }

    function requestState(state, source) {
        var normalized = String(state).toUpperCase()
        if (source === "dev") {
            if (normalized === "COMPACT")
                events.setHold(true)
            else
                events.setHold(false)
            controller.forcedState = normalized === "IDLE" ? "" : normalized
            if (normalized === "IDLE")
                controller.forcedState = ""
        }
        return states.request(normalized)
    }

    function collapse(source) {
        controller.forcedState = ""
        if (states.targetState === "COMPACT") {
            events.setHold(false)
            if (events.activeEvent)
                events.cancel("")
            states.request("IDLE")
            return
        }
        events.setHold(false)
        var destination = states.collapseTarget(events.hasActiveEvent)
        states.request(destination)
    }

    function initialize() {
        var initial = String(controller.initialState || "IDLE").toUpperCase()
        states.initialize(initial)
        if (initial === "COMPACT") {
            events.setHold(true)
            if (!events.activeEvent)
                events.simulate("notification")
        }
        var size = geometry.sizeFor(states.targetState)
        motion.jumpTo(size.width, size.height, size.radius)
    }

    onScreenWidthLogicalChanged: if (states) retargetGeometry()
    onScreenHeightLogicalChanged: if (states) retargetGeometry()

    function retargetGeometry() {
        var size = geometry.sizeFor(states.targetState)
        if (states.isAnimating)
            motion.animateTo(size.width, size.height, size.radius, states.activeTransition || "IDLE->COMPACT")
        else if (states.targetState === "EXPANDED" && states.currentState === "EXPANDED" && !controller.reducedMotion
                 && Math.abs(size.height - motion.surfaceHeight) > 0.6 && Math.abs(size.width - motion.surfaceWidth) < 0.6)
            // Mudanças de altura dentro do painel expandido, como a troca de tab,
            // acompanham a superfície com uma animação curta.
            motion.animateTo(size.width, size.height, size.radius, "COMPACT->EXPANDED", true)
        else
            motion.jumpTo(size.width, size.height, size.radius)
    }

    Connections {
        target: geometry
        function onExpandedHeightChanged() {
            if (states.targetState === "EXPANDED")
                window.retargetGeometry()
        }
    }

    // Região de entrada limitada à ilha e à hitbox ampliada do estado ocioso.
    readonly property var hit: {
        var stateForHit = motion.surfaceWidth <= Dimensions.idleSize + 2 && motion.surfaceHeight <= Dimensions.idleSize + 2 ? "IDLE" : states.targetState
        if (stateForHit === "IDLE" && (motion.surfaceWidth > Dimensions.idleSize + 2 || motion.surfaceHeight > Dimensions.idleSize + 2))
            stateForHit = "COMPACT"
        return geometry.hitbox(stateForHit, surface.originX, surface.originY, motion.surfaceWidth, motion.surfaceHeight)
    }

    Item {
        id: inputArea
        // A superfície visual usa as mesmas coordenadas da janela, então a região
        // de entrada acompanha diretamente a posição da hitbox.
        x: window.hit.x
        y: window.hit.y
        width: window.hit.width
        height: window.hit.height
    }

    Region {
        id: inputRegion
        item: inputArea
        radius: Math.round(Math.min(inputArea.width, inputArea.height) / 2) > 0 && states.targetState !== "EXPANDED"
            ? Math.round(motion.surfaceRadius + (inputArea.width - motion.surfaceWidth) / 2)
            : Math.round(motion.surfaceRadius)
    }
    mask: inputRegion

    IslandSurface {
        id: surface
        screenWidth: window.screenWidthLogical
        surfaceWidth: motion.surfaceWidth
        surfaceHeight: motion.surfaceHeight
        surfaceRadius: motion.surfaceRadius
        targetState: states.targetState
        activeEvent: events.activeEvent !== null ? events.activeEvent : controller.demoEvent
        tallContent: controller.tallContent
        presentation: presentation
        reducedMotion: controller.reducedMotion
        mediaContext: presentation.expandedContext === "media"
        activeTab: window.activeTab
        system: systemModel
        events: events
        pendingEvents: window.pendingEvents
        pendingTab: window.pendingTab
        pendingCritical: window.pendingCritical
        pendingByTab: window.pendingByTab
        detailEventId: window.detailEventId
        z: 1
        compactReferenceWidth: geometry.compactWidth
        expandedReferenceWidth: geometry.expandedWidth
        expandedReferenceHeight: geometry.expandedHeight
    }

    readonly property alias expandedContent: surface.expandedView

    Connections {
        target: surface.expandedView
        function onMediaCommand(command) {
            if (events.activeEvent && events.activeEvent.payload && events.activeEvent.payload.mock === true)
                return
            presentation.playback(command)
        }
        function onSeekRequested(positionMs) {
            if (events.activeEvent && events.activeEvent.payload && events.activeEvent.payload.mock === true)
                return
            presentation.seek(positionMs)
        }
        function onLyricsToggleRequested() {
            presentation.lyricsOpen = !presentation.lyricsOpen
        }
        function onTabRequested(tab) {
            window.selectTab(tab, "user")
        }
        function onPlayerRequested(player) {
            bridge.command("select-player", { player: player })
        }
    }

    MouseArea {
        id: pointer
        x: inputArea.x
        y: inputArea.y
        width: inputArea.width
        height: inputArea.height
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton
        cursorShape: states.targetState === "EXPANDED" ? Qt.ArrowCursor : Qt.PointingHandCursor
        propagateComposedEvents: true
        z: 0

        // Os controles do player ficam abaixo desta área. Quando o ponteiro
        // está sobre um deles, o pressionamento segue para o controle.
        onPressed: function (mouse) {
            if (states.targetState === "EXPANDED" && surface.expandedView.controlAt(mouse.x + pointer.x, mouse.y + pointer.y))
                mouse.accepted = false
        }

        onContainsMouseChanged: events.interactionActive = containsMouse
        onClicked: function (mouse) {
            if (states.targetState === "EXPANDED" && surface.expandedView.controlAt(mouse.x + pointer.x, mouse.y + pointer.y)) {
                mouse.accepted = false
                return
            }
            interaction.handleClick(states.targetState)
        }

        onWheel: function (wheel) {
            var delta = wheel.angleDelta.y !== 0 ? -wheel.angleDelta.y : -wheel.pixelDelta.y
            // angleDelta.y positivo indica rolagem para cima. delta positivo passa a indicar rolagem para baixo.
            var canScrollUp = states.targetState === "EXPANDED" && surface.expandedView.canScrollUp
            var result = interaction.handleScroll(states.targetState, delta, canScrollUp)
            if (result === "content") {
                surface.expandedView.contentY = Math.max(0, surface.expandedView.contentY + wheel.angleDelta.y * -0.5 + (wheel.pixelDelta.y !== 0 && wheel.angleDelta.y === 0 ? -wheel.pixelDelta.y : 0))
                wheel.accepted = true
                return
            }
            if (states.targetState === "EXPANDED" && delta > 0 && surface.expandedView.contentHeight > surface.expandedView.viewportHeight) {
                var maximum = Math.max(0, surface.expandedView.contentHeight - surface.expandedView.viewportHeight)
                surface.expandedView.contentY = Math.min(maximum, surface.expandedView.contentY + Math.abs(delta) * 0.5)
            }
            wheel.accepted = true
        }
    }

    Item {
        id: keyboardScope
        anchors.fill: parent
        focus: states.targetState === "EXPANDED"
    }

    // O atalho da janela recebe Escape mesmo quando o foco está em uma das
    // áreas internas alcançadas pela navegação com Tab.
    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut
        enabled: states.targetState === "EXPANDED"
        onActivated: interaction.handleEscape(states.targetState)
    }

    HyprlandFocusGrab {
        id: outsideGrab
        windows: [window]
        active: states.targetState === "EXPANDED" && controller.outsideClickEnabled
        onCleared: {
            if (states.targetState === "EXPANDED" && !controller.closingGrab)
                interaction.handleOutsideClick(states.targetState)
        }
    }

    // Telemetria de quadros durante as transições.
    property var frameSamples: []
    property real frameStartedAt: 0
    property bool sampling: false

    FrameAnimation {
        running: window.sampling
        onTriggered: {
            if (window.frameSamples.length < 4000) {
                window.frameSamples.push({
                    t: Date.now() - window.frameStartedAt,
                    frameTime: frameTime,
                    width: motion.surfaceWidth,
                    height: motion.surfaceHeight,
                    radius: motion.surfaceRadius,
                    state: states.targetState
                })
            }
        }
    }

    function startSampling() {
        frameSamples = []
        frameStartedAt = Date.now()
        sampling = true
    }

    function stopSampling() {
        sampling = false
        return frameSamples.length
    }

    function statusObject() {
        var place = geometry.placement(motion.surfaceWidth, motion.surfaceHeight)
        return {
            running: true,
            version: controller.version,
            pid: Quickshell.processId,
            state: states.snapshot(),
            geometry: {
                width: motion.surfaceWidth,
                height: motion.surfaceHeight,
                radius: surface.visibleRadius,
                x: place.x,
                y: place.y,
                centerX: place.x + motion.surfaceWidth / 2,
                targetWidth: motion.targetWidth,
                targetHeight: motion.targetHeight,
                animationProgress: motion.animationProgress,
                lastDuration: motion.lastDuration
            },
            screen: {
                name: screen ? screen.name : "",
                width: screen ? screen.width : 0,
                height: screen ? screen.height : 0,
                devicePixelRatio: screen ? screen.devicePixelRatio : 1,
                logicalWidth: window.screenWidthLogical,
                logicalHeight: window.screenHeightLogical
            },
            window: {
                width: width,
                height: height,
                namespace: "rice-island",
                layer: "overlay",
                exclusionMode: "ignore",
                keyboardFocus: controller.keyboardFocusMode,
                activeFocus: keyboardScope.activeFocus,
                surfaces: 1
            },
            inputRegion: {
                x: inputArea.x,
                y: inputArea.y,
                width: inputArea.width,
                height: inputArea.height
            },
            content: {
                compactOpacity: surface.compactOpacity,
                expandedOpacity: surface.expandedOpacity,
                expandedContentHeight: surface.expandedView.contentHeight,
                expandedViewportHeight: surface.expandedView.viewportHeight,
                expandedScrollable: states.targetState === "EXPANDED"
                    && surface.expandedView.contentHeight > surface.expandedView.viewportHeight + 1,
                expandedScrollY: surface.expandedView.contentY
            },
            events: events.snapshot(),
            presentation: presentation.snapshot(),
            platform: bridge.snapshot(),
            artwork: {
                status: surface.artworkStatus,
                x: surface.artworkX,
                y: surface.artworkY,
                size: surface.artworkDisplaySize,
                opacity: surface.artworkDisplayOpacity,
                visible: surface.artworkDisplayOpacity > 0.005
            },
            expandedContext: presentation.expandedContext,
            navigation: {
                activeTab: window.activeTab,
                expansionOrigin: window.expansionOrigin,
                pendingEvents: window.pendingEvents,
                pendingTab: window.pendingTab,
                pendingCritical: window.pendingCritical,
                pendingByTab: window.pendingByTab,
                detailEventId: window.detailEventId
            },
            system: systemModel.snapshot(),
            interaction: interaction.snapshot(),
            reducedMotion: controller.reducedMotion,
            forcedState: controller.forcedState,
            focusGrabActive: outsideGrab.active,
            transitions: controller.transitionLog.slice(-12)
        }
    }

    Component.onCompleted: initialize()

    function command(name, argument) {
        return controller.handleCommand(window, name, argument)
    }

    // Acesso dos comandos aos controladores.
    readonly property alias stateController: states
    readonly property alias eventController: events
    readonly property alias presentationModel: presentation
    readonly property alias platformBridge: bridge
    readonly property alias systemModel: systemModel
    readonly property alias interactionController: interaction
    readonly property alias transitionController: motion
    readonly property alias geometryModel: geometry
    readonly property alias grab: outsideGrab
}

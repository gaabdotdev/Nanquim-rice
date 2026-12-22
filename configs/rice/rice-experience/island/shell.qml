import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import "app/shell"

ShellRoot {
    id: root

    readonly property string version: "0.3.0"
    property bool platformEnabled: Quickshell.env("RICE_ISLAND_PLATFORM") !== "0"
    property string requestedContext: ""
    property string initialState: Quickshell.env("RICE_ISLAND_INITIAL_STATE") || "IDLE"
    property string forcedState: ""
    property bool reducedMotion: Quickshell.env("RICE_ISLAND_REDUCED_MOTION") === "1"
    property bool tallContent: Quickshell.env("RICE_ISLAND_TALL_CONTENT") === "1"
    property bool outsideClickEnabled: Quickshell.env("RICE_ISLAND_OUTSIDE_CLICK") !== "0"
    property bool closingGrab: false
    property bool surfaceActive: false
    property real screenWidthOverride: Number(Quickshell.env("RICE_ISLAND_SCREEN_WIDTH") || 0)
    property real screenHeightOverride: Number(Quickshell.env("RICE_ISLAND_SCREEN_HEIGHT") || 0)
    property string requestedScreen: Quickshell.env("RICE_ISLAND_SCREEN") || ""
    property var transitionLog: []
    property real startedAt: Date.now()

    // O foco de teclado só é habilitado no estado expandido.
    readonly property string keyboardFocusMode: island.stateController.targetState === "EXPANDED" ? "ondemand" : "none"

    readonly property var demoEvent: ({
        id: "demo-compact",
        type: "notification.received",
        kind: "notification",
        priority: "NORMAL",
        payload: {
            title: "Estado compacto",
            body: "Conteúdo demonstrativo da cápsula.",
            source: "Simulado",
            mock: true
        },
        duration: 0,
        state: "active"
    })

    // Seleção da tela: nome configurado, monitor focado do Hyprland no início,
    // ou a primeira tela disponível. A escolha permanece estável durante a sessão.
    property string selectedScreenName: ""

    function chooseScreen() {
        var screens = Quickshell.screens
        if (screens.length === 0)
            return null
        var wanted = requestedScreen
        if (wanted === "" && Hyprland.focusedMonitor)
            wanted = Hyprland.focusedMonitor.name
        for (var i = 0; i < screens.length; i++) {
            if (screens[i].name === wanted)
                return screens[i]
        }
        return screens[0]
    }

    property ShellScreen selectedScreen: null

    function refreshScreen() {
        var screens = Quickshell.screens
        var currentStillPresent = false
        for (var i = 0; i < screens.length; i++) {
            if (selectedScreen && screens[i].name === selectedScreen.name)
                currentStillPresent = true
        }
        if (selectedScreen && currentStillPresent)
            return
        selectedScreen = chooseScreen()
        selectedScreenName = selectedScreen ? selectedScreen.name : ""
    }

    Connections {
        target: Quickshell
        function onScreensChanged() { root.refreshScreen() }
    }

    Component.onCompleted: refreshScreen()

    function recordTransition(name) {
        var log = transitionLog.slice()
        log.push({ transition: name, at: Date.now() - startedAt })
        if (log.length > 200)
            log = log.slice(log.length - 200)
        transitionLog = log
    }

    IslandWindow {
        id: island
        controller: root
        targetScreen: root.selectedScreen
        visible: root.selectedScreen !== null
    }

    function reply(ok, message, extra) {
        var body = { ok: ok, message: message }
        if (extra) {
            for (var key in extra)
                body[key] = extra[key]
        }
        return JSON.stringify(body)
    }

    function handleCommand(view, name, argument) {
        var states = view.stateController
        var events = view.eventController
        var arg = String(argument || "")

        switch (name) {
        case "status":
            return JSON.stringify(view.statusObject())
        case "state":
            var result = view.requestState(arg, "dev")
            return reply(result.accepted, result.reason, { result: result, state: states.snapshot() })
        case "request":
            var requested = states.request(arg)
            return reply(requested.accepted, requested.reason, { result: requested, state: states.snapshot() })
        case "simulate":
            var options = {}
            var fixtureName = arg
            var parts = arg.split(":")
            fixtureName = parts[0]
            // A simulação solicitada pelo comando de desenvolvimento é exibida,
            // mesmo quando outro evento simulado está ativo.
            options.priority = "CRITICAL"
            if (parts.length > 1 && parts[1] !== "")
                options.priority = parts[1]
            if (parts.length > 2 && Number(parts[2]) > 0)
                options.duration = Number(parts[2])
            if (parts.length > 3 && parts[3] !== "")
                options.payload = { volume: Number(parts[3]) }
            root.forcedState = ""
            var simulated = events.simulate(fixtureName, options)
            return reply(simulated.accepted, simulated.reason, { result: simulated, events: events.snapshot() })
        case "event":
            var parsed = {}
            try {
                parsed = JSON.parse(arg)
            } catch (error) {
                return reply(false, "JSON inválido")
            }
            root.forcedState = ""
            var input = {
                type: parsed.type,
                payload: parsed.payload || {},
                origin: parsed.origin || "ipc",
                priority: parsed.priority,
                duration: parsed.duration,
                id: parsed.id,
                timestamp: parsed.timestamp,
                groupKey: parsed.groupKey,
                correlationId: parsed.correlationId,
                present: parsed.present,
                suppressed: parsed.suppressed,
                priorityClass: parsed.priorityClass,
                context: parsed.context,
                dedupeKey: parsed.dedupeKey,
                actions: parsed.actions,
                capabilities: parsed.capabilities
            }
            root.forcedState = ""
            var published = events.publishEvent(input)
            return reply(published.accepted, published.reason, { result: published, events: events.snapshot() })
        case "cancel":
            var cancelled = events.cancel(arg)
            return reply(true, cancelled.changed ? "cancelled" : "unchanged", { events: events.snapshot() })
        case "reset":
            root.forcedState = ""
            root.tallContent = false
            events.reset()
            states.request("IDLE")
            return reply(true, "reset", { state: states.snapshot() })
        case "collapse":
            view.collapse("programmatic")
            return reply(true, "collapse", { state: states.snapshot() })
        case "transitions":
            sequence.start()
            return reply(true, "sequência de transições iniciada")
        case "tall":
            root.tallContent = arg === "1" || arg === "true"
            return reply(true, "tall=" + root.tallContent)
        case "reduced-motion":
            root.reducedMotion = arg === "1" || arg === "true"
            return reply(true, "reducedMotion=" + root.reducedMotion)
        case "sample-start":
            view.startSampling()
            return reply(true, "amostragem iniciada")
        case "sample-stop":
            var count = view.stopSampling()
            return JSON.stringify({ ok: true, count: count, samples: view.frameSamples })
        case "scroll":
            var scrollResult = view.interactionController.handleScroll(states.targetState, Number(arg), view.expandedContent.canScrollUp)
            return reply(true, scrollResult, { interaction: view.interactionController.snapshot() })
        case "click":
            var clickResult = view.interactionController.handleClick(states.targetState)
            return reply(true, clickResult)
        case "escape":
            var escapeResult = view.interactionController.handleEscape(states.targetState)
            return reply(true, escapeResult)
        case "outside":
            var outsideResult = view.interactionController.handleOutsideClick(states.targetState)
            return reply(true, outsideResult)
        case "media-status":
            return JSON.stringify({ ok: true, presentation: view.presentationModel.snapshot(), platform: view.platformBridge.snapshot(), expandedContext: view.presentationModel.expandedContext, state: states.snapshot() })
        case "media-show":
            root.forcedState = ""
            if (arg === "expanded")
                root.requestedContext = "media"
            var shown = view.presentationModel.showMedia()
            if (arg === "expanded")
                states.request("EXPANDED")
            return reply(true, "exibição de mídia solicitada", { request: shown, presentation: view.presentationModel.snapshot() })
        case "media-hide":
            root.forcedState = ""
            var hidden = events.cancelKind("media")
            if (states.targetState === "EXPANDED" && view.presentationModel.expandedContext === "media")
                view.collapse("media-hide")
            else if (states.targetState === "COMPACT" && !events.activeEvent)
                states.request("IDLE")
            return reply(true, "mídia ocultada", { result: hidden, state: states.snapshot() })
        case "media-command":
            var commandName = arg
            var commandArgument = null
            if (arg.indexOf(":") >= 0) {
                commandName = arg.split(":")[0]
                commandArgument = Number(arg.split(":")[1])
            }
            if (["play", "pause", "play-pause", "next", "previous", "seek"].indexOf(commandName) < 0)
                return reply(false, "comando de mídia desconhecido: " + commandName)
            var mediaSnapshot = view.presentationModel.snapshot().media
            if (!mediaSnapshot.available)
                return reply(false, "Nenhum player disponível.", { media: mediaSnapshot })
            var controls = mediaSnapshot.controls
            if ((commandName === "next" && !controls.next) || (commandName === "previous" && !controls.previous)
                    || (commandName === "seek" && !controls.seek)
                    || ((commandName === "play" || commandName === "pause" || commandName === "play-pause") && !controls.playPause))
                return reply(false, "O player não oferece esta ação.", { command: commandName, controls: controls })
            var sent = commandName === "seek"
                ? view.presentationModel.seek(commandArgument === null || !isFinite(commandArgument) ? 0 : commandArgument)
                : view.presentationModel.sendCommand(commandName)
            if (sent === "")
                return reply(false, "O comando não foi enviado.", { command: commandName, simulation: view.presentationModel.simulation })
            return reply(true, "comando enviado ao player", { command: commandName, request: sent })
        case "lyrics-status":
            return JSON.stringify({ ok: true, lyrics: view.presentationModel.snapshot().lyrics })
        case "lyrics-open":
            view.presentationModel.lyricsOpen = arg === "1" || arg === "true"
            return reply(true, "lyricsOpen=" + view.presentationModel.lyricsOpen)
        case "select-player":
            view.platformBridge.command("select-player", { player: arg })
            return reply(true, "seleção de player solicitada", { player: arg })
        case "tab":
            if (arg === "")
                return JSON.stringify({ ok: true, navigation: view.statusObject().navigation })
            if (states.targetState !== "EXPANDED")
                return reply(false, "A navegação por tabs está disponível no estado expandido.", { navigation: view.statusObject().navigation })
            var selected = view.selectTab(arg, "ipc")
            return reply(selected, selected ? "tab=" + arg : "tab desconhecida: " + arg, { navigation: view.statusObject().navigation })
        case "system-status":
            return JSON.stringify({ ok: true, system: view.systemModel.snapshot(), navigation: view.statusObject().navigation, events: events.snapshot() })
        case "system-refresh":
            var refreshRequest = view.systemModel.refresh()
            return reply(refreshRequest !== "", refreshRequest !== "" ? "atualização solicitada" : "adaptador indisponível", { request: refreshRequest })
        case "system-action":
            var actionMessage = {}
            try {
                actionMessage = JSON.parse(arg)
            } catch (error) {
                return reply(false, "JSON inválido")
            }
            var actionRequest = view.systemModel.act(String(actionMessage.action || ""), actionMessage.params || {}, actionMessage.confirmed === true)
            return reply(actionRequest !== "", actionRequest !== "" ? "ação enviada" : "ação não enviada", { request: actionRequest, feedback: view.systemModel.feedback })
        case "quit":
            Qt.callLater(Qt.quit)
            return reply(true, "encerrando")
        default:
            return reply(false, "comando desconhecido: " + name)
        }
    }

    // Percorre as seis direções obrigatórias.
    Timer {
        id: sequence
        interval: 700
        repeat: true
        property int step: 0
        property var steps: ["COMPACT", "IDLE", "EXPANDED", "COMPACT", "EXPANDED", "IDLE"]
        onTriggered: {
            if (step === 0)
                island.eventController.setHold(true)
            if (step >= steps.length) {
                stop()
                step = 0
                island.eventController.setHold(false)
                return
            }
            island.stateController.request(steps[step])
            step += 1
        }
        onRunningChanged: if (running) step = 0
    }

    IpcHandler {
        target: "island"

        function status(): string { return root.handleCommand(island, "status", "") }
        function state(value: string): string { return root.handleCommand(island, "state", value) }
        function request(value: string): string { return root.handleCommand(island, "request", value) }
        function simulate(value: string): string { return root.handleCommand(island, "simulate", value) }
        function event(value: string): string { return root.handleCommand(island, "event", value) }
        function cancel(value: string): string { return root.handleCommand(island, "cancel", value) }
        function reset(): string { return root.handleCommand(island, "reset", "") }
        function collapse(): string { return root.handleCommand(island, "collapse", "") }
        function transitions(): string { return root.handleCommand(island, "transitions", "") }
        function tall(value: string): string { return root.handleCommand(island, "tall", value) }
        function reducedMotion(value: string): string { return root.handleCommand(island, "reduced-motion", value) }
        function sampleStart(): string { return root.handleCommand(island, "sample-start", "") }
        function sampleStop(): string { return root.handleCommand(island, "sample-stop", "") }
        function scroll(value: string): string { return root.handleCommand(island, "scroll", value) }
        function click(): string { return root.handleCommand(island, "click", "") }
        function escapeKey(): string { return root.handleCommand(island, "escape", "") }
        function outside(): string { return root.handleCommand(island, "outside", "") }
        function quit(): string { return root.handleCommand(island, "quit", "") }
        function mediaStatus(): string { return root.handleCommand(island, "media-status", "") }
        function mediaShow(value: string): string { return root.handleCommand(island, "media-show", value) }
        function mediaHide(): string { return root.handleCommand(island, "media-hide", "") }
        function mediaCommand(value: string): string { return root.handleCommand(island, "media-command", value) }
        function lyricsStatus(): string { return root.handleCommand(island, "lyrics-status", "") }
        function lyricsOpen(value: string): string { return root.handleCommand(island, "lyrics-open", value) }
        function selectPlayer(value: string): string { return root.handleCommand(island, "select-player", value) }
        function tab(value: string): string { return root.handleCommand(island, "tab", value) }
        function systemStatus(): string { return root.handleCommand(island, "system-status", "") }
        function systemRefresh(): string { return root.handleCommand(island, "system-refresh", "") }
        function systemAction(value: string): string { return root.handleCommand(island, "system-action", value) }
    }
}

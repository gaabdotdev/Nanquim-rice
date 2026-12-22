import QtQuick

// Estado dos providers de sistema apresentado pelas tabs.
// Guarda somente o que o adaptador enviou. Quando o adaptador se desconecta,
// as seções passam a indisponíveis para não exibir dados antigos como atuais.
Item {
    id: model
    visible: false
    width: 0
    height: 0

    property var bridge: null
    property var connectivity: ({ available: false, loading: true, message: "Carregando conectividade" })
    property var audio: ({ available: false, loading: true, message: "Carregando áudio", sinks: [], sources: [] })
    property var brightness: ({ available: false, loading: true, message: "Carregando brilho" })
    property var power: ({ available: false, loading: true, message: "Carregando energia" })
    property var activity: ({ loading: true })
    property var lastAction: null
    property var pendingActions: ({})
    property var feedback: ({ action: "", ok: true, message: "", at: 0 })
    property bool bridgeConnected: true
    property int updates: 0
    property bool simulation: false

    Component.onCompleted: {
        if (simulation || (bridge && !bridge.enabled))
            markUnavailable(simulation ? "Modo de simulação: integrações do sistema desativadas" : "Integração com o sistema desativada")
    }

    function markUnavailable(message) {
        var unavailable = { available: false, loading: false, message: message }
        connectivity = { available: false, loading: false, message: message, wifi: { hardwarePresent: false, message: message }, ethernet: { interfaces: [], message: message }, bluetooth: { adapterPresent: false, message: message } }
        audio = { available: false, loading: false, message: message, sinks: [], sources: [] }
        brightness = unavailable
        power = { available: false, loading: false, message: message, battery: { present: false, message: message }, profiles: { available: false, message: message } }
        activity = {
            loading: false,
            unavailable: true,
            message: message,
            notifications: { available: false, history: [], message: message },
            jobs: { available: false, items: [], message: message },
            benchmarks: { available: false, items: [], message: message },
            downloads: { available: false, message: message },
            agents: { available: false, message: message }
        }
    }

    signal actionFinished(var result)

    function handleMessage(message) {
        if (!message || !message.kind)
            return
        if (message.kind === "system-state" && message.section) {
            var state = message.state || { available: false, message: "Resposta vazia do provider" }
            state.loading = false
            state.receivedAt = Date.now()
            if (message.section === "connectivity")
                connectivity = state
            else if (message.section === "audio")
                audio = state
            else if (message.section === "brightness")
                brightness = state
            else if (message.section === "power")
                power = state
            else if (message.section === "activity")
                activity = state
            updates += 1
        } else if (message.kind === "command-result" && message.action) {
            lastAction = message
            var remaining = {}
            for (var key in pendingActions) {
                if (pendingActions[key] !== message.action)
                    remaining[key] = pendingActions[key]
            }
            pendingActions = remaining
            feedback = {
                action: message.action,
                ok: message.ok === true,
                message: String(message.message || (message.ok ? "Ação concluída" : "A ação falhou")),
                at: Date.now()
            }
            actionFinished(message)
        }
    }

    function markDisconnected() {
        bridgeConnected = false
        var unavailable = { available: false, loading: false, stale: true, message: "Adaptador do sistema desconectado" }
        connectivity = unavailable
        audio = { available: false, loading: false, stale: true, message: "Adaptador do sistema desconectado", sinks: [], sources: [] }
        brightness = unavailable
        power = unavailable
        activity = { loading: false, stale: true, unavailable: true, message: "Adaptador do sistema desconectado" }
        pendingActions = ({})
    }

    function markConnected() {
        bridgeConnected = true
        refresh()
    }

    function refresh(sections) {
        if (!bridge)
            return ""
        var body = { command: "system-refresh" }
        if (sections)
            body.sections = sections
        return bridge.send(body)
    }

    function setExpanded(expanded) {
        if (bridge)
            bridge.send({ command: "system-view", expanded: expanded === true })
    }

    function setPrivate(enabled) {
        if (bridge)
            bridge.send({ command: "system-privacy", private: enabled === true })
        if (enabled === true && activity && activity.notifications) {
            var next = {}
            for (var key in activity)
                next[key] = activity[key]
            next.notifications = {
                available: activity.notifications.available,
                hidden: true,
                history: [],
                message: "Conteúdo oculto enquanto a sessão está bloqueada ou o modo não perturbe está ativo"
            }
            activity = next
        }
    }

    function isPending(action) {
        for (var key in pendingActions) {
            if (pendingActions[key] === action)
                return true
        }
        return false
    }

    function act(action, params, confirmed) {
        if (simulation) {
            feedback = { action: action, ok: false, message: "Modo de simulação: a ação não foi enviada ao sistema.", at: Date.now() }
            return ""
        }
        if (!bridge || !bridgeConnected) {
            feedback = { action: action, ok: false, message: "Adaptador do sistema desconectado", at: Date.now() }
            return ""
        }
        if (isPending(action))
            return ""
        var request = bridge.send({
            command: "system-action",
            action: action,
            params: params || {},
            confirmed: confirmed === true
        })
        if (request !== "") {
            var next = {}
            for (var key in pendingActions)
                next[key] = pendingActions[key]
            next[request] = action
            pendingActions = next
            feedback = { action: action, ok: true, message: "Executando…", pending: true, at: Date.now() }
        }
        return request
    }

    function snapshot() {
        function brief(section) {
            return {
                available: section ? section.available !== false : false,
                loading: !!(section && section.loading),
                stale: !!(section && section.stale),
                message: section ? String(section.message || "") : ""
            }
        }
        return {
            connectivity: Object.assign(brief(connectivity), {
                state: connectivity.state || "",
                summary: connectivity.available === false ? "" : connectivitySummary(),
                wifiHardware: !!(connectivity.wifi && connectivity.wifi.hardwarePresent),
                wifiMessage: connectivity.wifi ? connectivity.wifi.message || "" : "",
                ethernet: connectivity.ethernet && connectivity.ethernet.interfaces ? connectivity.ethernet.interfaces.map(function (item) {
                    return { device: item.device, state: item.state, connection: item.connection, speedMbps: item.speedMbps }
                }) : [],
                bluetoothAdapter: !!(connectivity.bluetooth && connectivity.bluetooth.adapterPresent),
                bluetoothMessage: connectivity.bluetooth ? connectivity.bluetooth.message || "" : ""
            }),
            audio: Object.assign(brief(audio), {
                sinks: (audio.sinks || []).map(function (item) { return { id: item.id, name: item.name, default: item.default, volume: item.volume, muted: item.muted } }),
                sources: (audio.sources || []).map(function (item) { return { id: item.id, name: item.name, default: item.default, volume: item.volume, muted: item.muted, monitor: item.monitor } }),
                defaultSourceIsMonitor: audio.defaultSourceIsMonitor === true
            }),
            brightness: Object.assign(brief(brightness), { percent: brightness.percent === undefined ? null : brightness.percent, provider: brightness.provider || "" }),
            power: Object.assign(brief(power), {
                batteryPresent: !!(power.battery && power.battery.present),
                batteryPercentage: power.battery ? power.battery.percentage : null,
                batteryMessage: power.battery ? power.battery.message || "" : "",
                profile: power.profiles ? power.profiles.active || "" : "",
                profiles: power.profiles && power.profiles.items ? power.profiles.items.map(function (item) { return item.name }) : []
            }),
            activity: {
                loading: activity.loading === true,
                stale: activity.stale === true,
                notifications: activity.notifications && activity.notifications.history ? activity.notifications.history.length : 0,
                notificationsAvailable: !!(activity.notifications && activity.notifications.available),
                jobs: activity.jobs && activity.jobs.items ? activity.jobs.items.length : 0,
                jobsAvailable: !!(activity.jobs && activity.jobs.available),
                benchmarks: activity.benchmarks && activity.benchmarks.items ? activity.benchmarks.items.length : 0,
                downloadsAvailable: !!(activity.downloads && activity.downloads.available),
                agentsAvailable: !!(activity.agents && activity.agents.available)
            },
            feedback: feedback,
            pendingActions: Object.keys(pendingActions).length,
            updates: updates,
            bridgeConnected: bridgeConnected
        }
    }

    function connectivitySummary() {
        var wifi = connectivity.wifi
        if (wifi && wifi.connected)
            return "Wi-Fi · " + (wifi.connected.network || "conectado")
        var interfaces = connectivity.ethernet && connectivity.ethernet.interfaces ? connectivity.ethernet.interfaces : []
        for (var i = 0; i < interfaces.length; i++) {
            if (interfaces[i].connected)
                return "Ethernet · " + (interfaces[i].connection || interfaces[i].device)
        }
        if (connectivity.state === "connected")
            return "Conectado"
        return connectivity.state ? "Desconectado" : ""
    }
}

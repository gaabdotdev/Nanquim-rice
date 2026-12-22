import QtQuick
import "../../../design/tokens"
import "../controls"

// Tab Sistema: áudio de saída e entrada, brilho e energia.
Column {
    id: systemTab

    property var presentation: null
    property var system: null
    property string confirmProfile: ""

    spacing: 4

    readonly property var audioState: presentation ? presentation.audio : null
    readonly property var devices: system ? system.audio : ({ sinks: [], sources: [] })
    readonly property var brightness: system ? system.brightness : ({})
    readonly property var power: system ? system.power : ({})
    readonly property var microphone: {
        var sources = devices.sources || []
        for (var i = 0; i < sources.length; i++) {
            if (!sources[i].monitor && sources[i].default)
                return sources[i]
        }
        for (var j = 0; j < sources.length; j++) {
            if (!sources[j].monitor)
                return sources[j]
        }
        return null
    }

    SectionLabel {
        width: parent.width
        title: "Áudio"
        status: systemTab.audioState && systemTab.audioState.available ? "" : "indisponível"
    }

    InfoRow {
        width: parent.width
        label: "Saída"
        value: systemTab.audioState && systemTab.audioState.available ? systemTab.audioLabel(systemTab.audioState.sink || "") : "Indisponível"
        unavailable: !(systemTab.audioState && systemTab.audioState.available)
    }

    LevelSlider {
        width: parent.width
        label: "Volume de saída"
        value: systemTab.audioState && systemTab.audioState.available ? Number(systemTab.audioState.volume || 0) : 0
        muted: !!(systemTab.audioState && systemTab.audioState.muted)
        available: !!(systemTab.audioState && systemTab.audioState.available)
        pending: systemTab.system ? systemTab.system.isPending("audio.volume") : false
        onChangeRequested: function (value) { if (systemTab.system) systemTab.system.act("audio.volume", { value: value }, false) }
    }

    Row {
        width: parent.width
        spacing: 8
        height: 44
        ActionButton {
            label: systemTab.audioState && systemTab.audioState.muted ? "Ativar som" : "Silenciar"
            available: !!(systemTab.audioState && systemTab.audioState.available)
            pending: systemTab.system ? systemTab.system.isPending("audio.mute") : false
            onActivated: if (systemTab.system) systemTab.system.act("audio.mute", { state: "toggle" }, false)
        }
    }

    Flow {
        width: parent.width
        spacing: 8
        visible: (systemTab.devices.sinks || []).length > 1
        Repeater {
            model: (systemTab.devices.sinks || []).length > 1 ? systemTab.devices.sinks : []
            ActionButton {
                required property var modelData
                label: systemTab.audioLabel(modelData.name)
                selected: modelData.default === true
                pending: systemTab.system ? systemTab.system.isPending("audio.output") : false
                onActivated: if (systemTab.system && !modelData.default) systemTab.system.act("audio.output", { id: String(modelData.id) }, false)
            }
        }
    }

    InfoRow {
        width: parent.width
        label: "Microfone"
        value: systemTab.microphone ? (systemTab.microphone.muted ? "Mudo" : systemTab.microphone.volume + "%") : "Indisponível"
        detail: systemTab.microphone ? systemTab.audioLabel(systemTab.microphone.name) : ""
        unavailable: !systemTab.microphone
    }

    Row {
        width: parent.width
        spacing: 8
        height: 44
        ActionButton {
            label: systemTab.microphone && systemTab.microphone.muted ? "Ativar microfone" : "Silenciar microfone"
            available: !!systemTab.microphone
            pending: systemTab.system ? systemTab.system.isPending("audio.microphone-mute") : false
            onActivated: if (systemTab.system) systemTab.system.act("audio.microphone-mute", { state: "toggle" }, false)
        }
    }

    Flow {
        width: parent.width
        spacing: 8
        visible: systemTab.inputChoices.length > 1
        Repeater {
            model: systemTab.inputChoices.length > 1 ? systemTab.inputChoices : []
            ActionButton {
                required property var modelData
                label: systemTab.audioLabel(modelData.name)
                selected: modelData.default === true
                pending: systemTab.system ? systemTab.system.isPending("audio.input") : false
                onActivated: if (systemTab.system && !modelData.default) systemTab.system.act("audio.input", { id: String(modelData.id) }, false)
            }
        }
    }

    readonly property var inputChoices: (devices.sources || []).filter(function (item) { return !item.monitor })

    function audioLabel(name) {
        var text = String(name || "")
        var lower = text.toLowerCase()
        if (lower.indexOf("headset") >= 0 || lower.indexOf("headphone") >= 0 || lower.indexOf("fone") >= 0)
            return "Headset"
        if (lower.indexOf("hdmi") >= 0 || lower.indexOf("displayport") >= 0 || lower.indexOf("dp audio") >= 0)
            return "HDMI"
        if (lower.indexOf("ryzen hd audio") >= 0 || lower.indexOf("built-in") >= 0 || lower.indexOf("analog") >= 0 || lower.indexOf("controller") >= 0)
            return "Placa mãe"
        if (text.length > 28)
            return text.slice(0, 27) + "…"
        return text
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Brilho"
        status: brightness.loading ? "carregando" : (brightness.available ? "" : "indisponível")
    }

    LevelSlider {
        width: parent.width
        label: "Brilho da tela"
        value: brightness.available ? Number(brightness.percent || 0) : 0
        available: brightness.available === true
        pending: systemTab.system ? systemTab.system.isPending("brightness.set") : false
        onChangeRequested: function (value) { if (systemTab.system) systemTab.system.act("brightness.set", { value: value }, false) }
    }

    Text {
        visible: brightness.available !== true && !brightness.loading
        width: parent.width
        text: "Brilho indisponível"
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 11
        wrapMode: Text.WordWrap
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Energia"
    }

    InfoRow {
        width: parent.width
        label: "Bateria"
        value: power.battery && power.battery.present ? String(power.battery.percentage) + "%" : "Indisponível"
        detail: power.battery && power.battery.present ? String(power.battery.state || "") : (power.loading ? "Carregando" : "")
        unavailable: !(power.battery && power.battery.present)
    }

    InfoRow {
        width: parent.width
        label: "Perfil de energia"
        value: power.profiles && power.profiles.available ? String(({ "performance": "Desempenho", "balanced": "Equilibrado", "power-saver": "Economia", "battery-saver": "Economia" })[power.profiles.active] || power.profiles.active) : "Indisponível"
        detail: ""
        unavailable: !(power.profiles && power.profiles.available)
    }

    Flow {
        width: parent.width
        spacing: 8
        visible: !!(power.profiles && power.profiles.available)

        Repeater {
            model: power.profiles && power.profiles.items ? power.profiles.items : []
            ActionButton {
                required property var modelData
                readonly property var labels: ({ "performance": "Desempenho", "balanced": "Equilibrado", "power-saver": "Economia" })
                label: (systemTab.confirmProfile === modelData.name ? "Confirmar " : "") + (labels[modelData.name] || modelData.name)
                selected: modelData.active === true
                confirm: systemTab.confirmProfile === modelData.name
                available: modelData.active !== true
                pending: systemTab.system ? systemTab.system.isPending("power.profile") : false
                onActivated: {
                    if (systemTab.confirmProfile !== modelData.name) {
                        systemTab.confirmProfile = modelData.name
                        return
                    }
                    systemTab.confirmProfile = ""
                    if (systemTab.system)
                        systemTab.system.act("power.profile", { profile: modelData.name }, true)
                }
            }
        }
        ActionButton {
            visible: systemTab.confirmProfile !== ""
            label: "Cancelar"
            onActivated: systemTab.confirmProfile = ""
        }
    }
}

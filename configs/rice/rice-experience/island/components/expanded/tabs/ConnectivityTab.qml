import QtQuick
import "../../../design/tokens"
import "../controls"

// Tab Conectividade: Wi-Fi, Ethernet e Bluetooth com o estado real dos providers.
Column {
    id: connectivity

    property var system: null
    property string confirmAction: ""

    spacing: 4

    readonly property var state: system ? system.connectivity : ({})
    readonly property var wifi: state.wifi || ({})
    readonly property var ethernet: state.ethernet || ({})
    readonly property var bluetooth: state.bluetooth || ({})

    function request(action, params, needsConfirmation) {
        if (needsConfirmation && confirmAction !== action) {
            confirmAction = action
            return
        }
        confirmAction = ""
        if (system)
            system.act(action, params || {}, needsConfirmation === true)
    }

    SectionLabel {
        width: parent.width
        title: "Wi-Fi"
        status: connectivity.wifi.loading ? "carregando" : (connectivity.wifi.hardwarePresent ? (connectivity.wifi.enabled ? "ativado" : "desativado") : "indisponível")
    }

    InfoRow {
        width: parent.width
        label: connectivity.wifi.hardwarePresent ? (connectivity.wifi.connected ? String(connectivity.wifi.connected.network || "Conectado") : "Nenhuma rede conectada") : "Wi-Fi"
        value: connectivity.wifi.hardwarePresent ? (connectivity.wifi.signal !== undefined && connectivity.wifi.signal !== null ? "Sinal " + connectivity.wifi.signal : "") : "Indisponível"
        detail: connectivity.wifi.hardwarePresent ? (connectivity.wifi.connected ? "Interface " + connectivity.wifi.connected.interface : "") : (connectivity.wifi.loading ? "Carregando" : "")
        unavailable: !connectivity.wifi.hardwarePresent
    }

    Row {
        width: parent.width
        spacing: 8
        visible: connectivity.wifi.hardwarePresent === true
        height: visible ? 44 : 0

        ActionButton {
            label: connectivity.confirmAction === (connectivity.wifi.enabled ? "wifi.disable" : "wifi.enable") ? "Confirmar" : (connectivity.wifi.enabled ? "Desativar Wi-Fi" : "Ativar Wi-Fi")
            confirm: connectivity.confirmAction === (connectivity.wifi.enabled ? "wifi.disable" : "wifi.enable")
            available: connectivity.wifi.canToggle === true
            pending: connectivity.system ? connectivity.system.isPending(connectivity.wifi.enabled ? "wifi.disable" : "wifi.enable") : false
            onActivated: connectivity.request(connectivity.wifi.enabled ? "wifi.disable" : "wifi.enable", {}, connectivity.wifi.enabled)
        }
        ActionButton {
            visible: !!(connectivity.wifi.connected)
            label: connectivity.confirmAction === "wifi.disconnect" ? "Confirmar desconexão" : "Desconectar"
            confirm: connectivity.confirmAction === "wifi.disconnect"
            pending: connectivity.system ? connectivity.system.isPending("wifi.disconnect") : false
            onActivated: connectivity.request("wifi.disconnect", {}, true)
        }
        ActionButton {
            visible: connectivity.confirmAction !== ""
            label: "Cancelar"
            onActivated: connectivity.confirmAction = ""
        }
    }

    Repeater {
        model: connectivity.wifi.hardwarePresent && connectivity.wifi.networks ? connectivity.wifi.networks : []
        InfoRow {
            required property var modelData
            width: connectivity.width
            label: String(modelData.ssid)
            value: modelData.active ? "Conectada" : (modelData.signal !== undefined && modelData.signal !== null ? String(modelData.signal) + "%" : "")
            detail: (modelData.security ? String(modelData.security) : "Aberta") + (modelData.saved ? " · perfil salvo" : "")
            // O RICE Core recusa, fora de um terminal interativo, a conexão com redes sem perfil salvo.
            actionable: modelData.saved === true && !modelData.active
            onActivated: if (connectivity.system) connectivity.system.act("wifi.connect", { ssid: modelData.ssid, saved: modelData.saved === true }, false)
        }
    }

    Text {
        visible: connectivity.wifi.hardwarePresent === true && (!connectivity.wifi.networks || connectivity.wifi.networks.length === 0)
        width: parent.width
        text: "Nenhuma rede disponível encontrada"
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 12
        height: 28
        verticalAlignment: Text.AlignVCenter
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Ethernet"
        status: connectivity.ethernet.available === false ? "indisponível" : ""
    }

    Repeater {
        model: connectivity.ethernet.interfaces || []
        InfoRow {
            required property var modelData
            width: connectivity.width
            label: String(modelData.device)
            value: modelData.connected ? "Conectada" : String(modelData.state || "Desconectada")
            detail: [modelData.connection, modelData.speedMbps ? modelData.speedMbps + " Mb/s" : "", modelData.ipv4, modelData.method ? String(modelData.method).toUpperCase() : ""].filter(function (part) { return part !== "" && part !== null && part !== undefined }).join(" · ")
            unavailable: !modelData.connected
        }
    }

    Text {
        visible: !connectivity.ethernet.interfaces || connectivity.ethernet.interfaces.length === 0
        width: parent.width
        text: connectivity.ethernet.loading || connectivity.state.loading ? "Carregando" : String(connectivity.ethernet.message || connectivity.state.message || "Nenhuma interface Ethernet encontrada")
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 12
        height: 28
        verticalAlignment: Text.AlignVCenter
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Bluetooth"
        status: connectivity.bluetooth.adapterPresent ? (connectivity.bluetooth.powered === false ? "desativado" : "ativado") : "indisponível"
    }

    InfoRow {
        width: parent.width
        visible: !connectivity.bluetooth.adapterPresent
        label: "Bluetooth"
        value: "Indisponível"
        detail: connectivity.bluetooth.loading ? "Carregando" : ""
        unavailable: true
    }

    Repeater {
        model: connectivity.bluetooth.adapterPresent && connectivity.bluetooth.devices ? connectivity.bluetooth.devices : []
        Item {
            required property var modelData
            width: connectivity.width
            height: 44

            InfoRow {
                anchors.left: parent.left
                anchors.right: action.left
                anchors.rightMargin: 8
                height: parent.height
                label: String(modelData.name)
                value: modelData.connected ? "Conectado" : (modelData.paired ? "Pareado" : "")
            }
            ActionButton {
                id: action
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                label: modelData.connected ? "Desconectar" : "Conectar"
                available: modelData.connected || modelData.paired
                pending: connectivity.system ? connectivity.system.isPending(modelData.connected ? "bluetooth.disconnect" : "bluetooth.connect") : false
                onActivated: if (connectivity.system) connectivity.system.act(modelData.connected ? "bluetooth.disconnect" : "bluetooth.connect", { address: modelData.address }, false)
            }
        }
    }

    Text {
        visible: connectivity.bluetooth.adapterPresent === true && (!connectivity.bluetooth.devices || connectivity.bluetooth.devices.length === 0)
        width: parent.width
        text: "Nenhum dispositivo Bluetooth conhecido"
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 12
        height: 28
    }

}

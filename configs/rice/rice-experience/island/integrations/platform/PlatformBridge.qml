import QtQuick
import Quickshell
import Quickshell.Io

// Conexão com o adaptador da plataforma. O adaptador é um processo auxiliar
// que usa a API local do RICE Core e os sinais do sistema. Este componente
// apenas encaminha as mensagens recebidas.
Item {
    id: bridge
    visible: false
    width: 0
    height: 0

    property string scriptPath: ""
    property bool enabled: true
    property bool connected: false
    property int restarts: 0
    property int messages: 0
    property int requestSequence: 0
    property string lastError: ""
    property real restartDelay: 1000

    signal messageReceived(var message)
    signal connectionChanged(bool connected)

    function send(message) {
        if (!process.running)
            return ""
        requestSequence += 1
        var body = {}
        for (var key in message)
            body[key] = message[key]
        if (!body.request)
            body.request = "island-" + requestSequence
        process.write(JSON.stringify(body) + "\n")
        return body.request
    }

    function command(name, extra) {
        var body = extra || {}
        body.command = name
        return send(body)
    }

    Process {
        id: process
        running: bridge.enabled && bridge.scriptPath !== ""
        command: ["python3", "-u", bridge.scriptPath]
        stdinEnabled: true

        stdout: SplitParser {
            splitMarker: "\n"
            onRead: function (line) {
                if (!line)
                    return
                var message
                try {
                    message = JSON.parse(line)
                } catch (error) {
                    return
                }
                bridge.messages += 1
                bridge.messageReceived(message)
            }
        }

        stderr: SplitParser {
            splitMarker: "\n"
            onRead: function (line) {
                if (line)
                    bridge.lastError = String(line).slice(0, 200)
            }
        }

        onStarted: {
            bridge.connected = true
            bridge.restartDelay = 1000
            bridge.connectionChanged(true)
        }

        onExited: function (exitCode, exitStatus) {
            bridge.connected = false
            bridge.connectionChanged(false)
            if (bridge.enabled) {
                bridge.restarts += 1
                restartTimer.interval = bridge.restartDelay
                bridge.restartDelay = Math.min(15000, bridge.restartDelay * 2)
                restartTimer.start()
            }
        }
    }

    Timer {
        id: restartTimer
        repeat: false
        onTriggered: if (bridge.enabled) process.running = true
    }

    onEnabledChanged: if (!enabled) process.running = false

    function snapshot() {
        return {
            enabled: enabled,
            connected: connected,
            running: process.running,
            restarts: restarts,
            messages: messages,
            lastError: lastError
        }
    }
}

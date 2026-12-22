import QtQuick
import "../../../design/tokens"
import "../controls"

// Tab Atividade: notificações, jobs, benchmarks e operações.
// O item selecionado mostra os detalhes da notificação ou da tarefa.
Column {
    id: activity

    property var system: null
    property var events: null
    property string selectedId: ""
    property var selectedNotification: null

    spacing: 4

    readonly property var sessionItems: events && events.activity ? events.activity : []
    readonly property var activityData: system ? system.activity : ({})
    readonly property var selected: {
        if (selectedNotification)
            return selectedNotification
        for (var i = 0; i < sessionItems.length; i++) {
            if (String(sessionItems[i].id) === selectedId)
                return sessionItems[i]
        }
        return null
    }

    function statusLabel(status) {
        if (status === "active") return "Em andamento"
        if (status === "completed") return "Concluída"
        if (status === "failed") return "Falhou"
        if (status === "cancelled") return "Cancelada"
        if (status === "queued") return "Na fila"
        if (status === "suppressed") return "Oculta"
        if (status === "observed") return "Registrada"
        if (status === "discarded") return "Descartada"
        if (status === "unavailable") return "Indisponível"
        return status || ""
    }

    function pad(value) {
        return value < 10 ? "0" + value : String(value)
    }

    function formatDate(value) {
        var text = String(value || "")
        var match = text.match(/(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/)
        if (!match)
            return ""
        return match[3] + "/" + match[2] + " " + match[4] + ":" + match[5]
    }

    function benchmarkLabel(name) {
        var text = String(name || "")
        var match = text.match(/^benchmark(?:-([a-z]+))?-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})/)
        if (!match)
            return text.indexOf("benchmark") === 0 ? "Benchmark" : text
        var kind = "Benchmark"
        if (match[1] === "completion")
            kind = "Benchmark de conclusão"
        else if (match[1] === "plugins")
            kind = "Benchmark de plugins"
        return kind + " · " + match[4] + "/" + match[3] + " " + match[5] + ":" + match[6]
    }

    function selectNotification(item) {
        selectedId = ""
        selectedNotification = item
    }

    Rectangle {
        visible: activity.selected !== null
        width: parent.width
        height: visible ? details.implicitHeight + 24 : 0
        radius: 12
        color: Colors.islandBackgroundAlt
        border.width: 1
        border.color: Colors.border

        Column {
            id: details
            x: 12
            y: 12
            width: parent.width - 24
            spacing: 4

            Text {
                width: parent.width
                text: activity.selected ? String(activity.selected.title || "Detalhes") + ((activity.selected.count || 1) > 1 ? "  ·  " + activity.selected.count + " ocorrências" : "") : ""
                color: Colors.textPrimary
                font.family: Colors.fontFamily
                font.pixelSize: 14
                font.weight: Font.Medium
                wrapMode: Text.WordWrap
            }
            Text {
                visible: activity.selected && String(activity.selected.content || activity.selected.body || "") !== ""
                width: parent.width
                text: activity.selected ? String(activity.selected.content || activity.selected.body || "") : ""
                color: Colors.textSecondary
                font.family: Colors.fontFamily
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            Text {
                width: parent.width
                text: activity.selected ? [activity.selected.source || activity.selected.origin || "", activity.statusLabel(activity.selected.status)].filter(function (part) { return part !== "" }).join(" · ") : ""
                color: Colors.textMuted
                font.family: Colors.fontFamily
                font.pixelSize: 11
                elide: Text.ElideRight
            }
            ActionButton {
                label: "Fechar detalhes"
                onActivated: {
                    activity.selectedId = ""
                    activity.selectedNotification = null
                }
            }
        }
    }

    SectionLabel {
        width: parent.width
        title: "Notificações"
        status: (activityData.notifications && activityData.notifications.available === false) || activityData.unavailable || activityData.stale ? "indisponível" : (activityData.notifications && activityData.notifications.hidden ? "conteúdo oculto" : "")
    }

    Repeater {
        model: activity.sessionItems.filter(function (item) { return item.kind === "notification" }).slice(0, 8)
        InfoRow {
            required property var modelData
            width: activity.width
            label: String(modelData.title) + ((modelData.count || 1) > 1 ? " ×" + modelData.count : "")
            value: activity.statusLabel(modelData.status)
            detail: String(modelData.content || "")
            unavailable: modelData.status === "suppressed"
            actionable: modelData.status !== "suppressed"
            onActivated: {
                activity.selectedNotification = null
                activity.selectedId = String(modelData.id)
            }
        }
    }

    Repeater {
        model: activityData.notifications && activityData.notifications.history ? activityData.notifications.history.slice(0, 6) : []
        InfoRow {
            required property var modelData
            width: activity.width
            label: String(modelData.title)
            value: "Histórico"
            detail: modelData.source ? String(modelData.source) : ""
            actionable: true
            onActivated: activity.selectNotification({
                title: modelData.title,
                body: modelData.body || "",
                source: modelData.source,
                urgency: modelData.urgency,
                status: "completed",
                priorityClass: modelData.urgency === "critical" ? "P1" : "P2"
            })
        }
    }

    Text {
        visible: activity.sessionItems.filter(function (item) { return item.kind === "notification" }).length === 0
                 && (!activityData.notifications || !activityData.notifications.history || activityData.notifications.history.length === 0)
        width: parent.width
        height: 28
        verticalAlignment: Text.AlignVCenter
        text: activityData.loading ? "Carregando" : (activityData.notifications && activityData.notifications.message ? String(activityData.notifications.message) : (activityData.unavailable || activityData.stale ? String(activityData.message || "Histórico de notificações indisponível") : "Nenhuma notificação"))
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 12
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Jobs da RICE"
        status: (activityData.jobs && activityData.jobs.available === false) || activityData.unavailable || activityData.stale ? "indisponível" : ""
    }

    Repeater {
        model: activityData.jobs && activityData.jobs.items ? activityData.jobs.items.slice(0, 8) : []
        InfoRow {
            required property var modelData
            width: activity.width
            label: String(modelData.type)
            value: activity.statusLabel(modelData.status) + (modelData.status === "active" && modelData.progress !== null && modelData.progress !== undefined ? " · " + Math.round(Number(modelData.progress)) + "%" : "")
            detail: modelData.status === "failed" && modelData.error ? String(modelData.error) : activity.formatDate(modelData.createdAt)
            unavailable: modelData.status === "failed"
        }
    }

    Text {
        visible: !activityData.jobs || !activityData.jobs.items || activityData.jobs.items.length === 0
        width: parent.width
        height: 28
        verticalAlignment: Text.AlignVCenter
        text: activityData.loading ? "Carregando" : (activityData.jobs && activityData.jobs.available === false ? String(activityData.jobs.message || "Jobs indisponíveis") : (activityData.unavailable || activityData.stale ? String(activityData.message || "Jobs indisponíveis") : "Nenhum job registrado"))
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 12
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Benchmarks e diagnósticos"
    }

    Repeater {
        model: activityData.benchmarks && activityData.benchmarks.items ? activityData.benchmarks.items.slice(0, 4) : []
        InfoRow {
            required property var modelData
            width: activity.width
            label: activity.benchmarkLabel(modelData.name)
            value: activity.statusLabel(modelData.status)
            detail: {
                var detail = String(modelData.detail || "")
                var match = detail.match(/^(\d+)\s+mediç/)
                if (match)
                    return match[1] + (match[1] === "1" ? " medição" : " medições")
                return detail
            }
            unavailable: modelData.status === "failed"
        }
    }

    Repeater {
        model: activityData.network && activityData.network.items ? activityData.network.items.slice(0, 3) : []
        InfoRow {
            required property var modelData
            width: activity.width
            label: String(modelData.name)
            value: activity.statusLabel(modelData.status)
            detail: activity.formatDate(modelData.timestamp)
        }
    }

    Text {
        visible: (!activityData.benchmarks || !activityData.benchmarks.items || activityData.benchmarks.items.length === 0) && (!activityData.network || !activityData.network.items || activityData.network.items.length === 0)
        width: parent.width
        height: 28
        verticalAlignment: Text.AlignVCenter
        text: activityData.benchmarks && activityData.benchmarks.message ? String(activityData.benchmarks.message) : (activityData.unavailable || activityData.stale ? String(activityData.message || "Benchmarks indisponíveis") : "Nenhum benchmark registrado")
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 12
    }

    Item { width: parent.width; height: 8 }

    SectionLabel {
        width: parent.width
        title: "Outras atividades"
    }

    InfoRow {
        width: parent.width
        label: "Downloads"
        value: "Indisponível"
        detail: ""
        unavailable: true
    }

    InfoRow {
        width: parent.width
        label: "Agentes externos"
        value: "Indisponível"
        detail: ""
        unavailable: true
    }

    Repeater {
        model: activity.sessionItems.filter(function (item) { return item.kind !== "notification" && item.kind !== "media" && item.kind !== "volume" }).slice(0, 6)
        InfoRow {
            required property var modelData
            width: activity.width
            label: String(modelData.title)
            value: activity.statusLabel(modelData.status)
            detail: {
                var content = String(modelData.content || "")
                if (/^[a-z0-9_.-]+\.[a-z0-9_.-]+$/i.test(content))
                    return ""
                return content
            }
        }
    }
}

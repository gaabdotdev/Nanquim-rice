import QtQuick
import "EventCoordinator.js" as Coordinator
import "EventModel.js" as Mock

// Coordenador de eventos da ilha. Recebe eventos reais do adaptador da
// plataforma e os eventos simulados do Mock Mode.
Item {
    id: events
    visible: false
    width: 0
    height: 0

    property var store: Coordinator.createStore()
    property int revision: 0
    property bool interactionActive: false
    property bool holdCompact: false
    property bool expandedOpen: false
    property var activeEvent: null
    property int queuedCount: 0
    property bool notificationsSuppressed: false
    property string lastReason: ""
    property var activity: []

    readonly property bool hasActiveEvent: activeEvent !== null || holdCompact

    signal eventPresented(bool presentationChanged)
    signal eventEnded()
    signal eventObserved(var event)
    signal eventReceived(var event)

    function sync() {
        activeEvent = store.active ? Coordinator.cloneEvent(store.active) : null
        queuedCount = store.queue.length
        activity = visibleActivity()
        revision += 1
    }

    function visibleActivity() {
        var items = (store.activity || []).slice(0, 40)
        if (!notificationsSuppressed)
            return items
        return items.map(function (item) {
            if (item.kind !== "notification")
                return item
            var copy = {}
            for (var key in item)
                copy[key] = item[key]
            copy.title = "Notificação oculta"
            copy.content = ""
            copy.status = "suppressed"
            return copy
        })
    }

    function publishEvent(input) {
        var message = {}
        for (var key in (input || {}))
            message[key] = input[key]
        if (notificationsSuppressed && String(message.type || "").indexOf("notification.") === 0 && message.type !== "notification.closed")
            message.suppressed = true
        var before = store.active ? store.active.id + ":" + store.active.updates + ":" + store.active.kind : ""
        var result = Coordinator.receive(store, message, Date.now())
        lastReason = result.reason
        sync()
        if (result.accepted && result.reason !== "closed" && result.reason !== "closed-queued" && result.reason !== "closed-unknown") {
            var received = result.event
            if (!received)
                received = Coordinator.normalizedPreview(message)
            if (received)
                eventReceived(received)
        }
        if (result.reason === "observed" && result.event)
            eventObserved(result.event)
        if (!result.accepted)
            return result
        if (result.reason === "closed" && !store.active) {
            eventEnded()
            return result
        }
        var after = store.active ? store.active.id + ":" + store.active.updates + ":" + store.active.kind : ""
        if (store.active && (result.presentationChanged || before !== after || result.reason === "coalesced" || result.reason === "updated"))
            eventPresented(result.presentationChanged)
        return result
    }

    // Compatível com a interface da Fase 01.
    function publish(type, payload, options) {
        var input = { type: type, payload: payload || {}, origin: (payload && payload.mock) ? "mock" : "ipc" }
        if (options) {
            if (options.priority)
                input.priority = options.priority
            if (options.duration)
                input.duration = options.duration
            if (options.id)
                input.id = options.id
            if (options.payload) {
                var merged = {}
                for (var key in input.payload)
                    merged[key] = input.payload[key]
                for (var extra in options.payload)
                    merged[extra] = options.payload[extra]
                input.payload = merged
            }
        }
        return publishEvent(input)
    }

    function simulate(name, options) {
        var item = Mock.fixture(name)
        if (!item)
            return { accepted: false, reason: "unknown-fixture" }
        var payload = {}
        for (var key in item.payload)
            payload[key] = item.payload[key]
        if (options && options.payload) {
            for (var extra in options.payload)
                payload[extra] = options.payload[extra]
        }
        var input = { type: item.type, payload: payload, origin: "mock" }
        if (options) {
            if (options.priority)
                input.priority = options.priority
            if (options.duration)
                input.duration = options.duration
            if (options.id)
                input.id = options.id
        }
        return publishEvent(input)
    }

    function cancel(id) {
        var result = Coordinator.cancel(store, id || "", Date.now())
        sync()
        if (!store.active)
            eventEnded()
        else if (result.changed)
            eventPresented(true)
        return result
    }

    function cancelKind(kind) {
        var result = Coordinator.cancelKind(store, kind, Date.now())
        sync()
        if (result.changed) {
            if (!store.active)
                eventEnded()
            else
                eventPresented(true)
        }
        return result
    }

    function suppressNotifications(enabled) {
        notificationsSuppressed = enabled
        if (enabled) {
            var result = Coordinator.suppressKind(store, "notification", Date.now())
            sync()
            if (result.changed) {
                if (!store.active)
                    eventEnded()
                else
                    eventPresented(true)
            }
        }
        activity = visibleActivity()
        revision += 1
    }

    function reset() {
        Coordinator.clear(store)
        holdCompact = false
        interactionActive = false
        sync()
    }

    function setHold(enabled) {
        holdCompact = enabled
        revision += 1
    }

    function snapshot() {
        return {
            activeEvent: activeEvent,
            queuedCount: store.queue.length,
            queue: store.queue.map(function (item) {
                return { id: item.id, type: item.type, priority: item.priority, state: item.state, origin: item.origin }
            }),
            receivedCount: store.receivedCount,
            coalescedCount: store.coalescedCount,
            cancelledCount: store.cancelledCount,
            expiredCount: store.expiredCount,
            discardedCount: store.discardedCount,
            groupedCount: store.groupedCount,
            deduplicatedCount: store.deduplicatedCount,
            agedPromotions: store.agedPromotions,
            activity: (store.activity || []).slice(0, 40).map(function (item) {
                return {
                    id: item.id,
                    type: item.type,
                    kind: item.kind,
                    origin: item.origin,
                    priorityClass: item.priorityClass,
                    timestamp: item.timestamp,
                    title: item.title,
                    content: item.content,
                    context: item.context,
                    status: item.status,
                    count: item.count,
                    notificationId: item.notificationId === undefined ? null : item.notificationId,
                    mock: item.mock
                }
            }),
            staleCount: store.staleCount,
            duplicateCount: store.duplicateCount,
            suppressedCount: store.hiddenCount,
            holdCompact: holdCompact,
            interactionActive: interactionActive,
            notificationsSuppressed: notificationsSuppressed,
            lastReason: lastReason,
            history: store.history.slice(0, 10).map(function (item) {
                return { id: item.id, type: item.type, kind: item.kind, state: item.state, origin: item.origin, priority: item.priority }
            })
        }
    }

    Timer {
        id: expiryTimer
        interval: 50
        repeat: true
        running: events.activeEvent !== null || events.queuedCount > 0
        onTriggered: {
            if (events.interactionActive || events.holdCompact || events.expandedOpen) {
                Coordinator.extend(events.store, Date.now())
                return
            }
            if (!events.store.active)
                return
            var result = Coordinator.expire(events.store, Date.now())
            if (!result.changed)
                return
            events.sync()
            if (events.store.active)
                events.eventPresented(true)
            else
                events.eventEnded()
        }
    }
}

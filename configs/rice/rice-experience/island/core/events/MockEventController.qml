import QtQuick
import "EventModel.js" as Events

// Simulador de eventos da Etapa 01. Altera somente o conteúdo e o estado
// simulado da ilha.
Item {
    id: events
    visible: false
    width: 0
    height: 0

    property var store: Events.createStore()
    property int revision: 0
    property bool interactionActive: false
    property bool holdCompact: false
    property bool expandedOpen: false
    property var activeEvent: null
    property int queuedCount: 0

    readonly property bool hasActiveEvent: activeEvent !== null || holdCompact

    signal eventPresented(bool presentationChanged)
    signal eventEnded()

    function sync() {
        activeEvent = store.active ? Events.cloneEvent(store.active) : null
        queuedCount = store.queue.length
        revision += 1
    }

    function publish(type, payload, options) {
        var next = store
        var result = Events.receive(next, type, payload || {}, options || {}, Date.now())
        sync()
        if (result.accepted)
            eventPresented(result.presentationChanged)
        return result
    }

    function simulate(name, options) {
        var item = Events.fixture(name)
        if (!item)
            return { accepted: false, reason: "unknown-fixture" }
        var payload = {}
        for (var key in item.payload)
            payload[key] = item.payload[key]
        if (options && options.payload) {
            for (var extra in options.payload)
                payload[extra] = options.payload[extra]
        }
        var eventOptions = {}
        if (options) {
            if (options.priority)
                eventOptions.priority = options.priority
            if (options.duration)
                eventOptions.duration = options.duration
            if (options.id)
                eventOptions.id = options.id
        }
        return publish(item.type, payload, eventOptions)
    }

    function cancel(id) {
        var result = Events.cancel(store, id || "", Date.now())
        sync()
        if (!store.active)
            eventEnded()
        else if (result.changed)
            eventPresented(true)
        return result
    }

    function reset() {
        Events.clear(store)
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
                return { id: item.id, type: item.type, priority: item.priority, state: item.state }
            }),
            receivedCount: store.receivedCount,
            coalescedCount: store.coalescedCount,
            cancelledCount: store.cancelledCount,
            expiredCount: store.expiredCount,
            holdCompact: holdCompact,
            interactionActive: interactionActive,
            history: store.history.slice(0, 10)
        }
    }

    Timer {
        id: expiryTimer
        interval: 50
        repeat: true
        running: events.activeEvent !== null
        onTriggered: {
            if (!events.store.active)
                return
            if (events.interactionActive || events.holdCompact || events.expandedOpen) {
                Events.extend(events.store, Date.now())
                return
            }
            var result = Events.expire(events.store, Date.now())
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

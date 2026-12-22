import QtQuick
import "IslandState.js" as IslandState

// Única fonte de verdade da navegação entre IDLE, COMPACT e EXPANDED.
QtObject {
    id: controller

    property var model: IslandState.createModel("IDLE")
    property int revision: 0

    readonly property string currentState: model.currentState
    readonly property string targetState: model.targetState
    readonly property string previousStableState: model.previousStableState
    readonly property bool isAnimating: model.isAnimating
    readonly property string activeTransition: model.activeTransition
    readonly property string expandedOrigin: model.expandedOrigin
    readonly property int transitionCount: model.transitionCount
    readonly property int interruptionCount: model.interruptionCount
    readonly property int ignoredRequests: model.ignoredRequests
    readonly property int rejectedRequests: model.rejectedRequests

    signal transitionRequested(string transition, string from, string to, bool interrupted)
    signal settled(string state)
    signal requestRejected(string requested)

    function initialize(initial) {
        model = IslandState.createModel(initial)
        revision += 1
    }

    function request(state) {
        var next = IslandState.copyModel(model)
        var result = IslandState.request(next, state)
        model = next
        revision += 1
        if (!result.accepted) {
            requestRejected(String(state))
            return result
        }
        if (result.changed)
            transitionRequested(result.transition, result.from, result.to, result.interrupted)
        return result
    }

    function settle() {
        var next = IslandState.copyModel(model)
        var changed = IslandState.settle(next)
        if (changed) {
            model = next
            revision += 1
            settled(next.currentState)
        }
        return changed
    }

    function collapseTarget(eventActive) {
        return IslandState.collapseTarget(model, eventActive)
    }

    function snapshot() {
        return {
            currentState: model.currentState,
            targetState: model.targetState,
            previousStableState: model.previousStableState,
            isAnimating: model.isAnimating,
            activeTransition: model.activeTransition,
            expandedOrigin: model.expandedOrigin,
            transitionCount: model.transitionCount,
            interruptionCount: model.interruptionCount,
            ignoredRequests: model.ignoredRequests,
            rejectedRequests: model.rejectedRequests,
            lastRequest: model.lastRequest,
            lastResult: model.lastResult
        }
    }
}

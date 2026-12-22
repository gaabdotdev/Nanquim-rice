import QtQuick

// Regras de interação: clique, rolagem, Escape e clique externo.
// A captura de ponteiro pertence à área interativa da ilha.
QtObject {
    id: interaction

    property real scrollThreshold: 40
    property int scrollCooldown: 280
    property real scrollAccumulator: 0
    property real lastScrollAt: 0
    property real lastDirectionChangeAt: 0
    property int lastDirection: 0
    property int acceptedScrolls: 0
    property int ignoredScrolls: 0
    property int clicks: 0
    property int outsideClicks: 0
    property int escapePresses: 0
    property string lastAction: ""

    signal expandRequested(string source)
    signal collapseRequested(string source)

    // direction: positivo para rolagem para baixo, negativo para cima.
    // Retorna "expand", "collapse" ou "".
    function handleScroll(state, delta, contentCanScrollUp, now) {
        var time = now === undefined ? Date.now() : now
        if (delta === 0)
            return ""

        var direction = delta > 0 ? 1 : -1
        if (direction !== lastDirection) {
            scrollAccumulator = 0
            lastDirection = direction
        }
        scrollAccumulator += delta

        if (Math.abs(scrollAccumulator) < scrollThreshold) {
            ignoredScrolls += 1
            return ""
        }

        if (time - lastScrollAt < scrollCooldown) {
            ignoredScrolls += 1
            scrollAccumulator = 0
            return ""
        }

        scrollAccumulator = 0

        if (direction > 0 && (state === "IDLE" || state === "COMPACT")) {
            lastScrollAt = time
            acceptedScrolls += 1
            lastAction = "scroll-down"
            expandRequested("scroll-down")
            return "expand"
        }

        if (direction < 0 && state === "EXPANDED") {
            if (contentCanScrollUp) {
                ignoredScrolls += 1
                return "content"
            }
            lastScrollAt = time
            acceptedScrolls += 1
            lastAction = "scroll-up"
            collapseRequested("scroll-up")
            return "collapse"
        }

        ignoredScrolls += 1
        return ""
    }

    function handleClick(state) {
        clicks += 1
        if (state === "IDLE" || state === "COMPACT") {
            lastAction = "click"
            expandRequested("click")
            return "expand"
        }
        lastAction = "click-inside-expanded"
        return "stay"
    }

    function handleEscape(state) {
        escapePresses += 1
        lastAction = "escape"
        if (state === "IDLE")
            return "stay"
        collapseRequested("escape")
        return "collapse"
    }

    function handleOutsideClick(state) {
        outsideClicks += 1
        lastAction = "outside-click"
        if (state !== "EXPANDED")
            return "stay"
        collapseRequested("outside-click")
        return "collapse"
    }

    function snapshot() {
        return {
            clicks: clicks,
            outsideClicks: outsideClicks,
            escapePresses: escapePresses,
            acceptedScrolls: acceptedScrolls,
            ignoredScrolls: ignoredScrolls,
            lastAction: lastAction,
            scrollThreshold: scrollThreshold,
            scrollCooldown: scrollCooldown
        }
    }
}

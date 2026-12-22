import QtQuick
import "../../design/tokens"

// Fachada dos tokens de movimento usada pelo controlador de transições.
QtObject {
    id: tokens

    function duration(transition, reducedMotion) {
        return Motion.duration(transition, reducedMotion)
    }

    function widthCurve(transition) {
        return Motion.widthCurve(transition)
    }

    function heightCurve(transition) {
        return Motion.heightCurve(transition)
    }

    function radiusCurve() {
        return Motion.curveFirm
    }

    function scaledDuration(base, factor, reducedMotion) {
        if (reducedMotion)
            return Motion.reducedDuration
        var bounded = Math.max(Motion.minimumDurationFactor, Math.min(1, factor))
        return Math.max(1, Math.round(base * bounded))
    }
}

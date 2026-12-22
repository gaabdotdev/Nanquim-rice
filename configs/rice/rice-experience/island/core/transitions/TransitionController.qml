import QtQuick
import "MotionTokens.qml"

// Anima a geometria da superfície. Cada nova solicitação parte dos valores
// atuais de largura, altura e raio, inclusive quando a animação anterior
// ainda está em andamento.
Item {
    id: root
    visible: false
    width: 0
    height: 0

    property real surfaceWidth: 30
    property real surfaceHeight: 30
    property real surfaceRadius: 15

    property real targetWidth: 30
    property real targetHeight: 30
    property real targetRadius: 15

    property string activeTransition: ""
    property bool reducedMotion: false
    property int animationProgressPercent: 100
    property int lastDuration: 0
    property real animationProgress: 1

    property real startWidth: 30
    property real startHeight: 30

    signal finished()

    MotionTokens {
        id: motion
    }

    readonly property bool running: widthAnimation.running || heightAnimation.running || radiusAnimation.running

    function distanceFactor(fromWidth, fromHeight, toWidth, toHeight) {
        var dw = Math.abs(toWidth - fromWidth)
        var dh = Math.abs(toHeight - fromHeight)
        var distance = Math.sqrt(dw * dw + dh * dh)
        // Maior percurso previsto: da bolinha de 30 × 30 ao painel de 600 px.
        var reference = Math.sqrt(570 * 570 + 420 * 420)
        if (distance < 0.5)
            return 1
        return Math.max(0.5, Math.min(1, distance / reference * 1.35))
    }

    function animateTo(width, height, radius, transition, interrupted) {
        targetWidth = width
        targetHeight = height
        targetRadius = radius
        activeTransition = transition

        startWidth = surfaceWidth
        startHeight = surfaceHeight

        var factor = interrupted ? distanceFactor(surfaceWidth, surfaceHeight, width, height) : 1
        var duration = motion.scaledDuration(motion.duration(transition, reducedMotion), factor, reducedMotion)
        lastDuration = duration

        widthAnimation.stop()
        heightAnimation.stop()
        radiusAnimation.stop()
        progressAnimation.stop()

        widthAnimation.from = surfaceWidth
        widthAnimation.to = width
        widthAnimation.duration = duration
        widthAnimation.easing.bezierCurve = motion.widthCurve(transition)

        heightAnimation.from = surfaceHeight
        heightAnimation.to = height
        heightAnimation.duration = duration
        heightAnimation.easing.bezierCurve = motion.heightCurve(transition)

        radiusAnimation.from = surfaceRadius
        radiusAnimation.to = radius
        radiusAnimation.duration = duration
        radiusAnimation.easing.bezierCurve = motion.radiusCurve()

        animationProgress = 0
        progressAnimation.from = 0
        progressAnimation.to = 1
        progressAnimation.duration = duration

        if (reducedMotion || duration <= 1) {
            surfaceWidth = width
            surfaceHeight = height
            surfaceRadius = radius
            animationProgress = 1
            Qt.callLater(root.finished)
            return
        }

        widthAnimation.start()
        heightAnimation.start()
        radiusAnimation.start()
        progressAnimation.start()
    }

    function jumpTo(width, height, radius) {
        widthAnimation.stop()
        heightAnimation.stop()
        radiusAnimation.stop()
        progressAnimation.stop()
        surfaceWidth = width
        surfaceHeight = height
        surfaceRadius = radius
        targetWidth = width
        targetHeight = height
        targetRadius = radius
        animationProgress = 1
    }

    function checkFinished() {
        if (!widthAnimation.running && !heightAnimation.running && !radiusAnimation.running)
            finished()
    }

    NumberAnimation {
        id: widthAnimation
        target: root
        property: "surfaceWidth"
        easing.type: Easing.BezierSpline
        onFinished: root.checkFinished()
    }

    NumberAnimation {
        id: heightAnimation
        target: root
        property: "surfaceHeight"
        easing.type: Easing.BezierSpline
        onFinished: root.checkFinished()
    }

    NumberAnimation {
        id: radiusAnimation
        target: root
        property: "surfaceRadius"
        easing.type: Easing.BezierSpline
        onFinished: root.checkFinished()
    }

    NumberAnimation {
        id: progressAnimation
        target: root
        property: "animationProgress"
        easing.type: Easing.Linear
    }
}

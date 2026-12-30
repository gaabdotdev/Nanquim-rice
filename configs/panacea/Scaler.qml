import QtQuick

// Escala dos painéis trazidos do GAAB-sRICE. O monitor atual é 1920×1080,
// então a escala base fica em 1, como no arquivo original nessa resolução.
Item {
    id: root
    visible: false
    property real currentWidth: 1920.0
    property real currentHeight: 1080.0
    property real uiScale: 1.0
    readonly property real baseScale: {
        var rw = currentWidth / 1920.0
        var rh = currentHeight / 1080.0
        var r = Math.min(rw, rh)
        if (!(r > 0)) r = 1
        return r * uiScale
    }
    function s(val) { return Math.round(val * root.baseScale) }
}

pragma Singleton
import QtQuick

// Durações iniciais em milissegundos, dentro das faixas da especificação.
// As curvas usam Bézier cúbico sem ultrapassagem do destino.
QtObject {
    readonly property var durations: ({
        "IDLE->COMPACT": 220,
        "COMPACT->IDLE": 200,
        "COMPACT->EXPANDED": 290,
        "EXPANDED->COMPACT": 250,
        "IDLE->EXPANDED": 350,
        "EXPANDED->IDLE": 320
    })

    // Formato do Qt: c1x, c1y, c2x, c2y, fimX, fimY.
    // Aceleração inicial gradual e desaceleração suave, sem oscilação.
    // O primeiro ponto de controle tem y = 0 para que o movimento não comece
    // com um salto de velocidade.
    readonly property var curveFirm: [0.40, 0.0, 0.20, 1.0, 1.0, 1.0]
    // Avança um pouco antes: usado pela largura quando a forma passa pela cápsula.
    readonly property var curveLead: [0.34, 0.0, 0.18, 1.0, 1.0, 1.0]
    // Começa de forma gradual e acompanha a largura, sem pausa: usado pela altura na expansão.
    readonly property var curveFollow: [0.48, 0.0, 0.24, 1.0, 1.0, 1.0]
    // Recolhe de forma gradual: usado pela altura no retorno.
    readonly property var curveRetract: [0.36, 0.0, 0.24, 1.0, 1.0, 1.0]

    readonly property int reducedDuration: 1
    readonly property real minimumDurationFactor: 0.5

    function duration(transition, reducedMotion) {
        if (reducedMotion)
            return reducedDuration;
        return durations.hasOwnProperty(transition) ? durations[transition] : 280;
    }

    function widthCurve(transition) {
        if (transition === "IDLE->EXPANDED" || transition === "COMPACT->EXPANDED")
            return curveLead;
        if (transition === "EXPANDED->IDLE")
            return curveFollow;
        return curveFirm;
    }

    function heightCurve(transition) {
        if (transition === "IDLE->EXPANDED" || transition === "COMPACT->EXPANDED")
            return curveFollow;
        if (transition === "EXPANDED->IDLE" || transition === "EXPANDED->COMPACT")
            return curveRetract;
        return curveFirm;
    }
}

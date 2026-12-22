import QtQuick
import QtQuick.Shapes
import "../../design/tokens"

// Ícones lineares do Control Center, com o mesmo traço.
Item {
    id: icon

    property string kind: "activity"
    property color color: Colors.textPrimary
    property bool muted: false

    implicitWidth: 16
    implicitHeight: 16

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        antialiasing: true

        // Rede
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "network" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.18
            startY: icon.height * 0.22
            PathLine { x: icon.width * 0.82; y: icon.height * 0.22 }
            PathLine { x: icon.width * 0.82; y: icon.height * 0.58 }
            PathLine { x: icon.width * 0.18; y: icon.height * 0.58 }
            PathLine { x: icon.width * 0.18; y: icon.height * 0.22 }
            PathMove { x: icon.width * 0.50; y: icon.height * 0.58 }
            PathLine { x: icon.width * 0.50; y: icon.height * 0.80 }
            PathMove { x: icon.width * 0.30; y: icon.height * 0.80 }
            PathLine { x: icon.width * 0.70; y: icon.height * 0.80 }
        }

        // Energia
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "power" || icon.kind === "energy" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.56
            startY: icon.height * 0.08
            PathLine { x: icon.width * 0.24; y: icon.height * 0.56 }
            PathLine { x: icon.width * 0.50; y: icon.height * 0.56 }
            PathLine { x: icon.width * 0.44; y: icon.height * 0.92 }
            PathLine { x: icon.width * 0.76; y: icon.height * 0.42 }
            PathLine { x: icon.width * 0.50; y: icon.height * 0.42 }
            PathLine { x: icon.width * 0.56; y: icon.height * 0.08 }
        }

        // Sino
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "notification" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.22
            startY: icon.height * 0.70
            PathLine { x: icon.width * 0.22; y: icon.height * 0.46 }
            PathCubic {
                x: icon.width * 0.78
                y: icon.height * 0.46
                control1X: icon.width * 0.22
                control1Y: icon.height * 0.10
                control2X: icon.width * 0.78
                control2Y: icon.height * 0.10
            }
            PathLine { x: icon.width * 0.78; y: icon.height * 0.70 }
            PathLine { x: icon.width * 0.86; y: icon.height * 0.78 }
            PathLine { x: icon.width * 0.14; y: icon.height * 0.78 }
            PathLine { x: icon.width * 0.22; y: icon.height * 0.70 }
        }

        // Atividade
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "activity" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.08
            startY: icon.height * 0.52
            PathLine { x: icon.width * 0.30; y: icon.height * 0.52 }
            PathLine { x: icon.width * 0.40; y: icon.height * 0.22 }
            PathLine { x: icon.width * 0.56; y: icon.height * 0.78 }
            PathLine { x: icon.width * 0.66; y: icon.height * 0.52 }
            PathLine { x: icon.width * 0.92; y: icon.height * 0.52 }
        }

        // Sistema: controles
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "system" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            startX: icon.width * 0.12
            startY: icon.height * 0.30
            PathLine { x: icon.width * 0.88; y: icon.height * 0.30 }
            PathMove { x: icon.width * 0.12; y: icon.height * 0.70 }
            PathLine { x: icon.width * 0.88; y: icon.height * 0.70 }
        }

        // Desligar
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "shutdown" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            startX: icon.width * 0.72
            startY: icon.height * 0.28
            PathArc {
                x: icon.width * 0.28
                y: icon.height * 0.28
                radiusX: icon.width * 0.36
                radiusY: icon.height * 0.36
                direction: PathArc.Clockwise
                useLargeArc: true
            }
            PathMove { x: icon.width * 0.50; y: icon.height * 0.08 }
            PathLine { x: icon.width * 0.50; y: icon.height * 0.46 }
        }

        // Volume
        ShapePath {
            strokeWidth: 1.5
            fillColor: icon.kind === "volume" ? icon.color : "transparent"
            strokeColor: icon.kind === "volume" ? icon.color : "transparent"
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.12
            startY: icon.height * 0.38
            PathLine { x: icon.width * 0.32; y: icon.height * 0.38 }
            PathLine { x: icon.width * 0.55; y: icon.height * 0.18 }
            PathLine { x: icon.width * 0.55; y: icon.height * 0.82 }
            PathLine { x: icon.width * 0.32; y: icon.height * 0.62 }
            PathLine { x: icon.width * 0.12; y: icon.height * 0.62 }
            PathLine { x: icon.width * 0.12; y: icon.height * 0.38 }
        }
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "volume" && !icon.muted ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            startX: icon.width * 0.68
            startY: icon.height * 0.34
            PathQuad { x: icon.width * 0.68; y: icon.height * 0.66; controlX: icon.width * 0.84; controlY: icon.height * 0.50 }
        }
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "volume" && icon.muted ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            startX: icon.width * 0.68
            startY: icon.height * 0.36
            PathLine { x: icon.width * 0.90; y: icon.height * 0.64 }
            PathMove { x: icon.width * 0.90; y: icon.height * 0.36 }
            PathLine { x: icon.width * 0.68; y: icon.height * 0.64 }
        }

        // Voltar
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "back" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.62
            startY: icon.height * 0.18
            PathLine { x: icon.width * 0.30; y: icon.height * 0.50 }
            PathLine { x: icon.width * 0.62; y: icon.height * 0.82 }
        }

        // Mídia
        ShapePath {
            strokeWidth: 1.5
            fillColor: "transparent"
            strokeColor: icon.kind === "media" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: icon.width * 0.42
            startY: icon.height * 0.72
            PathLine { x: icon.width * 0.42; y: icon.height * 0.20 }
            PathLine { x: icon.width * 0.80; y: icon.height * 0.12 }
            PathLine { x: icon.width * 0.80; y: icon.height * 0.62 }
        }
    }

    Rectangle {
        visible: icon.kind === "notification"
        width: 4
        height: 2
        radius: 1
        color: icon.color
        anchors.horizontalCenter: parent.horizontalCenter
        y: icon.height * 0.84
    }
    Rectangle {
        visible: icon.kind === "system"
        width: 5
        height: 5
        radius: 1
        color: icon.color
        x: icon.width * 0.32
        y: icon.height * 0.30 - height / 2
    }
    Rectangle {
        visible: icon.kind === "system"
        width: 5
        height: 5
        radius: 1
        color: icon.color
        x: icon.width * 0.60
        y: icon.height * 0.70 - height / 2
    }
}

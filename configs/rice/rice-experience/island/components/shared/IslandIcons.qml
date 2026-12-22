import QtQuick
import QtQuick.Shapes
import "../../design/tokens"

// Ícones monocromáticos desenhados em vetor, sem dependência de fonte de ícones.
Item {
    id: icon

    property string kind: "notification"
    property color color: Colors.textPrimary
    property bool muted: false

    implicitWidth: 16
    implicitHeight: 16

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        antialiasing: true

        // Volume
        ShapePath {
            strokeWidth: 1.4
            fillColor: icon.kind === "volume" ? icon.color : "transparent"
            strokeColor: icon.kind === "volume" ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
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
            strokeWidth: 1.4
            fillColor: "transparent"
            strokeColor: icon.kind === "volume" && !icon.muted ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            startX: icon.width * 0.68
            startY: icon.height * 0.34
            PathQuad { x: icon.width * 0.68; y: icon.height * 0.66; controlX: icon.width * 0.84; controlY: icon.height * 0.50 }
        }
        ShapePath {
            strokeWidth: 1.4
            fillColor: "transparent"
            strokeColor: icon.kind === "volume" && icon.muted ? icon.color : "transparent"
            capStyle: ShapePath.RoundCap
            startX: icon.width * 0.68
            startY: icon.height * 0.36
            PathLine { x: icon.width * 0.90; y: icon.height * 0.64 }
            PathMove { x: icon.width * 0.90; y: icon.height * 0.36 }
            PathLine { x: icon.width * 0.68; y: icon.height * 0.64 }
        }

        // Notificação: sino simplificado
        ShapePath {
            strokeWidth: 1.4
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

        // Mídia: nota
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

        // Sistema: círculo com marca
        ShapePath {
            strokeWidth: 1.4
            fillColor: "transparent"
            strokeColor: icon.kind === "system" ? icon.color : "transparent"
            startX: icon.width * 0.50
            startY: icon.height * 0.12
            PathArc {
                x: icon.width * 0.50
                y: icon.height * 0.88
                radiusX: icon.width * 0.38
                radiusY: icon.height * 0.38
                direction: PathArc.Clockwise
            }
            PathArc {
                x: icon.width * 0.50
                y: icon.height * 0.12
                radiusX: icon.width * 0.38
                radiusY: icon.height * 0.38
                direction: PathArc.Clockwise
            }
        }
    }

    Rectangle {
        visible: icon.kind === "media"
        width: 5
        height: 4
        radius: 2
        color: icon.color
        x: icon.width * 0.42 - width + 1
        y: icon.height * 0.70
    }
    Rectangle {
        visible: icon.kind === "media"
        width: 5
        height: 4
        radius: 2
        color: icon.color
        x: icon.width * 0.80 - width + 1
        y: icon.height * 0.60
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
        width: 1.6
        height: 5
        radius: 0.8
        color: icon.color
        anchors.horizontalCenter: parent.horizontalCenter
        y: icon.height * 0.28
    }
    Rectangle {
        visible: icon.kind === "system"
        width: 2
        height: 2
        radius: 1
        color: icon.color
        anchors.horizontalCenter: parent.horizontalCenter
        y: icon.height * 0.64
    }
}

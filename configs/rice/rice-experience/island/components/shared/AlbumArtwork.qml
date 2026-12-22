import QtQuick
import QtQuick.Effects
import "../../design/tokens"
import "IslandIcons.qml"

// Capa do álbum em proporção 1:1. A imagem é recortada para preencher o
// quadrado e carregada de forma assíncrona a partir do arquivo em cache.
// Sem capa disponível, mostra um fundo neutro com o ícone de mídia.
Item {
    id: artwork

    property string source: ""
    property real cornerRadius: 6
    readonly property bool loaded: image.status === Image.Ready
    readonly property string imageStatus: {
        switch (image.status) {
        case Image.Ready: return "ready"
        case Image.Loading: return "loading"
        case Image.Error: return "error"
        default: return "empty"
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: artwork.cornerRadius
        color: Colors.islandSurface
        border.width: 1
        border.color: Colors.border

        IslandIcons {
            anchors.centerIn: parent
            width: Math.max(10, Math.min(24, parent.width * 0.42))
            height: width
            kind: "media"
            color: Colors.textMuted
            visible: image.status !== Image.Ready
        }
    }

    Item {
        id: imageLayer
        anchors.fill: parent
        visible: image.status === Image.Ready
        layer.enabled: true
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: cornerMask
        }

        Image {
            id: image
            anchors.fill: parent
            source: artwork.source
            asynchronous: true
            cache: true
            fillMode: Image.PreserveAspectCrop
            smooth: true
            sourceSize.width: 256
            sourceSize.height: 256
        }
    }

    Rectangle {
        id: cornerMask
        anchors.fill: parent
        radius: artwork.cornerRadius
        visible: false
        layer.enabled: true
    }

    Rectangle {
        anchors.fill: parent
        radius: artwork.cornerRadius
        color: "transparent"
        border.width: 1
        border.color: Colors.border
    }

    Accessible.role: Accessible.Graphic
    Accessible.name: image.status === Image.Ready ? "Capa do álbum" : "Capa indisponível"
}

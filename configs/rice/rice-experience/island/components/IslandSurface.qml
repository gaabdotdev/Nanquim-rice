import QtQuick
import QtQuick.Effects
import "../design/tokens"
import "../core/geometry/IslandGeometry.js" as Geometry
import "compact"
import "expanded"
import "shared"

// Superfície visual única. Os três estados alteram a geometria deste mesmo
// retângulo; o conteúdo é recortado pelos limites e pelos cantos da forma.
Item {
    id: surface

    property real surfaceWidth: 30
    property real surfaceHeight: 30
    property real surfaceRadius: 15
    property real screenWidth: 1920
    property string targetState: "IDLE"
    property var activeEvent: null
    property bool tallContent: false
    property real compactReferenceWidth: 540
    property real expandedReferenceWidth: 600
    property real expandedReferenceHeight: 392
    property var presentation: null
    property bool reducedMotion: false
    property bool mediaContext: false
    property string activeTab: "inicio"
    property var system: null
    property var events: null
    property int pendingEvents: 0
    property string pendingTab: ""
    property bool pendingCritical: false
    property string detailEventId: ""
    property var pendingByTab: ({})

    readonly property bool compactIsMedia: activeEvent !== null && activeEvent.kind === "media"
    readonly property bool expandedIsMedia: expandedContent.showMedia
    readonly property string activeEventType: activeEvent ? String(activeEvent.type || activeEvent.originalType || "") : ""
    readonly property bool compactFailed: targetState === "COMPACT" && (activeEventType.indexOf("failed") >= 0 || activeEventType.indexOf("interrupted") >= 0)
    readonly property real compactDesiredWidth: compactContent.desiredWidth
    // A capa expandida fica abaixo do cabeçalho e das tabs e acompanha a rolagem da tab Mídia.
    readonly property real expandedArtworkY: expandedContent.mediaArtworkTop - (expandedContent.showMedia ? expandedContent.contentY : 0)
    readonly property bool artworkUnderChrome: targetState === "EXPANDED" && expandedArtworkY < expandedContent.chromeHeight - 1 && surfaceHeight >= expandedReferenceHeight - 1
    readonly property string artworkSource: {
        if (activeEvent && activeEvent.payload && activeEvent.payload.mock === true && compactIsMedia)
            return ""
        if (mediaContext && activeEvent && activeEvent.kind === "media" && activeEvent.payload && activeEvent.payload.mock === true)
            return ""
        return presentation ? presentation.artworkSource : ""
    }

    // A capa compartilhada acompanha a geometria da superfície entre a
    // cápsula e o painel, usando a mesma imagem carregada.
    readonly property real artworkMorph: Geometry.smoothstep(Dimensions.compactHeight, Math.max(Dimensions.compactHeight + 40, expandedReferenceHeight * 0.72), surfaceHeight)
    readonly property real compactArtworkSize: 22
    readonly property real expandedArtworkSize: expandedContent.artworkDisplaySize
    readonly property real artworkSize: compactArtworkSize + (expandedArtworkSize - compactArtworkSize) * artworkMorph
    readonly property real compactArtworkX: (surfaceWidth - compactReferenceWidth) / 2 + Dimensions.compactPadding
    readonly property real compactArtworkY: (Dimensions.compactHeight - compactArtworkSize) / 2
    readonly property real expandedArtworkX: (surfaceWidth - expandedReferenceWidth) / 2 + expandedContent.artworkLeft
    readonly property real artworkOpacity: {
        var compactPart = compactIsMedia ? compactOpacity : 0
        var expandedPart = expandedIsMedia && !artworkUnderChrome ? expandedOpacity : 0
        if (targetState === "IDLE")
            return Math.max(compactPart, expandedPart)
        if (compactIsMedia && expandedIsMedia && artworkMorph > 0.001 && artworkMorph < 0.999)
            return 1
        return Math.max(compactPart, expandedPart)
    }

    readonly property real originX: (screenWidth - surfaceWidth) / 2
    readonly property real originY: Dimensions.topMargin

    // O conteúdo compacto mantém a largura final. Ele só fica visível quando a
    // cápsula já tem largura suficiente para exibi-lo sem cortar o texto.
    readonly property real widthReveal: Geometry.smoothstep(compactReferenceWidth * 0.91, compactReferenceWidth * 0.985, surfaceWidth)
    readonly property real heightProgress: Geometry.smoothstep(42, Math.max(120, expandedReferenceHeight * 0.62), surfaceHeight)
    readonly property real compactOpacity: widthReveal * (1 - Geometry.smoothstep(34, 78, surfaceHeight))
    // O conteúdo expandido só aparece quando a largura e a altura já oferecem
    // espaço para ele, evitando texto cortado pelas bordas durante a transição.
    readonly property real expandedWidthReveal: Geometry.smoothstep(expandedReferenceWidth * 0.90, expandedReferenceWidth * 0.985, surfaceWidth)
    readonly property real expandedHeightReveal: Geometry.smoothstep(58, Math.max(130, expandedReferenceHeight * 0.58), surfaceHeight)
    readonly property bool leavingExpanded: targetState !== "EXPANDED"
    // No recolhimento, o conteúdo acompanha a largura da superfície com escala
    // uniforme, sem distorção. A opacidade diminui quando a altura deixa de
    // oferecer espaço para o conteúdo.
    readonly property real expandedLeavingWidth: Geometry.smoothstep(expandedReferenceWidth * 0.72, expandedReferenceWidth * 0.94, surfaceWidth)
    readonly property real expandedLeavingHeight: Geometry.smoothstep(48, Math.max(120, expandedReferenceHeight * 0.40), surfaceHeight)
    // Na expansão, o conteúdo entra quando há espaço. No recolhimento, ele
    // acompanha a contração da superfície.
    readonly property real expandedOpacity: leavingExpanded
        ? expandedLeavingWidth * expandedLeavingHeight
        : expandedHeightReveal * expandedWidthReveal
    readonly property real expandedContentScale: leavingExpanded
        ? Math.max(0.72, Math.min(1, surfaceWidth / Math.max(1, expandedReferenceWidth)))
        : 1
    readonly property real expandedStagger: Geometry.smoothstep(70, Math.max(150, expandedReferenceHeight * 0.92), surfaceHeight)

    x: originX
    y: originY
    width: surfaceWidth
    height: surfaceHeight

    Rectangle {
        id: shape
        anchors.fill: parent
        radius: Math.min(surface.surfaceRadius, Math.min(width, height) / 2)
        color: Colors.islandBackground
        border.width: 1
        border.color: {
            if (surface.targetState === "IDLE" && surface.surfaceWidth <= Dimensions.idleSize + 2)
                return Colors.idleBorder
            if (surface.compactFailed)
                return Colors.critical
            return Colors.border
        }
        antialiasing: true
    }

    // Camada de conteúdo recortada pelo contorno arredondado.
    Item {
        id: contentLayer
        anchors.fill: parent
        layer.enabled: true
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: maskShape
        }

        CompactContent {
            id: compactContent
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top
            height: Dimensions.compactHeight
            // Mantém a largura final da cápsula para que o texto não seja comprimido.
            width: surface.compactReferenceWidth
            event: surface.activeEvent
            presentation: surface.presentation
            reducedMotion: surface.reducedMotion
            reveal: surface.compactOpacity
            visible: reveal > 0.005
            scale: 0.97 + 0.03 * reveal
            transformOrigin: Item.Center
        }

        ExpandedContent {
            id: expandedContent
            anchors.horizontalCenter: parent.horizontalCenter
            y: 0
            // A largura final mantém a organização do conteúdo estável durante a expansão.
            width: surface.expandedReferenceWidth
            height: parent.height
            reveal: surface.expandedOpacity
            stagger: surface.expandedStagger
            tall: surface.tallContent
            presentation: surface.presentation
            event: surface.activeEvent
            reducedMotion: surface.reducedMotion
            mediaContext: surface.mediaContext
            activeTab: surface.activeTab
            system: surface.system
            events: surface.events
            pendingEvents: surface.pendingEvents
            pendingTab: surface.pendingTab
            pendingCritical: surface.pendingCritical
            detailEventId: surface.detailEventId
            pendingByTab: surface.pendingByTab
            visible: reveal > 0.005
            scale: (0.985 + 0.015 * reveal) * surface.expandedContentScale
            transformOrigin: Item.Top
        }
        AlbumArtwork {
            id: sharedArtwork
            x: surface.compactArtworkX + (surface.expandedArtworkX - surface.compactArtworkX) * surface.artworkMorph
            y: surface.compactArtworkY + (surface.expandedArtworkY - surface.compactArtworkY) * surface.artworkMorph
            width: surface.artworkSize
            height: surface.artworkSize
            cornerRadius: expandedContent.artworkCornerRadius + (6 - expandedContent.artworkCornerRadius) * (1 - surface.artworkMorph)
            source: surface.artworkSource
            opacity: surface.artworkOpacity
            visible: opacity > 0.005 && (surface.compactIsMedia || surface.expandedIsMedia)
            z: 3
        }
    }

    Rectangle {
        id: maskShape
        anchors.fill: contentLayer
        radius: shape.radius
        color: "black"
        visible: false
        layer.enabled: true
    }

    readonly property alias expandedView: expandedContent
    readonly property string artworkStatus: sharedArtwork.imageStatus
    readonly property real artworkX: sharedArtwork.x
    readonly property real artworkY: sharedArtwork.y
    readonly property real artworkDisplaySize: sharedArtwork.width
    readonly property real artworkDisplayOpacity: sharedArtwork.opacity
    readonly property real visibleRadius: shape.radius

    Accessible.role: Accessible.Pane
    Accessible.name: "RICE Island, estado " + targetState
}

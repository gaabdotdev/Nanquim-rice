import QtQuick
import "IslandGeometry.js" as Geometry

// Dimensões dos estados para a tela atual.
QtObject {
    id: geometry

    property real screenWidth: 1920
    property real screenHeight: 1080
    property real expandedContentHeight: 392
    property real compactDesiredWidth: Geometry.COMPACT_WIDTH

    readonly property real topMargin: Geometry.TOP_MARGIN
    readonly property real bottomMargin: Geometry.BOTTOM_MARGIN
    readonly property real expandedWidth: Geometry.expandedWidth(screenWidth)
    readonly property real compactWidth: Geometry.compactWidth(screenWidth, compactDesiredWidth)
    readonly property real maxExpandedHeight: Geometry.maxExpandedHeight(screenHeight)
    readonly property real expandedHeight: Geometry.expandedHeight(screenHeight, expandedContentHeight)
    readonly property bool expandedScrollable: expandedContentHeight > maxExpandedHeight

    function sizeFor(state) {
        return Geometry.sizeFor(state, screenWidth, screenHeight, expandedContentHeight, compactDesiredWidth)
    }

    function placement(width, height) {
        return Geometry.placement(screenWidth, width, height)
    }

    function hitbox(state, x, y, width, height) {
        return Geometry.hitbox(state, x, y, width, height)
    }
}

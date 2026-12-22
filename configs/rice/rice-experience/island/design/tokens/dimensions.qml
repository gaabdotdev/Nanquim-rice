pragma Singleton
import QtQuick
import "../../core/geometry/IslandGeometry.js" as Geometry

QtObject {
    readonly property real idleSize: Geometry.IDLE_SIZE
    readonly property real compactWidth: Geometry.COMPACT_WIDTH
    readonly property real compactHeight: Geometry.COMPACT_HEIGHT
    readonly property real expandedMaxWidth: Geometry.EXPANDED_MAX_WIDTH
    readonly property real topMargin: Geometry.TOP_MARGIN
    readonly property real bottomMargin: Geometry.BOTTOM_MARGIN
    readonly property real idleRadius: Geometry.IDLE_RADIUS
    readonly property real compactRadius: Geometry.COMPACT_RADIUS
    readonly property real expandedRadius: Geometry.EXPANDED_RADIUS
    readonly property real idleHitbox: Geometry.IDLE_HITBOX

    readonly property real compactPadding: 16
    readonly property real expandedPadding: 16
    readonly property real expandedGap: 12
    readonly property real cardRadius: 10
    readonly property real controlRadius: 8
}

import QtQuick
import "../../../design/tokens"
import "../../../core/navigation/NavigationModel.js" as Navigation

// Navegação por tabs do estado expandido.
// As setas movem a seleção quando o foco está na barra. Ctrl+Tab e
// Ctrl+Shift+Tab alternam as tabs a partir de qualquer controle.
Item {
    id: bar

    property string activeTab: "inicio"
    property var badges: ({})
    property bool reducedMotion: false

    signal tabRequested(string tab)

    implicitHeight: 44

    readonly property var tabs: Navigation.TABS

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Colors.border
    }

    Row {
        id: row
        anchors.fill: parent
        spacing: 4

        Repeater {
            model: bar.tabs

            Item {
                id: tab
                required property var modelData
                required property int index
                readonly property bool current: modelData.id === bar.activeTab
                readonly property int badge: Number(bar.badges[modelData.id] || 0)

                width: (row.width - row.spacing * (bar.tabs.length - 1)) / bar.tabs.length
                height: parent.height
                activeFocusOnTab: current
                focus: true

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.topMargin: 6
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 6
                    radius: 8
                    color: tab.activeFocus ? Colors.selection : (hover.containsMouse ? Colors.islandBackgroundAlt : "transparent")
                    border.width: tab.activeFocus ? 1 : 0
                    border.color: Colors.textSecondary
                }

                Text {
                    anchors.centerIn: parent
                    width: Math.min(implicitWidth, parent.width - 8)
                    text: modelData.label + (tab.badge > 0 ? " · " + tab.badge : "")
                    color: tab.current ? Colors.textPrimary : Colors.textSecondary
                    font.family: Colors.fontFamily
                    font.pixelSize: parent.width < 96 ? 11 : 13
                    font.weight: tab.current ? Font.Medium : Font.Normal
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                }

                Rectangle {
                    visible: tab.current
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    width: Math.min(32, parent.width - 16)
                    height: 2
                    radius: 1
                    color: Colors.textPrimary
                }

                MouseArea {
                    id: hover
                    objectName: "island-control"
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        tab.forceActiveFocus()
                        bar.tabRequested(modelData.id)
                    }
                }

                Keys.onLeftPressed: bar.move(-1)
                Keys.onRightPressed: bar.move(1)
                Keys.onPressed: function (event) {
                    if (event.key === Qt.Key_Home) {
                        bar.tabRequested(bar.tabs[0].id)
                        event.accepted = true
                        Qt.callLater(function () { bar.focusTab(bar.tabs[0].id) })
                    } else if (event.key === Qt.Key_End) {
                        bar.tabRequested(bar.tabs[bar.tabs.length - 1].id)
                        event.accepted = true
                        Qt.callLater(function () { bar.focusTab(bar.tabs[bar.tabs.length - 1].id) })
                    }
                }
                Keys.onReturnPressed: bar.tabRequested(modelData.id)
                Keys.onEnterPressed: bar.tabRequested(modelData.id)
                Keys.onSpacePressed: bar.tabRequested(modelData.id)

                Accessible.role: Accessible.PageTab
                Accessible.name: modelData.label + (tab.badge > 0 ? ", " + tab.badge + " pendente(s)" : "")
                Accessible.checked: current
                Accessible.focusable: true
                Accessible.onPressAction: bar.tabRequested(modelData.id)
            }
        }
    }

    function move(direction) {
        var next = Navigation.nextTab(bar.activeTab, direction)
        bar.tabRequested(next)
        Qt.callLater(function () { bar.focusTab(next) })
    }

    function focusTab(id) {
        var index = Navigation.indexOf(id)
        var item = row.children.length > 0 ? null : null
        for (var i = 0; i < row.children.length; i++) {
            var child = row.children[i]
            if (child && child.modelData && child.modelData.id === id) {
                child.forceActiveFocus()
                return
            }
        }
    }

    Accessible.role: Accessible.PageTabList
    Accessible.name: "Áreas da RICE Island"
}

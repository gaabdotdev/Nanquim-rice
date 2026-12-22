import QtQuick
import "../../../design/tokens"

// Título de seção dentro de uma tab.
Text {
    id: label
    property string status: ""
    text: label.title + (label.status !== "" ? "  ·  " + label.status : "")
    property string title: ""
    color: Colors.textSecondary
    font.family: Colors.fontFamily
    font.pixelSize: 12
    font.weight: Font.Medium
    height: 24
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
}

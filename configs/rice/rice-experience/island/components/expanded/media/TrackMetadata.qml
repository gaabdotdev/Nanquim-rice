import QtQuick
import "../../../design/tokens"

// Nome da faixa e artista, um abaixo do outro.
Column {
    id: metadata

    property string title: ""
    property string artist: ""
    property string statusText: ""

    spacing: 4

    Text {
        width: parent.width
        text: metadata.title !== "" ? metadata.title : "Faixa sem título"
        color: Colors.textPrimary
        font.family: Colors.fontFamily
        font.pixelSize: 18
        font.weight: Font.Medium
        wrapMode: Text.Wrap
        maximumLineCount: 2
        elide: Text.ElideRight
    }

    Text {
        width: parent.width
        text: metadata.artist !== "" ? metadata.artist : "Artista desconhecido"
        color: Colors.textSecondary
        font.family: Colors.fontFamily
        font.pixelSize: 13
        elide: Text.ElideRight
        maximumLineCount: 1
    }

    Text {
        visible: metadata.statusText !== ""
        width: parent.width
        text: metadata.statusText
        color: Colors.textMuted
        font.family: Colors.fontFamily
        font.pixelSize: 11
        elide: Text.ElideRight
        maximumLineCount: 1
    }

    Accessible.role: Accessible.StaticText
    Accessible.name: title + (artist ? ", " + artist : "") + (statusText ? ". " + statusText : "")
}

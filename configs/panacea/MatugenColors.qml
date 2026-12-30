import QtQuick

// Os painéis do GAAB-sRICE leem nomes de cor do Matugen. Aqui esses nomes
// apontam para a paleta do tema ativo do Panacea, definida em EdgePalette.
Item {
    id: colors
    visible: false

    EdgePalette { id: p }

    readonly property color base: p.base
    readonly property color mantle: p.mantle
    readonly property color crust: p.crust
    readonly property color text: p.text
    readonly property color subtext0: p.subtext0
    readonly property color subtext1: p.subtext1
    readonly property color surface0: p.surface0
    readonly property color surface1: p.surface1
    readonly property color surface2: p.surface2
    readonly property color overlay0: p.overlay0
    readonly property color overlay1: Qt.rgba(p.text.r, p.text.g, p.text.b, 0.5)
    readonly property color overlay2: Qt.rgba(p.text.r, p.text.g, p.text.b, 0.65)
    readonly property color blue: p.blue
    readonly property color sapphire: p.sapphire
    readonly property color peach: p.peach
    readonly property color green: p.green
    readonly property color red: p.red
    readonly property color mauve: p.mauve
    readonly property color pink: p.pink
    readonly property color yellow: p.yellow
    readonly property color maroon: p.maroon
    readonly property color teal: p.teal
    readonly property bool nothing: p.nothing
    readonly property string fontFamily: p.fontFamily
    readonly property bool reduceMotion: p.reduceMotion
}

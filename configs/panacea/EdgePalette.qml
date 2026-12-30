import QtQuick
import Quickshell
import Quickshell.Io
import "Themes.js" as Themes

// Paleta do menu das extremidades, tirada do tema ativo do Panacea.
// Os módulos vindos do GAAB-sRICE leem os nomes de cor do Matugen
// (base, text, mauve...). Aqui esses nomes recebem as cores do Panacea:
// fundo preto, texto claro e o acento do tema. No tema Nothing o acento é
// branco, e o vermelho fica reservado para ações de atenção.
Item {
    id: palette
    visible: false

    property string themeId: "nothing"
    property color customFg: "#ffffff"
    property color customOn: "#3b82f6"
    property real mutedAlpha: 0.45
    property string fontFamily: "JetBrainsMono Nerd Font"
    property bool reduceMotion: false

    readonly property var theme: Themes.of(palette.themeId)
    readonly property bool customTheme: palette.themeId === "default"
    readonly property bool nothing: palette.themeId === "nothing"

    readonly property color base: palette.theme.bg
    readonly property color mantle: palette.theme.bg
    readonly property color crust: palette.theme.bg
    readonly property color text: palette.customTheme ? palette.customFg : palette.theme.fg
    readonly property color subtext0: Qt.rgba(palette.text.r, palette.text.g, palette.text.b, palette.mutedAlpha)
    readonly property color subtext1: Qt.rgba(palette.text.r, palette.text.g, palette.text.b, 0.65)

    // Superfícies dos cartões e botões, no mesmo tom translúcido usado
    // pelos cartões do menu SYSTEM do Panacea, composto sobre o preto.
    readonly property color surface0: Qt.tint(palette.base, Qt.rgba(palette.text.r, palette.text.g, palette.text.b, 0.06))
    readonly property color surface1: Qt.tint(palette.base, Qt.rgba(palette.text.r, palette.text.g, palette.text.b, 0.12))
    readonly property color surface2: Qt.tint(palette.base, Qt.rgba(palette.text.r, palette.text.g, palette.text.b, 0.18))
    readonly property color overlay0: Qt.rgba(palette.text.r, palette.text.g, palette.text.b, 0.35)

    readonly property color mauve: palette.customTheme ? palette.customOn : palette.theme.on
    readonly property color blue: palette.mauve
    readonly property color sapphire: palette.mauve
    readonly property color green: palette.text
    readonly property color peach: palette.subtext1
    readonly property color yellow: palette.text
    readonly property color red: palette.theme.crit
    readonly property color pink: palette.mauve
    readonly property color teal: palette.text
    readonly property color maroon: palette.theme.crit

    // Texto sobre o acento preenchido.
    readonly property color onAccent: (0.2126 * palette.mauve.r + 0.7152 * palette.mauve.g + 0.0722 * palette.mauve.b) > 0.6
                                      ? palette.base : "#ffffff"

    FileView {
        id: settingsFile
        path: Quickshell.env("HOME") + "/.config/panacea/settings.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: apply(text())
        onLoadFailed: {}

        function apply(raw) {
            try {
                var data = JSON.parse(raw)
                if (data.themeId !== undefined) palette.themeId = String(data.themeId)
                if (data.colFg !== undefined) palette.customFg = data.colFg
                if (data.colOn !== undefined) palette.customOn = data.colOn
                if (data.mutedAlpha !== undefined) palette.mutedAlpha = Number(data.mutedAlpha)
                if (data.fontFam !== undefined && String(data.fontFam).length > 0) palette.fontFamily = String(data.fontFam)
                if (data.reduceMotion !== undefined) palette.reduceMotion = !!data.reduceMotion
            } catch (e) {}
        }
    }
}

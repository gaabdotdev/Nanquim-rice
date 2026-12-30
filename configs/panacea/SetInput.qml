import QtQuick
import QtQuick.Layouts

// Мышь. Скоростью указателя и разгоном распоряжается libinput через
// компоновщик, а не оболочка, — поэтому здесь только две ручки, зато те
// самые, за которыми обычно лезут в конфиг руками.
//
// Клавиатура сюда не входит намеренно: раскладки и повтор живут в системных
// настройках Hyprland, а сочетания — в своём окне по Super+/.
ColumnLayout {
    id: page

    property var sys

    Layout.fillWidth: true
    spacing: 12

    SetCard {
        sys: page.sys

        SetLabel { sys: page.sys; text: page.sys.tr("Указатель") }

        // Шкала libinput: -1 — самая медленная, 0 — как есть, 1 — самая
        // быстрая. Это сдвиг кривой, а не умножение, поэтому шаг мелкий и
        // ноль подписан отдельно — на него возвращаются чаще всего.
        SetSlider {
            sys: page.sys
            label: page.sys.tr("Скорость указателя")
            from: -1; to: 1; step: 0.05
            decimals: 2
            value: page.sys.cfg.mouseSens
            onMoved: v => { page.sys.cfg.mouseSens = v; page.sys.applyInput(); }
        }

        Text {
            Layout.fillWidth: true
            text: page.sys.tr("0 — скорость как её отдаёт мышь. Влево медленнее, вправо быстрее.")
            color: page.sys.colMuted
            wrapMode: Text.WordWrap
            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 4 }
        }

        SetToggle {
            sys: page.sys
            label: page.sys.tr("Прямой ввод")
            sub: page.sys.tr("Без разгона: одно и то же движение по столу всегда даёт одно и то же расстояние по экрану. То, ради чего в играх выключают повышенную точность указателя.")
            on: page.sys.cfg.mouseRaw
            onToggled: v => { page.sys.cfg.mouseRaw = v; page.sys.applyInput(); }
        }
    }

    SetCard {
        sys: page.sys

        SetLabel { sys: page.sys; text: "Keyboard" }

        Text {
            Layout.fillWidth: true
            text: "Empty layout leaves the current Hyprland keyboard untouched. Apply writes kb_layout through hyprctl eval."
            color: page.sys.colMuted
            wrapMode: Text.WordWrap
            font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 4 }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: [
                    { label: "BR", layouts: "br", variants: "abnt2" },
                    { label: "BR US", layouts: "br,us", variants: "abnt2," },
                    { label: "US", layouts: "us", variants: "" }
                ]
                delegate: SetButton {
                    required property var modelData
                    sys: page.sys
                    text: modelData.label
                    onClicked: {
                        page.sys.cfg.keyboardLayouts = modelData.layouts
                        page.sys.cfg.keyboardVariants = modelData.variants
                        page.sys.cfg.keyboardOptions = page.sys.cfg.keyboardOptions || "grp:alt_shift_toggle"
                        page.sys.applyKeyboard()
                    }
                }
            }
        }

        SetLabel { sys: page.sys; text: "Layout" }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            radius: 10
            color: Qt.rgba(1, 1, 1, 0.06)
            border.width: 1
            border.color: layIn.activeFocus ? page.sys.colOn : Qt.rgba(1, 1, 1, 0.08)
            TextInput {
                id: layIn
                anchors.fill: parent
                anchors.margins: 8
                verticalAlignment: TextInput.AlignVCenter
                text: page.sys.cfg.keyboardLayouts
                color: page.sys.colFg
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
                onTextEdited: page.sys.cfg.keyboardLayouts = text
            }
        }

        SetLabel { sys: page.sys; text: "Variant" }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            radius: 10
            color: Qt.rgba(1, 1, 1, 0.06)
            border.width: 1
            border.color: varIn.activeFocus ? page.sys.colOn : Qt.rgba(1, 1, 1, 0.08)
            TextInput {
                id: varIn
                anchors.fill: parent
                anchors.margins: 8
                verticalAlignment: TextInput.AlignVCenter
                text: page.sys.cfg.keyboardVariants
                color: page.sys.colFg
                font { family: page.sys.fontBody; pixelSize: page.sys.fontSize - 2 }
                onTextEdited: page.sys.cfg.keyboardVariants = text
            }
        }

        SetButton {
            sys: page.sys
            text: "Apply keyboard"
            onClicked: page.sys.applyKeyboard()
        }
    }

    SetCard {
        sys: page.sys

        SetLabel { sys: page.sys; text: page.sys.tr("Сброс") }

        SetButton {
            sys: page.sys
            text: page.sys.tr("Вернуть заводские")
            onClicked: {
                page.sys.cfg.mouseSens = 0;
                page.sys.cfg.mouseRaw = false;
                page.sys.applyInput();
            }
        }
    }
}

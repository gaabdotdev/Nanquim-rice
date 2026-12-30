import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

// Calculator, units and currency. Same card language as Homelab / SysLoad.
FocusScope {
    id: view
    property var sys

    implicitHeight: col.implicitHeight
    focus: true

    property string tab: "calc"
    property string expr: ""
    property string result: "0"
    property string history: ""
    property string status: ""
    property string unitKind: "length"
    property string unitFrom: "km"
    property string unitTo: "m"
    property string unitValue: "1"
    property string unitResult: ""
    property string fxAmount: "1"
    property string fxFrom: "USD"
    property string fxTo: "BRL"
    property string fxResult: ""

    readonly property string script: sys ? (sys.scriptDir + "/calc.py") : ""

    function goBack() { view.sys.page = "main"; return true }
    Keys.onEscapePressed: view.goBack()

    function press(ch) {
        if (ch === "C") { view.expr = ""; view.result = "0"; return }
        if (ch === "⌫") { view.expr = view.expr.slice(0, -1); return }
        if (ch === "=") { view.evaluate(); return }
        view.expr += ch
    }

    function evaluate() {
        if (!view.expr.length) return
        pEval.command = ["python3", view.script, "eval", view.expr]
        pEval.running = false
        pEval.running = true
    }

    Process {
        id: pEval
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    if (data.ok) {
                        view.history = view.expr
                        view.result = String(data.result)
                        view.status = ""
                    } else {
                        view.status = data.error || "error"
                    }
                } catch (e) {
                    view.status = "calc failed"
                }
            }
        }
    }

    Process {
        id: pUnit
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    view.unitResult = data.ok ? String(data.result) : (data.error || "error")
                } catch (e) { view.unitResult = "convert failed" }
            }
        }
    }

    Process {
        id: pFx
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var data = JSON.parse(text)
                    if (data.ok) {
                        view.fxResult = String(data.result) + (data.stale ? "  ·  cached" : "")
                    } else {
                        view.fxResult = data.error || "rates unavailable"
                    }
                } catch (e) { view.fxResult = "rates unavailable" }
            }
        }
    }

    component TabBtn: Rectangle {
        property string idName: ""
        property string label: ""
        height: 24; radius: 8
        width: lab.implicitWidth + 14
        color: view.tab === idName ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.04)
        Text {
            id: lab
            anchors.centerIn: parent
            text: label
            color: view.tab === idName ? view.sys.colFg : view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: view.tab = idName
        }
    }

    component KeyBtn: Rectangle {
        property string label: ""
        Layout.fillWidth: true
        Layout.preferredHeight: 36
        radius: 10
        color: keyMa.containsMouse ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.05)
        border.color: view.sys.colLine
        border.width: 1
        Text {
            anchors.centerIn: parent
            text: label
            color: view.sys.colFg
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 1 }
        }
        MouseArea {
            id: keyMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: view.press(label)
        }
    }

    ColumnLayout {
        id: col
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Text {
                text: "CALC"
                color: view.sys.colMuted
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4; bold: true; letterSpacing: 1 }
            }
            Item { Layout.fillWidth: true }
            TabBtn { idName: "calc"; label: "MATH" }
            TabBtn { idName: "units"; label: "UNITS" }
            TabBtn { idName: "fx"; label: "FX" }
        }

        ColumnLayout {
            visible: view.tab === "calc"
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 72
                radius: 14
                color: Qt.rgba(1, 1, 1, 0.04)
                border.color: view.sys.colLine
                border.width: 1
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    Text {
                        Layout.fillWidth: true
                        text: view.history.length ? view.history : " "
                        color: view.sys.colMuted
                        horizontalAlignment: Text.AlignRight
                        elide: Text.ElideLeft
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                    }
                    TextInput {
                        Layout.fillWidth: true
                        text: view.expr
                        color: view.sys.colFg
                        horizontalAlignment: TextInput.AlignRight
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize + 2 }
                        onTextEdited: view.expr = text
                        onAccepted: view.evaluate()
                    }
                    Text {
                        Layout.fillWidth: true
                        text: view.status.length ? view.status : view.result
                        color: view.status.length ? view.sys.colCrit : view.sys.colOn
                        horizontalAlignment: Text.AlignRight
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize; bold: true }
                    }
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 4
                rowSpacing: 6
                columnSpacing: 6
                Repeater {
                    model: ["C", "⌫", "%", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "^", "="]
                    KeyBtn { label: modelData }
                }
            }
        }

        ColumnLayout {
            visible: view.tab === "units"
            Layout.fillWidth: true
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: [
                        { id: "length", label: "LENGTH" },
                        { id: "mass", label: "MASS" },
                        { id: "temp", label: "TEMP" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        height: 24; radius: 8
                        width: kindLbl.implicitWidth + 14
                        color: view.unitKind === modelData.id ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.04)
                        Text {
                            id: kindLbl
                            anchors.centerIn: parent
                            text: modelData.label
                            color: view.unitKind === modelData.id ? view.sys.colFg : view.sys.colMuted
                            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                view.unitKind = modelData.id
                                if (modelData.id === "temp") { view.unitFrom = "c"; view.unitTo = "f" }
                                else if (modelData.id === "mass") { view.unitFrom = "kg"; view.unitTo = "lb" }
                                else { view.unitFrom = "km"; view.unitTo = "m" }
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: ["unitValue", "unitFrom", "unitTo"]
                    delegate: Rectangle {
                        required property string modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 34
                        radius: 10
                        color: Qt.rgba(1, 1, 1, 0.06)
                        border.color: view.sys.colLine
                        border.width: 1
                        TextInput {
                            anchors.fill: parent
                            anchors.margins: 8
                            verticalAlignment: TextInput.AlignVCenter
                            text: modelData === "unitValue" ? view.unitValue : (modelData === "unitFrom" ? view.unitFrom : view.unitTo)
                            color: view.sys.colFg
                            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
                            onTextEdited: {
                                if (modelData === "unitValue") view.unitValue = text
                                else if (modelData === "unitFrom") view.unitFrom = text
                                else view.unitTo = text
                            }
                        }
                    }
                }
            }
            Rectangle {
                Layout.preferredHeight: 32
                Layout.preferredWidth: 88
                radius: 10
                color: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.22)
                Text { anchors.centerIn: parent; text: "CONVERT"; color: view.sys.colFg; font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 } }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        pUnit.command = ["python3", view.script, "convert", view.unitKind, view.unitValue, view.unitFrom, view.unitTo]
                        pUnit.running = false
                        pUnit.running = true
                    }
                }
            }
            Text {
                text: view.unitResult
                color: view.sys.colOn
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize }
            }
            Text {
                text: "length: m km cm mm mi ft in    mass: kg g lb oz    temp: c f k"
                color: view.sys.colMuted
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
            }
        }

        ColumnLayout {
            visible: view.tab === "fx"
            Layout.fillWidth: true
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: ["fxAmount", "fxFrom", "fxTo"]
                    delegate: Rectangle {
                        required property string modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 34
                        radius: 10
                        color: Qt.rgba(1, 1, 1, 0.06)
                        border.color: view.sys.colLine
                        border.width: 1
                        TextInput {
                            anchors.fill: parent
                            anchors.margins: 8
                            verticalAlignment: TextInput.AlignVCenter
                            text: modelData === "fxAmount" ? view.fxAmount : (modelData === "fxFrom" ? view.fxFrom : view.fxTo)
                            color: view.sys.colFg
                            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
                            onTextEdited: {
                                if (modelData === "fxAmount") view.fxAmount = text
                                else if (modelData === "fxFrom") view.fxFrom = text
                                else view.fxTo = text
                            }
                        }
                    }
                }
            }
            Rectangle {
                Layout.preferredHeight: 32
                Layout.preferredWidth: 88
                radius: 10
                color: Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.22)
                Text { anchors.centerIn: parent; text: "CONVERT"; color: view.sys.colFg; font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 } }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        pFx.command = ["python3", view.script, "fx", view.fxAmount, view.fxFrom, view.fxTo]
                        pFx.running = false
                        pFx.running = true
                    }
                }
            }
            Text {
                Layout.fillWidth: true
                text: view.fxResult
                color: view.sys.colOn
                wrapMode: Text.WordWrap
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize }
            }
            Text {
                Layout.fillWidth: true
                text: "Rates come from open.er-api.com and stay cached for 6 hours. A stale cache is labeled."
                color: view.sys.colMuted
                wrapMode: Text.WordWrap
                font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
            }
        }
    }
}

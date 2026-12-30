import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import Quickshell
import Quickshell.Io

// Выбор обоев во весь экран: карусель, где выбранные обои стоят по центру,
// а соседние уходят по бокам вглубь. Раньше это был узкий список под пилюлей
// — картинку в нём было почти не видно, а выбирают обои всё-таки глазами.
//
// Ход каруселью считается в дробных «позициях» (pos): каждая карточка знает
// своё расстояние до центра и по нему сама решает, насколько уменьшиться,
// побледнеть и сдвинуть картинку внутри рамки. Последнее и даёт параллакс:
// рамка едет быстрее, чем её содержимое.
Item {
    id: view
    property var sys

    // дробная позиция карусели; целевая — target, между ними анимация
    property real pos: 0
    property int  target: 0
    Behavior on pos {
        NumberAnimation { duration: 420; easing.type: Easing.OutQuint }
    }
    onTargetChanged: view.pos = view.target

    property string applying: ""
    // обои, которые сейчас разлетаются во весь экран после выбора
    property string flying: ""
    // Миниатюра выбранных обоев: она уже декодирована, поэтому разворот
    // начинается с картинки, а не с чёрного прямоугольника.
    property string flyingThumb: ""
    // Листал ли человек сам. Пока нет — держим фокус на текущих обоях, даже
    // если список успел обновиться: открывая меню, ищут именно то, что стоит.
    property bool userScrolled: false

    // Вкладка: "still" — обычные обои, "live" — видео. Модель, скрипт и
    // подписи меняются вместе с ней, карусель остаётся той же.
    property string mode: "still"

    // Gerenciador de wallpapers do GAAB-sRICE: biblioteca local, filtros por
    // cor, vídeos, busca online e escolha de monitores. A apresentação segue
    // a carrossel e os controles arredondados do Panacea.
    readonly property string managerScript: view.sys.scriptDir + "/wallpaper_manager.sh"
    property var localRows: []
    property var searchRows: []
    property bool localReady: false
    property bool searchReady: false
    property string currentFilter: "All"
    property bool hasSearched: false
    property bool searchPaused: false
    property string searchStatus: "idle"
    property bool downloading: false
    property string statusMessage: ""
    property var monitors: []
    property bool monitorSelectorOpen: false
    property int prepTicks: 0

    readonly property var filterData: [
        { name: "All", hex: "", label: "All" },
        { name: "Video", hex: "", label: "Video" },
        { name: "Red", hex: "#FF4500", label: "" },
        { name: "Orange", hex: "#FFA500", label: "" },
        { name: "Yellow", hex: "#FFD700", label: "" },
        { name: "Green", hex: "#32CD32", label: "" },
        { name: "Blue", hex: "#1E90FF", label: "" },
        { name: "Purple", hex: "#8A2BE2", label: "" },
        { name: "Pink", hex: "#FF69B4", label: "" },
        { name: "Monochrome", hex: "#A9A9A9", label: "" },
        { name: "Search", hex: "", label: "Search" }
    ]

    readonly property bool searchMode: view.currentFilter === "Search"
    // Накопитель колеса: мышь и тачпад сыплют десятками мелких событий, и по
    // одной карточке на каждое лента пролетала мимо. Шагаем, только когда
    // накопилось на щелчок (120 единиц), и не чаще одного шага за паузу.
    property real wheelAcc: 0
    readonly property bool live: view.mode === "live"
    // Открыто ли меню. Отдельным свойством, а не прямо sys.wallsOpen: пока
    // выбранные обои вставляются, меню уже «закрыто» для анимаций, но окно
    // ещё живёт — иначе оно мигало обратно перед исчезновением.
    readonly property bool open: view.sys.wallsOpen && view.applying.length === 0

    readonly property int cardW: Math.round(Math.min(width * 0.44, 760))
    readonly property int cardH: Math.round(cardW * 9 / 16)
    // шаг между карточками: меньше ширины, поэтому соседи заглядывают из-за краёв
    readonly property real step: cardW * 0.62

    ListModel { id: walls }

    focus: true
    Component.onCompleted: {
        reload(); jumpToActive(); forceActiveFocus(); warmDelay.restart();
        pLocalList.running = true;
        pSearchList.running = true;
        pMonitors.running = true;
        pPrep.running = true;
        prepPoll.restart();
    }

    Keys.onEscapePressed: {
        if (view.searchMode) {
            view.setFilter("All");
        } else {
            view.sys.closeWalls();
        }
    }
    Keys.onLeftPressed:   { if (!searchInput.activeFocus) view.move(-1); }
    Keys.onRightPressed:  { if (!searchInput.activeFocus) view.move(1); }
    Keys.onUpPressed:     { if (!searchInput.activeFocus) view.move(-1); }
    Keys.onDownPressed:   { if (!searchInput.activeFocus) view.move(1); }
    Keys.onReturnPressed: { if (!searchInput.activeFocus) view.activate(); }
    Keys.onEnterPressed:  { if (!searchInput.activeFocus) view.activate(); }
    Keys.onSpacePressed:  { if (!searchInput.activeFocus) view.activate(); }
    Keys.onPressed: event => {
        if (searchInput.activeFocus) return;
        if (event.key === Qt.Key_Home) { view.target = 0; event.accepted = true; }
        else if (event.key === Qt.Key_End) {
            view.target = Math.max(0, walls.count - 1); event.accepted = true;
        } else if (event.key === Qt.Key_Tab) {
            view.cycleFilter(1); event.accepted = true;
        } else if (event.key === Qt.Key_Backtab) {
            view.cycleFilter(-1); event.accepted = true;
        }
    }

    function move(d) {
        if (walls.count === 0) return;
        view.userScrolled = true;
        view.target = Math.max(0, Math.min(walls.count - 1, view.target + d));
    }
    function activate() {
        if (view.target < 0 || view.target >= walls.count) return;
        var w = walls.get(view.target);
        if (w.wActive) { view.sys.closeWalls(); return; }
        if (view.selectedOutputs() === "none") {
            view.statusMessage = "Select at least one monitor";
            return;
        }
        view.flyingThumb = w.wThumb;
        view.apply(w.wPath, w.wOrigin, w.wFile, w.wKind);
    }

    function matchesFilter(row) {
        if (view.currentFilter === "Search") return true;
        if (view.currentFilter === "Video") return row.wKind === "video";
        if (view.mode === "live" && view.currentFilter === "All")
            return row.wKind === "video";
        if (row.wKind === "video") return false;
        if (view.currentFilter === "All") return true;
        return (row.wColor || "Monochrome") === view.currentFilter;
    }

    function setFilter(name) {
        view.currentFilter = name;
        if (name === "Video") view.mode = "live";
        else if (name !== "Search" && view.mode === "live") view.mode = "still";
        view.userScrolled = false;
        view.reload();
        view.jumpToActive();
        if (name === "Search")
            Qt.callLater(function() { searchInput.forceActiveFocus(); });
        else
            view.forceActiveFocus();
    }

    function cycleFilter(direction) {
        var idx = 0;
        for (var i = 0; i < view.filterData.length; i++) {
            if (view.filterData[i].name === view.currentFilter) { idx = i; break; }
        }
        var next = (idx + direction + view.filterData.length) % view.filterData.length;
        view.setFilter(view.filterData[next].name);
    }

    function selectedOutputs() {
        if (view.monitors.length <= 1) return "all";
        var selected = [];
        for (var i = 0; i < view.monitors.length; i++) {
            if (view.monitors[i].selected) selected.push(view.monitors[i].name);
        }
        if (selected.length === 0) return "none";
        if (selected.length === view.monitors.length) return "all";
        return selected.join(",");
    }

    function toggleMonitor(index) {
        var item = view.monitors[index];
        var selectedCount = 0;
        for (var i = 0; i < view.monitors.length; i++)
            if (view.monitors[i].selected) selectedCount++;
        // O GAAB-sRICE não deixa a seleção ficar vazia quando só há um ativo:
        // clicar no único selecionado mantém esse monitor.
        if (item.selected && selectedCount === 1) return;
        var next = view.monitors.slice();
        next[index] = { name: item.name, selected: !item.selected };
        view.monitors = next;
    }

    function startOnlineSearch() {
        var query = searchInput.text.trim();
        if (query.length === 0) return;
        view.hasSearched = true;
        view.searchPaused = false;
        view.searchStatus = "running";
        view.searchRows = [];
        view.statusMessage = "";
        view.userScrolled = false;
        view.reload();
        pSearchStart.command = ["bash", view.managerScript, "search", query];
        pSearchStart.running = true;
        searchInput.focus = false;
        view.forceActiveFocus();
        searchPoll.restart();
    }

    function refreshManager() {
        pLocalList.running = false;
        pLocalList.running = true;
        if (view.searchMode) {
            pSearchList.running = false;
            pSearchList.running = true;
        }
        pSearchStatus.running = false;
        pSearchStatus.running = true;
    }

    // Обновление модели на месте: совпавшие строки только правим, лишние
    // убираем с конца. Карточки не пересоздаются, поэтому картинки не мигают
    // и не грузятся заново, а прокрутка не сбрасывается на первые обои.
    function applyRows(rows, act) {
        var first = walls.count === 0;
        for (var i = 0; i < rows.length; i++) {
            if (i < walls.count) walls.set(i, rows[i]);
            else                 walls.append(rows[i]);
        }
        while (walls.count > rows.length) walls.remove(walls.count - 1);
        // Пока не листали — стоим на текущих обоях. Список обновляется и на
        // открытии, и после прогрева миниатюр, и раньше фокус после этого
        // уезжал в непонятное место.
        if ((first || !view.userScrolled) && act >= 0) {
            view.target = act;
            view.pos = act;
        } else if (view.target >= walls.count) {
            view.target = Math.max(0, walls.count - 1);
        }
    }

    // Список читает корень (sys.wallList / sys.liveList) — здесь только
    // раскладываем его в модель. Открытие поэтому мгновенное: данные уже есть.
    //
    // Режим можно передать явно. Это важно при переключении вкладки: внутри
    // обработчика onModeChanged привязка live ещё отдаёт ПРЕЖНЕЕ значение, и
    // список брался от старой вкладки — картинки на «живых» и наоборот.
    function reload(liveOverride) {
        var source = view.searchMode ? view.searchRows : view.localRows;
        var rows = [];
        for (var i = 0; i < source.length; i++) {
            if (view.matchesFilter(source[i])) rows.push(source[i]);
        }
        var act = -1;
        for (var j = 0; j < rows.length; j++) if (rows[j].wActive) act = j;
        view.applyRows(rows, act);
    }

    Process {
        id: pLocalList
        command: ["bash", view.managerScript, "list"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    view.localRows = JSON.parse(text);
                    view.localReady = true;
                    if (!view.searchMode) view.reload();
                } catch (e) {
                    console.warn("wallpaper manager list:", e);
                }
            }
        }
    }
    Process {
        id: pSearchList
        command: ["bash", view.managerScript, "search-list"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    view.searchRows = JSON.parse(text);
                    view.searchReady = true;
                    if (view.searchMode) view.reload();
                } catch (e) {
                    console.warn("wallpaper manager search list:", e);
                }
            }
        }
    }
    Process {
        id: pSearchStatus
        command: ["bash", view.managerScript, "search-status"]
        stdout: StdioCollector {
            onStreamFinished: {
                view.searchStatus = text.trim() || "idle";
                if (view.searchStatus !== "running" && view.searchStatus !== "paused")
                    searchPoll.stop();
            }
        }
    }
    Process {
        id: pSearchStart
    }
    Process {
        id: pSearchControl
    }
    Process {
        id: pPrep
        command: ["bash", view.managerScript, "prep"]
    }
    Process {
        id: pMonitors
        command: ["bash", view.managerScript, "monitors"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var names = JSON.parse(text);
                    var list = [];
                    for (var i = 0; i < names.length; i++)
                        list.push({ name: names[i], selected: true });
                    view.monitors = list;
                } catch (e) {
                    view.monitors = [];
                }
            }
        }
    }
    Timer {
        id: searchPoll
        interval: 1000
        repeat: true
        onTriggered: {
            if (view.searchMode) {
                pSearchList.running = false;
                pSearchList.running = true;
            }
            pSearchStatus.running = false;
            pSearchStatus.running = true;
        }
    }
    Timer {
        id: prepPoll
        interval: 1500
        repeat: true
        onTriggered: {
            view.prepTicks++;
            view.refreshManager();
            if (view.prepTicks >= 12 || !view.sys.wallsOpen) prepPoll.stop();
        }
    }

    onModeChanged: {
        var isLive = view.mode === "live";
        if (isLive && view.currentFilter !== "Search" && view.currentFilter !== "Video")
            view.currentFilter = "Video";
        if (!isLive && view.currentFilter === "Video")
            view.currentFilter = "All";
        view.userScrolled = false;
        view.reload(isLive);
        view.jumpToActive();
        if (isLive) liveWarmDelay.restart();
    }

    // Прогрев миниатюр для новых обоев — уже после того, как карусель
    // открылась и что-то показала. Когда закончит, перечитываем список: те
    // карточки, что грузились из исходников, переедут на миниатюры.
    Process {
        id: pWarm
        command: ["sh", "-c", view.sys.scriptDir + "/themes.sh warm"]
        // Пока идёт прогрев, подхватываем уже готовые миниатюры: ждать все
        // три сотни ffmpeg до первого обновления — это минуты.
        onRunningChanged: {
            if (running) warmPoll.restart();
            else { warmPoll.stop(); view.sys.refreshWalls(); }
        }
    }
    Timer {
        id: warmPoll
        interval: 2500
        repeat: true
        onTriggered: if (view.sys.wallsOpen) view.sys.refreshWalls();
                     else pWarm.running = false;
    }
    Timer {
        id: warmDelay
        interval: 900
        onTriggered: pWarm.running = true
    }

    // Постеры для видео: кадр из середины каждого. Тоже после открытия —
    // вытаскивать кадры из десятка файлов синхронно значит ждать.
    Process {
        id: pLiveWarm
        command: ["bash", Quickshell.env("HOME")
                          + "/.config/hypr/scripts/live_wallpaper.sh", "warm"]
        onRunningChanged: if (!running) view.sys.refreshLiveWalls()
    }
    Timer {
        id: liveWarmDelay
        interval: 700
        onTriggered: pLiveWarm.running = true
    }

    Process {
        id: pSet
        // O resultado é tratado em onExited, quando o código de saída já existe.
        // O «applying» fica ativo até o fechamento para o menu não reaparecer
        // por um quadro antes de sumir.
        onExited: code => {
            applyWatchdog.stop();
            view.sys.endThemeFade();
            view.downloading = false;
            if (code !== 0) {
                view.applying = "";
                view.flying = "";
                view.flyingThumb = "";
                view.statusMessage = "Could not apply this wallpaper";
                view.refreshManager();
                return;
            }
            view.statusMessage = "";
            view.refreshManager();
            view.sys.refreshWalls();
            closeAfter.restart();
        }
    }
    Timer {
        id: closeAfter
        // ждём, пока карточка докатится до кромок: закрыть раньше — и виден
        // скачок, окно исчезает посреди движения
        interval: 560
        onTriggered: view.sys.closeWalls()
    }
    // Se switch_theme/ffmpeg/hyprpaper travar, não deixar scrim Overlay eterno
    Timer {
        id: applyWatchdog
        interval: view.downloading ? 75000 : 8000
        repeat: false
        onTriggered: {
            view.sys.endThemeFade();
            view.sys.closeWalls();
            view.applying = "";
            view.flying = "";
            view.flyingThumb = "";
            view.downloading = false;
        }
    }
    // На каждое открытие встаём на текущие обои: возвращаться к тому месту,
    // где листали в прошлый раз, незачем — глазами ищут «а что стоит сейчас».
    // Состояние применения сбрасываем только когда окна уже не видно.
    Connections {
        target: view.sys
        function onWallsOpenChanged() {
            if (view.sys.wallsOpen) {
                view.userScrolled = false;
                view.jumpToActive();
                view.refreshManager();
                pMonitors.running = true;
                pPrep.running = true;
                view.prepTicks = 0;
                prepPoll.restart();
                if (view.searchPaused || view.hasSearched) {
                    view.searchPaused = true;
                    pSearchControl.command = ["bash", view.managerScript, "search-control", "pause"];
                    pSearchControl.running = true;
                }
            } else {
                resetAfterClose.restart();
                if (view.hasSearched) {
                    view.searchPaused = true;
                    pSearchControl.command = ["bash", view.managerScript, "search-control", "pause"];
                    pSearchControl.running = true;
                    searchPoll.stop();
                }
            }
        }
    }
    function jumpToActive() {
        for (var i = 0; i < walls.count; i++) {
            if (walls.get(i).wActive) { view.target = i; view.pos = i; return; }
        }
    }
    Timer {
        id: resetAfterClose
        interval: 400
        onTriggered: { view.applying = ""; view.flying = ""; view.flyingThumb = ""; }
    }

    // Применяем по полному пути, а не по имени: в подкаталогах обоев имена
    // повторяются, и по имени можно было поставить не ту картинку.
    function apply(path, origin, file, kind) {
        view.applying = path;
        view.flying = path;
        view.downloading = origin === "search";
        // снимок нынешних обоев ДО скрипта: после него на диске уже новый путь
        view.sys.startThemeFade();
        applyWatchdog.restart();
        var outputs = view.selectedOutputs();
        if (origin === "search") {
            view.statusMessage = "Downloading wallpaper...";
            pSet.command = ["bash", view.managerScript, "apply-search", file, outputs];
        } else {
            pSet.command = ["bash", view.managerScript, "apply", path, outputs];
        }
        pSet.running = true;
    }

    // имя в читаемом виде: dark_mountains -> Dark mountains
    function pretty(n) {
        var s = String(n).replace(/_/g, " ");
        return s.charAt(0).toUpperCase() + s.slice(1);
    }

    // Превращение острова в меню: подложка начинает ровно там, где висит
    // пилюля (она на это время спрятана), и растягивается до кромок. Поэтому
    // меню читается как развернувшийся остров, а не как отдельное окно.
    Rectangle {
        id: morph
        color: view.sys.colBg
        z: -1
        x:      view.open ? 0 : view.sys.pillRectX
        y:      view.open ? 0 : view.sys.pillRectY
        width:  view.open ? view.width  : Math.max(8, view.sys.pillRectW)
        height: view.open ? view.height : Math.max(8, view.sys.pillRectH)
        radius: view.open ? 0 : Math.min(width, height) / 2
        opacity: view.open ? 0.30 : 0.96
        visible: view.sys.wallsOpen

        Behavior on x      { NumberAnimation { duration: view.sys.animMs; easing.type: Easing.OutQuint } }
        Behavior on y      { NumberAnimation { duration: view.sys.animMs; easing.type: Easing.OutQuint } }
        Behavior on width  { NumberAnimation { duration: view.sys.animMs; easing.type: Easing.OutQuint } }
        Behavior on height { NumberAnimation { duration: view.sys.animMs; easing.type: Easing.OutQuint } }
        Behavior on radius { NumberAnimation { duration: view.sys.animMs; easing.type: Easing.OutQuint } }
        Behavior on opacity { NumberAnimation { duration: view.sys.animMs } }
    }

    // клик по пустому месту закрывает — как у обзора столов
    MouseArea {
        anchors.fill: parent
        onClicked: view.sys.closeWalls()
        onWheel: wheel => {
            var d = wheel.angleDelta.y !== 0 ? wheel.angleDelta.y : -wheel.angleDelta.x;
            if (d === 0) return;
            // при смене направления копить заново, иначе прежний остаток
            // сначала уводит ленту в прежнюю сторону
            if ((d > 0) !== (view.wheelAcc > 0)) view.wheelAcc = 0;
            // ограничиваем запас: резкий рывок не должен ставить в очередь
            // десяток шагов, которые потом доигрываются сами
            view.wheelAcc = Math.max(-240, Math.min(240, view.wheelAcc + d));
            if (wheelCool.running || Math.abs(view.wheelAcc) < 120) return;
            view.wheelAcc += view.wheelAcc > 0 ? -120 : 120;
            view.move(view.wheelAcc > 0 ? -1 : (view.wheelAcc < 0 ? 1 : (d > 0 ? -1 : 1)));
            wheelCool.restart();
        }
    }

    // пауза между шагами: карточка успевает доехать до центра
    Timer { id: wheelCool; interval: 130 }

    // ------------------------------------------------------------- заголовок
    ColumnLayout {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: Math.round(view.height * 0.09)
        spacing: 2
        opacity: view.open ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: view.sys.animMs } }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: view.live ? view.sys.tr("Живые обои") : view.sys.tr("Обои")
            color: view.sys.colFg
            font {
                family: view.sys.fontFam
                pixelSize: view.sys.fontSize + 12; bold: true
            }
        }
        // Вкладки: картинки и видео. Карусель у них одна и та же — меняется
        // только источник строк и скрипт, который ставит фон.
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 10
            spacing: 8

            Repeater {
                model: [
                    { m: "still", t: view.sys.tr("Обои") },
                    { m: "live",  t: view.sys.tr("Живые обои") }
                ]
                Rectangle {
                    id: tabBtn
                    required property var modelData
                    readonly property bool picked: !view.searchMode && view.mode === tabBtn.modelData.m

                    Layout.preferredWidth: tabTxt.implicitWidth + 34
                    Layout.preferredHeight: 34
                    radius: 17
                    color: tabBtn.picked
                           ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g,
                                     view.sys.colOn.b, 0.24)
                           : (tabMa.containsMouse ? Qt.rgba(1, 1, 1, 0.12)
                                                  : Qt.rgba(1, 1, 1, 0.06))
                    border.color: tabBtn.picked ? view.sys.colOn : Qt.rgba(1, 1, 1, 0.10)
                    border.width: 1
                    Behavior on color { ColorAnimation { duration: 160 } }
                    Behavior on border.color { ColorAnimation { duration: 160 } }

                    Text {
                        id: tabTxt
                        anchors.centerIn: parent
                        text: tabBtn.modelData.t
                        color: tabBtn.picked ? view.sys.colFg : view.sys.colMuted
                        font {
                            family: view.sys.fontFam
                            pixelSize: view.sys.fontSize - 2
                            bold: tabBtn.picked
                        }
                        Behavior on color { ColorAnimation { duration: 160 } }
                    }
                    MouseArea {
                        id: tabMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            view.currentFilter = tabBtn.modelData.m === "live" ? "Video" : "All";
                            if (view.mode === tabBtn.modelData.m) {
                                view.userScrolled = false;
                                view.reload();
                                view.jumpToActive();
                            } else {
                                view.mode = tabBtn.modelData.m;
                            }
                            view.forceActiveFocus();
                        }
                    }
                }
            }
        }

        // Filtros do gerenciador: todos, vídeos, cores e busca online.
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 12
            Layout.preferredWidth: filterRow.implicitWidth + 16
            Layout.preferredHeight: 48
            radius: 24
            color: Qt.rgba(view.sys.colBg.r, view.sys.colBg.g, view.sys.colBg.b, 0.88)
            border.color: view.sys.colLine
            border.width: 1
            z: 20

            RowLayout {
                id: filterRow
                anchors.centerIn: parent
                spacing: 6

                Repeater {
                    model: view.monitors.length > 1 ? view.monitors : []
                    Rectangle {
                        required property var modelData
                        required property int index
                        Layout.preferredWidth: monTxt.implicitWidth + 20
                        Layout.preferredHeight: 32
                        radius: 16
                        color: modelData.selected
                               ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.24)
                               : Qt.rgba(1, 1, 1, 0.06)
                        border.color: modelData.selected ? view.sys.colOn : Qt.rgba(1, 1, 1, 0.10)
                        border.width: 1
                        Text {
                            id: monTxt
                            anchors.centerIn: parent
                            text: modelData.name
                            color: modelData.selected ? view.sys.colFg : view.sys.colMuted
                            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.toggleMonitor(index)
                        }
                    }
                }

                Repeater {
                    model: view.filterData
                    Rectangle {
                        id: filterBtn
                        required property var modelData
                        visible: modelData.name !== "Search"
                        Layout.preferredWidth: visible ? (modelData.hex !== "" ? 32 : filterLabel.implicitWidth + 22) : 0
                        Layout.preferredHeight: 32
                        radius: modelData.hex !== "" ? 16 : 16
                        color: modelData.hex !== ""
                               ? modelData.hex
                               : (view.currentFilter === modelData.name
                                  ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.24)
                                  : (filterMa.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.06)))
                        border.color: view.currentFilter === modelData.name
                                      ? view.sys.colFg
                                      : (modelData.hex !== "" ? Qt.rgba(0, 0, 0, 0.25) : Qt.rgba(1, 1, 1, 0.10))
                        border.width: view.currentFilter === modelData.name ? 2 : 1
                        scale: view.currentFilter === modelData.name && modelData.hex !== "" ? 1.08 : 1
                        Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                        Behavior on border.color { ColorAnimation { duration: 160 } }

                        Text {
                            id: filterLabel
                            anchors.centerIn: parent
                            visible: modelData.hex === ""
                            text: modelData.label
                            color: view.currentFilter === modelData.name ? view.sys.colFg : view.sys.colMuted
                            font {
                                family: view.sys.fontFam
                                pixelSize: view.sys.fontSize - 3
                                bold: view.currentFilter === modelData.name
                            }
                        }
                        MouseArea {
                            id: filterMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.setFilter(modelData.name)
                        }
                    }
                }

                Rectangle {
                    visible: view.searchMode && view.hasSearched
                    Layout.preferredWidth: visible ? 32 : 0
                    Layout.preferredHeight: 32
                    radius: 16
                    color: view.searchPaused
                           ? Qt.rgba(view.sys.colOn.r, view.sys.colOn.g, view.sys.colOn.b, 0.24)
                           : (pauseMa.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.06))
                    border.color: view.searchPaused ? view.sys.colOn : Qt.rgba(1, 1, 1, 0.10)
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: view.searchPaused ? String.fromCodePoint(0xF040A) : String.fromCodePoint(0xF03E4)
                        color: view.sys.colFg
                        font { family: view.sys.fontFam; pixelSize: 15 }
                    }
                    MouseArea {
                        id: pauseMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            view.searchPaused = !view.searchPaused;
                            pSearchControl.command = ["bash", view.managerScript, "search-control",
                                                      view.searchPaused ? "pause" : "run"];
                            pSearchControl.running = true;
                            if (!view.searchPaused) searchPoll.restart();
                            pSearchStatus.running = true;
                        }
                    }
                }

                Rectangle {
                    id: searchBox
                    Layout.preferredWidth: view.searchMode ? 300 : 36
                    Layout.preferredHeight: 34
                    radius: 17
                    clip: true
                    color: view.searchMode
                           ? Qt.rgba(1, 1, 1, 0.10)
                           : (searchMa.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.06))
                    border.color: view.searchMode ? view.sys.colOn : Qt.rgba(1, 1, 1, 0.10)
                    border.width: 1
                    Behavior on Layout.preferredWidth {
                        NumberAnimation { duration: 260; easing.type: Easing.OutCubic }
                    }

                    Text {
                        id: searchGlyph
                        anchors.left: parent.left
                        anchors.leftMargin: 10
                        anchors.verticalCenter: parent.verticalCenter
                        text: String.fromCodePoint(0xF0349)
                        color: view.searchMode ? view.sys.colFg : view.sys.colMuted
                        font { family: view.sys.fontFam; pixelSize: 16 }
                    }

                    MouseArea {
                        id: searchMa
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: !view.searchMode
                        cursorShape: Qt.PointingHandCursor
                        onClicked: view.setFilter("Search")
                    }

                    TextInput {
                        id: searchInput
                        anchors.left: searchGlyph.right
                        anchors.leftMargin: 8
                        anchors.right: searchSubmit.left
                        anchors.rightMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        visible: view.searchMode
                        clip: true
                        color: view.sys.colFg
                        selectionColor: view.sys.colOn
                        selectedTextColor: "#ffffff"
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 1 }
                        onAccepted: view.startOnlineSearch()
                        Keys.onEscapePressed: {
                            view.setFilter("All");
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: searchInput.text.length === 0 && !searchInput.activeFocus
                            text: "Search wallpapers"
                            color: view.sys.colMuted
                            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 1 }
                        }
                    }

                    Rectangle {
                        id: searchSubmit
                        anchors.right: parent.right
                        anchors.rightMargin: 4
                        anchors.verticalCenter: parent.verticalCenter
                        width: 26
                        height: 26
                        radius: 13
                        visible: view.searchMode
                        color: submitMa.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : "transparent"
                        Text {
                            anchors.centerIn: parent
                            text: String.fromCodePoint(0xF0054)
                            color: view.sys.colFg
                            font { family: view.sys.fontFam; pixelSize: 15 }
                        }
                        MouseArea {
                            id: submitMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.startOnlineSearch()
                        }
                    }
                }
            }
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 8
            text: {
                if (view.statusMessage.length > 0) return view.statusMessage;
                if (view.downloading) return "Downloading wallpaper...";
                if (view.searchMode) {
                    if (!view.hasSearched) return "Type something to search...";
                    if (view.searchPaused) return walls.count ? "Search paused · " + (view.target + 1) + " / " + walls.count : "Search paused";
                    if (walls.count === 0 && view.searchStatus === "running") return "Searching DuckDuckGo (FHD+)...";
                    if (walls.count === 0 && view.searchStatus !== "running") return "No wallpapers found";
                    if (view.searchStatus === "running") return (view.target + 1) + " / " + walls.count + " · Searching...";
                }
                if (walls.count)
                    return (view.target + 1) + " / " + walls.count
                           + (view.currentFilter !== "All" && view.currentFilter !== "Video" && !view.searchMode
                              ? " · " + view.currentFilter : "");
                if (view.searchMode ? view.searchReady : view.localReady)
                    return view.live ? view.sys.tr("Папка живых обоев пуста") : "No wallpapers found";
                return view.sys.tr("Читаю…");
            }
            color: view.sys.colMuted
            font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 2 }
        }
    }

    // -------------------------------------------------------------- карусель
    Item {
        id: reel
        anchors.fill: parent
        // Появляется вслед за подложкой, а при применении тает — на экране
        // остаётся только карточка, разворачивающаяся во весь экран.
        opacity: view.open ? 1 : 0
        scale: view.open ? 1 : 0.94
        Behavior on opacity { NumberAnimation { duration: view.sys.animMs } }
        Behavior on scale {
            NumberAnimation { duration: view.sys.animMs; easing.type: Easing.OutQuint }
        }

        Repeater {
            model: walls

            Item {
                id: card
                required property int    index
                required property string wName
                required property string wThumb
                required property bool   wActive
                required property bool   wOwn
                required property string wPath
                required property string wKind
                required property string wOrigin
                required property bool wDownloaded

                // расстояние до центра в карточках: дробное, пока идёт ход
                readonly property real d: card.index - view.pos
                readonly property real ad: Math.abs(card.d)
                readonly property bool centered: card.ad < 0.5

                width: view.cardW
                height: view.cardH
                x: reel.width / 2 - width / 2 + card.d * view.step
                // A barra de filtros aumentou o cabeçalho; as cartas descem
                // para não cobrir os filtros nem o contador.
                y: reel.height / 2 - height / 2 + Math.round(reel.height * 0.075)
                // дальние карточки мельче и бледнее — получается глубина
                scale: Math.max(0.5, 1 - card.ad * 0.16)
                opacity: Math.max(0, 1 - card.ad * 0.34)
                visible: card.ad < 4.2
                z: Math.round(100 - card.ad * 10)

                // clip у прямоугольника режет по его РАМКЕ, а не по радиусу:
                // из скруглённой карточки торчали острые углы обоев. Поэтому
                // содержимое рисуется в невидимый слой и накрывается маской
                // со скруглением, а рамка ложится сверху.
                Item {
                    id: frame
                    anchors.fill: parent
                    readonly property int r: 22
                    z: 1

                    Item {
                        id: shot
                        anchors.fill: parent
                        visible: false
                        layer.enabled: true

                        Rectangle { anchors.fill: parent; color: "#000000" }

                    // Параллакс: картинка шире рамки и едет в обратную сторону.
                    // Рамка ушла на step, картинка — только на часть его, и
                    // содержимое будто отстаёт от движения.
                    Image {
                        id: img
                        width: frame.width * 1.28
                        height: frame.height
                        x: -(frame.width * 0.14) + card.d * (view.step * 0.22)
                        // Грузим только то, что видно рядом с центром: иначе Qt
                        // берётся декодировать все три сотни разом, и открытие
                        // тянется секунды.
                        source: (card.ad < 5 && card.wThumb.indexOf("/") === 0)
                                ? "file://" + card.wThumb : ""
                        fillMode: Image.PreserveAspectCrop
                        // Пока миниатюры нет, сюда приходит исходник на 4K и
                        // больше. Без sourceSize Qt держал бы в памяти сотни
                        // полноразмерных кадров — по одному на карточку.
                        sourceSize.width: Math.round(view.cardW * 1.4)
                        asynchronous: true
                        cache: true
                        smooth: true
                        opacity: status === Image.Ready ? 1 : 0
                        Behavior on opacity {
                            NumberAnimation { duration: 260; easing.type: Easing.OutCubic }
                        }
                    }

                    // пока картинка грузится — мягкая пульсация вместо пустоты
                    Rectangle {
                        id: pulse
                        anchors.fill: parent
                        visible: img.status === Image.Loading
                        color: Qt.rgba(1, 1, 1, 0.06)
                        // именно по id: внутри анимации parent — null
                        SequentialAnimation on opacity {
                            running: pulse.visible
                            loops: Animation.Infinite
                            NumberAnimation { to: 0.35; duration: 620 }
                            NumberAnimation { to: 1.0;  duration: 620 }
                        }
                    }

                    // затемнение у боковых: центр должен читаться главным
                    Rectangle {
                        anchors.fill: parent
                        color: "#000000"
                        opacity: Math.min(0.55, card.ad * 0.3)
                    }
                    }

                    // маска: белое там, где картинку видно
                    Item {
                        id: cardMask
                        anchors.fill: parent
                        visible: false
                        layer.enabled: true
                        Rectangle {
                            anchors.fill: parent
                            radius: frame.r
                            color: "#ffffff"
                        }
                    }

                    MultiEffect {
                        anchors.fill: parent
                        source: shot
                        maskEnabled: true
                        maskSource: cardMask
                    }

                    // рамка поверх маски: под ней она обрезалась бы вместе с
                    // картинкой и выглядела тоньше на скруглениях
                    Rectangle {
                        anchors.fill: parent
                        radius: frame.r
                        color: "transparent"
                        border.color: card.wActive ? view.sys.colOn
                                    : card.centered ? Qt.rgba(1, 1, 1, 0.55)
                                                    : Qt.rgba(1, 1, 1, 0.10)
                        border.width: card.centered || card.wActive ? 2 : 1
                        Behavior on border.color { ColorAnimation { duration: 200 } }
                    }

                    // подпись — только у центральной, чтобы не рябило.
                    // Живёт вне маски: внутри неё кнопки не получали бы клики.
                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: 62
                        radius: frame.r
                        opacity: card.centered ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 200 } }
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: Qt.rgba(0, 0, 0, 0) }
                            GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.72) }
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 18
                            anchors.rightMargin: 14
                            anchors.bottomMargin: 4
                            spacing: 10

                            Text {
                                Layout.fillWidth: true
                                text: view.pretty(card.wName)
                                color: view.sys.colFg
                                elide: Text.ElideRight
                                font {
                                    family: view.sys.fontFam
                                    pixelSize: view.sys.fontSize + 1; bold: true
                                }
                            }

                            Rectangle {
                                visible: card.wKind === "video" || (card.wOrigin === "search" && card.wDownloaded)
                                Layout.preferredWidth: kindTxt.implicitWidth + 16
                                Layout.preferredHeight: 24
                                radius: 12
                                color: Qt.rgba(1, 1, 1, 0.14)
                                Text {
                                    id: kindTxt
                                    anchors.centerIn: parent
                                    text: card.wKind === "video" ? "Video" : "Saved"
                                    color: view.sys.colFg
                                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 4 }
                                }
                            }

                            // отметка «стоят сейчас»
                            Rectangle {
                                Layout.preferredWidth: 26
                                Layout.preferredHeight: 26
                                radius: 13
                                visible: card.wActive && view.applying.length === 0
                                color: view.sys.colOn
                                Text {
                                    anchors.centerIn: parent
                                    text: String.fromCodePoint(0xF012C)
                                    color: "#ffffff"
                                    font { family: view.sys.fontFam; pixelSize: 13 }
                                }
                            }

                            // корзина — только у своих обоев
                            Rectangle {
                                Layout.preferredWidth: 26
                                Layout.preferredHeight: 26
                                radius: 13
                                visible: card.wOwn && !card.wActive
                                color: delMa.containsMouse ? view.sys.colCrit
                                                           : Qt.rgba(1, 1, 1, 0.12)
                                Behavior on color { ColorAnimation { duration: 140 } }
                                Text {
                                    anchors.centerIn: parent
                                    text: String.fromCodePoint(0xF01B4)
                                    color: delMa.containsMouse ? "#ffffff" : view.sys.colMuted
                                    font { family: view.sys.fontFam; pixelSize: 13 }
                                }
                                MouseArea {
                                    id: delMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: view.removeWall(card.wName)
                                }
                            }
                        }
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    // боковую сначала ставим в центр, и только потом применяем
                    onClicked: {
                        if (card.centered) view.activate();
                        else { view.userScrolled = true; view.target = card.index; }
                    }
                }
            }
        }
    }

    // Выбранные обои разлетаются во весь экран: пока скрипт работает, карточка
    // растёт до кромок и тает — под ней уже новый фон.
    Rectangle {
        id: burst
        visible: view.flying.length > 0
        anchors.centerIn: parent
        width: view.flying.length ? view.width : view.cardW
        height: view.flying.length ? view.height : view.cardH
        radius: view.flying.length ? 0 : 22
        clip: true
        // не чёрный: пока крупная картинка декодируется, чёрная заливка
        // мелькала на весь экран
        color: "transparent"
        opacity: view.applying.length ? 1 : 0
        z: 200
        Behavior on width   { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        Behavior on height  { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        Behavior on radius  { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }

        // снизу — готовая миниатюра, сверху та же картинка в полном размере;
        // вторая проявляется, когда декодируется, и подмены не видно
        Image {
            id: burstThumb
            anchors.fill: parent
            source: view.flyingThumb.length ? "file://" + view.flyingThumb : ""
            fillMode: Image.PreserveAspectCrop
            asynchronous: false
            cache: true
        }
        Image {
            anchors.fill: parent
            source: view.flying.length ? "file://" + view.flying : ""
            fillMode: Image.PreserveAspectCrop
            // без ограничения Qt отказывается декодировать обои на десятки
            // мегапикселей: у него лимит 256 МБ на картинку
            sourceSize.width: view.width
            asynchronous: true
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 220 } }
        }
    }

    // --------------------------------------------------------------- подсказки
    RowLayout {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.round(view.height * 0.08)
        spacing: 22
        opacity: view.open ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: view.sys.animMs } }

        Repeater {
            model: [
                { k: "← →",   t: view.sys.tr("выбрать") },
                { k: "Enter", t: view.sys.tr("поставить") },
                { k: "Esc",   t: view.sys.tr("закрыть") }
            ]
            RowLayout {
                required property var modelData
                spacing: 7
                Rectangle {
                    Layout.preferredWidth: hintKey.implicitWidth + 16
                    Layout.preferredHeight: 26
                    radius: 8
                    color: Qt.rgba(1, 1, 1, 0.10)
                    Text {
                        id: hintKey
                        anchors.centerIn: parent
                        text: modelData.k
                        color: view.sys.colFg
                        font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                    }
                }
                Text {
                    text: modelData.t
                    color: view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                }
            }
        }

        // Папка живых обоев: складывать видео надо именно туда, поэтому её
        // открывает проводник — искать путь руками не нужно.
        Rectangle {
            visible: view.live
            // Ширина по содержимому, но не уже прежней: она была подобрана на
            // глаз под русскую надпись, и на другом языке текст вылезал за
            // края плашки.
            Layout.preferredWidth: Math.max(196, liveRow.implicitWidth + 24)
            Layout.preferredHeight: 38
            radius: 13
            color: folderMa.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(1, 1, 1, 0.06)
            border.color: folderMa.containsMouse ? view.sys.colOn : view.sys.colLine
            border.width: 1
            Behavior on color { ColorAnimation { duration: 160 } }
            Behavior on border.color { ColorAnimation { duration: 160 } }

            RowLayout {
                id: liveRow
                anchors.centerIn: parent
                spacing: 8
                Text {
                    text: String.fromCodePoint(0xF024B)
                    color: folderMa.containsMouse ? view.sys.colOn : view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: 16 }
                }
                Text {
                    text: view.sys.tr("Папка живых обоев")
                    color: folderMa.containsMouse ? view.sys.colFg : view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                }
            }
            MouseArea {
                id: folderMa
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.sys.openLiveFolder()
            }
        }

        // свои обои — через проводник, как и раньше
        Rectangle {
            visible: !view.live
            // Ширина по содержимому, но не уже прежней: она была подобрана на
            // глаз под русскую надпись, и на другом языке текст вылезал за
            // края плашки.
            Layout.preferredWidth: Math.max(156, ownRow.implicitWidth + 24)
            Layout.preferredHeight: 38
            radius: 13
            color: addMa.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(1, 1, 1, 0.06)
            border.color: addMa.containsMouse ? view.sys.colOn : view.sys.colLine
            border.width: 1
            Behavior on color { ColorAnimation { duration: 160 } }
            Behavior on border.color { ColorAnimation { duration: 160 } }

            RowLayout {
                id: ownRow
                anchors.centerIn: parent
                spacing: 8
                Text {
                    text: String.fromCodePoint(0xF0415)
                    color: addMa.containsMouse ? view.sys.colOn : view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: 16 }
                }
                Text {
                    text: view.sys.tr("Свои обои")
                    color: addMa.containsMouse ? view.sys.colFg : view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                }
            }
            MouseArea {
                id: addMa
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.sys.startWallpaperPick()
            }
        }

        // Связанная папка: картинки появляются в карусели без копирования.
        Rectangle {
            visible: !view.live
            Layout.preferredWidth: Math.max(156, libRow.implicitWidth + 24)
            Layout.preferredHeight: 38
            radius: 13
            color: libMa.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(1, 1, 1, 0.06)
            border.color: libMa.containsMouse ? view.sys.colOn : view.sys.colLine
            border.width: 1
            Behavior on color { ColorAnimation { duration: 160 } }
            Behavior on border.color { ColorAnimation { duration: 160 } }

            RowLayout {
                id: libRow
                anchors.centerIn: parent
                spacing: 8
                Text {
                    text: String.fromCodePoint(0xF024B)
                    color: libMa.containsMouse ? view.sys.colOn : view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: 16 }
                }
                Text {
                    text: view.sys.wallLibrary.length
                          ? (view.sys.wallLibrary.split("/").pop() || view.sys.tr("Папка обоев"))
                          : view.sys.tr("Папка обоев")
                    color: libMa.containsMouse ? view.sys.colFg : view.sys.colMuted
                    font { family: view.sys.fontFam; pixelSize: view.sys.fontSize - 3 }
                }
            }
            MouseArea {
                id: libMa
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.sys.startWallpaperFolderPick()
            }
        }

        // Отвязать папку, если уже связана
        Rectangle {
            visible: !view.live && view.sys.wallLibrary.length > 0
            Layout.preferredWidth: 38
            Layout.preferredHeight: 38
            radius: 13
            color: libClearMa.containsMouse ? view.sys.colCrit : Qt.rgba(1, 1, 1, 0.06)
            border.color: libClearMa.containsMouse ? view.sys.colCrit : view.sys.colLine
            border.width: 1
            Behavior on color { ColorAnimation { duration: 160 } }

            Text {
                anchors.centerIn: parent
                text: String.fromCodePoint(0xF0156)
                color: libClearMa.containsMouse ? "#ffffff" : view.sys.colMuted
                font { family: view.sys.fontFam; pixelSize: 15 }
            }
            MouseArea {
                id: libClearMa
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.sys.clearWallpaperLibrary()
            }
        }
    }

    // ------------------------------------------------------ удаление своих
    Process { id: pDel }
    function removeWall(name) {
        pDel.command = ["sh", "-c",
            view.sys.scriptDir + "/themes.sh del \"$1\"", "_", name];
        pDel.running = true;
        delTimer.restart();
    }
    Timer {
        id: delTimer
        interval: 250
        onTriggered: view.sys.refreshWalls()
    }

    // Свои обои приходят из проводника уже путём — имя спрашивать незачем,
    // оно берётся из имени файла.
    Process {
        id: pAdd
        onRunningChanged: if (!running) { view.sys.wallpaperPick = ""; view.sys.refreshWalls(); }
    }
    onVisibleChanged: if (visible) view.takePick()
    function takePick() {
        if (view.sys.wallpaperPick.length === 0) return;
        pAdd.command = ["sh", "-c",
            view.sys.scriptDir + "/themes.sh add \"$1\"", "_", view.sys.wallpaperPick];
        pAdd.running = true;
    }
    Connections {
        target: view.sys
        function onWallpaperPickChanged() { view.takePick(); }
    }
}

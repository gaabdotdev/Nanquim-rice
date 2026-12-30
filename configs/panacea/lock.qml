//@ pragma UseQApplication
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.Pam
import Quickshell.Services.Mpris
import "Themes.js" as Themes

// Экран блокировки в стиле динамического острова.
//
// Два состояния:
//   покой  — текущие обои резко, часы и замок по центру
//   ввод   — фон уходит в размытие, снизу выезжает капсула с точками пароля
//
// Запускается как отдельный процесс:  quickshell --path ~/.config/panacea/lock.qml
// Пока процесс жив, ext-session-lock держит сессию закрытой.
ShellRoot {
    id: root

    // ------------------------------------------------------------- состояние
    // Пароль живёт здесь, а не в TextInput: поле лежит внутри компонента
    // поверхности (своя на каждый экран) и снаружи по id не видно.
    property string password: ""
    property bool authMode: false          // показана капсула ввода
    property bool checking: false          // PAM проверяет пароль
    property string errorText: ""
    property int attempts: 0

    readonly property string user: Quickshell.env("USER") || "user"
    // Ник для приветствия: Ensi вместо системного ensi
    readonly property string nick:
        user.charAt(0).toUpperCase() + user.slice(1)

    readonly property string fontFam: "JetBrainsMono Nerd Font"
    readonly property string panaceaDir: Quickshell.env("HOME") + "/.config/panacea"

    // ------------------------------------------------------------- clima
    // O lock é outro processo e não enxerga o estado do shell. As mesmas
    // fontes são consultadas aqui: calendar/weather.sh para os quatro
    // medidores do dia, MPRIS para o player e scripts/lyrics.py para a letra.
    property string weatherKey: ""
    property string weatherCity: ""
    property string weatherUnits: "metric"
    property var weatherData: null

    function clamp01(v) {
        if (!isFinite(v)) return 0;
        return Math.max(0, Math.min(1, v));
    }

    readonly property var weatherGauges: {
        var day = null;
        if (weatherData && weatherData.forecast && weatherData.forecast.length > 0)
            day = weatherData.forecast[0];
        var unit = weatherData && weatherData.wind_unit ? String(weatherData.wind_unit) : "m/s";
        var wind = day && day.wind !== undefined && day.wind !== null ? Number(day.wind) : NaN;
        var humid = day && day.humidity !== undefined && day.humidity !== null ? Number(day.humidity) : NaN;
        var pop = day && day.pop !== undefined && day.pop !== null ? Number(day.pop) : NaN;
        var feels = day && day.feels_like !== undefined && day.feels_like !== null ? Number(day.feels_like) : NaN;
        return [
            {
                label: "WIND",
                icon: "\ue27e",
                value: isFinite(wind) ? String(day.wind) + unit : "--",
                fill: isFinite(wind) ? clamp01(wind / 25.0) : 0
            },
            {
                label: "HUMID",
                icon: "\uf043",
                value: isFinite(humid) ? String(day.humidity) + "%" : "--",
                fill: isFinite(humid) ? clamp01(humid / 100.0) : 0
            },
            {
                label: "RAIN",
                icon: "\ue371",
                value: isFinite(pop) ? String(day.pop) + "%" : "--",
                fill: isFinite(pop) ? clamp01(pop / 100.0) : 0
            },
            {
                label: "FEELS",
                icon: "\uf2c8",
                value: isFinite(feels) ? String(day.feels_like) + "°" : "--",
                fill: isFinite(feels) ? clamp01((feels + 15.0) / 55.0) : 0
            }
        ];
    }

    Process {
        id: pLockWeather
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    var parsed = JSON.parse(String(text || "").trim());
                    if (parsed && parsed.forecast)
                        root.weatherData = parsed;
                } catch (e) {}
            }
        }
    }

    function refreshLockWeather() {
        if (pLockWeather.running) return;
        pLockWeather.command = ["python3", root.panaceaDir + "/calendar/weather.sh",
                                root.weatherKey, root.weatherCity, root.weatherUnits,
                                root.isEn ? "en" : "ru"];
        pLockWeather.running = false;
        pLockWeather.running = true;
    }

    Timer {
        interval: 900000
        running: true
        repeat: true
        onTriggered: root.refreshLockWeather()
    }

    // -------------------------------------------------------------- mídia
    readonly property var lockStickyBox: ({ p: null })
    property string mediaArt: ""
    property string mediaArtTrack: ""

    readonly property var player: {
        var list = Mpris.players ? Mpris.players.values : [];
        var playing = null, any = null, stickyAlive = null;
        for (var i = 0; i < list.length; i++) {
            var p = list[i];
            if (!p) continue;
            if (!any) any = p;
            if (p === lockStickyBox.p) stickyAlive = p;
            if (p.isPlaying && !playing) playing = p;
        }
        return playing || stickyAlive || any;
    }
    onPlayerChanged: {
        if (player) lockStickyBox.p = player;
        refreshMediaArt();
        if (mediaActive) requestLyrics();
    }

    readonly property bool mediaActive:
        player !== null && player !== undefined
        && String(player.trackTitle || "").trim().length > 0
    readonly property bool playing:
        player !== null && player !== undefined && player.isPlaying === true
    readonly property string trackTitle:
        player ? String(player.trackTitle || "").trim() : ""
    readonly property string trackArtist:
        player ? String(player.trackArtist || "").trim() : ""
    readonly property string trackAlbum:
        player ? String(player.trackAlbum || "").trim() : ""
    readonly property real trackLength:
        player ? Number(player.length) || 0 : 0
    readonly property bool lengthInMilliseconds: trackLength > 10000
    readonly property int durationSec: trackLength > 0
        ? Math.round(lengthInMilliseconds ? trackLength / 1000 : trackLength)
        : 0
    readonly property real durationMs: durationSec * 1000
    readonly property string trackKey:
        [trackTitle, trackArtist, trackAlbum, durationSec].join("\u001f")
    readonly property bool seekable:
        player !== null && player !== undefined
        && player.positionSupported === true && player.canSeek === true
        && durationSec > 0

    function refreshMediaArt() {
        if (!player) return;
        var title = String(player.trackTitle || "");
        var art = String(player.trackArtUrl || "");
        if (title.length === 0) return;
        if (title !== mediaArtTrack) {
            mediaArtTrack = title;
            mediaArt = art;
        } else if (art.length > 0) {
            mediaArt = art;
        }
    }

    Connections {
        target: root.player
        ignoreUnknownSignals: true
        function onTrackArtUrlChanged() { root.refreshMediaArt(); }
        function onTrackTitleChanged() { root.refreshMediaArt(); }
        function onPostTrackChanged() { root.refreshMediaArt(); }
        function onIsPlayingChanged() { root.refreshMediaArt(); }
    }

    // ----------------------------------------------------------- letra
    property string lyricsLoadedKey: ""
    property string lyricsRequestedKey: ""
    property var lyricsLines: []
    property bool hasSyncedLyrics: false
    property int lyricsFailedAttempts: 0
    property bool lyricsMotionReady: false
    property real positionMs: 0
    property bool seekDragging: false
    property real seekDragFrac: 0

    readonly property var timedLines: {
        var result = [];
        for (var i = 0; i < lyricsLines.length; i++) {
            var text = String(lyricsLines[i].text || "").trim();
            if (text.length > 0)
                result.push({ time_ms: Number(lyricsLines[i].time_ms) || 0, text: text });
        }
        return result;
    }

    readonly property int currentLyricIndex: {
        var index = -1;
        for (var i = 0; i < timedLines.length; i++) {
            if (timedLines[i].time_ms <= positionMs)
                index = i;
            else
                break;
        }
        return index;
    }
    readonly property int displayLyricIndex: currentLyricIndex < 0 ? 0 : currentLyricIndex
    readonly property bool lyricsVisible: mediaActive && hasSyncedLyrics && timedLines.length > 0
    readonly property real progressFrac: durationMs > 0
        ? Math.max(0, Math.min(1, positionMs / durationMs))
        : 0
    readonly property real shownProgress: seekDragging ? seekDragFrac : progressFrac

    function fmtTime(sec) {
        if (!isFinite(sec) || sec < 0) sec = 0;
        var s = Math.floor(sec);
        var m = Math.floor(s / 60), x = s % 60;
        return m + ":" + (x < 10 ? "0" : "") + x;
    }

    function readPosition() {
        if (!player) return;
        if (typeof player.positionChanged === "function") player.positionChanged();
        var value = Number(player.position);
        if (isFinite(value) && value >= 0)
            positionMs = lengthInMilliseconds ? value : value * 1000;
    }

    function requestLyrics() {
        if (!mediaActive || trackTitle.length === 0 || trackArtist.length === 0) {
            hasSyncedLyrics = false;
            lyricsLines = [];
            lyricsLoadedKey = "";
            return;
        }
        if (lyricsLoadedKey === trackKey && hasSyncedLyrics) return;
        if (pLyrics.running) return;
        lyricsRequestedKey = trackKey;
        pLyrics.command = ["python3", panaceaDir + "/scripts/lyrics.py",
                           trackTitle, trackArtist, trackAlbum, String(durationSec)];
        pLyrics.running = false;
        pLyrics.running = true;
    }

    function applyLyrics(raw) {
        var key = lyricsRequestedKey;
        var data = null;
        try {
            data = JSON.parse(String(raw || "").trim());
        } catch (e) {
            data = null;
        }
        if (key !== trackKey) {
            Qt.callLater(requestLyrics);
            return;
        }
        if (data && data.state === "synchronized" && data.lines && data.lines.length > 0) {
            lyricsMotionReady = false;
            lyricsLines = data.lines;
            hasSyncedLyrics = true;
            lyricsLoadedKey = key;
            lyricsFailedAttempts = 0;
            readPosition();
            lyricsMotionDelay.restart();
            return;
        }
        lyricsLines = [];
        hasSyncedLyrics = false;
        lyricsLoadedKey = key;
        if (data && (data.state === "unavailable" || data.state === "error")
                && lyricsFailedAttempts < 2) {
            lyricsFailedAttempts += 1;
            lyricsRetry.restart();
        }
    }

    onTrackKeyChanged: {
        lyricsMotionReady = false;
        hasSyncedLyrics = false;
        lyricsLines = [];
        lyricsLoadedKey = "";
        lyricsRequestedKey = "";
        lyricsFailedAttempts = 0;
        positionMs = 0;
        lyricsRetry.stop();
        if (mediaActive) readPosition();
        requestLyrics();
    }

    Process {
        id: pLyrics
        stdout: StdioCollector {
            onStreamFinished: root.applyLyrics(text)
        }
        onRunningChanged: {
            if (!running && root.lyricsRequestedKey !== root.trackKey && !root.hasSyncedLyrics)
                Qt.callLater(root.requestLyrics);
        }
    }

    Timer {
        id: lyricsRetry
        interval: 30000
        repeat: false
        onTriggered: {
            root.lyricsLoadedKey = "";
            root.requestLyrics();
        }
    }

    Timer {
        id: lyricsMotionDelay
        interval: 80
        repeat: false
        onTriggered: root.lyricsMotionReady = true
    }

    Timer {
        interval: 250
        repeat: true
        running: root.mediaActive
        triggeredOnStart: true
        onTriggered: root.readPosition()
    }


    // Экран блокировки — отдельная программа, у неё нет доступа к состоянию
    // оболочки. Настройки читаем из того же файла: только те, что нужны здесь.
    FileView {
        id: cfgFile
        path: Quickshell.env("HOME") + "/.config/panacea/settings.json"
        watchChanges: true
        onFileChanged: reload()
        adapter: JsonAdapter {
            property int  lockBlur: 32
            property bool lockShowMedia: true
            property bool lockShowNotif: true
            property string lockHint: ""
        }
    }
    readonly property var cfg: cfgFile.adapter

    // Аварийная разблокировка для отладки: включается только тем,
    // кто запустил процесс с PANACEA_LOCK_TEST=1. В боевом запуске
    // такого канала нет.
    readonly property bool testMode: Quickshell.env("PANACEA_LOCK_TEST") === "1"

    // ------------------------------------------------- обои и акцент из темы
    property string wallpaper: ""

    // Палитра берётся из той же темы, что и оболочка. Раньше экран
    // блокировки жил своей жизнью: акцент он читал из hypr/palette.conf, и
    // при чёрно-белой теме оболочки встречал терракотовым кружком ввода.
    //
    // Тема читается из settings.json тем же разбором, что и язык, а таблица
    // цветов общая — Themes.js. Держать здесь свою копию нельзя: она
    // разошлась бы с оболочкой на первой же правке палитры.
    property string themeId: "default"
    readonly property var theme: Themes.of(root.themeId)
    // у «default» акцент остаётся за настройками, как и в оболочке
    property color cfgOn: "#3b82f6"
    readonly property color accent: root.themeId === "default" ? root.cfgOn
                                                               : root.theme.on
    readonly property color colFg:   root.theme.fg
    readonly property color colCrit: root.theme.crit
    // Фон нужен для надписей поверх залитого акцентом: на светлом акценте
    // белым по белому не видно ничего, а у темы Nothing он как раз белый.
    readonly property color colBg:   root.theme.bg
    function fgOn(c) {
        return (0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b) > 0.6
               ? root.colBg : "#ffffff";
    }

    // ------------------------------------------------------------------ язык
    // Экран блокировки — отдельный процесс и до настроек пилюли не дотягивается,
    // поэтому читает тот же settings.json сам. Без этого он оставался
    // русскоязычным даже при английском интерфейсе.
    property bool isEn: true
    function tr(k) { return root.isEn && root.dictEn[k] !== undefined ? root.dictEn[k] : k; }
    readonly property var dictEn: ({
        "Слишком много попыток": "Too many attempts",
        "Неверный пароль": "Wrong password",
        "Ошибка проверки": "Verification error",
        "PAM недоступен": "PAM unavailable",
        "Нажмите Enter": "Press Enter",
        "Пароль": "Password"
    })

    FileView {
        id: settingsFile
        path: Quickshell.env("HOME") + "/.config/panacea/settings.json"
        blockLoading: true
    }

    FileView {
        id: wallFile
        path: Quickshell.env("HOME") + "/.config/hypr/wallpaper.conf"
        // читаем синхронно: обои нужны в первом же кадре, иначе на долю
        // секунды мелькает чёрный экран
        blockLoading: true
    }

    Component.onCompleted: {
        try {
            var cfg = JSON.parse(settingsFile.text() || "{}");
            if (cfg && typeof cfg.lang === "string") root.isEn = cfg.lang !== "ru";
            if (cfg && typeof cfg.themeId === "string") root.themeId = cfg.themeId;
            if (cfg && typeof cfg.colOn === "string") root.cfgOn = cfg.colOn;
            if (cfg && typeof cfg.weatherKey === "string") root.weatherKey = cfg.weatherKey;
            if (cfg && typeof cfg.weatherCity === "string") root.weatherCity = cfg.weatherCity;
            if (cfg && typeof cfg.weatherUnits === "string") root.weatherUnits = cfg.weatherUnits;
        } catch (e) { /* настроек нет — остаёмся на английском и на теме по умолчанию */ }

        // scripts/lock.sh отдаёт уже ужатую под экран копию обоев
        var cached = Quickshell.env("PANACEA_LOCK_BG") || "";
        if (cached.length) { root.wallpaper = cached; }

        var w = /^\$wallpaper\s*=\s*(.+)$/m.exec(wallFile.text() || "");
        if (w && !cached.length) {
            var p = w[1].trim();
            if (p.indexOf("~") === 0) p = Quickshell.env("HOME") + p.slice(1);
            root.wallpaper = (p === "black" || p.length === 0) ? "" : p;
        }

        root.requestLyrics();
        root.refreshLockWeather();
    }

    // ------------------------------------------------------------------ часы
    property string timeText: "--:--"
    property string dateText: ""
    function tick() {
        var d = new Date();
        root.timeText = Qt.formatDateTime(d, "HH:mm");
        root.dateText = Qt.formatDateTime(d, "dddd, d MMMM");
    }
    Timer {
        interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: root.tick()
    }

    // ------------------------------------------------------------------- PAM
    PamContext {
        id: pam
        // /etc/pam.d/swaylock — штатный профиль для экранов блокировки
        config: "swaylock"
        user: root.user

        onPamMessage: {
            if (responseRequired) respond(root.password);
        }
        onCompleted: result => {
            root.checking = false;
            if (result === PamResult.Success) {
                root.password = "";
                lock.locked = false;
                quitTimer.start();
            } else {
                root.attempts++;
                root.errorText = result === PamResult.MaxTries
                                 ? root.tr("Слишком много попыток")
                                 : root.tr("Неверный пароль");
                root.password = "";
            }
        }
        onError: {
            root.checking = false;
            root.errorText = root.tr("Ошибка проверки");
            root.password = "";
        }
    }

    // даём композитору кадр на снятие блокировки, потом выходим
    Timer { id: quitTimer; interval: 220; onTriggered: Qt.quit() }

    function submit() {
        if (root.checking) return;
        if (!root.password.length) return;
        root.errorText = "";
        root.checking = true;
        if (!pam.start()) {
            root.checking = false;
            root.errorText = root.tr("PAM недоступен");
        }
    }

    IpcHandler {
        target: "lock"
        // работает только в тестовом запуске, см. testMode
        function unlock(): void {
            if (!root.testMode) return;
            lock.locked = false;
            quitTimer.start();
        }
        // тоже только для отладки: посмотреть режим ввода без клавиатуры
        function auth(): void {
            if (!root.testMode) return;
            root.authMode = true;
        }
    }

    // ---------------------------------------------------------------- экраны
    WlSessionLock {
        id: lock
        locked: true

        WlSessionLockSurface {
            id: surface
            color: "#000000"

            Item {
                anchors.fill: parent

                // ---------------------------------------------------- фон
                Image {
                    id: bg
                    anchors.fill: parent
                    source: root.wallpaper.length ? "file://" + root.wallpaper : ""
                    fillMode: Image.PreserveAspectCrop
                    cache: true
                    asynchronous: false
                    // Обои бывают на десятки мегапикселей (ember_stripes.jpg — 10667x7111),
                    // и Qt отказывается их декодировать: лимит 256 МБ на картинку.
                    // sourceSize заставляет JPEG декодироваться сразу уменьшенным;
                    // двойной запас по размеру экрана — чтобы кроп не мылил.
                    sourceSize: Qt.size(surface.width * 2, surface.height * 2)
                    layer.enabled: true
                    layer.smooth: true
                }

                // размытие включается только в режиме ввода
                MultiEffect {
                    anchors.fill: parent
                    source: bg
                    visible: bg.status === Image.Ready
                    blurEnabled: true
                    // сила размытия задаётся во вкладке Lock Screen
                    blurMax: root.cfg ? root.cfg.lockBlur : 32
                    blurMultiplier: 0.85
                    blur: root.authMode ? 1.0 : 0.0
                    Behavior on blur {
                        NumberAnimation { duration: 420; easing.type: Easing.OutCubic }
                    }
                }

                // затемнение: в покое лёгкое, при вводе заметнее
                Rectangle {
                    anchors.fill: parent
                    color: "#000000"
                    opacity: root.authMode ? 0.55 : 0.35
                    Behavior on opacity { NumberAnimation { duration: 420 } }
                }

                // ------------------------------------------------ часы и замок
                Column {
                    id: idleBlock
                    anchors.centerIn: parent
                    spacing: 18
                    // при вводе блок уезжает вверх и бледнеет
                    y: parent.height / 2 - height / 2 - (root.authMode ? 60 : 0)
                    Behavior on y {
                        NumberAnimation { duration: 420; easing.type: Easing.OutCubic }
                    }

                    // замок в матовом круге
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 96; height: 96; radius: 48
                        color: Qt.rgba(1, 1, 1, 0.08)
                        border.color: Qt.rgba(1, 1, 1, 0.16)
                        border.width: 1
                        opacity: root.authMode ? 0 : 1
                        scale: root.authMode ? 0.9 : 1
                        visible: opacity > 0.01
                        Behavior on opacity { NumberAnimation { duration: 300 } }
                        Behavior on scale { NumberAnimation { duration: 300 } }

                        Text {
                            anchors.centerIn: parent
                            text: String.fromCodePoint(0xF033E)
                            color: "#ffffff"
                            font { family: root.fontFam; pixelSize: 40 }
                        }
                    }

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: root.timeText
                        color: "#ffffff"
                        font { family: root.fontFam; pixelSize: 84; bold: true }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: root.dateText
                        color: Qt.rgba(1, 1, 1, 0.55)
                        font { family: root.fontFam; pixelSize: 17 }
                    }

                    // Своя строка хозяина машины: чей это компьютер, куда
                    // звонить, если нашли. Пустая — её просто нет.
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: text.length > 0
                        text: root.cfg ? root.cfg.lockHint : ""
                        color: Qt.rgba(1, 1, 1, 0.50)
                        font { family: root.fontFam; pixelSize: 14 }
                    }

                    // подсказка мигает, пока не начали вводить
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: root.tr("Нажмите Enter")
                        color: Qt.rgba(1, 1, 1, 0.40)
                        opacity: root.authMode ? 0 : 1
                        visible: opacity > 0.01
                        font { family: root.fontFam; pixelSize: 13; letterSpacing: 1 }
                        Behavior on opacity { NumberAnimation { duration: 300 } }
                        SequentialAnimation on scale {
                            running: !root.authMode
                            loops: Animation.Infinite
                            NumberAnimation { to: 1.04; duration: 1100; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 1.00; duration: 1100; easing.type: Easing.InOutSine }
                        }
                    }
                }

                // ------------------------------------------------------- clima
                // Quatro medidores do dia atual no mesmo desenho do painel de
                // calendário: vento, umidade, chuva e sensação térmica.
                Rectangle {
                    id: weatherCard
                    visible: root.weatherData !== null
                    opacity: visible ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 320 } }
                    width: Math.round(Math.min(420, Math.max(300, parent.width * 0.24)))
                    height: weatherRow.implicitHeight + 44
                    anchors.left: parent.left
                    anchors.leftMargin: Math.round(Math.max(32, parent.width * 0.045))
                    anchors.verticalCenter: parent.verticalCenter
                    radius: 24
                    color: "transparent"
                    border.width: 0

                    readonly property real gaugeSize:
                        Math.round(Math.min(62, Math.max(44, (width - 44 - 24) / 4)))

                    RowLayout {
                        id: weatherRow
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 22
                        spacing: 8

                        Repeater {
                            model: root.weatherGauges

                            ColumnLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.alignment: Qt.AlignHCenter
                                spacing: 6

                                Item {
                                    Layout.alignment: Qt.AlignHCenter
                                    Layout.preferredWidth: weatherCard.gaugeSize
                                    Layout.preferredHeight: weatherCard.gaugeSize

                                    Canvas {
                                        id: gaugeCanvas
                                        anchors.fill: parent
                                        rotation: -90

                                        property real animProgress: modelData.fill

                                        Behavior on animProgress {
                                            NumberAnimation { duration: 1000; easing.type: Easing.OutExpo }
                                        }
                                        onAnimProgressChanged: requestPaint()
                                        onWidthChanged: requestPaint()
                                        onHeightChanged: requestPaint()
                                        Component.onCompleted: requestPaint()

                                        onPaint: {
                                            var ctx = getContext("2d");
                                            ctx.clearRect(0, 0, width, height);
                                            var r = width / 2;
                                            var lw = Math.max(2, Math.round(width * 0.055));
                                            ctx.beginPath();
                                            ctx.arc(r, r, r - lw, 0, 2 * Math.PI);
                                            ctx.strokeStyle = Qt.rgba(1, 1, 1, 0.14);
                                            ctx.lineWidth = lw;
                                            ctx.stroke();

                                            if (animProgress > 0) {
                                                ctx.beginPath();
                                                ctx.arc(r, r, r - lw, 0, animProgress * 2 * Math.PI);
                                                var grad = ctx.createLinearGradient(0, 0, width, height);
                                                grad.addColorStop(0, root.accent.toString());
                                                grad.addColorStop(1, Qt.lighter(root.accent, 1.45).toString());
                                                ctx.strokeStyle = grad;
                                                ctx.lineWidth = lw + 1;
                                                ctx.lineCap = "round";
                                                ctx.stroke();
                                            }
                                        }
                                    }

                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData.value
                                        color: "#ffffff"
                                        font {
                                            family: root.fontFam
                                            pixelSize: Math.max(10, Math.round(weatherCard.gaugeSize * 0.21))
                                            bold: true
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.alignment: Qt.AlignHCenter
                                    spacing: 3

                                    Text {
                                        text: modelData.icon
                                        color: Qt.rgba(1, 1, 1, 0.55)
                                        font {
                                            family: root.fontFam
                                            pixelSize: Math.max(10, Math.round(weatherCard.gaugeSize * 0.19))
                                        }
                                    }
                                    Text {
                                        text: modelData.label
                                        color: Qt.rgba(1, 1, 1, 0.55)
                                        font {
                                            family: root.fontFam
                                            pixelSize: Math.max(8, Math.round(weatherCard.gaugeSize * 0.17))
                                            bold: true
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ------------------------------------------------------- mídia
                // Player MPRIS + letra sincronizada, no mesmo cartão escuro do
                // ecrã de bloqueio. Sem faixa ativa o cartão desaparece.
                Rectangle {
                    id: mediaCard
                    visible: root.mediaActive
                    opacity: visible ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 260 } }
                    width: Math.round(Math.min(400, Math.max(300, parent.width * 0.23)))
                    height: mediaColumn.implicitHeight + 38
                    anchors.right: parent.right
                    anchors.rightMargin: Math.round(Math.max(32, parent.width * 0.045))
                    anchors.verticalCenter: parent.verticalCenter
                    radius: 24
                    color: "transparent"
                    border.width: 0

                    ColumnLayout {
                        id: mediaColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 19
                        spacing: 12

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12

                            Rectangle {
                                Layout.preferredWidth: 56
                                Layout.preferredHeight: 56
                                Layout.alignment: Qt.AlignVCenter
                                radius: 13
                                color: Qt.rgba(1, 1, 1, 0.08)

                                Image {
                                    id: lockArt
                                    anchors.fill: parent
                                    source: root.mediaArt
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    cache: true
                                    sourceSize.width: 128
                                    sourceSize.height: 128
                                    visible: false
                                    layer.enabled: true
                                }
                                Item {
                                    id: lockArtMask
                                    anchors.fill: parent
                                    visible: false
                                    layer.enabled: true
                                    Rectangle { anchors.fill: parent; radius: 13; color: "#ffffff" }
                                }
                                MultiEffect {
                                    anchors.fill: parent
                                    source: lockArt
                                    maskEnabled: true
                                    maskSource: lockArtMask
                                    visible: lockArt.status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: lockArt.status !== Image.Ready
                                    text: "󰝚"
                                    color: Qt.rgba(1, 1, 1, 0.55)
                                    font { family: root.fontFam; pixelSize: 22 }
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 3

                                Text {
                                    Layout.fillWidth: true
                                    text: root.trackTitle
                                    color: "#ffffff"
                                    elide: Text.ElideRight
                                    font { family: root.fontFam; pixelSize: 15; bold: true }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: root.trackArtist
                                    color: Qt.rgba(1, 1, 1, 0.55)
                                    elide: Text.ElideRight
                                    font { family: root.fontFam; pixelSize: 12 }
                                }
                            }
                        }

                        Item {
                            id: lyricViewport
                            readonly property real lineStep: 26
                            Layout.fillWidth: true
                            Layout.preferredHeight: visible ? 78 : 0
                            visible: root.lyricsVisible
                            clip: true

                            Column {
                                id: lyricColumn
                                width: lyricViewport.width
                                y: (lyricViewport.height - lyricViewport.lineStep) / 2
                                   - root.displayLyricIndex * lyricViewport.lineStep
                                Behavior on y {
                                    enabled: root.lyricsMotionReady
                                    NumberAnimation { duration: 260; easing.type: Easing.OutCubic }
                                }

                                Repeater {
                                    model: root.timedLines

                                    Item {
                                        required property var modelData
                                        required property int index
                                        width: lyricColumn.width
                                        height: lyricViewport.lineStep

                                        readonly property bool isCurrent: index === root.displayLyricIndex
                                        readonly property int distance: Math.abs(index - root.displayLyricIndex)

                                        Text {
                                            anchors.fill: parent
                                            anchors.leftMargin: 2
                                            anchors.rightMargin: 2
                                            text: modelData.text
                                            elide: Text.ElideRight
                                            verticalAlignment: Text.AlignVCenter
                                            horizontalAlignment: Text.AlignLeft
                                            color: isCurrent ? "#ffffff" : Qt.rgba(1, 1, 1, 0.4)
                                            opacity: isCurrent ? 1 : (distance === 1 ? 0.72 : 0)
                                            font {
                                                family: root.fontFam
                                                pixelSize: isCurrent ? 15 : 13
                                                bold: isCurrent
                                            }
                                            Behavior on opacity { NumberAnimation { duration: 220 } }
                                            Behavior on color { ColorAnimation { duration: 220 } }
                                        }
                                    }
                                }
                            }
                        }

                        Item {
                            id: seekArea
                            Layout.fillWidth: true
                            Layout.preferredHeight: 20

                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width
                                height: 3
                                radius: 1.5
                                color: Qt.rgba(1, 1, 1, 0.16)

                                Rectangle {
                                    width: parent.width * root.shownProgress
                                    height: parent.height
                                    radius: parent.radius
                                    color: root.accent
                                    Behavior on width {
                                        enabled: !root.seekDragging
                                        NumberAnimation { duration: 220; easing.type: Easing.Linear }
                                    }
                                }
                                Rectangle {
                                    x: parent.width * root.shownProgress - width / 2
                                    width: 8; height: 8; radius: 4
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: "#ffffff"
                                    visible: root.seekable && (root.seekDragging || seekMa.containsMouse)
                                }
                            }

                            MouseArea {
                                id: seekMa
                                anchors.fill: parent
                                hoverEnabled: true
                                enabled: root.seekable
                                cursorShape: root.seekable ? Qt.PointingHandCursor : Qt.ArrowCursor

                                function fracAt(x) {
                                    return Math.max(0, Math.min(1, x / Math.max(1, width)));
                                }
                                onPressed: mouse => {
                                    if (!root.seekable) return;
                                    root.seekDragging = true;
                                    root.seekDragFrac = fracAt(mouse.x);
                                }
                                onPositionChanged: mouse => {
                                    if (!root.seekDragging) return;
                                    root.seekDragFrac = fracAt(mouse.x);
                                }
                                onReleased: mouse => {
                                    if (!root.seekDragging) return;
                                    root.seekDragFrac = fracAt(mouse.x);
                                    root.seekDragging = false;
                                    if (root.player && root.seekable)
                                        root.player.position = root.seekDragFrac * root.trackLength;
                                }
                                onCanceled: root.seekDragging = false
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Text {
                                text: root.fmtTime(root.seekDragging
                                                   ? root.seekDragFrac * root.durationSec
                                                   : root.positionMs / 1000)
                                color: Qt.rgba(1, 1, 1, 0.45)
                                font { family: root.fontFam; pixelSize: 10 }
                            }
                            Item { Layout.fillWidth: true }
                            Text {
                                text: root.fmtTime(root.durationSec)
                                color: Qt.rgba(1, 1, 1, 0.45)
                                font { family: root.fontFam; pixelSize: 10 }
                            }
                        }

                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 18

                            Rectangle {
                                width: 36; height: 36; radius: 18
                                color: prevMa.containsMouse ? Qt.rgba(1, 1, 1, 0.14)
                                                            : Qt.rgba(1, 1, 1, 0.06)
                                opacity: root.player && root.player.canGoPrevious ? 1 : 0.35
                                Behavior on color { ColorAnimation { duration: 140 } }
                                scale: prevMa.pressed ? 0.9 : (prevMa.containsMouse ? 1.06 : 1.0)
                                Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutBack } }

                                Text {
                                    anchors.centerIn: parent
                                    text: "󰒮"
                                    color: root.colFg
                                    font { family: root.fontFam; pixelSize: 16 }
                                }
                                MouseArea {
                                    id: prevMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    enabled: root.player !== null && root.player !== undefined
                                             && root.player.canGoPrevious === true
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: if (root.player) root.player.previous()
                                }
                            }

                            Rectangle {
                                width: 46; height: 46; radius: 23
                                color: root.colFg
                                scale: playMa.pressed ? 0.9 : (playMa.containsMouse ? 1.08 : 1.0)
                                Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutBack } }

                                Text {
                                    anchors.centerIn: parent
                                    text: root.playing ? "󰏤" : "󰐊"
                                    color: root.colBg
                                    font { family: root.fontFam; pixelSize: 18 }
                                }
                                MouseArea {
                                    id: playMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    enabled: root.player !== null && root.player !== undefined
                                             && root.player.canTogglePlaying === true
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: if (root.player) root.player.togglePlaying()
                                }
                            }

                            Rectangle {
                                width: 36; height: 36; radius: 18
                                color: nextMa.containsMouse ? Qt.rgba(1, 1, 1, 0.14)
                                                            : Qt.rgba(1, 1, 1, 0.06)
                                opacity: root.player && root.player.canGoNext ? 1 : 0.35
                                Behavior on color { ColorAnimation { duration: 140 } }
                                scale: nextMa.pressed ? 0.9 : (nextMa.containsMouse ? 1.06 : 1.0)
                                Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutBack } }

                                Text {
                                    anchors.centerIn: parent
                                    text: "󰒭"
                                    color: root.colFg
                                    font { family: root.fontFam; pixelSize: 16 }
                                }
                                MouseArea {
                                    id: nextMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    enabled: root.player !== null && root.player !== undefined
                                             && root.player.canGoNext === true
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: if (root.player) root.player.next()
                                }
                            }
                        }
                    }
                }

                // ------------------------------------------------- капсула ввода
                Item {
                    id: island
                    width: root.authMode ? 420 : 150
                    height: 62
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height / 2 + 130
                    opacity: root.authMode ? 1 : 0
                    visible: opacity > 0.01
                    scale: root.authMode ? 1 : 0.92

                    Behavior on width {
                        NumberAnimation { duration: 380; easing.type: Easing.OutBack }
                    }
                    Behavior on opacity { NumberAnimation { duration: 260 } }
                    Behavior on scale {
                        NumberAnimation { duration: 380; easing.type: Easing.OutBack }
                    }

                    // тряска при неверном пароле: двигаем трансформ, чтобы
                    // не воевать с anchors.horizontalCenter
                    transform: Translate { id: shakeT }
                    SequentialAnimation {
                        id: shake
                        loops: 2
                        NumberAnimation { target: shakeT; property: "x"; to: -9; duration: 55 }
                        NumberAnimation { target: shakeT; property: "x"; to:  9; duration: 55 }
                        NumberAnimation { target: shakeT; property: "x"; to:  0; duration: 55 }
                    }
                    Connections {
                        target: root
                        function onErrorTextChanged() {
                            if (root.errorText.length) shake.restart();
                        }
                    }

                    Rectangle {
                        id: capsule
                        anchors.fill: parent
                        radius: height / 2
                        color: Qt.rgba(0.04, 0.04, 0.05, 0.92)
                        border.width: 1
                        border.color: root.errorText.length
                                      ? Qt.rgba(0.94, 0.27, 0.27, 0.75)
                                      : Qt.rgba(1, 1, 1, 0.14)
                        Behavior on border.color { ColorAnimation { duration: 200 } }

                        Row {
                            anchors.centerIn: parent
                            spacing: 14

                            // замок / галочка / спиннер
                            Item {
                                width: 26; height: 26
                                anchors.verticalCenter: parent.verticalCenter

                                Text {
                                    anchors.centerIn: parent
                                    visible: !root.checking
                                    text: String.fromCodePoint(0xF033E)
                                    color: root.errorText.length ? root.colCrit : root.accent
                                    font { family: root.fontFam; pixelSize: 19 }
                                    Behavior on color { ColorAnimation { duration: 200 } }
                                }
                                Text {
                                    id: spinner
                                    anchors.centerIn: parent
                                    visible: root.checking
                                    text: String.fromCodePoint(0xF0772)
                                    color: root.accent
                                    font { family: root.fontFam; pixelSize: 19 }
                                    RotationAnimator on rotation {
                                        running: spinner.visible
                                        loops: Animation.Infinite
                                        from: 0; to: 360; duration: 900
                                    }
                                }
                            }

                            // точки по числу введённых символов
                            Row {
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 7
                                Repeater {
                                    model: Math.min(root.password.length, 16)
                                    Rectangle {
                                        width: 9; height: 9; radius: 5
                                        color: "#ffffff"
                                        opacity: 0.9
                                        // каждая точка появляется с отскоком
                                        scale: 0
                                        Component.onCompleted: scale = 1
                                        Behavior on scale {
                                            NumberAnimation {
                                                duration: 180; easing.type: Easing.OutBack
                                            }
                                        }
                                    }
                                }
                                // пустое поле — подсказка вместо точек
                                Text {
                                    visible: root.password.length === 0
                                    text: root.errorText.length ? root.errorText : root.tr("Пароль")
                                    color: root.errorText.length
                                           ? root.colCrit : Qt.rgba(1, 1, 1, 0.35)
                                    font { family: root.fontFam; pixelSize: 14 }
                                }
                            }
                        }
                    }
                }

                // имя пользователя под капсулой
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: island.y + island.height + 16
                    text: root.nick
                    color: Qt.rgba(1, 1, 1, 0.55)
                    opacity: root.authMode ? 1 : 0
                    visible: opacity > 0.01
                    font { family: root.fontFam; pixelSize: 14; letterSpacing: 1 }
                    Behavior on opacity { NumberAnimation { duration: 300 } }
                }

                // ------------------------------------------------------- ввод
                // Настоящее поле спрятано: рисуем точки сами, а раскладки,
                // Backspace и вставку пусть обрабатывает TextInput.
                TextInput {
                    id: pwInput
                    focus: true
                    width: 1; height: 1
                    opacity: 0
                    echoMode: TextInput.Password
                    activeFocusOnPress: false

                    Component.onCompleted: forceActiveFocus()
                    onTextChanged: {
                        root.password = text;
                        if (text.length) root.errorText = "";
                    }
                    onAccepted: root.submit()

                    // очистку инициирует корень (после проверки пароля)
                    Connections {
                        target: root
                        function onPasswordChanged() {
                            if (root.password === "" && pwInput.text !== "") pwInput.text = "";
                        }
                    }

                    Keys.onEscapePressed: {
                        if (root.authMode && !root.checking) {
                            pwInput.text = "";
                            root.errorText = "";
                            root.authMode = false;
                        }
                    }
                    Keys.onPressed: event => {
                        if (root.checking) { event.accepted = true; return; }
                        if (!root.authMode) {
                            root.authMode = true;
                            // Enter только раскрывает капсулу, печатать не должен
                            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter
                                || event.key === Qt.Key_Space)
                                event.accepted = true;
                        }
                    }
                }

                // фокус не должен теряться ни при каких обстоятельствах
                Timer {
                    interval: 400; running: true; repeat: true
                    onTriggered: if (!pwInput.activeFocus) pwInput.forceActiveFocus()
                }
            }
        }
    }
}

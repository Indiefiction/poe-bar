// PoE Bar – fit the game window above the docked bar (AppImage edition on KDE Plasma 6).
//
// The AppImage docks the bar itself (layer-shell, or a DOCK window under X11) and so
// reserves the strip at the bottom of the screen; a maximized game ends above it. A game
// in *Windowed* mode at its own resolution (e.g. 2552 × 1394) is not maximized, though:
// it keeps its size and runs on behind the bar. poe-bar loads this file at start via
// D-Bus (org.kde.kwin.Scripting.loadScript) and unloads it when it quits; it has no
// placeholders and installs nothing.
//
// What it does, and nothing else:
//   * Path of Exile 1/2 (Steam window classes steam_app_238960 / steam_app_2694490, or
//     the game's own .exe as class, e.g. pathofexile_x64.exe): no border, no fullscreen,
//     not maximized (poe-restore.js maximizes it when the bar quits), and exactly the
//     free area of its screen: KWin's maximize area, which leaves out the bar and any
//     panel. Placed again when it moves, when a screen changes and every two seconds
//     (the area changes when the bar changes its height).

const GAMES = ["steam_app_238960", "steam_app_2694490"];

function isGame(w) {
    const c = String(w.resourceClass || "").toLowerCase();
    return w.normalWindow && (GAMES.indexOf(c) >= 0 || (c.indexOf("pathofexile") === 0 && c.endsWith(".exe")));
}

function area(w) {
    const out = w.output || workspace.activeScreen;
    return out ? workspace.clientArea(KWin.MaximizeArea, out, workspace.currentDesktop) : null;
}

function apply(w) {
    if (!isGame(w) || w.fullScreen || w.minimized) return;
    const t = area(w);
    if (!t || t.width < 200 || t.height < 200) return;
    if (!w.noBorder) w.noBorder = true;
    const f = w.frameGeometry;
    if (f.x !== t.x || f.y !== t.y || f.width !== t.width || f.height !== t.height) {
        if (w.maximizeMode) w.setMaximize(false, false);  // a maximized game keeps its size
        w.frameGeometry = {x: t.x, y: t.y, width: t.width, height: t.height};
    }
}

function hook(w) {
    if (!isGame(w)) return;
    if (w.fullScreen) w.fullScreen = false;
    w.fullScreenChanged.connect(function () {
        if (w.fullScreen) { w.fullScreen = false; apply(w); }
    });
    w.frameGeometryChanged.connect(function () { apply(w); });
    w.outputChanged.connect(function () { apply(w); });
    apply(w);
}

function reapplyAll() { workspace.windowList().forEach(apply); }

workspace.windowList().forEach(hook);
workspace.windowAdded.connect(hook);
try { workspace.screensChanged.connect(reapplyAll); } catch (e) { print("poe-bar: " + e); }
// the bar's strip appears a moment after the game, or changes its height: look again
const timer = new QTimer();
timer.interval = 2000;
timer.timeout.connect(reapplyAll);
timer.start();

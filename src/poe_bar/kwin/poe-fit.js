// PoE Bar – fit the game window above the docked bar (AppImage edition on KDE Plasma 6).
//
// The AppImage docks the bar itself (layer-shell, or a DOCK window under X11) and so
// reserves the strip at the bottom of the screen; a maximized game ends above it. A game
// in *Windowed* mode at its own resolution (e.g. 2552 × 1394) is not maximized, though:
// it keeps its size and runs on behind the bar. poe-bar loads this file at start via
// D-Bus (org.kde.kwin.Scripting.loadScript) and unloads it when it quits; it installs
// nothing. poe-bar fills in one placeholder (the copy it loads is kept in
// ~/.cache/poe-bar/kwin/poe-fit.js):
//   BAR_PID     process id of PoE Bar, to tell its bar from other panels
//
// What it does, and nothing else:
//   * Path of Exile 1/2 (Steam window classes steam_app_238960 / steam_app_2694490, or
//     the game's own .exe as class, e.g. pathofexile_x64.exe): no border, no fullscreen,
//     not maximized (poe-restore.js maximizes it when the bar quits), and exactly the
//     free area of its screen: KWin's maximize area, which leaves out the bar and any
//     panel. Placed again when it moves, when a screen changes and every two seconds
//     (the area changes when the bar changes its height).
//   * Plasma panels at the bottom of the bar's screen: the bar is a panel too and lies over
//     them. A panel set to *Dodge windows* counts as shown and is not raised when the mouse
//     touches the edge, so it stayed behind the bar. When the mouse reaches the bottom edge
//     across the bar, those panels come to the front; once the mouse has left them, the bar
//     does again. Nothing else about the panels is changed.

const GAMES = ["steam_app_238960", "steam_app_2694490"];
const BAR_PID = @BAR_PID@;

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

// --- Plasma panels: reachable over the bar from the screen's bottom edge
function isBar(w) { return w.pid === BAR_PID && w.dock; }
function bar() { return workspace.stackingOrder.filter(isBar)[0]; }
function contains(g, p) { return p.x >= g.x && p.x < g.x + g.width && p.y >= g.y && p.y < g.y + g.height; }
let raised = [];

function panelsUnder(b) {
    const g = b.frameGeometry;
    return workspace.stackingOrder.filter(function (w) {
        const f = w.frameGeometry;
        return w.dock && !isBar(w) && w.output === b.output
            && f.y + f.height > g.y && f.x < g.x + g.width && f.x + f.width > g.x;
    });
}

function onCursor() {
    const b = bar();
    if (!b || !b.output) return;
    const p = workspace.cursorPos;
    const s = b.output.geometry;
    const g = b.frameGeometry;
    if (p.y >= s.y + s.height - 1 && p.x >= g.x && p.x < g.x + g.width) {
        if (!raised.length) {
            raised = panelsUnder(b);
            raised.forEach(function (w) { workspace.raiseWindow(w); });
        }
    } else if (raised.length && !raised.some(function (w) { return !w.hidden && contains(w.frameGeometry, p); })) {
        raised = [];
        workspace.raiseWindow(b);
    }
}

workspace.cursorPosChanged.connect(onCursor);

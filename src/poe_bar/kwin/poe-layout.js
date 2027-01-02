// PoE Bar – window layout for KWin (KDE Plasma 6).
//
// poe-bar loads this file at start via D-Bus (org.kde.kwin.Scripting.loadScript)
// and unloads it when it quits; nothing is installed permanently. Before
// loading, poe-bar replaces exactly two placeholders with values from
// ~/.config/poe-bar/config.json (the filled-in copy is kept in
// ~/.cache/poe-bar/kwin/ so you can compare it with this template):
//   OUTPUT      monitor connector of the main display, e.g. "DP-3"
//               ("" only if it could not be found: then the monitor KWin calls active)
//   BAR_HEIGHT  height of the bar in pixels
//
// When a monitor changes resolution, everything is placed again for the new size.
//
// What it does, and nothing else:
//   * Path of Exile 1/2 (Steam window classes steam_app_238960 / steam_app_2694490, or the .exe):
//     no border, no fullscreen, not maximized (poe-restore.js maximizes it when the bar
//     quits), placed at the top of OUTPUT, height = monitor - BAR_HEIGHT
//   * the PoE Bar (class local.poebar, title "PoE Bar"): the strip below the game,
//     hidden from taskbar, pager and window switcher, always fully opaque
//   * the overlay browser (class local.poebar.browser) and the market window (title "PoE Bar Market"):
//     exactly over the game, kept above,
//     always fully opaque (a window rule or shortcut lowering the opacity is undone)
//   * the small map timer (class local.poebar, title "PoE Bar Timer", shown while the bar is
//     hidden): beside the clock in PoE 2 (PoE 1: in the middle of the bar's strip), kept
//     above; it never keeps the keyboard, that goes back to the game
//   * the Expedition price list (title "PoE Bar Expedition"): at the right of the game, kept above
//   * the price tags beside a remnant's list (title "PoE Bar Remnant @X,Y") and on the items of the
//     game's open windows ("PoE Bar Prices N @X,Y"), and the card beside those ("PoE Bar Panel
//     @X,Y"): X,Y pixels from the game window's corner, kept above; they never keep the keyboard
//   * the button that starts and stops those prices ("PoE Bar Switch"): on PoE 2's experience bar,
//     above the map timer, kept above; it never keeps the keyboard
//   * four global shortcuts to show / hide / close the overlay browser

const OUTPUT = "@OUTPUT@";
const BAR_HEIGHT = @BAR_HEIGHT@;

const GAMES = ["steam_app_238960", "steam_app_2694490"];
const BAR = "local.poebar";
const BROWSER = "local.poebar.browser";

function isGame(w) {  // Steam's class, or the game's own .exe as class (e.g. pathofexile_x64.exe)
    const c = String(w.resourceClass || "").toLowerCase();
    return GAMES.indexOf(c) >= 0 || (w.normalWindow && c.indexOf("pathofexile") === 0 && c.endsWith(".exe"));
}
function isBrowser(w) { return w.resourceClass === BROWSER && w.normalWindow; }
// the market window of the bar: over the game like the browser, kept above (it hides itself when closed)
function isMarket(w) { return w.resourceClass === BAR && w.caption === "PoE Bar Market"; }
function isOver(w) { return isBrowser(w) || isMarket(w); }
function isBar(w) {
    // only the strip itself, not the regex editor dialog of the same app
    return w.resourceClass === BAR && !w.transient && w.caption === "PoE Bar";
}

function isTimer(w) { return w.resourceClass === BAR && w.caption === "PoE Bar Timer"; }
function isSheet(w) { return w.resourceClass === BAR && w.caption === "PoE Bar Expedition"; }
function isHint(w) { return w.resourceClass === BAR && /^PoE Bar (Remnant|Prices|Panel)\b/.test(String(w.caption)); }
function isSwitch(w) { return w.resourceClass === BAR && w.caption === "PoE Bar Switch"; }
function hasButtons(w) { return isSwitch(w) || (isHint(w) && String(w.caption).indexOf("PoE Bar Panel") === 0); }

function screenGeo() {
    for (const s of workspace.screens) {
        if (s.name === OUTPUT) return s.geometry;
    }
    return OUTPUT === "" && workspace.activeScreen ? workspace.activeScreen.geometry : null;
}

function target(w) {
    const g = screenGeo();
    if (!g) return null;
    if (isGame(w) || isOver(w))  // the browser and the market window cover the game exactly
        return {x: g.x, y: g.y, width: g.width, height: g.height - BAR_HEIGHT};
    if (isBar(w))
        return {x: g.x, y: g.y + g.height - BAR_HEIGHT, width: g.width, height: BAR_HEIGHT};
    return null;
}

function apply(w) {
    const t = target(w);
    if (!t || w.fullScreen) return;
    if (isOver(w) && !w.keepAbove) w.keepAbove = true;
    const f = w.frameGeometry;
    if (f.x !== t.x || f.y !== t.y || f.width !== t.width || f.height !== t.height) {
        // a maximized game (left so by poe-restore.js) keeps its size: un-maximize first
        if (isGame(w)) w.setMaximize(false, false);
        w.frameGeometry = t;
    }
}

// Path of Exile 2 shows the time of day at the left end of its experience bar; the timer goes
// to the right of it, standing on that bar. Measured in a game window 1280 px high: 268 px
// left of the window's middle, 21 px above its bottom edge; the game scales this with its height.
// PoE 1 has no clock there: the timer goes into the middle of the bar's strip.
const CLOCK = {height: 1280, left: 268, bottom: 21};
function timerTarget(w) {
    const s = screenGeo();
    if (!s) return null;
    const f = w.frameGeometry, g = game();
    if (g && (g.resourceClass === "steam_app_2694490" || g.caption === "Path of Exile 2")) {
        const r = g.frameGeometry, k = r.height / CLOCK.height;
        return {x: Math.round(r.x + r.width / 2 - CLOCK.left * k),
                y: Math.round(r.y + r.height - CLOCK.bottom * k - f.height), width: f.width, height: f.height};
    }
    return {x: s.x + Math.round((s.width - f.width) / 2),
            y: s.y + s.height - BAR_HEIGHT + Math.round((BAR_HEIGHT - f.height) / 2), width: f.width, height: f.height};
}

function placeTimer(w) {
    const t = timerTarget(w), f = w.frameGeometry;
    if (t && (f.x !== t.x || f.y !== t.y)) w.frameGeometry = t;
}

// The Expedition price list stands at the right: a remnant's own list opens at the left
function placeSheet(w) {
    const s = screenGeo(), f = w.frameGeometry;
    if (!s) return;
    const x = s.x + Math.max(0, s.width - f.width - 20);
    const y = s.y + Math.max(0, Math.round((s.height - BAR_HEIGHT - f.height) / 2));
    if (f.x !== x || f.y !== y) w.frameGeometry = {x: x, y: y, width: f.width, height: f.height};
}

// The price tags and their card say in their title where they belong in the game window
function placeHint(w) {
    const m = /@(-?\d+),(-?\d+)/.exec(String(w.caption)), g = game(), f = w.frameGeometry;
    if (!m || !g) return;
    const r = g.frameGeometry, x = r.x + Number(m[1]), y = r.y + Number(m[2]);
    if (f.x !== x || f.y !== y) w.frameGeometry = {x: x, y: y, width: f.width, height: f.height};
}

// The button for the price check: where the map timer stands, or on top of it while that is shown.
// Reckoned from the screen: it may be there before the game's window is
function placeSwitch(w) {
    const s = screenGeo(), f = w.frameGeometry;
    if (!s) return;
    const h = s.height - BAR_HEIGHT, k = h / CLOCK.height;
    const x = Math.round(s.x + s.width / 2 - CLOCK.left * k);
    let y = s.y + h - CLOCK.bottom * k;
    const t = workspace.windowList().filter(function (o) { return isTimer(o) && !o.deleted; })[0];
    if (t) y = Math.min(y, t.frameGeometry.y - 4);
    y = Math.round(y - f.height);
    if (f.x !== x || f.y !== y) w.frameGeometry = {x: x, y: y, width: f.width, height: f.height};
}
function placeSwitches() { workspace.windowList().filter(isSwitch).forEach(placeSwitch); }

// The price tags belong to the game: not to be seen while another program is in front of it
function showHint() {
    const a = workspace.activeWindow, g = game();
    const on = !!g && (!a || (isGame(a) && !a.minimized) || (a.resourceClass === BAR));
    workspace.windowList().filter(function (w) { return isHint(w) || isSwitch(w); }).forEach(function (w) {
        w.opacity = on ? 1 : 0;
        if (hasButtons(w) && w.minimized === on) w.minimized = !on;  // out of the other program's way
    });
}

function hookSmall(w, place) {
    w.noBorder = true;
    w.skipTaskbar = true;
    w.skipPager = true;
    w.skipSwitcher = true;
    w.keepAbove = true;
    place(w);
    let fixing = false;  // as for the timer: a tiling script must not move them away
    function hold() {
        if (fixing) return;
        fixing = true;
        if (!w.keepAbove) w.keepAbove = true;
        place(w);
        fixing = false;
    }
    w.frameGeometryChanged.connect(hold);
    w.keepAboveChanged.connect(hold);
    if (isHint(w) || isSwitch(w)) {
        w.captionChanged.connect(hold);
        focusGame(w);
        showHint();
    }
}

function hookTimer(w) {
    w.noBorder = true;
    w.skipTaskbar = true;
    w.skipPager = true;
    w.skipSwitcher = true;
    w.keepAbove = true;
    placeTimer(w);
    // A tiling script (Krohnkite) puts new windows back to where they opened and out of the
    // foreground, after this one ran: the timer then sat behind the game. Hold both
    let fixing = false;  // two scripts answering each other must not start a loop
    function hold() {
        if (fixing) return;
        fixing = true;
        if (!w.keepAbove) w.keepAbove = true;
        placeTimer(w);
        placeSwitches();
        fixing = false;
    }
    w.frameGeometryChanged.connect(hold);
    w.keepAboveChanged.connect(hold);
    placeSwitches();
    focusGame(w);
}

function focusGame(w) {  // the timer and the price tags need no keyboard: leave it with the game
    const g = game();
    if (g && (isTimer(w) || isHint(w) || isSwitch(w)) && workspace.activeWindow === w) workspace.activeWindow = g;
}

function hook(w) {
    if (isTimer(w)) { hookTimer(w); return; }
    if (isSheet(w)) { hookSmall(w, placeSheet); return; }
    if (isHint(w)) { hookSmall(w, placeHint); return; }
    if (isSwitch(w)) { hookSmall(w, placeSwitch); return; }
    if (!isGame(w) && !isBar(w) && !isOver(w)) return;
    if (isGame(w)) {
        w.noBorder = true;
        if (w.fullScreen) w.fullScreen = false;
        w.fullScreenChanged.connect(function () {
            if (w.fullScreen) { w.fullScreen = false; apply(w); }
        });
    }
    if (isBar(w)) {
        w.noBorder = true;
        w.skipTaskbar = true;
        w.skipPager = true;
        w.skipSwitcher = true;
    }
    if (isMarket(w)) {
        w.noBorder = true;
        w.skipTaskbar = true;
        w.skipPager = true;
        w.skipSwitcher = true;
    }
    if (isBar(w) || isOver(w)) {
        // never see-through: a window rule ("Opacity"), another script or a shortcut may lower
        // a window's opacity; the bar and the browser over the game stay at 100 %
        let fixing = false;  // a forced rule answering our reset must not start a loop
        w.opacity = 1.0;
        w.opacityChanged.connect(function () {
            if (fixing || w.opacity >= 1.0) return;
            fixing = true;
            w.opacity = 1.0;
            fixing = false;
        });
    }
    apply(w);
    w.frameGeometryChanged.connect(function () { apply(w); });
    if (isOver(w)) {
        w.keepAbove = true;
        workspace.activeWindow = w;
    }
}

function browsers() { return workspace.windowList().filter(isBrowser); }
function game() { return workspace.windowList().filter(isGame)[0]; }

function showBrowser() {
    const b = browsers();
    b.forEach(function (w) { w.minimized = false; w.keepAbove = true; apply(w); });
    if (b.length) workspace.activeWindow = b[0];
}

function hideBrowser() {
    browsers().forEach(function (w) { w.minimized = true; });
    const g = game();
    if (g) workspace.activeWindow = g;
}

function closeBrowser() {
    browsers().forEach(function (w) { w.closeWindow(); });
}

function toggleBrowser() {
    const b = browsers();
    if (b.some(function (w) { return !w.minimized; })) hideBrowser(); else showBrowser();
}

workspace.windowList().forEach(hook);
workspace.windowAdded.connect(hook);
workspace.windowActivated.connect(function (w) { if (w) focusGame(w); showHint(); });
workspace.windowRemoved.connect(function (w) {  // price list closed: back to the game
    const g = game();
    if (g && isSheet(w)) workspace.activeWindow = g;
    if (isTimer(w)) placeSwitches();
    if (isGame(w)) showHint();
});

// Resolution or monitor changes: place all windows again for the new size.
function reapplyAll() {
    workspace.windowList().forEach(apply);
    workspace.windowList().filter(isTimer).forEach(placeTimer);
    workspace.windowList().filter(isSheet).forEach(placeSheet);
    workspace.windowList().filter(isHint).forEach(placeHint);
    placeSwitches();
}
const watchedScreens = [];
function watchScreens() {
    for (const s of workspace.screens) {
        if (watchedScreens.indexOf(s) >= 0) continue;
        watchedScreens.push(s);
        try { s.geometryChanged.connect(reapplyAll); } catch (e) { print("poe-bar: " + e); }
    }
    reapplyAll();
}
try { workspace.screensChanged.connect(watchScreens); } catch (e) { print("poe-bar: " + e); }
watchScreens();

registerShortcut("PoEBarToggleBrowser", "PoE Bar: Browser über dem Spiel ein/aus", "Meta+Shift+B", toggleBrowser);
registerShortcut("PoEBarShowBrowser", "PoE Bar: Browser über dem Spiel zeigen", "", showBrowser);
registerShortcut("PoEBarHideBrowser", "PoE Bar: Browser ausblenden, zurück zum Spiel", "", hideBrowser);
registerShortcut("PoEBarCloseBrowser", "PoE Bar: Browser schließen", "", closeBrowser);

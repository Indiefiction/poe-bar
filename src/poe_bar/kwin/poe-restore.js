// PoE Bar – undo the window layout when the bar quits (KDE Plasma 6).
//
// poe-bar loads this once, right after it has unloaded poe-layout.js (or poe-fit.js), and unloads it
// again a moment later. It has no placeholders and no handlers; it runs once:
//   * Path of Exile 1/2 (steam_app_238960 / steam_app_2694490): maximized again, so the
//     game fills the whole monitor (still without a border) instead of leaving the
//     strip of the bar empty
//   * the overlay browser (class local.poebar.browser): closed; without the bar nothing
//     could hide it any more, and it is kept above the game

const GAMES = ["steam_app_238960", "steam_app_2694490"];

function isGame(w) {  // also the game's own .exe as class (AppImage edition, poe-fit.js)
    const c = String(w.resourceClass || "").toLowerCase();
    return GAMES.indexOf(c) >= 0 || (w.normalWindow && c.indexOf("pathofexile") === 0 && c.endsWith(".exe"));
}

workspace.windowList().forEach(function (w) {
    if (isGame(w) && !w.fullScreen)
        w.setMaximize(true, true);
    else if (w.resourceClass === "local.poebar.browser" && w.normalWindow)
        w.closeWindow();
});

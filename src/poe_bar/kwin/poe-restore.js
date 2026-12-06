// PoE Bar – undo the window layout when the bar quits (KDE Plasma 6).
//
// poe-bar loads this once, right after it has unloaded poe-layout.js, and unloads it
// again a moment later. It has no placeholders and no handlers; it runs once:
//   * Path of Exile 1/2 (steam_app_238960 / steam_app_2694490): maximized again, so the
//     game fills the whole monitor (still without a border) instead of leaving the
//     strip of the bar empty
//   * the overlay browser (class local.poebar.browser): closed; without the bar nothing
//     could hide it any more, and it is kept above the game

const GAMES = ["steam_app_238960", "steam_app_2694490"];

workspace.windowList().forEach(function (w) {
    if (GAMES.indexOf(w.resourceClass) >= 0 && !w.fullScreen)
        w.setMaximize(true, true);
    else if (w.resourceClass === "local.poebar.browser" && w.normalWindow)
        w.closeWindow();
});

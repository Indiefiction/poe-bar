# Changelog

## Unreleased
- No frieze along the top any more (the strip with the running Greek key, its rosettes and wreath); the bar's top edge is the silver line, in both themes. One animated effect less
- KDE (from source): the bar started in the middle of the screen once the bar's parts had been customized: their arrangement was saved under "layout", the key of the window layout backend, so no layout script was loaded. The arrangement has its own key now ("bar_parts"); an old one is moved on start
- Twitch chat as a part of the bar (hidden at first: add it in settings → Twitch, or drag it in while editing the bar): read only and anonymous (no login, no token), with Twitch, 7TV, BTTV and FFZ emotes, animated ones moving (not in the calm theme or with animations off); names in their colours, role marks, optional time, at most 150 messages, deleted messages and timeouts removed; it follows new messages and holds while you scroll up ("▼ new messages"). Settings → Twitch: channel, on/off, emote services, time, text size. Tray: on/off once a channel is set
- Settings in pages with a sidebar: General, Bar, Zone guide, Links, Twitch, Advanced (the last page shown is remembered). New: a link editor for your own links per game (name, URL, drag to reorder, delete; wrong URLs are marked), the path to Client.txt with a file chooser, open the config folder, reset all settings (with a question first; the old file is kept as config.json.bak), version
- Tray menu in a new order: show the bar, edit the bar at the top; Appearance (theme, font size, height), screen, language and, on Windows, placement and width; settings and quit last
- Right-click on the bar: edit the bar, hide this part, theme, settings, quit (price cards and regex entries keep their own right-click)
- Edit mode on the bar (*Edit the bar…*): the parts get frames and names; drag them to another place, onto a layer tab or onto the Hidden tray (and back from it), drag a part's right edge for its width (5 % steps, live), × hides, right-click: hide, move to a layer, reset the width. Undo up to 30 steps (Ctrl+Z), Default, statues, Done (Esc). Without a game the bar shows for editing and hides again after. The list window and the edit mode share their rules and stay in step.
- PoE 2: Renly's Tools (https://renlys.tools/) instead of poe2.re as the regex site, on its link button and in the regex clipboard's hints.
- Calm theme for less visual clutter (*Theme* in the tray menu and the settings): no statues, frieze or pilasters, no marble, gradients, shadows or glow; flat dark surfaces with thin borders, plain sans type, the game's colour only as a fine accent. *Salon* (the marble gallery) stays the default.
- Death counter: in the campaign the ☠ beside the run timer shows the session's deaths (every zone is a run of its own there, so the per-zone count fell back to 0 at the next zone); in maps it stays the deaths in this map, the tooltip shows both. The display-mode warning no longer hides the deaths.
- Language: English or German (*Language / Sprache* in the tray menu and at the top of the settings; *Automatic* follows the system). The bar starts anew in the chosen language. The zone guide's content, area and item names stay English as their sources write them.
- Tray icon in the KDE (source) edition too: height, screen, font size, language, the overlay browser, start with login (`~/.config/autostart/poe-bar.desktop`), customize, settings, quit.
- Link buttons always form a full rectangle: the buttons are spread evenly over the rows and every row spans the whole width (11 links: 4, 4, 3), no empty cells
- PoE 2: no Timeless jewel calculator link
- PoE 2 checklist: the 0.5.5 note on the Verisium Anvil is left out in Clearfell (the first zone); Act 4, where the anvil is unlocked, still has it
- Links: pob.cool (Path of Building in the browser) for PoE 1 and PoE 2
- Quit button (⏻) in the main, chart and guide layer. On quit the KWin layout gives the game the whole monitor again (maximized, still without a border) and closes the overlay browser; when the bar starts again it un-maximizes the game and puts it above the bar.
- The run panel warns when the game runs in *Windowed Fullscreen* or *Fullscreen*: then the game covers the bar (it ignores the size KWin gives it). Read from the game's own settings file.
- Zone guide for PoE 2: the route is now the campaign checklist of domistae's PoE2 Guide (poe2-leveling, MIT, patch 0.5.5) for Acts I–IV and the interludes. *Now* starts with the zone's visual cue (how to find the way), then the steps with their rewards in colour, tips under the steps they belong to, patch changes, warnings and notes for the league you play; *Zone* lists the zone's rewards and bosses. It follows the game log like the Exile UI route and keeps its place on side trips (fetch a waypoint, come back) and detours to town. *Settings → Guide route* switches back to Exile UI's compass route. `tools/update-guides.py` fetches both sources.
- Link buttons show each site's icon next to its name (also your own links and the run panel's Wiki / Lab layout buttons): fetched once from the site in the background and cached, muted at rest and in full colour on hover. *Site icons* in the settings turns them off.
- Customizable bar: every part of every layer is a module (links, game log, regex, buttons, currency card, price cards, chart, the guide's columns). *Customize the bar…* (settings or tray) lists the layers from left to right: drag a part to another place, into another layer or to Hidden, or use ◀ ▶ and its layer menu; each part's width can be set from 50 to 200 % of the automatic width; the statues can be switched off. Changes apply at once and are saved. The parts that lead back to the other layers and to the settings stay in their layer.
- The price cards are only in the chart layer now (by default); the main layer has the links, the game log, the regex clipboard and the buttons.
- Links: Wealthy Exile (wealth tracker) for PoE 1; for PoE 2, which has no stash API yet, Exiled Wealth (PoE login and a small Windows scanner)
- Chart layer: the price history moved out of the market layer into a layer of its own (*Chart ▸* in the market layer, or click a price card): the selected currency with its value, 7-day change and low/high in the shown range, a list of all currencies to switch between, a large chart with 7 d / 14 d / 30 d / All. The market layer gives the chart's room to the price cards, which now fill whole columns. The zone guide does not take over while the chart layer is open.
- Windows: the bar now lies on the screen's bottom edge, over the taskbar (*Placement → Bottom edge*, the default). As an app bar Windows always kept it above the taskbar, which left a gap at the bottom once the game hid the taskbar; *Above the taskbar* keeps that behaviour.
- Windows: while the game runs, its window is made borderless and set to the full screen width, from the top of the screen down to the bar (settings / tray: *Fit the game window above the bar*, on by default; off gives the frame back). Use the game's *Windowed* display mode.
- Windows: width of the docked bar in % of the screen, left, centered or right (settings and tray menu)
- Windows build: free placement (tray menu *Placement* or settings): the bar becomes a window on top that you move by dragging an empty spot and resize by dragging its edges; it comes back where you left it. *Back to the bottom* puts it back, *Docked* makes it an app bar again. Everything in the bar follows the window's size: the layout steps follow its width, the sections grow and shrink with it, the type follows its height (smallest bar about 750 × 120 px). The same applies to `--layout none`.
- Windows build: the docked bar shrinks its content to the screen when it would be wider or taller than the strip (small screens, wider fonts), and is put back if something moves it; the tray icon is retried for a minute when Explorer is not ready after login. Placement, drags and the tray are written to `%LOCALAPPDATA%\poe-bar\poe-bar.log`.
- Windows build (test): docks as an app bar at the bottom of the game's screen, tray icon, autostart through the registry; built and smoke-tested with a stand-in game window on GitHub Actions
- AppImage for any x86_64 distribution (tested on Ubuntu 22.04/24.04, Debian 12, Fedora 45, openSUSE Tumbleweed, Alpine 3.24; also without FUSE). Starts in the tray and shows the bar while PoE runs, docked at the bottom of the screen the game is on: layer-shell on Wayland (KDE Plasma, Hyprland, Sway, niri, COSMIC, labwc, Wayfire), a dock window on X11 and GNOME. Tray menu: height, screen, font size, start with login, settings. Links open in the default browser; no KWin, no overlay browser, no trade tool button. Bundles Python, GTK 4 and the Noto Serif fonts with all license texts. Built by `packaging/build-appimage.sh` in a clean Arch root.
- Font size setting (automatic, small, medium, large) in the settings window
- The interface is in English
- Shorter project page
- Zone guide as a second layer of the bar, for PoE 1 and PoE 2, with data from Exile UI (MIT): route of the current zone with compass directions, the next zone, rewards (uncut gems, currency, books, permanent buffs, trials, crafting recipes, PoE 1 quest gems per class), bosses, level recommendation, page buttons. Follows the zone changes from `Client.txt`, finds its place again after skipped zones, keeps the page on detours to town. Switches by itself in the campaign; options for league start or twink, optional rewards and the PoE 1 bandit choice.
- Speedrun timer for the campaign: starts with a new character, pauses in hideout, maps, while AFK and between sessions; splits per act with best times
- Run panel from the game's own log (`logs/Client.txt`, read only): area and area level, run timer that pauses in town and hideout, deaths per run, maps and average time per session, character level with the PoE 1 experience range; links to the wiki, the PoE 1 leveling route and the Labyrinth layout depending on the area. Can be switched off in the settings ("Game log").
- Narrower regex clipboard
- Larger type in the guide, run panel, rates and regex panel; bars lower than 160 px keep the smaller type
- Layout steps start where they fit; below 1880 px the statues give way first
- Trade tool button: Awakened PoE Trade runs under XWayland so its overlay lets clicks through; its web links (e.g. *Trade* in a price check) open in the overlay browser

## 0.2.0 – 2026-11-29
- Own repository; code split into small modules
- Window layout built in: the KWin script is loaded over D-Bus at start and unloaded on exit, nothing is installed
- Always on the main display (KDE priority 1); windows are placed again when the resolution or monitor changes
- Five layouts from 1366 px to ultrawide and 4K; automatic or fixed bar height
- Settings window (gear button or `--settings`): bar height with live resizing of the game window, monitor, animations, browser
- poe.ninja: one request per refresh instead of eleven, history on demand, no requests while no game runs
- Command line: `--demo`, `--size`, `--layout`, `--config`, `--quit-after`, `--settings`

## 0.1.0 – 2026-11-29
- First version as a single file: links, regex clipboard, rates with history, overlay browser
- Salon gallery design with statues, marble and frieze; short, event-driven animations
- Bar and overlay disappear within half a second after the game closes

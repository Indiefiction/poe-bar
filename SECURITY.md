# Security and transparency

This file is the binding list of what PoE Bar does on your computer. A pull request that adds a new file, network, process or D-Bus access must update this list in the same change.

There are two editions (see the README): the source edition for KDE Plasma (KWin places the windows, overlay browser, trade tool button, tray icon) and the AppImage (docks itself, tray icon, default browser). Rows marked *source* or *AppImage* apply to that edition only; what the Windows build does is listed under *Windows build*.

## Reads

| What | Why | Code |
|---|---|---|
| `/proc/<pid>/cmdline` of all processes | detect PoE (the Steam launcher or `PathOfExile*.exe`). Processes that do not match are skipped after two checks. No scanning while the game runs. | `detect.py: detect_game` |
| `/proc/<pid>/stat` of the game process | notice when the game ends (every 300 ms) | `detect.py: pid_alive` |
| `logs/Client.txt` of the running game (found through the game's working directory, the Steam libraries in `steamapps/libraryfolders.vdf`, or `client_log_poe1` / `client_log_poe2` in the config) | run panel: area, area level, run timer, deaths, character level. Only while the game runs; at start at most the last 4 MB, then only new lines (inotify). Chat lines are not evaluated, nothing is stored or sent. | `gamelog.py` |
| `kscreen-doctor -j` (at start and when monitors change; AppImage: only on KDE) | find the main display (KDE priority 1) | `layout/kwin.py: primary_output` |
| *AppImage:* X11 window list (`_NET_CLIENT_LIST`), the game window's `_NET_WM_PID`, class and position, and the RandR outputs, over `$DISPLAY` (XWayland on Wayland desktops) | find the screen the game is on; at the game's start, then every 3 s while it runs. Only reads; no other window is changed. | `screens.py` |
| *Source, PoE 2, in maps:* the X11 window list and the pixels of the game's window (left 62 %, about once a second) over `$DISPLAY` | read the list of an open Verisium Remnant (text by tesseract) and show its prices. The picture stays in memory, is not saved and never leaves the computer; off with `"remnant_hint": false` or the button over the game | `remnantwatch.py` |
| *Source, PoE 2, while the game runs:* the X11 window list and the pixels of the game's window over `$DISPLAY`: the upper 45 % about three times a second, the whole window about four times a second while a stash, inventory, merchant, Ritual or Currency Exchange window is open | recognise the goods in it by their pictures and show their prices; while the mouse stays on a unique or an unknown item, read its tooltip; in a Ritual window also the Tribute, the number of rerolls and what a favour's tooltip says it costs (text by tesseract, which gets only these letters as a temporary picture file, deleted right after). Otherwise the picture stays in memory; it never leaves the computer; off with `"item_prices": false`, the button over the game or the bar's button | `gamewatch.py`, `tooltip.py`, `favours.py` |
| `~/.config/poe-bar/config.json` | settings | `config.py` |
| the game's own settings file (`…/compatdata/<appid>/pfx/…/Documents/My Games/<game>/(poe2_)production_Config.ini`, on Windows `Documents/My Games/<game>/…`) | only the lines `fullscreen=` and `borderless_windowed_fullscreen=`, while the game runs and when the file changes: in those modes the game covers the bar, so the run panel says how to switch to *Windowed*. Read only. | `gamelog.py: display_mode` |
| `src/poe_bar/data/exile-ui/*.json` (part of PoE Bar) | zone guide: route, areas and quest gem rewards from Exile UI, unchanged copies with SHA-256 in `SOURCE.md`; only `tools/update-guides.py`, run by hand, downloads them | `guide.py` |
| `src/poe_bar/data/poe2-leveling/*.html` (part of PoE Bar) | PoE 2 campaign checklist from domistae's PoE2 Guide, unchanged copies with SHA-256 in `SOURCE.md`; only the guide text is read (no scripts run, no styles, no images), and only `tools/update-guides.py`, run by hand, downloads them | `guide.py: ChecklistData` |

## Writes

| Path | Content |
|---|---|
| `~/.config/poe-bar/config.json` | settings and regex searches |
| `~/.cache/poe-bar/rates.json` | last fetched rates |
| `~/.cache/poe-bar/runeshapes.json` | last fetched prices of the Expedition rewards |
| `~/.cache/poe-bar/pricebook.json` | last fetched prices of all goods and uniques |
| `~/.cache/poe-bar/tribute.json` | *source, Windows:* what favours cost, what deferring and a reroll cost, how much Tribute the last twelve maps brought and a mark for the current map, all of it read from the Ritual window. Never sent anywhere; off with `"ritual_plan": false` |
| `~/.cache/poe-bar/items/` | the item pictures the goods are recognised by (about 1100, 14 MB) |
| `~/.cache/poe-bar/icons/` | currency icons |
| `~/.cache/poe-bar/favicons/` | site icons of the link buttons (PNG, at most 64 px); an empty `.none` file marks a site without an icon for a week |
| `~/.cache/poe-bar/emotes/` | *Twitch chat, only if you use it:* emote images (PNG or GIF, at most 512 KB each) |
| `~/.cache/poe-bar/textures/` | generated marble textures |
| `~/.cache/poe-bar/kwin/poe-layout.js` | filled-in copy of the KWin script; only `OUTPUT` and `BAR_HEIGHT` are replaced |
| `~/.cache/poe-bar/guide.json` | zone guide: current page (PoE 2 also the checklist position) and speedrun timer (times per act, best times) per game |
| `~/.local/share/poe-bar/browser-profile/` | *source:* the overlay browser's own Firefox profile |
| `~/.config/autostart/poe-bar-appimage.desktop` | *AppImage:* only if you turn on *start with login*; starts the AppImage file (`$APPIMAGE`). Turning it off deletes the file. |
| `~/.config/autostart/poe-bar.desktop` | *source:* only if you turn on *start with login* (tray menu); starts the checkout's `poe-bar` launcher. Turning it off deletes the file. |

## Network (HTTPS GET only)

| Destination | When |
|---|---|
| `poe.ninja/<game>/api/data/index-state` | league list, at most every 6 hours |
| `api.github.com/repos/Indiefiction/poe-bar/releases` | Windows build and AppImage only: *Updates → Check for updates…* (tray menu, settings), or once a day after *Look once a day* is switched on (off by default). Sends no data of yours but the program's name as User-Agent |
| `github.com/Indiefiction/poe-bar/releases/download/…` (and GitHub's file server it sends on to) | only after *Update and restart*: the new build and its `.sha256` |
| `poe.ninja/<game>/api/economy/exchange/current/overview` | rates, every 10 minutes and only while the game runs |
| `poe.ninja/poe2/api/economy/exchange/current/overview` for six item groups | Expedition prices: only when the list is opened or remnants are being read, at most every 10 minutes |
| `poe.ninja/poe2/api/economy/exchange/current/overview` for 14 item groups and `…/stash/current/item/overview` for 8 kinds of uniques | prices in the game's windows: at the first start and when such a window is open, at most every 30 minutes (uniques: every 3 hours) or when you click ⟳; three requests at a time |
| `assets.poe.ninja/…`, `web.poecdn.com/…` | item pictures, once each |
| `poe.ninja/<game>/api/economy/exchange/current/details` | history of one currency, only when you click it; cached for 1 hour |
| `api.poe2scout.com/poe2/Leagues/<league>/Items/<number>/History` | PoE 2: hourly prices of that currency for the chart, cached for 1 hour; `…/Items` (the numbers of the items) at most once a day |
| the same address for about 200 goods, and `poe.ninja/poe2/api/economy/stash/current/item/history` for about 80 uniques | PoE 2, layer *Top 30*: only while it is shown, at most once an hour or when you click ⟳; three requests at a time |
| `api.poe2scout.com/poe2/Leagues/<league>/Items/<number>/DailyStatsHistory` of the Divine Orb | PoE 2, layer *Top 30*: the day the league began, asked once per league |
| `web.poecdn.com/gen/image/…`, for PoE 2 `assets.poe.ninja/…` | currency icons, once |
| `www.poe2wiki.net/w/api.php` (Cargo query of item names, 40 per request) | PoE 2: what each priced thing does, for the market's tooltips and window; at most once a week per name, kept in `~/.cache/poe-bar/wiki.json` |
| `poe2db.tw/us/<name>` | only when you click *poe2db* in the market window (opens in the browser) |
| the sites of the link buttons (built-in and your own `extra_links_*`, plus the run panel's wiki / poelab buttons) | site icons, once per site: the link's page and, if it names no icon, the site's start page (at most 256 KB each, only to find `<link rel="icon">`), then the icon itself (at most 1 MB) or `/favicon.ico`. Cached; switched off with *Site icons* in the settings (`"site_icons": false`). |

### Twitch chat (only if you add it to the bar and set a channel)

| Destination | When |
|---|---|
| `irc.chat.twitch.tv:6697` (TLS) | while the chat is part of the bar, a channel is set (`twitch_channel`) and the bar is shown. Anonymous and read only: the nick is `justinfan<random number>`, no password or token; PoE Bar sends only `CAP REQ` (tags, commands), `NICK`, `JOIN #<channel>` and `PONG`. Nothing is ever sent to the channel. |
| `7tv.io/v3/emote-sets/global`, `7tv.io/v3/users/twitch/<room-id>` | 7TV emote names, when the chat starts and once per channel (off: `"twitch_7tv": false`) |
| `api.betterttv.net/3/cached/emotes/global`, `…/3/cached/users/twitch/<room-id>` | BTTV emote names, the same (off: `"twitch_bttv": false`) |
| `api.frankerfacez.com/v1/set/global`, `…/v1/room/id/<room-id>` | FFZ emote names, the same (off: `"twitch_ffz": false`) |
| `cdn.7tv.app`, `cdn.betterttv.net`, `cdn.frankerfacez.com`, `static-cdn.jtvnw.net` | an emote's image, once, the first time it appears in the chat; cached |

The room id comes from the chat itself (`ROOMSTATE`). Other config keys: `twitch_enabled`, `twitch_time`, `twitch_font`.

No telemetry, no background updates, no update checks, no other destinations. Requests send only PoE Bar's User-Agent, no cookies. The overlay browser (source, Windows) or your default browser (AppImage) loads the pages you click.

## D-Bus (KDE, source edition)

| Call | Why |
|---|---|
| `org.kde.kwin.Scripting.loadScript / start / unloadScript` | load the layout script at start, unload it on exit; on exit also run `kwin/poe-restore.js` once (maximizes the game again, closes the overlay browser) and unload it half a second later |
| `org.kde.kglobalaccel.Component.invokeShortcut` | show, hide or close the overlay browser |
| `org.freedesktop.DBus.NameHasOwner("org.kde.KWin")` | check whether KWin is running |

PoE Bar itself offers two actions on the session bus (`org.gtk.Actions` on `local.poebar`): `settings` opens the settings window, `open-url` opens an `http`/`https` link like one of its link buttons. The trade tools reach `open-url` through `src/poe_bar/shims/xdg-open` (see below).

The KWin script (`src/poe_bar/kwin/poe-layout.js`) only sets position, size, border and fullscreen state of the PoE windows, the bar and the overlay browser, and registers four shortcuts.

## AppImage: compositor and D-Bus

- **Docking:** on Wayland the bar asks the compositor for a layer-shell surface (gtk4-layer-shell, namespace `dock`, so KWin treats it as a panel): anchored to the bottom of one screen, with an exclusive zone of its height, so maximized windows end above it. On X11 (and GNOME, through XWayland) it sets its own window to type `DOCK` with `_NET_WM_STRUT_PARTIAL` and moves it to the bottom of the screen. Only the bar's own surface is configured.
- **Game window on KDE Plasma:** a game in *Windowed* mode keeps its own size and would run on behind the bar. If KWin is on the session bus (`NameHasOwner("org.kde.KWin")`) and `fit_game` is not `false` in the config, the AppImage loads `kwin/poe-fit.js` with `org.kde.kwin.Scripting.loadScript / start` (name `poe-bar-fit`). That script only sets border, fullscreen state, position and size of the PoE windows (Steam class `steam_app_238960` / `steam_app_2694490`, or the game's `.exe` as class): the free area of their screen above the bar and any panel, again whenever that area changes. It also follows the mouse position (`workspace.cursorPosChanged`): at the bottom edge across the bar it raises the Plasma panels under the bar (stacking only), and the bar again once the mouse has left them. The filled-in copy it loads (`BAR_PID`, PoE Bar's process id, to tell the bar from other panels) is `~/.cache/poe-bar/kwin/poe-fit.js`. On exit it is unloaded and `kwin/poe-restore.js` runs once, as in the source edition (the game maximized again).
- **Tray icon:** PoE Bar offers `org.kde.StatusNotifierItem` (`/StatusNotifierItem`) and `com.canonical.dbusmenu` (`/MenuBar`) under the name `org.kde.StatusNotifierItem-<pid>-1` and registers it with `org.kde.StatusNotifierWatcher`. Both editions have it. Menu clicks change only PoE Bar's own settings; *Language / Sprache* saves the choice and starts PoE Bar anew in its own process (`os.execv`, same program and arguments).
- **Actions:** `org.gtk.Actions` on `local.poebar.appimage`: `settings` and `open-url` as above; nothing calls `open-url` in this edition.
- **Fonts:** the bundled Noto Serif fonts are added to fontconfig for this process only; nothing is installed.

## Windows build

Built by `.github/workflows/windows.yml` on GitHub Actions.

- **Reads:** the process list (`CreateToolhelp32Snapshot`: names and ids), the program path of `PathOfExile*.exe` (`QueryFullProcessImageNameW`, to tell PoE 1 from PoE 2 and find `logs\Client.txt` next to it), whether it still runs (`GetExitCodeProcess`), where its windows are (`EnumWindows`, `GetWindowRect`, `MonitorFromWindow`). Nothing else of the game is touched.
- **The game's picture (PoE 2):** `gamewatch.py` and `remnantwatch.py` look at it as in the source edition (what, how often and how to turn it off: see *Reads*), as processes of their own (`PoE-Bar.exe --watch …`). `wingrab.py` asks Windows for a copy of the game window's contents (`PrintWindow`); whether a title plate is still there is looked up on the screen at that place (`BitBlt`). Only while the game or PoE Bar is in front. If the copy stays empty, the game window's area is copied from the screen instead. No picture leaves the computer.
- **Windows over the game** (`winover.py`): the bar's own windows, placed ten times a second where the game's window is (`GetClientRect`, `GetForegroundWindow`), put away while another program is in front. Price tags and map timer let mouse and keyboard through (`WS_EX_TRANSPARENT`). If one of these windows got the keyboard, the game's window gets it back (`SetForegroundWindow`); nothing is ever typed or clicked into the game. If the picture has to come from the screen, they are left out of screen copies (`SetWindowDisplayAffinity`).
- **Hotkey** (`RegisterHotKey`): Win+Shift+B while a game runs. No keyboard hook, no other key is seen.
- **Browser over the game** (`winbrowser.py`): starts Firefox (else Edge or Chrome; path from the registry's *App Paths*) with a profile of its own in `%LOCALAPPDATA%\poe-bar\browser-profile`, moves only that browser's window over the game and closes it when the game ends. Its process ids and start times are kept in `browser.json` beside it, so that your normal browser is never taken for it.
- **Trade tool button:** opens the start menu entry *Awakened PoE Trade* or *Exiled Exchange 2*.
- **Docking:** the bar registers its own window as an app bar (`SHAppBarMessage`): Windows keeps the strip at the bottom of one screen free, like for the taskbar. It is given back while the bar is hidden and on exit.
- **Tray icon:** `Shell_NotifyIconW` with a hidden window of PoE Bar for its clicks.
- **Writes:** settings in `%APPDATA%\poe-bar\config.json`, cache in `%LOCALAPPDATA%\poe-bar\cache\`, messages in `%LOCALAPPDATA%\poe-bar\*.log`. *Start with login* writes the value `PoE Bar` under `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run` (pointing at `PoE-Bar.exe`); turning it off deletes it.
- **Fonts:** the bundled Noto Serif fonts are added for this process only (Pango's font map, or `AddFontResourceExW` with `FR_PRIVATE`); nothing is installed.
- **Not signed:** the build has no code signature, so Windows SmartScreen warns on the first start. Check the SHA-256 checksum next to the download.
- **Self-update** (`selfupdate.py`, `update.ps1`): only when you click *Update and restart*. The zip goes beside the program folder and must match the release's `.sha256`; it is unpacked to `PoE-Bar.new` (paths outside it are refused). A copy of `update.ps1` in `%TEMP%` waits until PoE Bar has ended, renames the program folder to `PoE-Bar.old`, the new one to the program folder and starts the new `PoE-Bar.exe`; if the swap fails, the old folder is put back. It writes to `%LOCALAPPDATA%\poe-bar\update.log`. Without a signature the check proves only that the download is whole: what is installed is what GitHub serves over HTTPS for this repository. A folder PoE Bar may not write beside (e.g. under *Program Files*) is not updated.

## Processes

- *AppImage:* hands links you click to the desktop's default browser (`Gio.AppInfo.launch_default_for_uri`). Programs it starts get an environment without the AppImage's library paths.
- *Source:* starts Firefox with its own profile (`--profile`, `--class local.poebar.browser`) when you click a link.
- *Source:* ends exactly those Firefox processes when the game ends: first gracefully through KWin, after 3 seconds with `SIGTERM`.
- *Source:* starts the trade tool of the running game (`awakened-poe-trade` or `exiled-exchange-2`) when you click its button, with two additions to its environment:
  - `AWAKENED_POE_TRADE_OZONE_PLATFORM=x11`: Awakened PoE Trade runs under XWayland, the only way its overlay lets clicks through to the game.
  - `src/poe_bar/shims` first in `PATH`: its `xdg-open` hands web links of the tool (such as the *Trade* button of a price check) to the bar, which opens them in the overlay browser. Files, folders, `localhost` pages and everything else go to the system `xdg-open` unchanged.

## What PoE Bar does not do

- no access to game memory, no input to the game, no automation
- no changes to game files or the game client
- no accounts, no passwords, no data sent to third parties (the Twitch chat only names the channel it reads)

## Reporting a vulnerability

Please do not open a public issue. Use *Security → Report a vulnerability* in the GitHub repository (private report).

## The AppImage

- **On KDE Plasma** (KWin on D-Bus and X11 for the game) the AppImage runs like the source edition: everything under *Reads*, *D-Bus (KDE, source edition)* and *Processes* applies to it as well, with the bundled tesseract. `"appimage_full": false` in the config (or `POEBAR_APPIMAGE_FULL=0`) keeps it to the docking edition.
- **Build:** `packaging/build-appimage.sh` builds it in a clean Arch Linux root (official bootstrap image, signature checked) without root rights. The libraries come unchanged from Arch packages; their names and versions are listed in `share/doc/poe-bar/packages.txt` inside the AppImage and next to each release. PoE Bar's own code is plain Python and can be read after `--appimage-extract`.
- **Bundled libraries and updates:** the AppImage carries its own Python, GTK, OpenSSL and C library. Security fixes in these reach you only with a new PoE Bar release: *Updates → Check for updates…* in the tray menu fetches it (or once a day, if you switch that on). The new AppImage must match the release's `.sha256` and begin like a program (ELF); it takes the old one's name, the old one is kept beside it as `<name>.old`. Like the Windows build it is not signed: the check proves only that the download is whole.
- **Verifying:** each release comes with a SHA-256 checksum (`sha256sum -c PoE-Bar-<version>-x86_64.AppImage.sha256`). Planned: building releases in a public GitHub Actions run with a build attestation (`gh attestation verify`).
- **Certificates:** HTTPS uses the system's CA certificates (`/etc/ssl/certs`, `/etc/pki/…`). If there are none, the rates stay empty and the bar says so.

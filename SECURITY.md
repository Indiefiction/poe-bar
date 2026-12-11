# Security and transparency

This file is the binding list of what PoE Bar does on your computer. A pull request that adds a new file, network, process or D-Bus access must update this list in the same change.

There are two editions (see the README): the source edition for KDE Plasma (KWin places the windows, overlay browser, trade tool button, tray icon) and the AppImage (docks itself, tray icon, default browser). Rows marked *source* or *AppImage* apply to that edition only.

## Reads

| What | Why | Code |
|---|---|---|
| `/proc/<pid>/cmdline` of all processes | detect PoE (the Steam launcher or `PathOfExile*.exe`). Processes that do not match are skipped after two checks. No scanning while the game runs. | `detect.py: detect_game` |
| `/proc/<pid>/stat` of the game process | notice when the game ends (every 300 ms) | `detect.py: pid_alive` |
| `logs/Client.txt` of the running game (found through the game's working directory, the Steam libraries in `steamapps/libraryfolders.vdf`, or `client_log_poe1` / `client_log_poe2` in the config) | run panel: area, area level, run timer, deaths, character level. Only while the game runs; at start at most the last 4 MB, then only new lines (inotify). Chat lines are not evaluated, nothing is stored or sent. | `gamelog.py` |
| `kscreen-doctor -j` (at start and when monitors change; AppImage: only on KDE) | find the main display (KDE priority 1) | `layout/kwin.py: primary_output` |
| *AppImage:* X11 window list (`_NET_CLIENT_LIST`), the game window's `_NET_WM_PID`, class and position, and the RandR outputs, over `$DISPLAY` (XWayland on Wayland desktops) | find the screen the game is on; at the game's start, then every 3 s while it runs. Only reads; no other window is changed. | `screens.py` |
| `~/.config/poe-bar/config.json` | settings | `config.py` |
| the game's own settings file (`…/compatdata/<appid>/pfx/…/Documents/My Games/<game>/(poe2_)production_Config.ini`, on Windows `Documents/My Games/<game>/…`) | only the lines `fullscreen=` and `borderless_windowed_fullscreen=`, while the game runs and when the file changes: in those modes the game covers the bar, so the run panel says how to switch to *Windowed*. Read only. | `gamelog.py: display_mode` |
| `src/poe_bar/data/exile-ui/*.json` (part of PoE Bar) | zone guide: route, areas and quest gem rewards from Exile UI, unchanged copies with SHA-256 in `SOURCE.md`; only `tools/update-guides.py`, run by hand, downloads them | `guide.py` |
| `src/poe_bar/data/poe2-leveling/*.html` (part of PoE Bar) | PoE 2 campaign checklist from domistae's PoE2 Guide, unchanged copies with SHA-256 in `SOURCE.md`; only the guide text is read (no scripts run, no styles, no images), and only `tools/update-guides.py`, run by hand, downloads them | `guide.py: ChecklistData` |

## Writes

| Path | Content |
|---|---|
| `~/.config/poe-bar/config.json` | settings and regex searches |
| `~/.cache/poe-bar/rates.json` | last fetched rates |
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
| `poe.ninja/<game>/api/economy/exchange/current/overview` | rates, every 10 minutes and only while the game runs |
| `poe.ninja/<game>/api/economy/exchange/current/details` | history of one currency, only when you click it; cached for 1 hour |
| `web.poecdn.com/gen/image/…` | currency icons, once |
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

No telemetry, no background updates, no update checks, no other destinations. Requests send only PoE Bar's User-Agent, no cookies. The overlay browser (source) or your default browser (AppImage) loads the pages you click.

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

Work in progress (branch `windows`, built by `.github/workflows/windows.yml`).

- **Reads:** the process list (`CreateToolhelp32Snapshot`: names and ids), the program path of `PathOfExile*.exe` (`QueryFullProcessImageNameW`, to tell PoE 1 from PoE 2 and find `logs\Client.txt` next to it), whether it still runs (`GetExitCodeProcess`), where its windows are (`EnumWindows`, `GetWindowRect`, `MonitorFromWindow`). Nothing else of the game is touched.
- **Docking:** the bar registers its own window as an app bar (`SHAppBarMessage`): Windows keeps the strip at the bottom of one screen free, like for the taskbar. It is given back while the bar is hidden and on exit.
- **Tray icon:** `Shell_NotifyIconW` with a hidden window of PoE Bar for its clicks.
- **Writes:** settings in `%APPDATA%\poe-bar\config.json`, cache in `%LOCALAPPDATA%\poe-bar\cache\`, messages in `%LOCALAPPDATA%\poe-bar\poe-bar.log`. *Start with login* writes the value `PoE Bar` under `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run` (pointing at `PoE-Bar.exe`); turning it off deletes it.
- **Fonts:** the bundled Noto Serif fonts are added for this process only (Pango's font map, or `AddFontResourceExW` with `FR_PRIVATE`); nothing is installed.
- **Not signed:** the build has no code signature yet, so Windows SmartScreen warns on the first start. Check the SHA-256 checksum next to the download.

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

- **Build:** `packaging/build-appimage.sh` builds it in a clean Arch Linux root (official bootstrap image, signature checked) without root rights. The libraries come unchanged from Arch packages; their names and versions are listed in `share/doc/poe-bar/packages.txt` inside the AppImage and next to each release. PoE Bar's own code is plain Python and can be read after `--appimage-extract`.
- **Bundled libraries and updates:** the AppImage carries its own Python, GTK, OpenSSL and C library. Security fixes in these reach you only with a new PoE Bar release; it does not update itself. Use the newest release.
- **Verifying:** each release comes with a SHA-256 checksum (`sha256sum -c PoE-Bar-<version>-x86_64.AppImage.sha256`). Planned: building releases in a public GitHub Actions run with a build attestation (`gh attestation verify`).
- **Certificates:** HTTPS uses the system's CA certificates (`/etc/ssl/certs`, `/etc/pki/…`). If there are none, the rates stay empty and the bar says so.

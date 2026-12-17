# PoE Bar

A lightweight bar for Linux and Windows that sits below **Path of Exile 1 and 2**: links for the game you are playing, a regex clipboard and live currency rates with price history.

![PoE Bar under Path of Exile 2](docs/assets/img/bar.png)

Open source (MIT) · AppImage for any Linux distribution · Windows build (test) · PoE 1 and PoE 2 · **[Project page](https://indiefiction.github.io/poe-bar/)**

> PoE Bar is a fan project and is not affiliated with or endorsed by Grinding Gear Games.

## Features

- **Links for the running game**, each with its site's icon: Trade (current league), poe.ninja, poedb / poe2db, Path of Building in the browser (pob.cool), poe.re (PoE 1) / Renly's Tools (PoE 2), FilterBlade, Craft of Exile, a wealth tracker (Wealthy Exile for PoE 1, Exiled Wealth for PoE 2), bug forum, Timeless and Cluster Jewel calculators (PoE 1), plus your own
- **Overlay browser:** a separate Firefox profile placed exactly over the game window; `Meta+Shift+B` shows or hides it
- **Run panel:** reads the game's own `logs/Client.txt` (read only): current area and area level, a run timer that pauses in town and hideout, deaths, maps and average time per session, and links to the wiki, the PoE 1 leveling route or the Labyrinth layout depending on where you are
- **Zone guide (second layer):** in the campaign the bar switches to a guide for the zone you are in, for PoE 1 and PoE 2: the fastest route with compass directions, the next zone, rewards (uncut gems, currency, books, permanent buffs, trials, crafting recipes, PoE 1 quest gems for your class), bosses, area level against the recommended level, and a speedrun timer with splits per act and best times (it starts by itself when a new character enters the first zone; right-click its card to reset it). For PoE 2 (1.0, Acts 1–6, no interludes) the route is by default the checklist of [domistae's PoE2 Guide](https://domistae.github.io/poe2-leveling/) for Acts 1–4 and PoE Bar's own pages for Acts 5–6: steps with their rewards, tips, the zone's *visual cue* for finding the way and notes for the current league; it follows side trips (fetch a waypoint, come back) without skipping ahead. *Settings → Guide route* switches PoE 2 to Exile UI's compass route. Data from [Exile UI](https://github.com/Lailloken/Exile-UI) and [poe2-leveling](https://github.com/domistae/poe2-leveling) (both MIT). Back to links and prices with *Market*, to the guide with *Guide ▸*.
- **Trade tool button:** starts Awakened PoE Trade or Exiled Exchange 2 so that their overlay lets clicks through and their web links open in the overlay browser
- **Regex clipboard:** up to nine searches per game; click copies, right-click edits; warns above 250 characters
- **Currency rates:** Divine Orb rate plus the most valuable traded currencies with their 7-day trend; *Chart ▸* or a click on a price card opens the chart layer: price history over 7 / 14 / 30 days or the league, low and high, all currencies to switch between
- **Two themes:** *Salon* (dark marble, statues, mouldings) or *Calm* (flat, plain type, less visual clutter)
- **Language:** English or German
- **Twitch chat (optional):** read only and anonymous, with Twitch, 7TV, BTTV and FFZ emotes (animated); add it in settings → Twitch or drag it in while editing the bar
- **Customizable, right on the bar:** every card, every link and every button is an element of its own. *Edit the bar…* (tray) dims the bar and frames them: drag a part to another place, onto a layer tab (Main / Chart / Guide) or onto the *Hidden* tray; drag a part's right edge for its width; × hides it, right-click for more; Undo (Ctrl+Z), Default, statues, Done (Esc). *Customize the bar (list)…* shows the same as lists in a window
- **Window layout:** game on top, bar below, browser over the game, always on the main display
- **Settings (gear button, tray or `--settings`):** in pages: General, Bar, Zone guide, Links (with an editor for your own links), Twitch, Advanced (path to Client.txt, config folder, reset all); right-click on the bar for the quick menu
- **Any resolution:** five layouts from 1366 px wide to ultrawide and 4K; re-arranges itself when the resolution changes
- **Light on resources:** about 0.5 % of one CPU core with animations, 0.0 % without

## Two editions

| | AppImage | From source |
|---|---|---|
| Runs on | any x86_64 distribution (tested: Ubuntu 22.04/24.04, Debian 12, Fedora 45, openSUSE Tumbleweed, Alpine 3.24) | KDE Plasma 6 |
| Placement | the bar docks itself at the bottom of the screen the game is on, across its whole width (layer-shell on Wayland, a dock window on X11); a maximized game ends above it; on KDE Plasma a small KWin script fits the game window into the space above the bar | a KWin script places game, bar and overlay browser |
| Controls | tray icon: height, screen, font size, language, start with login, settings | tray icon (the same, plus the overlay browser), gear button, settings window |
| Links | default browser | overlay browser over the game, or default browser |
| Trade tool button | – | yes |

Layer-shell docking works on KDE Plasma, Hyprland, Sway, niri, COSMIC, labwc and Wayfire. GNOME has no layer-shell; there the bar runs through XWayland as a dock window, and the tray icon needs the *AppIndicator support* extension.

## Quick start

### AppImage

```bash
chmod +x PoE-Bar-*-x86_64.AppImage
./PoE-Bar-*-x86_64.AppImage
```

It starts in the tray and shows the bar while PoE 1 or PoE 2 runs. In the game, set *Options → Graphics → Display mode* to **Windowed**. On KDE Plasma the game window then loses its border and fills the space above the bar, also when the bar changes its height; elsewhere maximize it. In *Windowed Fullscreen* or *Fullscreen* the game always takes the whole screen and covers the bar; the run panel then says so. Opening the AppImage a second time opens the settings.

### Windows (test build)

Unpack `PoE-Bar-*-windows-x64.zip` and start `PoE-Bar\PoE-Bar.exe`. It is not signed yet: SmartScreen asks once (*More info → Run anyway*). Like the AppImage it starts in the tray and docks the bar at the bottom of the game's screen as an app bar, the strip Windows keeps free like for the taskbar; run the game **Windowed** and maximized. By default the bar lies on the bottom edge of the screen, over the taskbar, and while the game runs PoE Bar makes the game window borderless and fits it exactly above the bar (full width, screen height minus the bar); in the game, use *Display mode: Windowed*. The bar's width (in % of the screen, left/centered/right) is in the settings and the tray menu; *Placement → Above the taskbar* docks it as an app bar instead, and *Fit the game window* can be switched off. To put the bar anywhere, choose *Placement → Free* in the tray menu (or the settings): drag an empty spot to move it, drag its edges to resize it, and everything in it adapts to the new size; *Back to the bottom* resets it. Windows 11 puts new tray icons behind the **^** arrow; to keep it visible, turn on *PoE Bar* under *Settings → Personalization → Taskbar → Other system tray icons*. Settings live in `%APPDATA%\poe-bar`. Built by `packaging/windows/build.sh` on GitHub Actions (`.github/workflows/windows.yml`), which also runs a smoke test with a stand-in game window.

### From source (KDE Plasma 6)

```bash
# Arch / CachyOS
sudo pacman -S --needed python-gobject python-cairo gtk4 noto-fonts firefox git

git clone https://github.com/Indiefiction/poe-bar.git
cd poe-bar
./poe-bar --demo poe2 --quit-after 30   # preview without the game
./poe-bar                               # normal use: appears once PoE is running
```

In the game, set *Options → Graphics → Display mode* to **Windowed** (KWin then removes the border and puts the game above the bar; *Windowed Fullscreen* always covers the whole screen). The ⏻ button quits the bar and maximizes the game again; the button next to it (arrow onto a line) only hides the bar, the game window keeps its place, and a click on the tray icon shows the bar again. While it is hidden, the map timer stands beside the clock in the game (PoE 1: in the free strip); the tray menu turns it off. To start the bar with your desktop, create `~/.config/autostart/poe-bar.desktop` with `Exec=/path/to/poe-bar`.

### Command line

| Option | Effect |
|---|---|
| `--settings` | open the settings window (in the running bar, if there is one) |
| `--demo poe1\|poe2` | behave as if the game were running (testing, screenshots) |
| `--size 1920x1080` | simulate a different main display |
| `--layout auto\|kwin\|dock\|none` | window layout backend |
| `--edition pc\|appimage` | run the AppImage edition from source (tests) |
| `--config PATH` | use another config file |
| `--quit-after SECONDS` | quit after a while |

## Configuration

`~/.config/poe-bar/config.json`. The important settings are also in the settings window.

| Key | Default | Meaning |
|---|---|---|
| `bar_height` | `"auto"` | height in px (120–320) or `"auto"` ≈ one ninth of the screen height |
| `monitor` | `"primary"` | source edition: main display (KDE priority 1) or a connector name such as `"DP-2"` |
| `dock_monitor` | `"game"` | AppImage: the screen the game is on, `"primary"` or a connector name |
| `font_size` | `"auto"` | `"small"`, `"medium"`, `"large"` (needs a bar of 170 px); `"auto"`: small below 160 px |
| `animations` | `true` | short effects on or off |
| `game_log` | `true` | run panel and zone guide from the game's `logs/Client.txt` |
| `mini_timer` | `true` | source edition: small map timer (time, deaths) beside the game's clock while the bar is hidden |
| `guide_auto` | `true` | show the zone guide by itself in the campaign, the market layer in hideout and maps |
| `guide_leaguestart` | `true` | guide route for a new league (`false`: twink run with gear) |
| `guide_optionals` | `true` | show optional rewards in the guide |
| `guide_bandit` | `"none"` | PoE 1 bandit choice for the guide: `none`, `alira`, `kraityn`, `oak` |
| `client_log_poe1`, `client_log_poe2` | found automatically | path of `Client.txt` if the game is not in a Steam library |
| `animation_fps` | `15` | frame rate during an effect |
| `browser` | `"overlay"` | source edition: `"default"` opens links in your normal browser |
| `layout` | `"auto"` | force `"kwin"`, `"dock"` or `"none"` |
| `league_poe1`, `league_poe2` | current league | force a league |
| `currencies_poe1`, `currencies_poe2` | automatic | your own selection, e.g. `["mirror-of-kalandra"]` |
| `extra_links_poe1`, `extra_links_poe2` | – | `[["Name", "https://…", "Tooltip"]]` |

## Project layout

```
poe-bar                     start script (run from source)
src/poe_bar/
  app.py                    window, links, regex, rates, game detection, layouts per screen width
  settings.py               settings window
  edition.py                source edition or AppImage edition
  dock.py                   docks the bar: layer-shell (Wayland) or X11 dock window
  screens.py                finds the game window's screen over X11 (read only)
  tray.py                   tray icon (StatusNotifierItem + DBusMenu over D-Bus)
  autostart.py              AppImage: XDG autostart entry
  fonts.py                  AppImage: adds the bundled Noto Serif fonts for this process
  detect.py                 detects PoE via /proc (read only)
  gamelog.py                reads the game's Client.txt for the run panel (read only)
  minitimer.py              the map timer's own small window while the bar is hidden (pc)
  guide.py                  zone guide: route, rewards, progress, speedrun timer
  data/exile-ui/            guide data from Exile UI (MIT), unchanged; see SOURCE.md
  data/poe2-leveling/       PoE 2 campaign checklist from domistae's PoE2 Guide (MIT), unchanged; see SOURCE.md
  data/poe-bar/             PoE 2 1.0 Acts 5-6 (areas, pages, checklist), PoE Bar's own; sources in SOURCE.md
  shims/xdg-open            hands web links of the trade tools to the bar
  economy.py                poe.ninja client (one request per refresh)
  chart.py                  price history chart
  gallery.py                statue niches, pilasters, frieze
  gfx.py                    drawing helpers, marble generator, animation clock
  style.py                  GTK CSS
  layout/                   window layout backends (kwin, dock, none)
  kwin/poe-layout.js        KWin script, loaded at runtime
  assets/                   statue photos (CC BY 2.0)
tools/update-guides.py      fetches the guide data from Exile UI and poe2-leveling (by hand, pinned commits)
tools/build-act56.py        writes PoE Bar's own PoE 2 Act 5/6 guide data (data/poe-bar/)
packaging/build-appimage.sh builds the AppImage in a clean Arch root (see PLAN-AppImage.md)
packaging/tests/            test runs in an invisible nested KWin and in other distributions
docs/                       project page (GitHub Pages)
```

## Transparency

[SECURITY.md](SECURITY.md) lists everything PoE Bar reads, writes, sends over the network and asks KDE to do. In short:
- It reads `/proc` to detect the game, and the game's own `logs/Client.txt` for the run panel.
- It talks only to `poe.ninja` and `web.poecdn.com`.
- Source edition: it loads a KWin script over D-Bus at start and unloads it on exit.
- AppImage: it asks X11 where the game window is, shows a tray icon over D-Bus and, if you turn it on, writes an autostart entry. On KDE it loads a KWin script that fits the game window above the bar, and unloads it on exit.
- It does not read game memory, send input to the game or modify game files.

## Performance

| State | CPU (one core) |
|---|---|
| No game running | about 0.01 % (scan for new processes every 2 s, no downloads) |
| Game running, animations on | about 0.5 % |
| Game running, animations off | 0.0 % |
| AppImage (software rendering), game running | about 0.2 % |

## Contributing

Bug reports and ideas are welcome as issues. See [CONTRIBUTING.md](CONTRIBUTING.md) for pull requests.

## License and credits

- Code: [MIT](LICENSE)
- Zone guide data: Exile UI and poe2-leveling (domistae), MIT
- Statue photos: ketrin1407 via Wikimedia Commons, CC BY 2.0
- AppImage: bundled libraries under their own licenses (LGPL, PSF, Apache 2.0, MIT, …), Noto Serif fonts (OFL 1.1); all license texts are inside the AppImage
- Currency data: poe.ninja; currency icons © Grinding Gear Games, loaded at runtime and not redistributed

Details in [CREDITS.md](CREDITS.md).

*Path of Exile is a trademark of Grinding Gear Games. PoE Bar is a fan project, not affiliated with or endorsed by Grinding Gear Games.*

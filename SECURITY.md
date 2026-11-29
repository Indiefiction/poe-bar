# Security and transparency

This file is the binding list of what PoE Bar does on your computer. A pull request that adds a new file, network, process or D-Bus access must update this list in the same change.

## Reads

| What | Why | Code |
|---|---|---|
| `/proc/<pid>/cmdline` of all processes | detect PoE (the Steam launcher or `PathOfExile*.exe`). Processes that do not match are skipped after two checks. No scanning while the game runs. | `detect.py: detect_game` |
| `/proc/<pid>/stat` of the game process | notice when the game ends (every 300 ms) | `detect.py: pid_alive` |
| `kscreen-doctor -j` (at start and when monitors change) | find the main display (KDE priority 1) | `layout/kwin.py: primary_output` |
| `~/.config/poe-bar/config.json` | settings | `config.py` |

## Writes

| Path | Content |
|---|---|
| `~/.config/poe-bar/config.json` | settings and regex searches |
| `~/.cache/poe-bar/rates.json` | last fetched rates |
| `~/.cache/poe-bar/icons/` | currency icons |
| `~/.cache/poe-bar/textures/` | generated marble textures |
| `~/.cache/poe-bar/kwin/poe-layout.js` | filled-in copy of the KWin script; only `OUTPUT` and `BAR_HEIGHT` are replaced |
| `~/.local/share/poe-bar/browser-profile/` | the overlay browser's own Firefox profile |

## Network (HTTPS GET only)

| Destination | When |
|---|---|
| `poe.ninja/<game>/api/data/index-state` | league list, at most every 6 hours |
| `poe.ninja/<game>/api/economy/exchange/current/overview` | rates, every 10 minutes and only while the game runs |
| `poe.ninja/<game>/api/economy/exchange/current/details` | history of one currency, only when you click it; cached for 1 hour |
| `web.poecdn.com/gen/image/…` | currency icons, once |

No telemetry, no background updates, no other destinations. The overlay browser loads the pages you click.

## D-Bus (KDE)

| Call | Why |
|---|---|
| `org.kde.kwin.Scripting.loadScript / start / unloadScript` | load the layout script at start, unload it on exit |
| `org.kde.kglobalaccel.Component.invokeShortcut` | show, hide or close the overlay browser |
| `org.freedesktop.DBus.NameHasOwner("org.kde.KWin")` | check whether KWin is running |

The KWin script (`src/poe_bar/kwin/poe-layout.js`) only sets position, size, border and fullscreen state of the PoE windows, the bar and the overlay browser, and registers four shortcuts.

## Processes

- Starts Firefox with its own profile (`--profile`, `--class local.poebar.browser`) when you click a link.
- Ends exactly those Firefox processes when the game ends: first gracefully through KWin, after 3 seconds with `SIGTERM`.

## What PoE Bar does not do

- no access to game memory, no input to the game, no automation
- no changes to game files or the game client
- no accounts, no passwords, no data sent to third parties

## Reporting a vulnerability

Please do not open a public issue. Use *Security → Report a vulnerability* in the GitHub repository (private report).

## Verifying releases

Once AppImages are published, they are built by a public GitHub Actions run from a git tag. Each release comes with signed `SHA256SUMS` and a build attestation (`gh attestation verify`). Any AppImage can be unpacked with `--appimage-extract` and compared with the source.

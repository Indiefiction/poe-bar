# PoE Bar

A lightweight bar for Linux that sits below **Path of Exile 1 and 2**: links for the game you are playing, a regex clipboard and live currency rates with price history.

![PoE Bar under Path of Exile 2](docs/assets/img/bar-poe2.png)

Open source (MIT) · KDE Plasma 6 · PoE 1 and PoE 2 · **[Project page](https://indiefiction.github.io/poe-bar/)**

> PoE Bar is a fan project and is not affiliated with or endorsed by Grinding Gear Games.

## Features

- **Links for the running game:** Trade (current league), poe.ninja, poedb / poe2db, poe.re / poe2.re, FilterBlade, Craft of Exile, bug forum, Timeless and Cluster Jewel calculators, plus your own
- **Overlay browser:** a separate Firefox profile placed exactly over the game window; `Meta+Shift+B` shows or hides it
- **Regex clipboard:** up to nine searches per game; click copies, right-click edits; warns above 250 characters
- **Currency rates:** Divine Orb rate plus the most valuable traded currencies with their 7-day trend; price history over 7 / 14 / 30 days or the league
- **Window layout:** game on top, bar below, browser over the game, always on the main display
- **Settings (gear button or `--settings`):** bar height with live resizing of the game window, monitor, animations, browser
- **Any resolution:** five layouts from 1366 px wide to ultrawide and 4K; re-arranges itself when the resolution changes
- **Light on resources:** about 0.5 % of one CPU core with animations, 0.0 % without

The bar's interface is currently in German.

## Quick start

```bash
# Arch / CachyOS (other distributions: see the project page)
sudo pacman -S --needed python-gobject python-cairo gtk4 noto-fonts firefox git

git clone https://github.com/Indiefiction/poe-bar.git
cd poe-bar
./poe-bar --demo poe2 --quit-after 30   # preview without the game
./poe-bar                               # normal use: appears once PoE is running
```

In the game, set *Options → Graphics → Display mode* to **Windowed**. To start the bar with your desktop, create `~/.config/autostart/poe-bar.desktop` with `Exec=/path/to/poe-bar`.

### Command line

| Option | Effect |
|---|---|
| `--settings` | open the settings window (in the running bar, if there is one) |
| `--demo poe1\|poe2` | behave as if the game were running (testing, screenshots) |
| `--size 1920x1080` | simulate a different main display |
| `--layout auto\|kwin\|none` | window layout backend |
| `--config PATH` | use another config file |
| `--quit-after SECONDS` | quit after a while |

## Configuration

`~/.config/poe-bar/config.json`. The important settings are also in the settings window.

| Key | Default | Meaning |
|---|---|---|
| `bar_height` | `"auto"` | height in px (120–320) or `"auto"` ≈ one ninth of the screen height |
| `monitor` | `"primary"` | main display (KDE priority 1) or a connector name such as `"DP-2"` |
| `animations` | `true` | short effects on or off |
| `animation_fps` | `15` | frame rate during an effect |
| `browser` | `"overlay"` | `"default"` opens links in your normal browser |
| `layout` | `"auto"` | force `"kwin"` or `"none"` |
| `league_poe1`, `league_poe2` | current league | force a league |
| `currencies_poe1`, `currencies_poe2` | automatic | your own selection, e.g. `["mirror-of-kalandra"]` |
| `extra_links_poe1`, `extra_links_poe2` | – | `[["Name", "https://…", "Tooltip"]]` |

## Project layout

```
poe-bar                     start script (run from source)
src/poe_bar/
  app.py                    window, links, regex, rates, game detection, layouts per screen width
  settings.py               settings window
  detect.py                 detects PoE via /proc (read only)
  economy.py                poe.ninja client (one request per refresh)
  chart.py                  price history chart
  gallery.py                statue niches, pilasters, frieze
  gfx.py                    drawing helpers, marble generator, animation clock
  style.py                  GTK CSS
  layout/                   window layout backends (kwin, none)
  kwin/poe-layout.js        KWin script, loaded at runtime
  assets/                   statue photos (CC BY 2.0)
docs/                       project page (GitHub Pages)
```

## Transparency

[SECURITY.md](SECURITY.md) lists everything PoE Bar reads, writes, sends over the network and asks KDE to do. In short:
- It reads `/proc` to detect the game.
- It talks only to `poe.ninja` and `web.poecdn.com`.
- It loads a KWin script over D-Bus at start and unloads it on exit.
- It does not read game memory, send input to the game or modify game files.

## Performance

| State | CPU (one core) |
|---|---|
| No game running | about 0.01 % (scan for new processes every 2 s, no downloads) |
| Game running, animations on | about 0.5 % |
| Game running, animations off | 0.0 % |

## Contributing

Bug reports and ideas are welcome as issues. See [CONTRIBUTING.md](CONTRIBUTING.md) for pull requests.

## License and credits

- Code: [MIT](LICENSE)
- Statue photos: ketrin1407 via Wikimedia Commons, CC BY 2.0
- Currency data: poe.ninja; currency icons © Grinding Gear Games, loaded at runtime and not redistributed

Details in [CREDITS.md](CREDITS.md).

*Path of Exile is a trademark of Grinding Gear Games. PoE Bar is a fan project, not affiliated with or endorsed by Grinding Gear Games.*

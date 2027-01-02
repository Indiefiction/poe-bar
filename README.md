# PoE Bar

A bar under **Path of Exile 1 and 2** for Linux and Windows. It appears when the game starts, docks at the bottom of the game's screen and puts what you need while playing in one strip: links, run timer, zone guide, regex clipboard and the market with live prices.

![PoE Bar under Path of Exile 2](docs/assets/img/bar.png)

**Download 1.0:** [Linux (AppImage)](https://github.com/Indiefiction/poe-bar/releases/latest/download/PoE-Bar-1.0.0-x86_64.AppImage) · [Windows (ZIP)](https://github.com/Indiefiction/poe-bar/releases/latest/download/PoE-Bar-1.0.0-windows-x64.zip) · MIT · Unofficial fan project, not affiliated with or endorsed by Grinding Gear Games.

## Install

**Linux (AppImage, any distribution):**

```bash
chmod +x PoE-Bar-*-x86_64.AppImage
./PoE-Bar-*-x86_64.AppImage
```

**Windows:** unpack `PoE-Bar-*-windows-x64.zip` and start `PoE-Bar\PoE-Bar.exe`. The program is not signed, so SmartScreen asks once (*More info → Run anyway*).

In the game, set *Options → Graphics → Display mode* to **Windowed**. PoE Bar starts in the tray; everything else is in its menu and in the settings (gear button).

The AppImage runs on any x86_64 distribution. On **KDE Plasma** it has everything, like the Windows build: the prices over the game, the Expedition prices beside a remnant, the browser over the game, the trade tool button and the map timer. On other desktops it docks itself and shows the bar with links, run timer, guide, regex and market.

**Updates:** tray menu → *Updates → Check for updates…* fetches the newest release, checks it and restarts. Your settings stay.

## What it does

- **Links** for the game you are playing, the **run timer** and, in the campaign, the **zone guide**
- **Regex clipboard** for the stash and vendor searches
- **Market** (PoE 2): your currencies, what rose, what is worth holding, search over everything poe.ninja prices, charts; *⤢ Market window* opens it large over the game, with what each item does
- **Prices in the game's windows** (PoE 2): stash, inventory, merchants, Ritual, remnants; Expedition rewards priced
- **Browser over the game** and a **map timer** while the bar is hidden

PoE Bar only looks at the game: it reads its log file and, in PoE 2, the pixels of its window. It never clicks, types, reads the game's memory or changes its files. Everything it reads, writes and sends is listed in [SECURITY.md](SECURITY.md).

## The layers and windows

**Main layer:** the tools (browser over the game, trade tool, Expedition list, prices in the game), the links of the running game as icons, the run card (area, timer, deaths, session), the regex clipboard and the market: search and categories at the left, then the tiles (your currencies, what rose in 1 to 10 days, or what is worth holding), the price chart and the buttons (refresh, settings, hide, quit).

![Main layer](docs/assets/img/bar.png)

**Zone guide:** in the campaign the bar turns to the guide by itself: the zone with its timer, what to do now, the next zone, its rewards and your speedrun time. *Main* leads back.

![Zone guide](docs/assets/img/guide.png)

**Market window** (PoE 2, *⤢ Market window*): the market over the game with many more tiles, a large chart and a card with everything about the chosen item: what it does (from the PoE 2 wiki), its changes and links to its wiki and poe2db pages. Esc closes it.

![Market window](docs/assets/img/market-window.png)

**Expedition list** (PoE 2, *Expedition*): every reward a Verisium Remnant can offer, the most valuable first, with the price of the whole reward and its waves. Open a remnant in the game and the prices stand beside its list.

![Expedition list](docs/assets/img/expedition.png)

**Over the game** (PoE 2): open the stash, inventory, a merchant, the Currency Exchange or a Ritual, and every stack gets a price tag, with a card of the most valuable things; a small button beside the game's clock turns it on and off.

**Theme *Calm*:** the same bar without statues, mouldings and marble (tray menu → *Appearance → Theme*).

![Theme Calm](docs/assets/img/calm.png)

**Edit the bar** (tray menu): drag the parts between the layers, hide them or bring hidden ones back.

![Edit mode](docs/assets/img/edit.png)

## From source (KDE Plasma 6)

```bash
sudo pacman -S --needed python-gobject python-cairo gtk4 noto-fonts git
sudo pacman -S --needed tesseract tesseract-data-eng python-numpy python-pillow   # PoE 2 prices
git clone https://github.com/Indiefiction/poe-bar.git
cd poe-bar && ./poe-bar
```

`./poe-bar --help` lists the options; `./poe-bar --demo poe2` shows the bar without the game.

## License and credits

Code: [MIT](LICENSE). Prices: poe.ninja and poe2scout.com; item texts: poe2wiki.net; zone guide data: Exile UI and poe2-leveling (MIT). Details in [CREDITS.md](CREDITS.md), changes in [CHANGELOG.md](CHANGELOG.md).

*Path of Exile is a trademark of Grinding Gear Games.*

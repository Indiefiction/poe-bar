# Credits and licenses

## Code

PoE Bar is licensed under the [MIT license](LICENSE).

## Statue photos (`src/poe_bar/assets/`)

Both photos are by **ketrin1407** (Flickr) via Wikimedia Commons, licensed [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). PoE Bar cuts them out, crops them and converts them to grey tones with a coloured accent when it starts.

| File | Work | Source |
|---|---|---|
| `venus.png` | Charles Georges Ferville-Suan (1847–1925), *Vénus*, 1889 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Charles_Georges_Ferville-Suan_(1847-1925)_-_Venus_(1889)_(21334953896).png) |
| `diane.png` | Henri-Édouard Lombard (1855–1929), *Diane*, Salon of 1895 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Henri-%C3%89douard_Lombard_(1855%E2%80%931929)_%E2%80%93_Diane_(1895).png) |

The history of *Diane* follows the notice "Henri Lombard, Diane" by the Académie des beaux-arts (France Lechleiter, 2022).

## Zone guide data (`src/poe_bar/data/exile-ui/`)

The route, area list and PoE 1 quest gem rewards of the zone guide come from **[Exile UI](https://github.com/Lailloken/Exile-UI)** by Lailloken (formerly Lailloken UI), MIT license, copyright (c) 2022 Lailloken. The files are unchanged copies from one pinned commit; `SOURCE.md` in that folder lists the commit, the original paths and SHA-256 sums, and `LICENSE.md` there is Exile UI's license. `tools/update-guides.py` fetches a newer version. PoE Bar draws Exile UI's icons as words and arrows; no images are copied.

## PoE 2 campaign checklist (`src/poe_bar/data/poe2-leveling/`)

For PoE 2 the guide's default route is the campaign checklist of **[PoE2 Guide](https://github.com/domistae/poe2-leveling)** by domistae ([live site](https://domistae.github.io/poe2-leveling/)), MIT license, copyright (c) 2026 domistae: the steps, rewards, tips, visual cues and league notes of Acts I–IV (1.0 has no interludes any more). The act pages are unchanged copies from one pinned commit; `SOURCE.md` in that folder lists the commit, the original paths and SHA-256 sums, and `LICENSE.md` there is its license. PoE Bar reads only the guide text from them (no styles, scripts or images) and `tools/update-guides.py poe2-leveling` fetches a newer version.

## PoE 2 1.0, Acts 5 and 6 (`src/poe_bar/data/poe-bar/`)

The areas, route pages and checklist of the two acts PoE 2 1.0 added are PoE Bar's own text, written in the formats of Exile UI and poe2-leveling until those cover the new acts. The facts (area codes, levels, bosses, quests, rewards, route) were taken and cross-checked from [poe2db](https://poe2db.tw/us/Act_5), [pathofexile.gg](https://pathofexile.gg/path-of-exile-2-act-5-walkthrough), [Output Lag](https://outputlag.com/guides/path-of-exile-2-act-5-secrets-lumerius-gemcrust-skull-oriath/), [MetaBot](https://metabot.gg/en/path-of-exile-2/campaign/act-5) and the patch notes; `SOURCE.md` in that folder lists them.

## Fonts

The bar uses **Noto Serif** and **Noto Serif Display**, copyright 2022 The Noto Project Authors, [SIL Open Font License 1.1](https://openfontlicense.org). The source edition takes them from the system. The AppImage bundles the regular, medium and bold styles with italics unchanged, together with the license text (`poe_bar/fonts/OFL.txt`). The project page uses system fonts only and loads nothing from other hosts.

## Data

- **Rates:** [poe.ninja](https://poe.ninja), fetched at runtime
- **Remnant rewards** (`src/poe_bar/data/expedition/`): names, amounts and runes from the tables of the installed game, © Grinding Gear Games, exported with [pathofexile-dat](https://github.com/SnosMe/poe-dat-viewer) (MIT); see `SOURCE.md` there
- **Special stash tabs** (`src/poe_bar/data/gamegrid/stashtabs.json`): the places of the goods in them come from [poe2pricer](https://github.com/saxe78/poe2pricer), copyright 2026 saxe78, MIT, taken from [thomasfantou's fork](https://github.com/thomasfantou/poe2pricer); the license is in `stashtabs.LICENSE.txt` there. The shapes of the digits PoE 2 writes on items (`glyphs.json`) were measured from screenshots for PoE Bar
- **Item pictures:** © Grinding Gear Games, loaded at runtime from `assets.poe.ninja` and `web.poecdn.com` to recognise the goods in the game's windows; not included in the repository or any package
- **Currency icons:** © Grinding Gear Games, loaded at runtime from the official CDN `web.poecdn.com` and, for PoE 2, from poe.ninja's picture host `assets.poe.ninja`; not included in the repository or any package
- **Site icons** on the link buttons: © their sites' owners, loaded at runtime from each site; not included in the repository or any package

## Runtime libraries

Source edition: GTK 4, PyGObject, pycairo and python-xlib come from your distribution.

The AppImage bundles unmodified Arch Linux packages, among them:

| Component | License |
|---|---|
| Python | PSF License |
| GTK 4, GLib, Pango, cairo, HarfBuzz, gdk-pixbuf and their dependencies | LGPL 2.1+ (cairo: LGPL 2.1 / MPL 1.1, HarfBuzz: MIT) |
| PyGObject, pycairo, python-xlib | LGPL 2.1+ (pycairo: LGPL 2.1 / MPL 1.1) |
| gtk4-layer-shell | MIT |
| OpenSSL | Apache 2.0 |
| GNU C Library | LGPL 2.1+ |
| AppImage runtime and loader: [uruntime](https://github.com/VHSgunzo/uruntime), [sharun](https://github.com/pkgforge-dev/Anylinux-sharun), cross-libc-dlopen, built with [quick-sharun](https://github.com/pkgforge-dev/Anylinux-AppImages) | MIT |

The Windows build bundles unmodified MSYS2 packages: those named above except gtk4-layer-shell, python-xlib and the GNU C Library, and for the prices in the game:

| Component | License |
|---|---|
| [NumPy](https://numpy.org) with OpenBLAS | BSD 3-Clause |
| [Pillow](https://python-pillow.github.io) | MIT-CMU |
| [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) and its English data (`tessdata_fast`) | Apache 2.0 |
| [Leptonica](http://www.leptonica.org) | BSD 2-Clause |

Their license texts are in the package under `licenses/packages/`, with `packages.txt` listing the exact versions.

Every package's license text is inside the AppImage under `share/licenses/`, and `share/doc/poe-bar/packages.txt` lists the exact package versions. The libraries are shared objects in the AppImage and can be replaced. The sources of these versions are available from Arch Linux (`gitlab.archlinux.org/archlinux/packaging/packages/<name>`, tag = version) and from the upstream projects; on request we provide them as well.

## Trademarks

Path of Exile is a trademark of Grinding Gear Games. PoE Bar is a fan project, not affiliated with or endorsed by Grinding Gear Games.

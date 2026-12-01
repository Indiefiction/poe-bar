# PoE Bar as an AppImage – plan

As of 1 December 2026. Phase 0 and phase 1 are done; the AppImage is built, tested and published as the test release `v0.2.0-dev`. Open: GNOME test, extras from phase 3.

## Status of phase 1 (1 Dec)

- **Build:** `packaging/build-appimage.sh` builds `dist/PoE-Bar-<version>-dev-x86_64.AppImage` (64 MB) with the package list and a SHA-256 checksum.
  - Launcher: `packaging/appimage/poe-bar`. It loads gtk4-layer-shell first, sets `GSK_RENDERER=cairo` and the AppImage edition.
  - Fonts: Noto Serif and Noto Serif Display, 12 files from the build machine, with the OFL text.
  - Licenses: the AppImage holds every package's license text (`share/licenses`), plus `LICENSE`, `CREDITS.md` and `packages.txt` (`share/doc/poe-bar`).
- **Code:** `edition.py`, `layout/dock.py`, `dock.py`, `screens.py`, `tray.py`, `autostart.py`, `fonts.py`; the switch is in `app.py` and `settings.py`.
- **Tested:**
  - in the nested test KWin: docks with layer-shell on the game's screen, no button column, bundled fonts
  - in six distributions
  - without FUSE
  - fonts on Alpine, which has none of its own
  - on the real Plasma with a test home: tray icon and menu, autostart on and off, height, quit
  - the source edition with the new code: settings, previews, a real restart with the KWin script
- **Measured:** CPU load with cairo while the bar is visible: 0.17 % of one core. Font size "large" needs a bar of 167 px.
- **Project page:** `docs/index.html`, minimal; no fonts or scripts from other hosts.
- **Interface:** English only.
- **Open:**
  - GNOME test (about 600 MB download)
  - sources of the LGPL libraries with each release
  - build in GitHub Actions with an attestation
  - update notice, first-run setup (phase 3)

## Status of phase 0 (1 Dec)

- **Build root:** `build/arch/` is a clean Arch base system (bootstrap image of 1 Nov, signature checked) that runs without root through bubblewrap (`packaging/buildroot.sh`).
- **Prototype build:** `packaging/build-prototype.sh` builds `build/appimage-proto/out/*.AppImage` with quick-sharun (62 MB): Python 3.14, GTK 4.24, gtk4-layer-shell 1.3 and its own glibc loader. GTK draws with cairo; no GPU drivers inside.
- **New building blocks:**
  - `src/poe_bar/dock.py`: docking with layer-shell, X11 fallback
  - `src/poe_bar/tray.py`: tray icon with StatusNotifierItem and DBusMenu
  - `src/poe_bar/screens.py`: game window and screen over XWayland/RandR
  - prototype: `packaging/prototype/poe-bar-proto`
- **Tested in an invisible nested KWin** (two virtual screens, a stand-in game window; `packaging/tests/run-nested.sh`):
  - The bar docks with layer-shell on the screen of the game window.
  - A maximized window ends exactly above the bar.
  - The X11 screen names match GTK's.
  - X11 fallback: window type, strut and position are set correctly. KWin on Wayland does not keep the strip free for X11 windows; that does not matter, since KWin uses layer-shell.
- **Tested on the real Plasma, bar hidden:** the running PoE 1 was found by process id on DP-3; the tray icon was accepted; clicking a height in the menu changes it.
- **Tested in six distributions** (`packaging/tests/indistro.sh`; base systems in `build/distros/`, each in the nested KWin):
  - Ubuntu 22.04.5, Ubuntu 24.04.5, Debian 12, Fedora 45, openSUSE Tumbleweed and Alpine 3.24 (musl instead of glibc).
  - Everywhere: layer-shell docking, the game's screen, a free strip for maximized windows.
  - The X11 fallback also works on Ubuntu 24.04 and Fedora 45.
  - Without FUSE the AppImage extracts itself and starts.
  - HTTPS: the bundled Python uses the system's CA certificates. Tested with Fedora, openSUSE and Alpine, and with Debian and Ubuntu with `/etc/ssl/certs`. The bare Debian and Ubuntu base images have no certificates; desktop installations do.

## Goal

- The AppImage starts as a **tray icon**, without a visible bar.
- When PoE 1 or PoE 2 starts, the bar opens **on the screen PoE is on**, **docked at the bottom edge**. When the game ends, it goes away.
- The **height** is set in the menu (tray menu and settings window).
- It runs on **other distributions and desktops**, not just CachyOS with KDE.

Carried over from the first AppImage plan (30 Nov):
- no KWin
- the tool does not change the PoE window itself
- no trade tool button
- the source edition stays as it is

## What was already there

- **Background mode:** the bar keeps running without a window, detects PoE through `/proc`, shows itself when the game starts and hides when it ends (`poll_game`).
- **Exchangeable placement:** placement lives in `layout/` (`make_layout`); the dock backend sits next to the KWin one.
- **Settings window:** height and screen change live.
- **Game log:** finding `Client.txt` through `/proc/PID/cwd` works wherever the game is installed, also with Steam as Flatpak or Snap, Lutris and Heroic.

## Design

### 1. Docking with layer-shell (Wayland)

gtk4-layer-shell registers the bar with the compositor as a panel, like a taskbar:
- **Anchors:** bottom, left and right; height from the settings.
- **Reserved strip:** the compositor keeps the strip free ("exclusive zone"). Maximized windows end above it, including PoE in *Windowed* mode. The tool does not touch the game window.
- **Desktops:** KDE Plasma, Hyprland, Sway, niri, COSMIC, labwc and Wayfire. GNOME has no layer-shell.
- **Python detail:** the library must be loaded before `libwayland-client`; the launcher does that with `ctypes` before `import gi`.
- **Layer:** "top", below a fullscreen window. The "overlay" layer would lie over a fullscreen game but cover its bottom edge: life and mana globes and the skill bar (open decision 1).

### 2. X11 fallback (GNOME and X11 sessions)

- **X11 sessions** (Plasma X11, Cinnamon, Xfce, MATE): the bar becomes a window of type *Dock* with `_NET_WM_STRUT_PARTIAL`, placed with Xlib. These window managers keep the strip free.
- **GNOME on Wayland:** the bar runs through XWayland (`GDK_BACKEND=x11`) the same way. Whether Mutter honours struts of XWayland windows is untested; if not, the bar is an ordinary window on GNOME (limited support).

### 3. Finding the game's screen

- **Over XWayland:** PoE runs through Proton as an X11 window; Proton's Wayland driver is still opt-in. The bar looks for the window with `_NET_WM_PID` = PoE's process id, reads its position and matches it to a RandR output.
- **Matching the monitor:** since Xwayland 23.1 the outputs carry the Wayland names, such as `DP-3`, so the name matches the `GdkMonitor` and gtk4-layer-shell's `set_monitor`.
- **Moving screens:** when the game moves to another screen, the bar docks there. Checked every 3 s, only while the game runs.
- **Fallback:** the screen chosen in the menu, else the main screen; used when X11 is not reachable or the game uses Proton's Wayland driver.

### 4. Tray icon (StatusNotifierItem)

- **Own implementation:** GTK 4 has no tray, and libappindicator is GTK 3 and cannot be mixed with GTK 4. So StatusNotifierItem and DBusMenu are served over Gio, without an extra library (models: SafeEyes and eduVPN).
- **Visible** on KDE, Xfce, Cinnamon, Hyprland with Waybar and Ubuntu (AppIndicator extension preinstalled). Fedora and plain GNOME need the "AppIndicator support" extension.
- **Without a tray host:** the settings window opens at start.
- **Menu:** status · show the bar without the game · height · screen · font size · start with login · settings · quit.

### 5. Package

- **Clean build root:** a clean Arch root without root rights, through bubblewrap. CachyOS packages are out, they are compiled for newer CPUs.
- **Tool: quick-sharun** from *Anylinux AppImages*. It bundles all libraries with its own glibc loader, so the AppImage also runs on old or unusual distributions; Python through `DEPLOY_PYTHON=1`. Plan B would have been linuxdeploy with Python from conda-forge.
- **Runtime:** uruntime; libfuse2 is not needed on the target. Without FUSE it extracts and runs.
- **Clean environment for started programs:** programs it starts, such as the browser, get an environment without the AppImage's library paths.
- **Not Flatpak:** the sandbox hides other processes; game detection would be impossible.

### 6. What the AppImage leaves out

- **Overlay browser:** the Firefox over PoE needs KWin placement; links open in the default browser.
- **Trade tool button** and its `xdg-open` shim.
- **Game window placement:** instead, PoE runs in *Windowed* mode, maximized; on Plasma also "borderless maximized windows".

## Steps

- **Phase 0 – prototype, settle the risk:** done.
- **Phase 1 – code** (one code base, edition switch: source or AppImage): done.
- **Phase 2 – package:** done (`packaging/build-appimage.sh`, package list, checksum). Still open: update information for zsync, AppStream metadata.
- **Phase 3 – extras:** see below.
- **Phase 4 – test matrix:** see below.
- **Phase 5 – publishing:** done for the test release (public repository, pre-release `v0.2.0-dev`).

## Extras for a finished product

**Important**
- **First-run setup:** detected game, path of `Client.txt`, league, height, screen, autostart, a note on PoE's display mode.
- **Menu entry:** "add to the application menu" with icon; "remove" cleans up autostart, menu entry, settings and cache.
- **Updates:** check the releases once a day (can be turned off); update with zsync, which loads only the changed parts.
- **Diagnostics:** log file `~/.cache/poe-bar/poe-bar.log`; a "copy diagnostics" button with version, distribution, desktop, Wayland/X11, layer-shell yes/no, tray yes/no and found logs.
- **Game detection** for Lutris, Heroic, Bottles and Steam as Flatpak or Snap.
- **Aspect ratio warning:** if the bar makes the game area wider than 12:5, PoE shows black bars; the settings show the resulting game area and warn.

**Useful**
- **Global shortcuts** through the desktop portal (GlobalShortcuts; KDE, GNOME 48+, Hyprland): show or hide the bar, switch between market and guide.
- **Notification** when an update is available.
- **Steam Deck** in desktop mode (KDE).

**Optional**
- **Update the guide data from the menu:** Exile UI at a pinned commit, with checksums.
- **Separate settings** for PoE 1 and PoE 2, such as height and screen.

## Licenses and rules

- **Licenses:** PoE Bar MIT; Exile UI data MIT; statue photos CC BY 2.0 (credited); Noto OFL; GTK, PyGObject and other bundled libraries under their own licenses (LGPL and others), texts included.
- **Currency icons** keep coming from GGG's CDN at runtime and are not in the package.
- **GGG's rules:** the bar only reads the log and sends nothing to the game, like Exile UI and Awakened PoE Trade.
- **Trademark note:** fan project; Path of Exile is a trademark of Grinding Gear Games.

## Test matrix

| System | Desktop | Expected |
|---|---|---|
| Arch / CachyOS | KDE Plasma 6, Wayland | everything |
| Fedora | KDE / GNOME | KDE everything; GNOME tray only with the extension |
| Ubuntu 24.04 | GNOME | X11 fallback, tray present |
| Ubuntu 22.04 | GNOME | starts despite the older glibc |
| Debian 12 / 13 | GNOME / KDE | as above |
| openSUSE Tumbleweed | KDE | everything |
| Linux Mint | Cinnamon (X11) | X11 path |
| any | Hyprland, Sway | layer-shell, tray through Waybar |
| Steam Deck | desktop mode | everything; not possible in game mode (gamescope) |

Plus one run each on NVIDIA and AMD.

## Open decisions

1. **Fullscreen PoE:** keep the strip free (PoE windowed and maximized; current behaviour) or lie over the game (covers globes and skill bar).
2. **GNOME:** is limited support fine?
3. **Sources of the LGPL libraries:** upload them with each release, or provide them on request (the current wording in CREDITS.md).

## Sources

- [Anylinux AppImages – How to make these](https://pkgforge-dev.github.io/Anylinux-AppImages/HOW-TO-MAKE-THESE.html)
- [quick-sharun.sh](https://github.com/pkgforge-dev/Anylinux-AppImages/blob/main/useful-tools/quick-sharun.sh)
- [gtk4-layer-shell](https://github.com/wmww/gtk4-layer-shell)
- [gtk4-layer-shell: linking.md](https://sources.debian.org/src/gtk4-layer-shell/1.3.0-1/linking.md)
- [KDE Discuss: dock app on Wayland](https://discuss.kde.org/t/how-do-i-write-a-dock-app-which-works-on-wayland/44641)
- [AppImage type2-runtime](https://github.com/AppImage/type2-runtime)
- [AppImage docs: FUSE](https://docs.appimage.org/user-guide/troubleshooting/fuse.html)
- [AppImage docs: updates](https://docs.appimage.org/packaging-guide/optional/updates.html)
- [AppImageSpec](https://github.com/AppImage/AppImageSpec/blob/master/draft.md)
- [SafeEyes: tray through StatusNotifierItem](https://www.github.com/slgobinath/SafeEyes/pull/558)
- [eduVPN: tray through StatusNotifierItem](https://codeberg.org/eduVPN/linux-app/pulls/712)
- [GNOME Discourse: tray in GTK 4](https://discourse.gnome.org/t/system-tray-icons-in-gtk4/22615)
- [AppIndicator extension](https://extensions.gnome.org/extension/615/appindicator-support/)
- [Fedora: tray support](https://pagure.io/fedora-workstation/issue/246)
- [Xwayland: output names for RandR](https://gitlab.freedesktop.org/xorg/xserver/-/merge_requests/1056)
- [KWin: matching outputs by name](https://invent.kde.org/plasma/kwin/-/merge_requests/7670)
- [CachyOS: Proton Wayland still experimental](https://discuss.cachyos.org/t/how-to-activate-proton-enable-wayland-1-permanently/20250)
- [PoE 3.19.0b: aspect ratio 12:5](https://pathofexile.com/forum/view-thread/3296830/filter-account-type/staff)

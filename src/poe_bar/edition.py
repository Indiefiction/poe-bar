"""Which edition runs.

"pc"        started from the source checkout (./poe-bar): KWin places the game,
            the bar and the overlay browser; the trade tool button is there.
"appimage"  the AppImage for any distribution: the bar docks itself at the
            bottom of the game's screen (layer-shell or X11 dock), lives in the
            tray, opens links in the default browser. Nothing else is placed.
"windows"   the Windows build: like the AppImage, the bar docks itself as an
            app bar (the screen edge Windows keeps free, like for the taskbar).
            Its windows over the game are placed as on KDE (winover.py).

The AppImage's launcher sets POEBAR_EDITION=appimage, the Windows launcher
POEBAR_EDITION=windows; `poe-bar --edition appimage` does the same from the
source checkout (for tests).
"""
import os
import sys

WINDOWS = sys.platform == "win32"
_env = os.environ.get("POEBAR_EDITION")
EDITION = "windows" if WINDOWS else "appimage" if _env == "appimage" else "pc"


def set_edition(name):
    global EDITION
    EDITION = name
    os.environ["POEBAR_EDITION"] = name


def is_appimage():
    return EDITION == "appimage"


def is_standalone():
    """Tray icon, docks itself, default browser: the AppImage and the Windows build."""
    return EDITION in ("appimage", "windows")


def over_game():
    """Can this edition put windows over the game (prices, browser, map timer) and hide the bar?
    On KDE the KWin script places them, on Windows winover.py; the AppImage has neither."""
    return EDITION in ("pc", "windows")

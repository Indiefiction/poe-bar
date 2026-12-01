"""Which edition runs.

"pc"        started from the source checkout (./poe-bar): KWin places the game,
            the bar and the overlay browser; the trade tool button is there.
"appimage"  the AppImage for any distribution: the bar docks itself at the
            bottom of the game's screen (layer-shell or X11 dock), lives in the
            tray, opens links in the default browser. Nothing else is placed.

The AppImage's launcher sets POEBAR_EDITION=appimage; `poe-bar --edition
appimage` does the same from the source checkout (for tests).
"""
import os

EDITION = "appimage" if os.environ.get("POEBAR_EDITION") == "appimage" else "pc"


def set_edition(name):
    global EDITION
    EDITION = name
    os.environ["POEBAR_EDITION"] = name


def is_appimage():
    return EDITION == "appimage"

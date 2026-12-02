"""Dock backend (AppImage edition, any desktop).

The bar docks itself at the bottom edge of one screen; no other window is
placed and nothing is sent to the compositor beyond the bar's own surface:
  Wayland  wlr-layer-shell (gtk4-layer-shell): anchored bottom/left/right with an
           exclusive zone of the bar's height, so maximized windows end above it
  X11      a window of type DOCK with _NET_WM_STRUT_PARTIAL (also GNOME via XWayland)
Which screen: settings["monitor"] is "game" (the screen the game window is on,
found over X11, see screens.py), "primary" or a connector name such as "DP-3".
Windows: an app bar (see win32.py); its screens have no connector names, so they
are called "Screen 1", "Screen 2", … in the order Windows lists them.
"""
import os
import shutil
import sys

WINDOWS = sys.platform == "win32"


def _gdk_monitors():
    from gi.repository import Gdk
    disp = Gdk.Display.get_default()
    if disp is None:
        return []
    ms = disp.get_monitors()
    return [ms.get_item(i) for i in range(ms.get_n_items())]


def named_monitors():
    """[(name, GdkMonitor)]: the connector ("DP-3"), or "Screen N" where there is none (Windows)."""
    return [(m.get_connector() or f"Screen {i + 1}", m) for i, m in enumerate(_gdk_monitors())]


def name_of(monitor):
    for name, m in named_monitors():
        if m == monitor:
            return name
    return ""


def primary_output():
    """KDE knows a main display (kscreen-doctor, read only); Windows its main screen;
    elsewhere the first screen."""
    if WINDOWS:
        from .. import win32
        m = win32.gdk_monitor_for(win32.primary_monitor(), _gdk_monitors())
        if m is not None:
            return name_of(m)
    if shutil.which("kscreen-doctor") and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", ""):
        from .kwin import primary_output as kde_primary
        name = kde_primary()
        if name:
            return name
    mons = named_monitors()
    return mons[0][0] if mons else ""


class DockLayout:
    name = "dock"

    def __init__(self, settings):
        self.settings = settings   # {"monitor": "game" / "primary" / "DP-3", "bar_height": 160}
        self.game_output = ""      # connector of the game's screen, set by the app
        self.output = ""
        self.dock = None
        self.resolve()

    @property
    def mode(self):
        return self.dock.mode if self.dock else ""

    def resolve(self):
        mon = str(self.settings.get("monitor") or "game")
        if mon == "game":
            self.output = self.game_output or primary_output()
        elif mon == "primary":
            self.output = primary_output()
        else:
            self.output = mon
        names = [n for n, _m in named_monitors()]
        if names and self.output not in names:  # unplugged screen: fall back to the main one
            self.output = primary_output()

    def monitor(self):
        mons = named_monitors()
        for name, m in mons:
            if name == self.output:
                return m
        return mons[0][1] if mons else None

    def attach(self, win):
        """Turn the bar window into a dock. Call before the window is shown."""
        from ..dock import Dock
        self.dock = Dock(win, int(self.settings.get("bar_height") or 160), self.monitor())
        self.dock.over_taskbar = self.settings.get("over_taskbar", True)
        self.dock.width_pct = int(self.settings.get("width_pct") or 100)
        self.dock.align = self.settings.get("align") or "center"
        if self.settings.get("free"):
            self.dock.set_free(True, self.settings.get("free_rect"))

    @property
    def free(self):
        """Windows: the bar is moved and resized by the user instead of docked."""
        return bool(self.dock and self.dock.free)

    def set_dock_layout(self, over_taskbar=None, width_pct=None, align=None):
        """Windows: bottom edge or above the taskbar, width in %, alignment."""
        for k, v in (("over_taskbar", over_taskbar), ("width_pct", width_pct), ("align", align)):
            if v is not None:
                self.settings[k] = v
        if self.dock:
            self.dock.set_layout(over_taskbar, width_pct, align)

    def set_free(self, on, rect=None):
        self.settings["free"] = bool(on)
        if self.dock:
            self.dock.set_free(on, rect)

    def start(self):
        if self.dock:
            self.dock.apply(int(self.settings.get("bar_height") or 160), self.monitor())
        return True

    def stop(self):
        if self.dock:
            self.dock.close()

    def invoke(self, _action):
        pass

"""Dock backend (AppImage edition, any desktop).

The bar docks itself at the bottom edge of one screen; no other window is
placed and nothing is sent to the compositor beyond the bar's own surface:
  Wayland  wlr-layer-shell (gtk4-layer-shell): anchored bottom/left/right with an
           exclusive zone of the bar's height, so maximized windows end above it
  X11      a window of type DOCK with _NET_WM_STRUT_PARTIAL (also GNOME via XWayland)
Which screen: settings["monitor"] is "game" (the screen the game window is on,
found over X11, see screens.py), "primary" or a connector name such as "DP-3".
"""
import os
import shutil


def _gdk_monitors():
    from gi.repository import Gdk
    disp = Gdk.Display.get_default()
    if disp is None:
        return []
    ms = disp.get_monitors()
    return [ms.get_item(i) for i in range(ms.get_n_items())]


def primary_output():
    """KDE knows a main display (kscreen-doctor, read only); elsewhere the first screen."""
    if shutil.which("kscreen-doctor") and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", ""):
        from .kwin import primary_output as kde_primary
        name = kde_primary()
        if name:
            return name
    mons = _gdk_monitors()
    return (mons[0].get_connector() or "") if mons else ""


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
        names = [m.get_connector() for m in _gdk_monitors()]
        if names and self.output not in names:  # unplugged screen: fall back to the main one
            self.output = primary_output()

    def monitor(self):
        mons = _gdk_monitors()
        for m in mons:
            if m.get_connector() == self.output:
                return m
        return mons[0] if mons else None

    def attach(self, win):
        """Turn the bar window into a dock. Call before the window is shown."""
        from ..dock import Dock
        self.dock = Dock(win, int(self.settings.get("bar_height") or 160), self.monitor())

    def start(self):
        if self.dock:
            self.dock.apply(int(self.settings.get("bar_height") or 160), self.monitor())
        return True

    def stop(self):
        pass

    def invoke(self, _action):
        pass

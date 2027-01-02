"""Window layout backends.

Under Wayland a program may not move other programs' windows; only the
compositor can. So each desktop gets a small backend that asks its compositor
to place the game, the bar and the overlay browser. Every backend documents
exactly what it sends to the compositor.

Backends so far:
  kwin  KDE Plasma 6 (Wayland and X11): runtime-loaded KWin script (PC edition)
  dock  any desktop: the bar docks itself at the bottom of a screen (AppImage edition)
  none  anything else: no automatic placement, the bar is an ordinary window
"""
import os

from .dock import DockLayout
from .kwin import KWinLayout


class NullLayout:
    """No compositor integration: windows stay where the desktop puts them."""

    name = "none"

    def __init__(self, settings):
        self.settings = settings
        mon = str(settings.get("monitor") or "primary")
        self.output = "" if mon == "primary" else mon

    def resolve(self):
        pass

    def start(self):
        return True

    def stop(self):
        pass

    def invoke(self, _action):
        pass


def make_layout(settings, choice="auto"):
    """Pick a backend. choice: "auto", "kwin", "dock" or "none" (config key "layout")."""
    if choice == "none":
        return NullLayout(settings)
    if choice == "dock":
        return DockLayout(settings)
    if choice == "kwin" or (choice == "auto" and KWinLayout.available()):
        return KWinLayout(settings)
    if choice == "auto" and os.environ.get("XDG_CURRENT_DESKTOP"):
        print(f"poe-bar: no layout backend for {os.environ['XDG_CURRENT_DESKTOP']} yet; windows are not placed")
    return NullLayout(settings)

"""The map timer on its own: a small plaque shown while the bar is hidden (PC edition).

It repeats the run panel's timer and the deaths. The KWin script (kwin/poe-layout.js) puts it
beside the game's own clock (PoE 1: into the free strip under the game), keeps it above other
windows and hands the keyboard back to the game. Clicks go through it to the game.
"""
import time

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from . import gamelog  # noqa: E402

TITLE = "PoE Bar Timer"  # the KWin script knows the window by this title: not translated


def wanted(bar_hidden, game, has_log, config):
    """Is the timer window to be shown?"""
    return bool(bar_hidden and game and has_log and config.get("mini_timer", True))


class MiniTimer:
    def __init__(self, app):
        self.app = app
        self.win = None

    def build(self):
        self.win = win = Gtk.Window(application=self.app, title=TITLE)
        win.add_css_class("poebar")
        win.add_css_class("minitimer")
        win.set_decorated(False)
        win.set_resizable(False)  # as large as its content
        win.set_hide_on_close(True)
        row = Gtk.Box(spacing=10)
        row.add_css_class("timerplaque")
        self.time = Gtk.Label()
        self.time.add_css_class("run-time")
        self.line = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        self.deaths = Gtk.Label()
        self.deaths.add_css_class("run-deaths")
        self.deaths.add_css_class("dead")
        row.append(self.time)
        row.append(self.line)
        row.append(self.deaths)
        win.set_child(row)
        win.connect("map", lambda *_: self.click_through())

    def click_through(self):
        """No part of the window takes the mouse: it lies over the game."""
        surface = self.win.get_surface()
        if surface is not None:
            surface.set_input_region(cairo.Region())

    def update(self):
        """Show or hide the window and refresh what it says (every second while a game runs)."""
        app, st = self.app, self.app.runlog
        show = not app.standalone and wanted(app.bar_hidden, app.detected, st is not None, app.config)
        if not show:
            if self.win is not None and self.win.get_visible():
                self.win.set_visible(False)
            return
        if self.win is None:
            self.build()
        for g in ("poe1", "poe2"):  # the accent of the running game, the bar's theme
            (self.win.add_css_class if g == app.game else self.win.remove_css_class)(f"theme-{g}")
        (self.win.add_css_class if app.calm() else self.win.remove_css_class)("calm")
        run = st.run
        self.time.set_label(gamelog.fmt_duration(run.total(time.time())) if run is not None else "––:––")
        paused = run is not None and run.active_since is None
        (self.time.add_css_class if paused else self.time.remove_css_class)("paused")
        n = run.deaths if run is not None else 0
        self.deaths.set_label(f"☠ {n}" if n else "")
        self.deaths.set_visible(bool(n))
        self.line.set_visible(bool(n))
        if not self.win.get_visible():
            self.win.set_visible(True)
        self.click_through()  # GTK sets its own region again when the size changes

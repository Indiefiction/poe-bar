"""The map timer on its own: a small plaque shown while the bar is hidden.

It repeats the run panel's timer and the deaths. The KWin script (kwin/poe-layout.js) puts it
beside the game's own clock (PoE 1: into the free strip under the game), keeps it above other
windows and hands the keyboard back to the game. Clicks go through it to the game. On Windows
the same plaque is painted by a winover.Painted.
"""
import time

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, PangoCairo  # noqa: E402

from . import edition, gamelog  # noqa: E402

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

    def paint(self, text, deaths, paused):
        """Windows: the plaque of style.py (.timerplaque), painted."""
        from .overlay import layout, rounded
        app = self.app
        calm = app.calm()
        if self.win is None:
            from .winover import Painted
            self.win = app.over.add(Painted("timer", app.over.timer_spot))
            self.said = None
        say = (text, deaths, paused, calm, app.game, app.over.scale())
        if say == self.said:
            return
        self.said = say
        probe = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
        font = "Noto Sans, Segoe UI, Sans" if calm else "Noto Serif Display, Noto Serif, Serif"
        # as wide as with other digits: it must not tremble every second
        tw = max(layout(probe, "".join(d if c.isdigit() else c for c in text), 26, font).get_pixel_size()[0]
                 for d in "0458")
        th = layout(probe, text, 26, font).get_pixel_size()[1]
        dw = layout(probe, deaths, 18, "Noto Sans, Segoe UI, Sans").get_pixel_size()[0] if deaths else 0
        w, h = tw + 26 + (dw + 21 if deaths else 0), 38

        def draw(cr, w, h):
            rounded(cr, 0.5, 0.5, w - 1, h - 1, 4)
            if calm:
                cr.set_source_rgb(0.086, 0.09, 0.102)
            else:
                g = cairo.LinearGradient(0, 0, 0, h)
                for at, v in ((0, 0.25), (0.24, 0.17), (0.58, 0.14), (1, 0.10)):
                    g.add_color_stop_rgb(at, v, v * 1.05, v * 1.14)
                cr.set_source(g)
            cr.fill_preserve()
            cr.set_source_rgb(*((0.165, 0.176, 0.2) if calm else (0.42, 0.44, 0.47)))
            cr.set_line_width(1)
            cr.stroke()
            if not calm:                    # the accent of the running game
                cr.set_source_rgba(*((1, 0.70, 0.40, 0.65) if app.game == "poe1" else (0.70, 0.86, 0.96, 0.65)))
                cr.rectangle(3, h - 3, w - 6, 2)
                cr.fill()

            def write(what, x, size, font, colour, high):
                lay = layout(cr, what, size, font)
                y = (h - high) / 2 - 1
                cr.move_to(x, y + 1)
                cr.set_source_rgba(0, 0, 0, 0.9)
                PangoCairo.show_layout(cr, lay)
                cr.move_to(x, y)
                cr.set_source_rgb(*colour)
                PangoCairo.show_layout(cr, lay)
            write(text, 13, 26, font, (0.545, 0.565, 0.592) if paused else (0.93, 0.945, 0.957), th)
            if deaths:
                cr.set_source_rgba(0.70, 0.725, 0.757, 0.38)
                cr.rectangle(13 + tw + 10, 8, 1, h - 16)
                cr.fill()
                sans = "Noto Sans, Segoe UI, Sans"
                write(deaths, 13 + tw + 21, 18, sans, (0.91, 0.50, 0.43),
                      layout(cr, deaths, 18, sans).get_pixel_size()[1])
        self.win.at = (0, 0)                # it is wanted; where: Over.timer_spot
        self.win.paint(w, h, app.over.scale(), draw)

    def update(self):
        """Show or hide the window and refresh what it says (every second while a game runs)."""
        app, st = self.app, self.app.runlog
        show = edition.over_game() and wanted(app.bar_hidden, app.detected, st is not None, app.config)
        if app.over is not None:            # Windows
            if show:
                run = st.run
                n = run.deaths if run is not None else 0
                self.paint(gamelog.fmt_duration(run.total(time.time())) if run is not None else "––:––",
                           f"☠ {n}" if n else "", run is not None and run.active_since is None)
            elif self.win is not None:
                self.win.at = self.said = None
            return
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

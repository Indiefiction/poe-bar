"""What the hints over the game share: the process that watches, and the window that shows.

Watcher    runs one of the modules that look at the game's window (gamewatch.py, remnantwatch.py) as a process of its
           own and hands its JSON lines to the main loop; starts it again if it ends, later each time
TagWindow  a painted window over the game that takes no click and no keyboard. The KWin script
           (kwin/poe-layout.js) reads from its title where in the game window it belongs; on Windows
           it is a winover.Painted
"""
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import GLib, Gtk, Pango, PangoCairo  # noqa: E402

from . import edition  # noqa: E402


def missing(app, ocr=False):
    """None if the game's window can be read and written over here, else what is missing."""
    if edition.WINDOWS:
        if getattr(app, "over", None) is None:
            return "Windows 10"
    elif getattr(app.layout, "name", "") != "kwin":
        return "KDE Plasma"
    elif not os.environ.get("DISPLAY"):
        return "X11"
    if ocr:
        from .ocr import program
        if not program():
            return "tesseract"
    return next((m for m in ("numpy", "PIL") if importlib.util.find_spec(m) is None), None)


def game_scale(app, width):
    """GTK's pixels for one pixel of the game's window, which is width pixels wide."""
    if getattr(app, "over", None) is not None:
        return 1 / app.over.scale()
    return app.monitor_size()[0] / width        # KWin makes it as wide as the screen


def command(module):
    """How a watcher is started: the Windows build has no Python beside it, there the program does it."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--watch", module]
    return [sys.executable, "-m", "poe_bar." + module]


class Watcher:
    def __init__(self, module, on_message, on_gone, over=None):
        """on_message(dict) for every line; on_gone() when the process was stopped or ended."""
        self.over = over        # winover.Over
        self.module, self.on_message, self.on_gone = module, on_message, on_gone
        self.proc = None
        self.failed = 0         # it ended by itself so often in a row
        self.next_start = 0

    def update(self, want):
        """Start or stop it as wanted. -> was it started just now?"""
        if want and self.proc is None and time.time() >= self.next_start:
            return self.start()
        if not want and self.proc is not None:
            self.stop()
        return False

    def start(self):
        src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ, PYTHONPATH=src + os.pathsep + os.environ.get("PYTHONPATH", ""),
                   PYTHONIOENCODING="utf-8", POEBAR_BAR_PID=str(os.getpid()))
        try:
            self.proc = subprocess.Popen(command(self.module), env=env, encoding="utf-8",
                                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=None)
        except OSError as e:
            print(f"poe-bar: {self.module}: {e}")
            self.next_start = time.time() + 300
            return False
        threading.Thread(target=self._follow, args=(self.proc,), daemon=True).start()
        return True

    def stop(self, wait=False):
        """wait: until it has ended; before the bar starts anew in this process, which then knows nothing of it."""
        p, self.proc = self.proc, None
        if p is not None:
            p.terminate()
            if wait:
                try:
                    p.wait(2)
                except subprocess.TimeoutExpired:
                    p.kill()
            self.on_gone()

    def _follow(self, proc):
        """Thread: every line of the process to the main loop."""
        for line in proc.stdout:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            GLib.idle_add(self._message, proc, msg)
        GLib.idle_add(self._end, proc, proc.wait())

    def _message(self, proc, msg):
        if proc is self.proc:
            self.failed = 0
            if "grab" in msg:           # Windows: how it reads the game's window
                self.over and self.over.keep_secret()
            else:
                self.on_message(msg)
        return False

    def _end(self, proc, code):
        if proc is self.proc:
            self.proc = None
            self.failed += 1
            self.next_start = time.time() + min(300, 5 * 2 ** self.failed)
            print(f"poe-bar: {self.module} ended ({code})")
            self.on_gone()
        return False


def no_input(win):
    """No part of the window takes the mouse."""
    return _input(win, cairo.Region())


def all_input(win):
    """The whole window takes the mouse (again)."""
    return _input(win, cairo.Region(cairo.RectangleInt(0, 0, 8192, 8192)))


def _input(win, region):
    s = win.get_surface()
    if s is not None:
        s.set_input_region(region)
        win.queue_draw()        # a new region counts from the next picture on: so draw one
    return False


class TagWindow:
    """Mapped once, one pixel large and empty: a window that appears only when there is something to
    show would take the keyboard from the game each time."""

    def __init__(self, app, title, css_class):
        self.title = title
        self.draw = None
        self.at = None
        self.over = getattr(app, "over", None)
        if self.over is not None:       # Windows
            from .winover import Painted
            self.painted = self.over.add(Painted(title))
            return
        self.win = w = Gtk.Window(application=app, title=f"{title} @0,0")
        w.add_css_class(css_class)
        w.set_decorated(False)
        w.set_resizable(False)
        w.set_hide_on_close(True)
        w.set_can_focus(False)
        self.area = Gtk.DrawingArea()
        self.area.set_content_width(1)
        self.area.set_content_height(1)
        self.area.set_draw_func(self._paint)
        w.set_child(self.area)
        w.connect("map", lambda *_: no_input(w))
        w.set_visible(True)

    def _paint(self, _area, cr, w, h):
        if self.draw is not None:
            self.draw(cr, w, h)

    def show(self, x, y, w, h, draw):
        """Paint with draw(cr, w, h) at x, y in the game window."""
        self.draw = draw
        if self.over is not None:
            s = self.over.scale()
            self.painted.at = (round(x * s), round(y * s)) if draw else None
            if draw:
                self.painted.paint(max(1, w), max(1, h), s, draw)
            self.over.tick()
            return
        if (x, y, w, h) != self.at:
            self.at = (x, y, w, h)
            self.win.set_title(f"{self.title} @{x},{y}")
            self.area.set_content_width(max(1, w))
            self.area.set_content_height(max(1, h))
            GLib.idle_add(no_input, self.win)
            GLib.timeout_add(60, no_input, self.win)
        self.area.queue_draw()

    def clear(self):
        if self.draw is not None:
            self.show(0, 0, 1, 1, None)

    def set_visible(self, on):
        """Off: no window at all, not even the empty one (the game has ended)."""
        if self.over is None:
            if self.win.get_visible() != on:
                self.win.set_visible(on)
        elif not on:
            self.clear()


# --- painting -------------------------------------------------------------------------------------
_layouts = {}


def layout(cr, text, size, font="Noto Sans, Segoe UI, Sans Bold"):
    """A line of text ready to paint; size in pixels."""
    lay = PangoCairo.create_layout(cr)
    key = (font, round(size * 4))
    if key not in _layouts:
        f = Pango.FontDescription(font)
        f.set_absolute_size(size * Pango.SCALE)
        _layouts[key] = f
    lay.set_font_description(_layouts[key])
    lay.set_text(text, -1)
    return lay


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -0.5), (x + w - r, y + h - r, 0), (x + r, y + h - r, 0.5), (x + r, y + r, 1)):
        cr.arc(cx, cy, r, a * 3.14159265, (a + 0.5) * 3.14159265)
    cr.close_path()

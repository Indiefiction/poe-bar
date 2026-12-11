"""Dock a GTK window as a panel at the bottom edge of one screen.

Wayland: wlr-layer-shell through gtk4-layer-shell (KDE Plasma, Hyprland, Sway,
niri, COSMIC, labwc, Wayfire). The compositor keeps the strip free like for a
taskbar, so maximized windows end above it.
X11 (X11 sessions, and GNOME through XWayland): a window of type DOCK with
_NET_WM_STRUT_PARTIAL, placed with python-xlib.
Windows, "bottom" (default): the bar lies on the screen's bottom edge, over the
taskbar, always on top; the app fits the game window above it (see app.py).
Windows, "appbar": an app bar (SHAppBarMessage, see win32.py): Windows keeps the
strip free like for the taskbar, but always above the taskbar. It is given back
while the bar is hidden.
Windows, free placement (Dock.free): no reserved strip; the bar is a window on
top that the user moves and resizes, kept at Dock.free_rect (physical pixels).

Call preload() before GTK is imported: gtk4-layer-shell must be loaded before
libwayland-client.
"""
import ctypes
import os
import sys

WINDOWS = sys.platform == "win32"

_preloaded = False


def preload():
    """Load gtk4-layer-shell ahead of GTK. Returns True if the library is there."""
    global _preloaded
    if WINDOWS:
        return False
    for name in ("libgtk4-layer-shell.so.0", "libgtk4-layer-shell.so"):
        try:
            ctypes.CDLL(name)
            _preloaded = True
            return True
        except OSError:
            continue
    return False


def layer_shell():
    """The Gtk4LayerShell module if the compositor offers layer-shell, else None."""
    if not _preloaded or backend() != "wayland":
        return None
    try:
        import gi
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gtk4LayerShell as LS
        return LS if LS.is_supported() else None
    except (ImportError, ValueError):
        return None


def backend():
    """'wayland' or 'x11' (the GDK backend in use)."""
    from gi.repository import Gdk
    name = type(Gdk.Display.get_default()).__name__
    return "wayland" if "Wayland" in name else "x11" if "X11" in name else name


class Dock:
    """Keeps one window docked at the bottom of a monitor."""

    # Layer-shell namespace. KWin derives the window type from it ("dock" -> a panel, like
    # Plasma's); any other name makes the bar a normal window to KWin and its scripts, and a
    # tiling script such as Krohnkite then tiles it: seen, the bar in the middle of the screen
    def __init__(self, win, height, monitor=None, namespace="dock"):
        self.win, self.height, self.monitor = win, height, monitor
        self.ls = layer_shell()
        self.appbar = None
        self.placed = None  # Windows: (x, y, width, height) of the app bar in physical pixels
        self.free = False       # Windows: moved and resized by the user instead of docked
        self.free_rect = None   # Windows: (x, y, width, height) of the free bar, physical pixels
        self.settled = False    # Windows: placement done after the bar was shown
        self.lifted = False     # Windows: the window was taller than asked and placed higher
        self.watch_src = None   # Windows: keeps the docked bar where it belongs
        self.over_taskbar = True  # Windows: on the screen's bottom edge (False: app bar above the taskbar)
        self.width_pct = 100      # Windows: width of the docked bar, % of the screen
        self.align = "center"     # Windows: where a narrower bar sits: left / center / right
        self.screen = None        # Windows: (l, t, r, b) of the bar's screen, physical pixels
        self.phys_height = None   # Windows: the bar's height in physical pixels
        if WINDOWS:
            self.mode = "appbar"
        else:
            self.mode = "layer-shell" if self.ls else "x11" if backend() == "x11" else "plain"
        if self.mode == "appbar":
            from gi.repository import GLib
            from .win32 import AppBar
            self.appbar = AppBar()
            win.set_decorated(False)
            # the bar's own window exists once it is mapped; the strip is free again while it is hidden
            win.connect("map", lambda *_: self._on_map())
            win.connect("unmap", lambda *_: self._on_unmap())
        elif self.ls:
            LS = self.ls
            LS.init_for_window(win)
            LS.set_namespace(win, namespace)
            LS.set_layer(win, LS.Layer.TOP)
            for edge in (LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
                LS.set_anchor(win, edge, True)
            LS.set_keyboard_mode(win, LS.KeyboardMode.ON_DEMAND)
        elif self.mode == "x11":
            win.set_decorated(False)
            win.connect("realize", lambda *_: self._x11_apply())
            # window managers place a window when it is mapped: move it again afterwards
            from gi.repository import GLib
            win.connect("map", lambda *_: GLib.timeout_add(150, lambda: self._x11_apply() and False))
        self.apply()

    def apply(self, height=None, monitor=None):
        if height is not None:
            self.height = height
        if monitor is not None:
            self.monitor = monitor
        if self.free:  # the user's size counts, the content adapts to it
            self.win.set_size_request(-1, -1)
            if self.win.get_mapped():
                self.free_rect = self.current_rect() or self.free_rect  # keep where the user put it
                self._win_apply()
            return
        if self.mode == "appbar":
            # Windows: only the placement below sizes the shown window. A minimum height or a new
            # default size would make GTK resize it itself, at a stale position (seen: the bar at
            # the top of the screen, 568 px high)
            self.win.set_size_request(-1, -1)
            if not self.win.get_mapped():
                self.win.set_default_size(self.logical_width(), self.height)
        else:
            self.win.set_default_size(self.logical_width() if self.mode != "layer-shell" else 1, self.height)
            self.win.set_size_request(-1, self.height)
        if self.ls:
            self.ls.set_exclusive_zone(self.win, self.height)
            self.ls.set_monitor(self.win, self.monitor)
        elif self.mode == "x11" and self.win.get_realized():
            self._x11_apply()
        elif self.mode == "appbar" and self.win.get_mapped():
            self._win_apply()

    def close(self):
        if self.appbar:
            self.appbar.remove()

    def logical_width(self):
        """Width of the docked bar in GDK (logical) pixels."""
        w = self._geometry()[2]
        return max(200, round(w * self.width_pct / 100)) if self.mode == "appbar" else w

    def set_layout(self, over_taskbar=None, width_pct=None, align=None):
        """Windows: on the bottom edge or above the taskbar, width in % of the screen, alignment."""
        if over_taskbar is not None:
            self.over_taskbar = bool(over_taskbar)
        if width_pct is not None:
            self.width_pct = max(30, min(100, int(width_pct)))
        if align in ("left", "center", "right"):
            self.align = align
        self.apply()

    def _on_map(self):
        """Windows may still position a new window after it is shown (and GTK may present it
        again): place it right away and twice more, then only watch."""
        from gi.repository import GLib
        self.settled = False
        for ms in (50, 400, 1500):
            GLib.timeout_add(ms, lambda last=(ms == 1500): self._map_step(last))

    def _map_step(self, last):
        if self.win.get_mapped():
            self._win_apply()
            if last:
                self.settled = True
                if self.watch_src is None:
                    from gi.repository import GLib
                    self.watch_src = GLib.timeout_add_seconds(2, self._watch)
        return False

    def _on_unmap(self):
        self.settled = False
        if self.watch_src is not None:
            from gi.repository import GLib
            GLib.source_remove(self.watch_src)
            self.watch_src = None
        self.appbar.remove()

    def _watch(self):
        """Docked: put the bar back if something moved it (free: the user moves it)."""
        if not self.win.get_mapped():
            self.watch_src = None
            return False
        if not self.free and self.placed:
            if self.over_taskbar:
                self.appbar.keep_on_top()  # the taskbar comes forward now and then
            if self.lifted:  # taller than asked: try the asked height again (its content may fit now)
                self._win_apply()
                return True
            now = self.current_rect()
            if now and tuple(now) != tuple(self.placed):
                import time
                t = time.monotonic()
                self.fixes = [f for f in getattr(self, "fixes", []) if t - f < 30] + [t]
                if len(self.fixes) <= 3:  # at most three corrections per 30 s: do not fight forever
                    print(f"poe-bar: bar was moved to {now}, docking it again at {self.placed}", flush=True)
                    self._win_apply()
        return True

    def set_free(self, on, rect=None):
        """Switch between docked (app bar) and free placement (Windows)."""
        self.free = bool(on) and self.mode == "appbar"
        if rect:
            self.free_rect = tuple(int(v) for v in rect)
        elif self.free and not self.free_rect and self.placed:
            self.free_rect = self.placed  # start where the docked bar was
        self.apply()

    def current_rect(self):
        """(x, y, width, height) of the bar window in physical pixels (Windows), or None."""
        if self.appbar and self.appbar.hwnd:
            from . import win32
            return win32.window_rect(self.appbar.hwnd)
        return None

    def _win_apply(self):
        """Register the bar as app bar and place it at the bottom of its screen (physical pixels)."""
        from . import win32
        hwnd = win32.own_window(self.win.get_title() or "")
        if not hwnd:
            print("poe-bar: own window not found, not placed", flush=True)
            return False
        mon = self.monitor
        if mon is None:
            from gi.repository import Gdk
            mons = Gdk.Display.get_default().get_monitors()
            mon = mons.get_item(0) if mons.get_n_items() else None
        rect = None
        if mon is not None:  # the Windows screen whose geometry matches the GDK monitor
            g = mon.get_geometry()
            s = (mon.get_scale() if hasattr(mon, "get_scale") else mon.get_scale_factor()) or 1
            infos = win32.monitors()
            scored = [(abs(round(g.width * s) - (i["rect"][2] - i["rect"][0])) * 10
                       + abs(round(g.x * s) - i["rect"][0]) + abs(round(g.y * s) - i["rect"][1]), i) for i in infos]
            if scored:
                rect = min(scored, key=lambda t: t[0])[1]["rect"]
            scale = s
        else:
            scale = 1
        if rect is None:
            info = win32.primary_monitor()
            if not info:
                return False
            rect = info["rect"]
        self.appbar.attach(hwnd)
        if self.free:
            if not self.free_rect:  # first time free: where the docked bar would be
                l, t, r, b = rect
                h = round(self.height * scale)
                self.free_rect = (l, b - h, r - l, h)
            self.placed = self.free_rect = self.appbar.place_free(*self.free_rect)
        else:
            l, t, r, b = rect
            h = round(self.height * scale)
            w = min(r - l, round((r - l) * self.width_pct / 100))
            x = l if self.align == "left" else r - w if self.align == "right" else l + (r - l - w) // 2
            self.placed = self._place_docked(x, t, w, b, h)
            self.lifted = False
            now = self.current_rect()
            if self.placed and now and self.placed[3] < now[3] <= (b - t) // 2:
                # GTK keeps the window taller than asked (its content does not fit yet): lift it by
                # that much, so it never ends below the screen's edge; it goes back once it fits
                print(f"poe-bar: bar is {now[3]} px high instead of {h}, lifted to stay on the screen",
                      flush=True)
                self.placed = self._place_docked(x, t, w, b, now[3])
                self.lifted = True
        self.screen = tuple(rect)
        # the game window ends where the bar really starts
        self.phys_height = self.placed[3] if self.placed and not self.free else round(self.height * scale)
        if self.placed != getattr(self, "_logged", None):
            self._logged = self.placed
            how = "free" if self.free else "on the bottom edge" if self.over_taskbar else "above the taskbar"
            print(f"poe-bar: {how} at {self.placed} on screen {rect}, "
                  f"now {self.current_rect()}", flush=True)
        return False

    def _place_docked(self, x, t, w, b, h):
        if self.over_taskbar:
            return self.appbar.place_bottom(x, b - h, w, h)
        return self.appbar.place((x, t, x + w, b), h)

    def _geometry(self):
        """(x, y, width, height) of the target monitor in GDK (logical) pixels."""
        mon = self.monitor
        if mon is None:
            from gi.repository import Gdk
            mons = Gdk.Display.get_default().get_monitors()
            mon = mons.get_item(0) if mons.get_n_items() else None
        if mon is None:
            return (0, 0, 1280, 720)
        g = mon.get_geometry()
        return (g.x, g.y, g.width, g.height)

    def _x11_apply(self):
        """Window type DOCK, strut at the bottom, placed over the monitor's bottom edge."""
        try:
            from gi.repository import GdkX11  # noqa: F401
            from Xlib import X, Xatom, display
        except ImportError:
            return
        surf = self.win.get_surface()
        if surf is None or not hasattr(surf, "get_xid"):
            return
        d = display.Display()
        try:
            w = d.create_resource_object("window", surf.get_xid())
            root = d.screen().root
            scale = self.win.get_scale_factor()
            # X11 positions are physical pixels; take the monitor from RandR by connector name
            x, y, mw, mh = [v * scale for v in self._geometry()]
            name = self.monitor.get_connector() if self.monitor else None
            from . import screens
            for o in screens.outputs(d) or ():
                if o[0] == name:
                    x, y, mw, mh = o[1:]
            h = self.height * scale
            root_h = root.get_geometry().height
            atom = d.intern_atom
            w.change_property(atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [atom("_NET_WM_WINDOW_TYPE_DOCK")])
            w.change_property(atom("_NET_WM_STATE"), Xatom.ATOM, 32,
                              [atom("_NET_WM_STATE_ABOVE"), atom("_NET_WM_STATE_STICKY"),
                               atom("_NET_WM_STATE_SKIP_TASKBAR"), atom("_NET_WM_STATE_SKIP_PAGER")])
            bottom = root_h - (y + mh) + h
            w.change_property(atom("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32,
                              [0, 0, 0, bottom, 0, 0, 0, 0, 0, 0, x, x + mw - 1])
            w.change_property(atom("_NET_WM_STRUT"), Xatom.CARDINAL, 32, [0, 0, 0, bottom])
            from Xlib import Xutil
            w.set_wm_normal_hints(flags=Xutil.USPosition | Xutil.PPosition | Xutil.USSize | Xutil.PMinSize
                                  | Xutil.PMaxSize, x=x, y=y + mh - h, width=mw, height=h,
                                  min_width=mw, min_height=h, max_width=mw, max_height=h)
            w.configure(x=x, y=y + mh - h, width=mw, height=h, stack_mode=X.Above)
            d.sync()
        finally:
            d.close()


def environment():
    """Short description of the session, for diagnostics."""
    keys = ("XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY", "GDK_BACKEND")
    return {k: os.environ.get(k, "") for k in keys}

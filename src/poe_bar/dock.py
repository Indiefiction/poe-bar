"""Dock a GTK window as a panel at the bottom edge of one screen.

Wayland: wlr-layer-shell through gtk4-layer-shell (KDE Plasma, Hyprland, Sway,
niri, COSMIC, labwc, Wayfire). The compositor keeps the strip free like for a
taskbar, so maximized windows end above it.
X11 (X11 sessions, and GNOME through XWayland): a window of type DOCK with
_NET_WM_STRUT_PARTIAL, placed with python-xlib.

Call preload() before GTK is imported: gtk4-layer-shell must be loaded before
libwayland-client.
"""
import ctypes
import os

_preloaded = False


def preload():
    """Load gtk4-layer-shell ahead of GTK. Returns True if the library is there."""
    global _preloaded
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

    def __init__(self, win, height, monitor=None, namespace="poe-bar"):
        self.win, self.height, self.monitor = win, height, monitor
        self.ls = layer_shell()
        self.mode = "layer-shell" if self.ls else "x11" if backend() == "x11" else "plain"
        if self.ls:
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
        self.win.set_default_size(self._geometry()[2] if self.mode != "layer-shell" else 1, self.height)
        self.win.set_size_request(-1, self.height)
        if self.ls:
            self.ls.set_exclusive_zone(self.win, self.height)
            self.ls.set_monitor(self.win, self.monitor)
        elif self.mode == "x11" and self.win.get_realized():
            self._x11_apply()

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

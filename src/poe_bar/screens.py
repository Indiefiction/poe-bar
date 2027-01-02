"""Which screen is the game on? Asked over X11 (read only).

Path of Exile runs through Proton/Wine as an X11 window, also on Wayland
desktops (XWayland). Its window is found by process id (_NET_WM_PID) or by
window class, and its position is matched against the RandR outputs. Since
Xwayland 23.1 these outputs carry the Wayland connector names (e.g. "DP-3"),
the same names GTK reports for its monitors.

Needs python-xlib. Every function returns None instead of raising when X11,
the extension or the window is not there.
"""
import os

GAME_CLASSES = ("pathofexile", "steam_app_238960", "steam_app_2694490")


def _display():
    if not os.environ.get("DISPLAY"):
        return None
    try:
        from Xlib import display
        return display.Display()
    except Exception:
        return None


def outputs(d=None):
    """[(name, x, y, width, height)] of the active RandR outputs."""
    own = d is None
    d = d or _display()
    if d is None:
        return None
    try:
        from Xlib.ext import randr
        if not d.has_extension("RANDR"):
            return None
        root = d.screen().root
        res = randr.get_screen_resources_current(root)
        out = []
        for o in res.outputs:
            info = randr.get_output_info(d, o, res.config_timestamp)
            if not info.crtc:
                continue
            c = randr.get_crtc_info(d, info.crtc, res.config_timestamp)
            if c.width and c.height:
                out.append((info.name, c.x, c.y, c.width, c.height))
        return out
    except Exception:
        return None
    finally:
        if own:
            d.close()


def _prop(d, win, name):
    from Xlib import X
    try:
        p = win.get_full_property(d.intern_atom(name), X.AnyPropertyType)
        return p.value if p else None
    except Exception:
        return None


def game_window(pids=(), d=None):
    """(x, y, width, height, how) of the game window in root coordinates."""
    own = d is None
    d = d or _display()
    if d is None:
        return None
    try:
        root = d.screen().root
        clients = _prop(d, root, "_NET_CLIENT_LIST")
        if clients is None:  # no EWMH window manager: look at the top-level windows
            clients = [w.id for w in root.query_tree().children]
        pids = set(int(p) for p in pids)
        best = None
        for wid in clients:
            w = d.create_resource_object("window", wid)
            how = None
            pid = _prop(d, w, "_NET_WM_PID")
            if pid is not None and len(pid) and int(pid[0]) in pids:
                how = "pid"
            else:
                try:
                    cls = w.get_wm_class() or ()
                except Exception:
                    cls = ()
                if any(c and c.lower().startswith(GAME_CLASSES) for c in cls):
                    how = "class"
            if not how:
                continue
            try:
                g = w.get_geometry()
                pos = root.translate_coords(w, 0, 0)
            except Exception:
                continue
            if g.width < 200 or g.height < 200:  # launcher splash, tooltips
                continue
            cand = (pos.x, pos.y, g.width, g.height, how)
            # prefer a pid match, then the largest window
            if best is None or (how == "pid") > (best[4] == "pid") or \
                    (how == best[4] and g.width * g.height > best[2] * best[3]):
                best = cand
        return best
    except Exception:
        return None
    finally:
        if own:
            d.close()


def game_output(pids=()):
    """Name of the output that shows most of the game window, or None.

    Returns (name, details) where details explains the result for diagnostics.
    Windows: the screen Windows puts the game window on, named like the bar's
    screen list ("Screen 1", …, see layout/dock.py)."""
    import sys
    if sys.platform == "win32":
        from . import win32
        from .layout.dock import _gdk_monitors, name_of
        info, details = win32.game_monitor(pids)
        m = win32.gdk_monitor_for(info, _gdk_monitors())
        return (name_of(m) if m is not None else None), details
    d = _display()
    if d is None:
        return None, "no X11 (DISPLAY missing or unreachable)"
    try:
        win = game_window(pids, d)
        outs = outputs(d)
    finally:
        d.close()
    if not outs:
        return None, "no RandR outputs"
    if not win:
        return None, f"game window not found; outputs: {', '.join(o[0] for o in outs)}"
    x, y, w, h, how = win
    best, area = None, 0
    for name, ox, oy, ow, oh in outs:
        a = max(0, min(x + w, ox + ow) - max(x, ox)) * max(0, min(y + h, oy + oh) - max(y, oy))
        if a > area:
            best, area = name, a
    return best, f"window {w}x{h}+{x}+{y} (by {how}) on {best}"

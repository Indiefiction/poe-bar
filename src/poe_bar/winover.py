"""Windows: the bar's small windows over the game, kept where kwin/poe-layout.js keeps them on KDE.

Painted   a window the bar paints itself (price tags, the hint beside a remnant, the map timer). Mouse
          and keyboard go through it to the game
Held      a GTK window of the bar (the card and the button of the price check, the Expedition list): on
          top of the game, no taskbar button. The first two never keep the keyboard
Over      looks ten times a second where the game's window is and puts them there; while another
          program is in front they are put away. Also the two hotkeys. Of the game it reads the place
          of its window and nothing else; the only thing it does to it is to give it the keyboard back
          when one of these windows got it
"""
import ctypes
import math
import os
from ctypes import wintypes as wt

import cairo
from gi.repository import GLib

from . import win32
from .tray_win import BITMAPINFOHEADER, WNDCLASSW, WNDPROC, gdi32, kernel32
from .tray_win import user32 as tray_user32

user32 = win32.user32


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte), ("SourceConstantAlpha", ctypes.c_ubyte),
                ("AlphaFormat", ctypes.c_ubyte)]


user32.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), wt.HDC,
                                       ctypes.POINTER(wt.POINT), wt.DWORD, ctypes.POINTER(BLENDFUNCTION), wt.DWORD]
user32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, ctypes.c_ubyte, wt.DWORD]
user32.BeginPaint.argtypes = [wt.HWND, ctypes.c_void_p]
user32.BeginPaint.restype = wt.HDC
user32.EndPaint.argtypes = [wt.HWND, ctypes.c_void_p]
user32.InvalidateRect.argtypes = [wt.HWND, ctypes.c_void_p, wt.BOOL]
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int,
                         ctypes.c_int, wt.DWORD]
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.SelectObject.argtypes = [wt.HDC, wt.HANDLE]
gdi32.SelectObject.restype = wt.HANDLE

EVERY = 100                                     # ms between two looks at the game's window
CLOCK = {"height": 1280, "left": 268, "bottom": 21}     # as in kwin/poe-layout.js: beside PoE 2's clock
SMALL = win32.WS_EX_TOOLWINDOW | win32.WS_EX_NOACTIVATE
WM_HOTKEY = 0x312
WM_PAINT, WM_ERASEBKGND = 0xF, 0x14
SRCCOPY = 0x00CC0020
LWA_COLORKEY = 1
KEY = 0x010001                                  # this colour is not there, see Painted.flat
MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 4, 8, 0x4000
MOVE = win32.SWP_NOACTIVATE | win32.SWP_NOSIZE
WS_POPUP = 0x80000000

_CLASS = "PoEBarOverGame"
_class = None
_hotkeys = {}                                   # id -> what to do
_flat = {}                                      # hwnd -> Painted, while Windows asks it to draw itself


def _wndproc(hwnd, msg, wp, lp):
    if msg == WM_HOTKEY and wp in _hotkeys:
        GLib.idle_add(lambda f=_hotkeys[wp]: (f(), False)[1])
        return 0
    if hwnd in _flat and msg == WM_ERASEBKGND:
        return 1
    if hwnd in _flat and msg == WM_PAINT:
        _flat[hwnd].redraw()
        return 0
    return tray_user32.DefWindowProcW(hwnd, msg, wp, lp)


def _window(title, ex):
    global _class
    module = kernel32.GetModuleHandleW(None)
    if _class is None:
        c = WNDCLASSW()
        c.lpfnWndProc = WNDPROC(_wndproc)
        c.hInstance = module
        c.lpszClassName = _CLASS
        _class = (c, c.lpfnWndProc)             # both have to stay alive
        tray_user32.RegisterClassW(ctypes.byref(c))
    return tray_user32.CreateWindowExW(ex, _CLASS, title, WS_POPUP, 0, 0, 1, 1, None, None, module, None)


class Item:
    """One window over the game. where(game, size) -> (x, y) on the screen, or None: put it away."""
    keyboard = False
    always = False                              # also while another program is in front

    def __init__(self, name, where):
        self.name, self.where = name, where
        self.hwnd = None
        self.shown = False
        self.secret = None                      # the hwnd that is kept out of pictures of the screen
        self.refused = False

    def rect(self):
        return win32.window_rect(self.hwnd) if self.hwnd else None

    def keep_secret(self):
        """Leave the window out of copies of the screen."""
        return win32.keep_out_of_pictures(self.hwnd)

    def size(self):
        r = self.rect()
        return (r[2], r[3]) if r else (0, 0)


class Painted(Item):
    def __init__(self, name, where=None):
        super().__init__(name, where or self.beside)
        self.hwnd = _window(name, SMALL | win32.WS_EX_LAYERED | win32.WS_EX_TRANSPARENT | win32.WS_EX_TOPMOST)
        self.at = None                          # place in the game's window, in its pixels
        self.pixels = (0, 0)
        self.last = None                        # what paint() was called with
        self.flat = False                       # drawn like any other window, one colour of it see-through
        self.face = None                        # flat: (dc, bitmap, the bitmap the dc had before)

    def beside(self, game, _size):
        return (game[0] + self.at[0], game[1] + self.at[1]) if self.at else None

    def size(self):
        return self.pixels

    def paint(self, w, h, scale, draw):
        """w, h: size before scaling; draw(cr, w, h)."""
        self.last = (w, h, scale, draw)
        W, H = max(1, math.ceil(w * scale)), max(1, math.ceil(h * scale))
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        cr = cairo.Context(surf)
        cr.scale(scale, scale)
        draw(cr, w, h)
        surf.flush()
        bmi = BITMAPINFOHEADER()
        bmi.biSize, bmi.biWidth, bmi.biHeight = ctypes.sizeof(bmi), W, -H
        bmi.biPlanes, bmi.biBitCount = 1, 32
        bits = ctypes.c_void_p()
        dc = gdi32.CreateCompatibleDC(None)
        bitmap = gdi32.CreateDIBSection(dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        if bitmap:
            old = gdi32.SelectObject(dc, bitmap)
            n = W * H * 4                       # cairo's rows of ARGB32 have no gaps between them
            ctypes.memmove(bits, (ctypes.c_char * n).from_buffer(surf.get_data()), n)
            if self.flat:
                import numpy as np
                px = np.ctypeslib.as_array(ctypes.cast(bits, ctypes.POINTER(ctypes.c_uint32)), (H, W))
                px[(px >> 24) < 128] = KEY      # no half see-through edges here
                self.drop_face()
                self.face, self.pixels = (dc, bitmap, old), (W, H)
                user32.SetWindowPos(self.hwnd, None, 0, 0, W, H, win32.SWP_NOACTIVATE | win32.SWP_NOMOVE
                                    | win32.SWP_NOZORDER)
                user32.InvalidateRect(self.hwnd, None, False)
                return
            blend = BLENDFUNCTION(0, 0, 255, 1)
            user32.UpdateLayeredWindow(self.hwnd, None, None, ctypes.byref(wt.SIZE(W, H)), dc,
                                       ctypes.byref(wt.POINT(0, 0)), 0, ctypes.byref(blend), 2)
            gdi32.SelectObject(dc, old)
            gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(dc)
        self.pixels = (W, H)

    def drop_face(self):
        if self.face:
            dc, bitmap, old = self.face
            gdi32.SelectObject(dc, old)
            gdi32.DeleteObject(bitmap)
            gdi32.DeleteDC(dc)
            self.face = None

    def redraw(self):
        ps = ctypes.create_string_buffer(128)   # PAINTSTRUCT, 72 bytes
        dc = user32.BeginPaint(self.hwnd, ps)
        if dc and self.face:
            gdi32.BitBlt(dc, 0, 0, *self.pixels, self.face[0], 0, 0, SRCCOPY)
        user32.EndPaint(self.hwnd, ps)

    def set_flat(self, on):
        """Windows does not keep a window out of screen copies that was painted with UpdateLayeredWindow
        (error 8), but it does with one that draws itself."""
        self.flat = on
        win32.ex_style(self.hwnd, 0, win32.WS_EX_LAYERED)       # off and on again: the way of painting
        win32.ex_style(self.hwnd, win32.WS_EX_LAYERED)          # can only be chosen anew after that
        if on:
            _flat[self.hwnd] = self
            user32.SetLayeredWindowAttributes(self.hwnd, KEY, 255, LWA_COLORKEY)
        else:
            _flat.pop(self.hwnd, None)
            self.drop_face()
        if self.last:
            self.paint(*self.last)

    def keep_secret(self):
        self.set_flat(True)
        if super().keep_secret():
            return True
        error = ctypes.get_last_error()
        self.set_flat(False)
        ctypes.set_last_error(error)
        return False

    def put(self, spot):
        if spot is None:
            if self.shown:
                user32.ShowWindow(self.hwnd, win32.SW_HIDE)
        elif not self.shown or tuple(self.rect()[:2]) != spot:
            user32.SetWindowPos(self.hwnd, win32.HWND_TOPMOST, spot[0], spot[1], 0, 0, MOVE | win32.SWP_SHOWWINDOW)
        self.shown = spot is not None


class Held(Item):
    def __init__(self, name, win, where, keyboard=False):
        """keyboard: it may have the keyboard, and stays while another program is in front."""
        super().__init__(name, where)
        self.win, self.keyboard, self.always = win, keyboard, keyboard

    def find(self):
        """GTK makes a new window when it likes to: look for it again if the last one is gone."""
        if self.hwnd and user32.IsWindow(self.hwnd) and win32.pid_of(self.hwnd) == os.getpid():
            return self.hwnd
        self.hwnd = win32.own_window(self.win.get_title() or "") if self.win.get_mapped() else None
        return self.hwnd

    def put(self, spot):
        if not self.win.get_mapped() or not self.find():
            self.shown = False
            return
        win32.ex_style(self.hwnd, win32.WS_EX_TOOLWINDOW if self.keyboard else SMALL, win32.WS_EX_APPWINDOW)
        self.shown = spot is not None
        # away means beside all screens: hidden and shown again, GTK would ask for the keyboard
        spot = spot or (-20000, -20000)
        r = self.rect()
        if r and r[:2] != spot:
            user32.SetWindowPos(self.hwnd, win32.HWND_TOPMOST, spot[0], spot[1], 0, 0, MOVE)


class Over:
    def __init__(self, app):
        self.app = app
        self.items = []
        self.hwnd = None                        # the game's window
        self.rect = None                        # what it shows: (x, y, width, height) on the screen
        self.front = False                      # is the game (or the bar) in front?
        self.secret = False
        self.src = None
        self.host = None
        self.keys = {}                          # hotkey id -> is it ours now?
        self.browser = None                     # winbrowser.Browser

    def add(self, item):
        self.items.append(item)
        self.items.sort(key=lambda i: i.name != "timer")        # the button stands on the timer
        self.run()
        return item

    def run(self):
        if self.src is None:
            self.src = GLib.timeout_add(EVERY, self.tick)

    # --- the game's window ------------------------------------------------------------------------
    def find(self):
        app = self.app
        if not app.detected:
            self.hwnd = None
        elif not self.hwnd or not user32.IsWindow(self.hwnd) or not user32.IsWindowVisible(self.hwnd):
            self.hwnd = win32.game_window([p for p in app.watch_pids if p != os.getpid()])[0]
        self.rect = win32.client_rect(self.hwnd) if self.hwnd and not user32.IsIconic(self.hwnd) else None
        return self.rect

    def scale(self):
        """Pixels of the game's screen for one of GTK's."""
        from gi.repository import Gdk
        mons = Gdk.Display.get_default().get_monitors()
        info = win32.monitor_info(user32.MonitorFromWindow(self.hwnd, 2)) if self.hwnd else win32.primary_monitor()
        m = win32.gdk_monitor_for(info, [mons.get_item(i) for i in range(mons.get_n_items())])
        return ((m.get_scale() if hasattr(m, "get_scale") else m.get_scale_factor()) if m else 1) or 1

    def back_to_game(self):
        """One of the bar's windows closed: the keyboard belongs to the game."""
        front = win32.foreground()
        if self.hwnd and (not front or win32.pid_of(front) == os.getpid()):
            win32.to_front(self.hwnd)

    # --- ten times a second -------------------------------------------------------------------------
    def tick(self):
        game = self.find()
        front = win32.foreground()
        if game and any(i.hwnd == front and not i.keyboard for i in self.items if front):
            win32.to_front(self.hwnd)
            front = self.hwnd
        self.front = bool(game) and (not front or front == self.hwnd
                                     or win32.pid_of(front) in (os.getpid(), win32.pid_of(self.hwnd)))
        for i in self.items:
            size = i.size()
            spot = i.where(game, size) if self.front or i.always else None
            i.put(tuple(round(v) for v in spot) if spot else None)
            if self.secret and i.hwnd and i.shown and not i.refused and i.secret != i.hwnd:
                if i.keep_secret():
                    i.secret = i.hwnd
                else:
                    i.refused = True
                    print(f"poe-bar: {i.name} cannot be kept out of screen copies "
                          f"({ctypes.get_last_error()})", flush=True)
        if self.browser is not None:
            self.browser.hold(self.browser_rect())
        self.hotkeys()
        return True

    def keep_secret(self):
        """The game's picture is copied from the screen (wingrab.py): without these windows on it."""
        if not self.secret:
            print("poe-bar: the game's picture is read from the screen", flush=True)
        self.secret = True

    # --- places, as in kwin/poe-layout.js --------------------------------------------------------------
    def clock(self, game, size):
        """Beside the clock on PoE 2's experience bar."""
        k = game[3] / CLOCK["height"]
        return game[0] + game[2] / 2 - CLOCK["left"] * k, game[1] + game[3] - CLOCK["bottom"] * k - size[1]

    def bar_strip(self):
        """(left, top, right, bottom) of the screen and the height of the bar's strip on it."""
        dock = getattr(self.app.layout, "dock", None)
        screen = getattr(dock, "screen", None) or (win32.screen_of(self.hwnd) if self.hwnd else None)
        return screen, (getattr(dock, "phys_height", 0) or 0) if dock is not None and not dock.free else 0

    def timer_spot(self, game, size):
        if self.app.mini.win.at is None:        # not wanted now
            return None
        if self.app.detected == "poe2":
            return self.clock(game, size)
        (l, _t, r, b), high = self.bar_strip()
        return l + (r - l - size[0]) / 2, b - (high + size[1]) / 2

    def switch_spot(self, game, size):
        x, y = self.clock(game, size)
        timer = next((i for i in self.items if i.name == "timer" and i.shown), None)
        if timer is not None:
            y = min(y, timer.rect()[1] - 4 - size[1])
        return x, y

    def sheet_spot(self, _game, size):
        screen, high = self.bar_strip()
        if not screen:
            return None
        l, t, r, b = screen
        return l + max(0, r - l - size[0] - round(20 * self.scale())), t + max(0, (b - t - high - size[1]) / 2)

    def browser_rect(self):
        """The browser covers the game; without one, the place where it would be."""
        if self.rect:
            return self.rect
        screen, high = self.bar_strip()
        return (screen[0], screen[1], screen[2] - screen[0], screen[3] - screen[1] - high) if screen else None

    # --- hotkeys ------------------------------------------------------------------------------------------
    def hotkeys(self):
        """Win+Shift+B (browser over the game) while a game runs."""
        app = self.app
        want = {1: (MOD_WIN | MOD_SHIFT, ord("B"), lambda: app.on_browser_toggle(None), self.browser is not None
                    and bool(app.detected))}
        for i, (mod, key, do, on) in want.items():
            if on == self.keys.get(i, False):
                continue
            self.keys[i] = on
            if self.host is None:
                self.host = _window("PoE Bar hotkeys", SMALL)
            if on:
                _hotkeys[i] = do
                if not user32.RegisterHotKey(self.host, i, mod | MOD_NOREPEAT, key):
                    print(f"poe-bar: hotkey {i} belongs to another program", flush=True)
            else:
                user32.UnregisterHotKey(self.host, i)

    # --- tests ----------------------------------------------------------------------------------------------
    def report(self):
        front = win32.foreground()
        return {"game": self.rect, "front": self.front, "scale": self.scale(),
                "keyboard": win32.title_of(front) if front else None,
                "browser": self.browser.report() if self.browser else None,
                "windows": {i.name: {"shown": i.shown, "rect": i.rect(), "secret": bool(i.hwnd) and i.secret == i.hwnd}
                            for i in self.items}}

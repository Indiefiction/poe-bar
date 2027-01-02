"""Windows: the picture of the game's own window, for remnantwatch.py and gamewatch.py.

Read only. Windows is asked for a copy of what the game's window shows (PrintWindow); nothing is sent
to the game, and its memory and files are not touched. Only while the game, or the bar, is in front.
If that copy stays empty (it depends on the graphics driver), the same place is copied from the screen
instead; then the bar's own windows over the game have to be left out of such copies, and the bar is
told so: {"grab": "screen"}.
"""
import ctypes
import os
import time
from ctypes import wintypes as wt

import numpy as np

from . import win32
from .detect import detect_game
from .tray_win import BITMAPINFOHEADER

user32, gdi32 = win32.user32, ctypes.WinDLL("gdi32", use_last_error=True)
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.POINTER(BITMAPINFOHEADER), wt.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HANDLE]
gdi32.SelectObject.restype = wt.HANDLE
gdi32.DeleteObject.argtypes = [wt.HANDLE]
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int,
                         ctypes.c_int, wt.DWORD]
SRCCOPY = 0x00CC0020
PW_CLIENTONLY, PW_RENDERFULLCONTENT = 1, 2      # without the frame; also what the graphics card drew
EMPTY = 3                                       # so many empty pictures in a row, then from the screen


class Canvas:
    """A picture in memory that Windows can draw into and numpy can read."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        bmi = BITMAPINFOHEADER()
        bmi.biSize, bmi.biWidth, bmi.biHeight = ctypes.sizeof(bmi), w, -h       # top-down
        bmi.biPlanes, bmi.biBitCount = 1, 32
        bits = ctypes.c_void_p()
        self.dc = gdi32.CreateCompatibleDC(None)
        self.bitmap = gdi32.CreateDIBSection(self.dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        if not self.bitmap or not bits:
            gdi32.DeleteDC(self.dc)
            raise MemoryError("no bitmap")
        self.old = gdi32.SelectObject(self.dc, self.bitmap)
        self.pixels = np.ctypeslib.as_array(ctypes.cast(bits, ctypes.POINTER(ctypes.c_uint8)), (h, w, 4))

    def rgb(self, w=None, h=None):
        gdi32.GdiFlush()
        return self.pixels[:h, :w, 2::-1].copy()

    def close(self):
        self.pixels = None
        gdi32.SelectObject(self.dc, self.old)
        gdi32.DeleteObject(self.bitmap)
        gdi32.DeleteDC(self.dc)


def empty(a):
    """One colour all over: Windows had nothing to copy."""
    s = a[::16, ::16]
    return s.size == 0 or int(s.max()) - int(s.min()) < 6


class GameWindow:
    """Copies pixels of the game's window, nothing else of the screen."""

    def __init__(self, tell=None, game="poe2"):
        win32.dpi_aware()               # sizes in real pixels, also on a scaled screen
        self.tell, self.game = tell, game
        self.win = None
        self.how = "screen" if os.environ.get("POEBAR_GRAB") == "screen" else "window"      # tests set it
        self.told = False
        self.blank = 0
        self.searched = 0
        self.canvas = {}                # "window" / "screen" -> Canvas
        self.bar = {os.getpid(), int(os.environ.get("POEBAR_BAR_PID") or 0)}

    def find(self):
        if time.time() - self.searched < 1.5:
            return None
        self.searched = time.time()
        game, pids, _launcher = detect_game()
        self.win = win32.game_window(pids)[0] if game == self.game else None
        return self.win

    def _place(self):
        """(x, y, width, height) of what the window shows, on the screen; None if it is not in front."""
        if not self.win or not user32.IsWindow(self.win):
            self.win = None
            if not self.find():
                return None
        if not user32.IsWindowVisible(self.win) or user32.IsIconic(self.win):
            return None
        front = win32.foreground()
        if front and front != self.win and win32.pid_of(front) not in self.bar:
            return None
        r = win32.client_rect(self.win)
        return r if r and r[2] >= 400 and r[3] >= 300 else None

    def _canvas(self, name, w, h):
        c = self.canvas.get(name)
        if c is None or (c.w, c.h) != (w, h):
            if c is not None:
                c.close()
            c = self.canvas[name] = Canvas(w, h)
        return c

    def _window(self, w, h):
        c = self._canvas("window", w, h)
        return c if user32.PrintWindow(self.win, c.dc, PW_CLIENTONLY | PW_RENDERFULLCONTENT) else None

    def _screen(self, x, y, w, h, name="screen"):
        c = self._canvas(name, w, h)
        dc = user32.GetDC(None)
        try:
            return c if gdi32.BitBlt(c.dc, 0, 0, w, h, dc, x, y, SRCCOPY) else None
        finally:
            user32.ReleaseDC(None, dc)

    def grab(self, part=1.0, down=1.0):
        """(RGB array of the left and upper part of the window, width, height) or None."""
        r = self._place()
        if r is None:
            return None
        x, y, w, h = r
        pw, ph = int(w * part), int(h * down)
        if self.how == "window":
            c = self._window(w, h)
            a = c.rgb(pw, ph) if c else None
            if a is not None and not empty(a):
                self.blank = 0
                return a, w, h
            self.blank += 1
            if self.blank < EMPTY:
                return None
            c = self._screen(x, y, pw, ph)
            if c is None or empty(c.rgb()):     # a black screen between two areas: nothing is wrong
                return None
            self.how = "screen"
        if not self.told and self.tell:
            self.told = True
            self.tell({"grab": "screen"})
        c = self._screen(x, y, pw, ph)
        return (c.rgb(), w, h) if c else None

    def piece(self, x, y, w, h):
        """RGB array of a small part of the window, or None. From the screen: much less work."""
        r = self._place()
        if r is None or x < 0 or y < 0 or x + w > r[2] or y + h > r[3]:
            return None
        c = self._screen(r[0] + x, r[1] + y, w, h, "piece")
        return c.rgb() if c else None

    def close(self):
        for c in self.canvas.values():
            c.close()
        self.canvas = {}

"""Windows: the browser over the game, with a profile of its own (on KDE: app.py and the KWin script).

Firefox if it is installed, else Edge or Chrome. Its window covers the game's exactly and stays on top;
only windows of the browser started here are touched, never those of your normal browser."""
import os
import signal
import subprocess
import time

from . import win32
from .config import load_json, save_json

NAMES = ("firefox.exe", "msedge.exe", "chrome.exe")
CLASSES = ("MozillaWindowClass", "Chrome_WidgetWin_1")
FRAME_BOUNDS = 9                    # DWMWA_EXTENDED_FRAME_BOUNDS: what is seen of a window


def program():
    """Path of the browser to use, or None."""
    import winreg
    for name in NAMES:
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                path = winreg.QueryValue(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + name)
            except OSError:
                continue
            path = path.strip('"')
            if os.path.isfile(path):
                return path
    return None


def seen_rect(hwnd):
    """A window without the invisible edges Windows puts around it for the mouse."""
    import ctypes
    from ctypes import wintypes as wt
    r = wt.RECT()
    if ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(wt.HWND(hwnd), FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


class Browser:
    def __init__(self, over, profile):
        self.over, self.profile = over, profile
        self.file = os.path.join(os.path.dirname(profile), "browser.json")
        # pid -> when it was started: Windows gives a number to another process later, and that one
        # must never be taken for ours. Kept in a file, for the bar may start anew meanwhile
        self.pids = {int(p): t for p, t in load_json(self.file, {}).items() if t and win32.started(p) == t}
        self.opened = 0
        self.held = 0
        self.fixes = 0
        self.away = False           # minimized with the button
        self.front = False          # give it the keyboard as soon as its window is there

    def follow(self):
        """The processes that belong to the browser started here: it starts others and may end itself."""
        now, old = win32.parents(), dict(self.pids)
        live = {p: t for p, t in old.items() if p in now and now[p][1].lower() in NAMES and win32.started(p) == t}
        more = True
        while more:
            up = {**old, **live}
            more = {p: win32.started(p) for p, (parent, name) in now.items()
                    if parent in up and p not in live and name.lower() in NAMES}
            more = {p: t for p, t in more.items() if t and t >= up[now[p][0]]}     # a child is younger
            live.update(more)
        if live or time.time() - self.opened > 20:      # the first process may be gone before its child is seen
            self.pids = live
        if self.pids != old:
            save_json(self.file, self.pids)
        return set(live)

    def windows(self):
        """Its main windows, also minimized ones."""
        import ctypes
        out = []
        pids = self.follow() if self.pids else set()

        def one(hwnd, _l):
            if win32.user32.IsWindowVisible(hwnd) and win32.pid_of(hwnd) in pids:
                buf = ctypes.create_unicode_buffer(64)
                win32.user32.GetClassNameW(hwnd, buf, 64)
                if buf.value in CLASSES and win32.user32.GetWindowLongPtrW(hwnd, win32.GWL_STYLE) & win32.WS_MAXIMIZEBOX:
                    out.append(hwnd)
            return True
        if pids:
            win32.user32.EnumWindows(win32.WNDENUMPROC(one), 0)
        return out

    def open(self, url):
        """-> False if there is no browser for it"""
        exe = program()
        if exe is None:
            return False
        os.makedirs(self.profile, exist_ok=True)
        if os.path.basename(exe).lower() == "firefox.exe":
            args = [exe, "--profile", self.profile] + ([] if self.windows() else ["--new-instance"]) + [url]
        else:
            args = [exe, "--user-data-dir=" + self.profile + "-edge", "--no-first-run", "--no-default-browser-check", url]
        p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.pids[p.pid] = win32.started(p.pid) or 0
        self.opened, self.held = time.time(), 0
        self.front, self.away, self.fixes = True, False, 0
        self.over.run()
        return True

    def hold(self, rect):
        """Every look of winover.Over: its window over the game, on top."""
        if not self.pids or rect is None or time.time() - self.held < (0.2 if self.front else 0.7):
            return
        self.held = time.time()
        for hwnd in self.windows()[:1]:
            if win32.user32.IsIconic(hwnd):
                if self.away or not self.front:
                    continue
                win32.user32.ShowWindow(hwnd, win32.SW_RESTORE)
            if win32.user32.IsZoomed(hwnd):
                win32.user32.ShowWindow(hwnd, win32.SW_RESTORE)
            whole, seen = win32.window_rect(hwnd), seen_rect(hwnd)
            if not whole or not seen:
                continue
            if seen != tuple(rect) and self.fixes < 40:     # it may not get as small as the game is
                self.fixes += 1
                x, y, w, h = rect
                win32.user32.SetWindowPos(hwnd, win32.HWND_TOPMOST, x + whole[0] - seen[0], y + whole[1] - seen[1],
                                          w + whole[2] - seen[2], h + whole[3] - seen[3], win32.SWP_NOACTIVATE)
            elif seen == tuple(rect):
                self.fixes = 0
            if self.front:
                self.front = False
                win32.to_front(hwnd)

    def toggle(self):
        wins = self.windows()
        if any(not win32.user32.IsIconic(w) for w in wins):
            self.away = True
            for w in wins:
                win32.user32.ShowWindow(w, win32.SW_MINIMIZE)
            win32.to_front(self.over.hwnd)
            return
        self.away, self.front, self.fixes, self.held = False, bool(wins), 0, 0

    def close(self):
        """The game has ended: ask it to close, and end it if it still runs after that."""
        for w in self.windows():
            win32.user32.PostMessageW(w, win32.WM_CLOSE, 0, 0)

    def end(self):
        for pid in self.follow() if self.pids else ():
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass

    def report(self):
        wins = self.windows()
        return {"windows": len(wins), "rect": seen_rect(wins[0]) if wins else None,
                "minimized": bool(wins and win32.user32.IsIconic(wins[0])),
                "keyboard": bool(wins) and win32.foreground() == wins[0]}

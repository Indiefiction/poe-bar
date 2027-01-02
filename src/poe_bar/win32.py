"""Windows: processes, windows, screens and the app bar, with ctypes only.

What PoE Bar asks Windows for, all read only except its own window:
  processes   CreateToolhelp32Snapshot (names and ids), QueryFullProcessImageNameW
              (the game's folder, to find logs/Client.txt), GetExitCodeProcess
  windows     EnumWindows + GetWindowThreadProcessId + GetWindowRect: where the
              game window is; MonitorFromWindow: on which screen
  app bar     SHAppBarMessage for the bar's own window: Windows keeps the strip
              at the bottom of one screen free, like for the taskbar, so a
              maximized game ends above the bar
  small windows  the bar's own windows over the game (winover.py): their style, place and
              order; the keyboard goes back to the game if one of them got it
"""
import ctypes
import os
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
TH32CS_SNAPPROCESS = 0x2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
INVALID_HANDLE = ctypes.c_void_p(-1).value
MONITOR_DEFAULTTONEAREST = 2
MONITOR_DEFAULTTOPRIMARY = 1
MONITORINFOF_PRIMARY = 1


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", wt.WCHAR * 260)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]


class APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uCallbackMessage", wt.UINT),
                ("uEdge", wt.UINT), ("rc", wt.RECT), ("lParam", wt.LPARAM)]


kernel32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
kernel32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.GetCurrentProcessId.restype = wt.DWORD

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.EnumDisplayMonitors.argtypes = [wt.HDC, ctypes.POINTER(wt.RECT), MONITORENUMPROC, wt.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsIconic.argtypes = [wt.HWND]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
user32.MonitorFromWindow.restype = wt.HMONITOR
user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
user32.MonitorFromPoint.restype = wt.HMONITOR
user32.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
user32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
shell32.SHAppBarMessage.argtypes = [wt.DWORD, ctypes.POINTER(APPBARDATA)]
shell32.SHAppBarMessage.restype = ctypes.c_size_t


# --- processes

def processes():
    """[(pid, exe name)] of all processes."""
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE:
        return []
    out = []
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((int(e.th32ProcessID), e.szExeFile))
            ok = kernel32.Process32NextW(snap, ctypes.byref(e))
    finally:
        kernel32.CloseHandle(snap)
    return out


def image_path(pid):
    """Full path of a process's program file, or ""."""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(len(buf))
        return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        kernel32.CloseHandle(h)


def pid_alive(pid):
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h:
        return False
    try:
        code = wt.DWORD()
        return bool(kernel32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(h)


# --- windows and screens

def windows_of(pids):
    """[(hwnd, (left, top, right, bottom))] of the visible top-level windows of these processes."""
    pids = set(int(p) for p in pids)
    found = []

    def cb(hwnd, _l):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            r = wt.RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(r)):
                found.append((hwnd, (r.left, r.top, r.right, r.bottom)))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return found


def own_window(title):
    """The visible top-level window of this process with this title (the bar), or None."""
    me = kernel32.GetCurrentProcessId()
    hit = []

    def cb(hwnd, _l):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == me:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            if buf.value == title:
                hit.append(hwnd)
                return False
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return hit[0] if hit else None


def monitor_info(hmon):
    mi = MONITORINFOEXW()
    mi.cbSize = ctypes.sizeof(mi)
    if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return None
    r = mi.rcMonitor
    return {"device": mi.szDevice, "rect": (r.left, r.top, r.right, r.bottom),
            "primary": bool(mi.dwFlags & MONITORINFOF_PRIMARY)}


def monitors():
    """[{"device", "rect", "primary"}] of all screens, in physical pixels."""
    out = []

    def cb(hmon, _hdc, _r, _l):
        info = monitor_info(hmon)
        if info:
            out.append(info)
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
    return out


def game_monitor(pids):
    """(monitor info, details) of the screen showing the largest window of these processes."""
    wins = windows_of(pids)
    wins = [(h, r) for h, r in wins if r[2] - r[0] >= 200 and r[3] - r[1] >= 200]
    if not wins:
        return None, "game window not found"
    hwnd, r = max(wins, key=lambda w: (w[1][2] - w[1][0]) * (w[1][3] - w[1][1]))
    info = monitor_info(user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST))
    if not info:
        return None, "no screen for the game window"
    return info, f"window {r[2] - r[0]}x{r[3] - r[1]}+{r[0]}+{r[1]} on {info['device']}"


def gdk_monitor_for(info, gdk_monitors):
    """The GDK monitor that is this Windows screen (matched by geometry), or None.

    GDK reports logical pixels (physical / scale); Windows physical ones."""
    if not info or not gdk_monitors:
        return None
    l, t, r, b = info["rect"]

    def miss(m):
        g = m.get_geometry()
        s = (m.get_scale() if hasattr(m, "get_scale") else m.get_scale_factor()) or 1
        return (abs(g.width * s - (r - l)) + abs(g.height * s - (b - t))) * 10 + \
            abs(g.x * s - l) + abs(g.y * s - t)

    return min(gdk_monitors, key=miss)


def primary_monitor():
    return monitor_info(user32.MonitorFromPoint(wt.POINT(0, 0), MONITOR_DEFAULTTOPRIMARY))


# --- the app bar

ABM_NEW, ABM_REMOVE, ABM_QUERYPOS, ABM_SETPOS = 0, 1, 2, 3
ABE_BOTTOM = 3
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x80
WS_EX_APPWINDOW = 0x40000
HWND_TOPMOST = wt.HWND(-1)
SWP_NOACTIVATE = 0x10
SWP_SHOWWINDOW = 0x40
WM_APPBAR = 0x8000 + 0x50  # WM_APP + 0x50, the bar's callback message (unused: re-applied on a timer)


user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
SM_SWAPBUTTON = 23
SWP_NOZORDER = 0x4
SWP_NOSIZE, SWP_NOMOVE = 0x1, 0x2


def cursor_pos():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def left_button_down():
    """The primary mouse button is held (the right one when the buttons are swapped)."""
    vk = 0x02 if user32.GetSystemMetrics(SM_SWAPBUTTON) else 0x01
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


class Drag:
    """Moves (edge None) or resizes (edge "NORTH", "SOUTH_EAST", ...) a window while the
    mouse button is held: call step() every few ms until it returns False. Physical pixels;
    min_size() gives the smallest (width, height) the content allows right now."""

    def __init__(self, hwnd, edge, min_size, cursor=None, button=None):
        """cursor / button: where the mouse is and whether it is held (tests simulate a drag)."""
        self.hwnd, self.edge, self.min_size = hwnd, edge or "", min_size
        self.cursor, self.button = cursor or cursor_pos, button or left_button_down
        self.cx, self.cy = self.cursor()
        self.rect = window_rect(hwnd)
        self.last = self.rect

    def step(self):
        if not self.rect or not self.button():
            return False
        x0, y0, w0, h0 = self.rect
        mx, my = self.cursor()
        dx, dy = mx - self.cx, my - self.cy
        e = self.edge
        if not e:
            x, y, w, h = x0 + dx, y0 + dy, w0, h0
        else:
            minw, minh = self.min_size()
            x, y, w, h = x0, y0, w0, h0
            if "EAST" in e:
                w = max(minw, w0 + dx)
            if "WEST" in e:
                w = max(minw, w0 - dx)
                x = x0 + w0 - w
            if "SOUTH" in e:
                h = max(minh, h0 + dy)
            if "NORTH" in e:
                h = max(minh, h0 - dy)
                y = y0 + h0 - h
        if (x, y, w, h) != self.last:
            self.last = (x, y, w, h)
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE)
        return True


def window_rect(hwnd):
    """(x, y, width, height) of a window in physical pixels, or None."""
    r = wt.RECT()
    if not hwnd or not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return (r.left, r.top, r.right - r.left, r.bottom - r.top)


def clamp_to_screens(x, y, w, h):
    """Keep a saved rectangle on a screen that exists now (a screen may have been unplugged)."""
    infos = monitors()
    if not infos:
        return (x, y, w, h)
    for i in infos:
        l, t, r, b = i["rect"]
        if l <= x + w // 2 < r and t <= y + h // 2 < b:
            break
    else:
        i = next((m for m in infos if m["primary"]), infos[0])
        l, t, r, b = i["rect"]
    w, h = min(w, r - l), min(h, b - t)
    return (max(l, min(x, r - w)), max(t, min(y, b - h)), w, h)


class AppBar:
    """One window registered as app bar at the bottom of one screen, or floating freely."""

    def __init__(self):
        self.hwnd = None
        self.registered = False

    def _data(self):
        d = APPBARDATA()
        d.cbSize = ctypes.sizeof(d)
        d.hWnd = self.hwnd
        return d

    def attach(self, hwnd):
        if self.hwnd == hwnd:
            return
        self.remove()
        self.hwnd = hwnd
        # no taskbar button, no Alt+Tab entry: the tray icon is the way in
        ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)

    def register(self):
        if self.hwnd and not self.registered:
            d = self._data()
            d.uCallbackMessage = WM_APPBAR
            shell32.SHAppBarMessage(ABM_NEW, ctypes.byref(d))
            self.registered = True

    def unregister(self):
        """Give the reserved strip back; the window stays where it is."""
        if self.hwnd and self.registered:
            shell32.SHAppBarMessage(ABM_REMOVE, ctypes.byref(self._data()))
            self.registered = False

    def place(self, rect, height):
        """Reserve `height` physical pixels at the bottom of the screen `rect` and move the window there.
        Windows puts app bars above the taskbar: the bar ends where the taskbar starts."""
        if not self.hwnd:
            return None
        self.register()
        l, t, r, b = rect
        d = self._data()
        d.uEdge = ABE_BOTTOM
        d.rc = wt.RECT(l, b - height, r, b)
        shell32.SHAppBarMessage(ABM_QUERYPOS, ctypes.byref(d))
        d.rc.top = d.rc.bottom - height  # Windows may move the bottom up (above a taskbar there)
        shell32.SHAppBarMessage(ABM_SETPOS, ctypes.byref(d))
        x, y, w, h = d.rc.left, d.rc.top, d.rc.right - d.rc.left, d.rc.bottom - d.rc.top
        user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        return (x, y, w, h)

    def place_bottom(self, x, y, w, h):
        """On the screen's bottom edge, over the taskbar: no reserved strip (Windows would stack
        an app bar above the taskbar), just a window on top at (x, y) with this size."""
        if not self.hwnd:
            return None
        self.unregister()
        user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        return (x, y, w, h)

    def keep_on_top(self):
        """Back above the taskbar and other always-on-top windows (Windows raises the taskbar)."""
        if self.hwnd:
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE)

    def place_free(self, x, y, w, h):
        """Free placement: no reserved strip, the window on top at (x, y) with this size (physical pixels)."""
        if not self.hwnd:
            return None
        self.unregister()
        x, y, w, h = clamp_to_screens(x, y, w, h)
        user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        return (x, y, w, h)

    def remove(self):
        if self.hwnd:
            self.unregister()
            self.hwnd = None


def environment():
    import platform
    return {"windows": platform.version(), "LOCALAPPDATA": bool(os.environ.get("LOCALAPPDATA"))}


# --- the game window: borderless, above the bar (what PoE Bar changes in another program's window:
#     its frame styles and its position/size, nothing else; the frame comes back with restore_game)

GWL_STYLE = -16
WS_CAPTION, WS_THICKFRAME, WS_SYSMENU = 0x00C00000, 0x00040000, 0x00080000
WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_MAXIMIZE, WS_MINIMIZE = 0x00020000, 0x00010000, 0x01000000, 0x20000000
WS_EX_DLGMODALFRAME, WS_EX_WINDOWEDGE, WS_EX_CLIENTEDGE, WS_EX_STATICEDGE = 0x1, 0x100, 0x200, 0x20000
FRAME = WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
FRAME_EX = WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE
SWP_NOOWNERZORDER, SWP_FRAMECHANGED = 0x200, 0x20
SW_RESTORE = 9
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.IsWindow.argtypes = [wt.HWND]
_frames = {}  # hwnd -> (style, exstyle) before PoE Bar took the frame away


def game_window(pids):
    """(hwnd, (x, y, w, h)) of the largest visible window of these processes, or (None, None)."""
    me = int(kernel32.GetCurrentProcessId())
    pids = [p for p in pids if int(p) != me]  # never the bar's own windows (demo mode)
    wins = [(h, r) for h, r in windows_of(pids) if r[2] - r[0] >= 200 and r[3] - r[1] >= 200] if pids else []
    if not wins:
        return None, None
    hwnd, r = max(wins, key=lambda w: (w[1][2] - w[1][0]) * (w[1][3] - w[1][1]))
    return hwnd, (r[0], r[1], r[2] - r[0], r[3] - r[1])


def screen_of(hwnd):
    info = monitor_info(user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST))
    return info["rect"] if info else None


def has_frame(hwnd):
    return bool(user32.GetWindowLongPtrW(hwnd, GWL_STYLE) & (WS_CAPTION | WS_THICKFRAME))


def fit_game(hwnd, x, y, w, h):
    """Borderless at (x, y, w, h), physical pixels. The old frame is remembered for restore_game."""
    style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    if style & (WS_MAXIMIZE | WS_MINIMIZE):
        user32.ShowWindow(hwnd, SW_RESTORE)  # a maximized window ignores a new size
        style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    if style & FRAME or ex & FRAME_EX:
        _frames.setdefault(hwnd, (style, ex))
        user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style & ~FRAME)
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex & ~FRAME_EX)
    user32.SetWindowPos(hwnd, None, x, y, w, h,
                        SWP_NOZORDER | SWP_NOOWNERZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED)


def restore_game(hwnd):
    """Give the game window its frame back (if PoE Bar took it away)."""
    old = _frames.pop(hwnd, None)
    if old and user32.IsWindow(hwnd):
        user32.SetWindowLongPtrW(hwnd, GWL_STYLE, old[0])
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, old[1])
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_NOZORDER | SWP_NOOWNERZORDER | SWP_NOACTIVATE
                            | SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED)


# --- the bar's small windows over the game (winover.py) and the processes that look at it (wingrab.py)

WS_EX_TRANSPARENT, WS_EX_LAYERED, WS_EX_NOACTIVATE, WS_EX_TOPMOST = 0x20, 0x80000, 0x08000000, 0x8
WDA_EXCLUDEFROMCAPTURE = 0x11
WM_CLOSE = 0x10
SW_HIDE, SW_MINIMIZE = 0, 6
user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
user32.SetWindowDisplayAffinity.argtypes = [wt.HWND, wt.DWORD]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.IsZoomed.argtypes = [wt.HWND]
kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
kernel32.GetCurrentProcess.restype = wt.HANDLE
kernel32.GetProcessTimes.argtypes = [wt.HANDLE] + [ctypes.POINTER(wt.FILETIME)] * 4
kernel32.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]


def dpi_aware():
    """Sizes in real pixels on every screen (a process of ours without GTK, which does this itself)."""
    try:
        f = user32.SetProcessDpiAwarenessContext
        f.argtypes, f.restype = [ctypes.c_void_p], wt.BOOL
        if f(ctypes.c_void_p(-4)):      # per monitor, version 2
            return
    except AttributeError:              # before Windows 10 1703
        pass
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
    except (OSError, AttributeError):
        pass


def foreground():
    """The window that has the keyboard, or None."""
    return user32.GetForegroundWindow() or None


def to_front(hwnd):
    return bool(hwnd and user32.SetForegroundWindow(hwnd))


def pid_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def client_rect(hwnd):
    """(x, y, width, height) on the screen of what a window shows inside its frame, or None."""
    r, p = wt.RECT(), wt.POINT(0, 0)
    if not user32.GetClientRect(hwnd, ctypes.byref(r)) or not user32.ClientToScreen(hwnd, ctypes.byref(p)):
        return None
    return p.x, p.y, r.right - r.left, r.bottom - r.top


def title_of(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def ex_style(hwnd, add, remove=0):
    """Give a window these extended styles; nothing is done if it has them."""
    now = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    want = (now | add) & ~remove
    if want != now:
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, want)


def keep_out_of_pictures(hwnd):
    """The window is seen on the screen but not in copies of it (Windows 10 2004 and later)."""
    return bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))


def parents():
    """{pid: (pid that started it, exe name)} of all processes."""
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE:
        return {}
    out = {}
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[int(e.th32ProcessID)] = (int(e.th32ParentProcessID), e.szExeFile)
            ok = kernel32.Process32NextW(snap, ctypes.byref(e))
    finally:
        kernel32.CloseHandle(snap)
    return out


def started(pid):
    """When a process was started (a number that no later process with the same id has), or None."""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h:
        return None
    try:
        t = [wt.FILETIME() for _ in range(4)]
        if not kernel32.GetProcessTimes(h, *(ctypes.byref(x) for x in t)):
            return None
        return t[0].dwHighDateTime << 32 | t[0].dwLowDateTime
    finally:
        kernel32.CloseHandle(h)


def start_menu_entry(name):
    """Path of a program's shortcut in the start menu (yours, then everybody's), or None."""
    for root in (os.environ.get("APPDATA"), os.environ.get("ProgramData")):
        top = os.path.join(root or "", "Microsoft", "Windows", "Start Menu", "Programs")
        for folder, _dirs, files in os.walk(top) if root else ():
            for f in files:
                if f.lower() == name.lower() + ".lnk":
                    return os.path.join(folder, f)
    return None


def modest_child(parent):
    """This process gives way to the game and ends together with the bar (pid parent)."""
    import threading
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x4000)     # below normal
    h = kernel32.OpenProcess(0x00100000, False, int(parent)) if parent else None       # only to wait for it
    if h:
        threading.Thread(target=lambda: (kernel32.WaitForSingleObject(h, 0xFFFFFFFF), os._exit(0)), daemon=True).start()

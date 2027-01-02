"""Tray icon on Windows: Shell_NotifyIconW with a popup menu, ctypes only.

Same interface as tray.Tray (menu entries are the same dicts). A hidden window
of this process receives the icon's clicks; GTK's message loop delivers them.
Left click: on_activate. Right click: the menu. The icon comes back by itself
when Explorer restarts ("TaskbarCreated").
"""
import ctypes
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

WM_APP = 0x8000
WM_TRAY = WM_APP + 1
WM_LBUTTONUP, WM_RBUTTONUP, WM_CONTEXTMENU, WM_NULL = 0x0202, 0x0205, 0x007B, 0x0000
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
MF_STRING, MF_GRAYED, MF_CHECKED, MF_POPUP, MF_SEPARATOR = 0x0, 0x1, 0x8, 0x10, 0x800
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x2, 0x100, 0x80
SM_CXSMICON = 49


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
                ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
                ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wt.HICON)]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", wt.BOOL), ("xHotspot", wt.DWORD), ("yHotspot", wt.DWORD),
                ("hbmMask", wt.HBITMAP), ("hbmColor", wt.HBITMAP)]


user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = wt.ATOM
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.CreateWindowExW.restype = wt.HWND
user32.DestroyWindow.argtypes = [wt.HWND]
user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
user32.RegisterWindowMessageW.restype = wt.UINT
user32.CreatePopupMenu.restype = wt.HMENU
user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
user32.DestroyMenu.argtypes = [wt.HMENU]
user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.LPVOID]
user32.TrackPopupMenu.restype = wt.BOOL
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
user32.CreateIconIndirect.restype = wt.HICON
user32.DestroyIcon.argtypes = [wt.HICON]
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.POINTER(BITMAPINFOHEADER), wt.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wt.UINT, wt.UINT, ctypes.c_void_p]
gdi32.CreateBitmap.restype = wt.HBITMAP
gdi32.DeleteObject.argtypes = [wt.HANDLE]
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HMODULE
shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wt.BOOL

_CLASS = "PoEBarTray"
_registered_class = None


def _icon(pixmaps):
    """HICON from the tray pixmaps (A R G B bytes, premultiplied), the size Windows wants."""
    want = user32.GetSystemMetrics(SM_CXSMICON) or 16
    w, h, data = min(pixmaps, key=lambda p: (p[0] < want, abs(p[0] - want)))
    bmi = BITMAPINFOHEADER()
    bmi.biSize, bmi.biWidth, bmi.biHeight = ctypes.sizeof(bmi), w, -h  # top-down
    bmi.biPlanes, bmi.biBitCount = 1, 32
    bits = ctypes.c_void_p()
    color = gdi32.CreateDIBSection(None, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    out = bytearray(w * h * 4)
    for i in range(0, len(out), 4):
        a, r, g, b = data[i], data[i + 1], data[i + 2], data[i + 3]
        if a:  # icons want straight alpha
            r, g, b = min(255, r * 255 // a), min(255, g * 255 // a), min(255, b * 255 // a)
        out[i:i + 4] = bytes((b, g, r, a))
    ctypes.memmove(bits, bytes(out), len(out))
    mask = gdi32.CreateBitmap(w, h, 1, 1, None)
    info = ICONINFO(True, 0, 0, mask, color)
    icon = user32.CreateIconIndirect(ctypes.byref(info))
    gdi32.DeleteObject(mask)
    gdi32.DeleteObject(color)
    return icon


class Tray:
    """One tray icon with a menu. Call set_menu() to change the entries."""

    def __init__(self, app_id, title, pixmaps, menu, on_activate=None, tooltip=""):
        global _registered_class
        self.app_id, self.title, self.on_activate = app_id, title, on_activate
        self.menu = menu
        self.tooltip = tooltip or title
        self.error = None
        self.registered = False
        hinst = kernel32.GetModuleHandleW(None)
        if _registered_class is None:
            wc = WNDCLASSW()
            wc.lpfnWndProc = WNDPROC(_dispatch)
            wc.hInstance = hinst
            wc.lpszClassName = _CLASS
            _registered_class = (wc, wc.lpfnWndProc)
            user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(0, _CLASS, title, 0, 0, 0, 0, 0, None, None, hinst, None)
        _WINDOWS[self.hwnd] = self
        self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self.hicon = _icon(pixmaps)
        self._add()

    @property
    def host_available(self):
        return True

    def _data(self):
        d = NOTIFYICONDATAW()
        d.cbSize = ctypes.sizeof(d)
        d.hWnd, d.uID = self.hwnd, 1
        d.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        d.uCallbackMessage = WM_TRAY
        d.hIcon = self.hicon
        d.szTip = (self.tooltip or self.title)[:127]
        return d

    def _add(self):
        """Add the icon. Right after login Explorer may not take it yet: retry every 2 s for a
        minute (Explorer also announces itself with "TaskbarCreated", see _wndproc)."""
        self.registered = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self._data())))
        if not self.registered:  # maybe it is there already (Explorer kept it): update it instead
            self.registered = bool(shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(self._data())))
        if self.registered:
            self.error = None
            print("poe-bar: tray icon added", flush=True)
            return
        self.error = f"Shell_NotifyIcon failed ({ctypes.get_last_error()})"
        print(f"poe-bar: tray icon not added yet: {self.error}", flush=True)
        if not getattr(self, "_retry", None):
            from gi.repository import GLib
            self._tries = 0

            def retry():
                self._tries += 1
                if self.hwnd and not self.registered and self._tries <= 30:
                    self._add()
                    return not self.registered
                self._retry = None
                return False

            self._retry = GLib.timeout_add_seconds(2, retry)

    def set_menu(self, menu):
        self.menu = menu

    def set_tooltip(self, text):
        self.tooltip = text
        if self.registered:
            shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(self._data()))

    def close(self):
        if self.registered:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._data()))
            self.registered = False
        if self.hwnd:
            _WINDOWS.pop(self.hwnd, None)
            user32.DestroyWindow(self.hwnd)
            self.hwnd = None
        if self.hicon:
            user32.DestroyIcon(self.hicon)
            self.hicon = None

    def _build(self, entries, actions):
        hmenu = user32.CreatePopupMenu()
        for e in entries:
            if e.get("separator"):
                user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
                continue
            flags = MF_STRING
            if e.get("enabled") is False:
                flags |= MF_GRAYED
            if (e.get("check") or e.get("radio")) and e.get("state"):
                flags |= MF_CHECKED
            label = e.get("label", "").replace("&", "&&")
            if e.get("children"):
                sub = self._build(e["children"], actions)
                user32.AppendMenuW(hmenu, flags | MF_POPUP, sub, label)
            else:
                actions.append(e)
                user32.AppendMenuW(hmenu, flags, len(actions), label)
        return hmenu

    def _popup(self):
        actions = []
        hmenu = self._build(self.menu, actions)
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)  # else the menu does not close on a click elsewhere
        cmd = user32.TrackPopupMenu(hmenu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                                    pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(hmenu)
        if cmd and 0 < cmd <= len(actions):
            e = actions[cmd - 1]
            if e.get("on"):
                from gi.repository import GLib
                GLib.idle_add(lambda: (e["on"](e), False)[1])

    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == WM_TRAY:
            ev = lp & 0xFFFF
            if ev == WM_LBUTTONUP and self.on_activate:
                from gi.repository import GLib
                GLib.idle_add(lambda: (self.on_activate(), False)[1])
            elif ev in (WM_RBUTTONUP, WM_CONTEXTMENU):
                self._popup()
            return 0
        if msg == self.taskbar_created:  # Explorer restarted: add the icon again
            self._add()
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)


_WINDOWS = {}


def _dispatch(hwnd, msg, wp, lp):
    tray = _WINDOWS.get(hwnd)
    if tray is not None:
        try:
            return tray._wndproc(hwnd, msg, wp, lp)
        except Exception as e:  # never let an exception cross into Windows
            print(f"poe-bar: tray: {e}")
            return 0
    return user32.DefWindowProcW(hwnd, msg, wp, lp)

"""Fonts that come with the AppImage and the Windows build (Noto Serif, Noto Serif
Display; SIL OFL).

The source checkout uses the system's fonts. The builds copy the two families
into poe_bar/fonts/; they are added for this process only, nothing is installed:
  Linux    fontconfig (FcConfigAppFontAddDir)
  Windows  Pango's own font map (pango_font_map_add_font_file, Pango 1.56+), and
           AddFontResourceExW(FR_PRIVATE) as a fallback for older Pango
Call before GTK draws text.
"""
import ctypes
import os
import sys

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
REGISTERED = None  # how the fonts were added, for the self-test


def _files():
    return [os.path.join(FONT_DIR, f) for f in sorted(os.listdir(FONT_DIR))
            if f.lower().endswith((".ttf", ".otf"))]


def _register_windows():
    try:
        import gi
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import PangoCairo
        fm = PangoCairo.FontMap.get_default()
        if hasattr(fm, "add_font_file"):
            ok = [fm.add_font_file(p) for p in _files()]
            if ok and all(ok):
                return "pango"
    except Exception:
        pass
    gdi32 = ctypes.WinDLL("gdi32")
    gdi32.AddFontResourceExW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    n = sum(gdi32.AddFontResourceExW(p, 0x10, None) > 0 for p in _files())  # FR_PRIVATE
    return "gdi" if n else None


def register():
    """Returns True if bundled fonts were added."""
    global REGISTERED
    if not os.path.isdir(FONT_DIR):
        return False
    if sys.platform == "win32":
        REGISTERED = _register_windows()
        return bool(REGISTERED)
    for name in ("libfontconfig.so.1", "libfontconfig.so"):
        try:
            fc = ctypes.CDLL(name)
            break
        except OSError:
            continue
    else:
        return False
    fc.FcConfigAppFontAddDir.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    fc.FcConfigAppFontAddDir.restype = ctypes.c_int
    REGISTERED = "fontconfig" if fc.FcConfigAppFontAddDir(None, FONT_DIR.encode()) else None
    return bool(REGISTERED)

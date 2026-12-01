"""Fonts that come with the AppImage (Noto Serif, Noto Serif Display; SIL OFL).

The source checkout uses the system's fonts. The AppImage build copies the two
families into poe_bar/fonts/; they are added to fontconfig for this process
only (FcConfigAppFontAddDir), nothing is installed. Call before GTK draws text.
"""
import ctypes
import os

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def register():
    """Returns True if bundled fonts were added."""
    if not os.path.isdir(FONT_DIR):
        return False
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
    return bool(fc.FcConfigAppFontAddDir(None, FONT_DIR.encode()))

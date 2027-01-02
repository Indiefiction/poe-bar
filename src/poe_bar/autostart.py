r"""Start with the desktop (all editions).

Linux: an XDG autostart entry, one per edition so the two never touch each other:
~/.config/autostart/poe-bar-appimage.desktop starts the AppImage file itself (the
path the AppImage runtime reports in $APPIMAGE; if the file was moved, refresh()
points the entry to the new place on the next start), poe-bar.desktop starts the
`poe-bar` launcher of a source checkout.

Windows: the value "PoE Bar" under HKEY_CURRENT_USER\Software\Microsoft\
Windows\CurrentVersion\Run, the place Windows' own startup apps list reads;
it points at PoE-Bar.exe.
"""
import os
import re
import sys

WINDOWS = sys.platform == "win32"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "PoE Bar"

AUTOSTART_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "autostart")
ENTRY_APPIMAGE = os.path.join(AUTOSTART_DIR, "poe-bar-appimage.desktop")
ENTRY_CHECKOUT = os.path.join(AUTOSTART_DIR, "poe-bar.desktop")
# the `poe-bar` launcher next to src/ in a source checkout
LAUNCHER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "poe-bar")


def _entry():
    return ENTRY_APPIMAGE if os.environ.get("APPIMAGE") else ENTRY_CHECKOUT


def program_path():
    """The file autostart starts: the AppImage ($APPIMAGE), PoE-Bar.exe, or a checkout's launcher."""
    if WINDOWS:
        return sys.executable if getattr(sys, "frozen", False) else ""
    return os.environ.get("APPIMAGE") or (LAUNCHER if os.path.isfile(LAUNCHER) else "")


def _win_command(path):
    return f'"{path}"'


def _win_get():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, RUN_NAME)[0]
    except OSError:
        return None


def _win_set(value):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if value is None:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, value)


def exec_value(path):
    """Quote a path for the Exec key (Desktop Entry spec: double quotes, \\-escapes, %%)."""
    v = path.replace("%", "%%")
    if re.search(r"[\s\"'\\><~|&;$*?#()`]", v):
        v = '"' + re.sub(r'(["`$\\])', r"\\\1", v) + '"'
    return v.replace("\\", "\\\\")  # the value itself is a string with \\-escapes


def enabled():
    if WINDOWS:
        return _win_get() is not None
    return os.path.isfile(_entry())


def _write(path):
    os.makedirs(AUTOSTART_DIR, exist_ok=True)
    entry = _entry()
    tmp = entry + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\n"
                "Type=Application\n"
                "Name=PoE Bar\n"
                "Comment=Bar under Path of Exile; shows itself when the game runs\n"
                f"Exec={exec_value(path)}\n"
                "Icon=poe-bar\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n")
    os.replace(tmp, entry)


def enable():
    """Returns an error text, or None."""
    path = program_path()
    if not path:
        return "autostart works only from PoE-Bar.exe" if WINDOWS else "the program file was not found"
    try:
        if WINDOWS:
            _win_set(_win_command(path))
        else:
            _write(path)
    except OSError as e:
        return str(e)
    return None


def disable():
    try:
        if WINDOWS:
            _win_set(None)
            return None
        os.remove(_entry())
    except FileNotFoundError:
        pass
    except OSError as e:
        return str(e)
    return None


def refresh():
    """Keep an existing entry pointing at the AppImage that runs now."""
    path = program_path()
    if not path or not enabled():
        return
    try:
        if WINDOWS:
            if _win_get() != _win_command(path):
                _win_set(_win_command(path))
            return
        with open(_entry(), encoding="utf-8") as f:
            if f"Exec={exec_value(path)}\n" in f.read():
                return
        _write(path)
    except OSError:
        pass

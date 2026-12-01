r"""Start with the desktop (AppImage and Windows editions).

Linux: an XDG autostart entry.

Writes ~/.config/autostart/poe-bar-appimage.desktop (its own name, so an entry
for a source checkout stays untouched), which starts the AppImage file itself:
the path the AppImage runtime reports in $APPIMAGE. If the file was moved,
refresh() points the entry to the new place on the next start.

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
ENTRY = os.path.join(AUTOSTART_DIR, "poe-bar-appimage.desktop")


def program_path():
    """The file autostart starts: the AppImage ($APPIMAGE) or PoE-Bar.exe ("" from a checkout)."""
    if WINDOWS:
        return sys.executable if getattr(sys, "frozen", False) else ""
    return os.environ.get("APPIMAGE", "")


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
    return os.path.isfile(ENTRY)


def _write(path):
    os.makedirs(AUTOSTART_DIR, exist_ok=True)
    tmp = ENTRY + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\n"
                "Type=Application\n"
                "Name=PoE Bar\n"
                "Comment=Bar under Path of Exile; shows itself when the game runs\n"
                f"Exec={exec_value(path)}\n"
                "Icon=poe-bar\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n")
    os.replace(tmp, ENTRY)


def enable():
    """Returns an error text, or None."""
    path = program_path()
    if not path:
        return "autostart works only from PoE-Bar.exe" if WINDOWS else "autostart works only from the AppImage"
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
        os.remove(ENTRY)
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
        with open(ENTRY, encoding="utf-8") as f:
            if f"Exec={exec_value(path)}\n" in f.read():
                return
        _write(path)
    except OSError:
        pass

"""Start with the desktop (AppImage edition): an XDG autostart entry.

Writes ~/.config/autostart/poe-bar-appimage.desktop (its own name, so an entry
for a source checkout stays untouched), which starts the AppImage file itself:
the path the AppImage runtime reports in $APPIMAGE. If the file was moved,
refresh() points the entry to the new place on the next start.
"""
import os
import re

AUTOSTART_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "autostart")
ENTRY = os.path.join(AUTOSTART_DIR, "poe-bar-appimage.desktop")


def appimage_path():
    return os.environ.get("APPIMAGE", "")


def exec_value(path):
    """Quote a path for the Exec key (Desktop Entry spec: double quotes, \\-escapes, %%)."""
    v = path.replace("%", "%%")
    if re.search(r"[\s\"'\\><~|&;$*?#()`]", v):
        v = '"' + re.sub(r'(["`$\\])', r"\\\1", v) + '"'
    return v.replace("\\", "\\\\")  # the value itself is a string with \\-escapes


def enabled():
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
    path = appimage_path()
    if not path:
        return "Autostart geht nur aus dem AppImage heraus"
    try:
        _write(path)
    except OSError as e:
        return str(e)
    return None


def disable():
    try:
        os.remove(ENTRY)
    except FileNotFoundError:
        pass
    except OSError as e:
        return str(e)
    return None


def refresh():
    """Keep an existing entry pointing at the AppImage that runs now."""
    path = appimage_path()
    if not path or not enabled():
        return
    try:
        with open(ENTRY, encoding="utf-8") as f:
            if f"Exec={exec_value(path)}\n" in f.read():
                return
        _write(path)
    except OSError:
        pass

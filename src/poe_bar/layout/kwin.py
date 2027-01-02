"""KWin backend (KDE Plasma 6).

What it sends to KWin over the session D-Bus, nothing else:
  org.kde.kwin.Scripting.unloadScript("poe-bar-layout")       remove an old copy
  org.kde.kwin.Scripting.loadScript(<file>, "poe-bar-layout")  load the layout script
  org.kde.kwin.Scripting.start()                              start loaded scripts
  org.kde.kglobalaccel.Component.invokeShortcut(<name>)       show / hide / close the browser
  on quit: unloadScript("poe-bar-layout"), then loadScript(<poe-restore.js>, "poe-bar-restore"),
  start() and, half a second later, unloadScript("poe-bar-restore"): maximizes the game
  again and closes the overlay browser
To find the main display it runs `kscreen-doctor -j` once (read only) and takes
the enabled output with priority 1, unless config.json names a "monitor".
On quit it unloads the script again. The script itself is
src/poe_bar/kwin/poe-layout.js; the filled-in copy it loads is written to
~/.cache/poe-bar/kwin/poe-layout.js.
"""
import json
import os
import subprocess
import time

from ..config import CACHE_DIR

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

SCRIPT_NAME = "poe-bar-layout"
RESTORE_NAME = "poe-bar-restore"
TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kwin", "poe-layout.js")
RESTORE = os.path.join(os.path.dirname(TEMPLATE), "poe-restore.js")
GENERATED = os.path.join(CACHE_DIR, "kwin", "poe-layout.js")
OLD_INSTALLED = "poe-layout"  # the hand-installed script of the first version
ACTIONS = {"toggle": "PoEBarToggleBrowser", "show": "PoEBarShowBrowser",
           "hide": "PoEBarHideBrowser", "close": "PoEBarCloseBrowser"}


def primary_output():
    """Connector name of the main display (KDE output priority 1), "" if unknown."""
    try:
        out = subprocess.run(["kscreen-doctor", "-j"], capture_output=True, text=True, timeout=5).stdout
        outs = [o for o in json.loads(out).get("outputs", []) if o.get("enabled")]
        outs.sort(key=lambda o: o.get("priority") or 99)
        return outs[0]["name"] if outs else ""
    except Exception:
        return ""


def _bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def _call(dest, path, iface, method, args=None, reply="()"):
    res = _bus().call_sync(dest, path, iface, method, args, GLib.VariantType.new(reply),
                           Gio.DBusCallFlags.NONE, 3000, None)
    return res.unpack() if res is not None else ()


def scripting(method, args, reply):
    return _call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", method, args, reply)


def load_script(path, name):
    """(Re)load one KWin script under its name and start it. True if KWin took it."""
    scripting("unloadScript", GLib.Variant("(s)", (name,)), "(b)")
    (sid,) = scripting("loadScript", GLib.Variant("(ss)", (path, name)), "(i)")
    if sid < 0:
        return False
    # Scripting.start() rather than Script<id>.run(): after an unload KWin reuses the
    # id, and run() on that path would reach the old, already removed script.
    scripting("start", None, "()")
    return True


def unload_and_restore(name):
    """Unload a script, then give the game the whole monitor again (poe-restore.js)."""
    try:
        scripting("unloadScript", GLib.Variant("(s)", (name,)), "(b)")
    except Exception:
        pass
    try:
        if load_script(RESTORE, RESTORE_NAME):
            time.sleep(0.5)  # it runs once; then remove it again
        scripting("unloadScript", GLib.Variant("(s)", (RESTORE_NAME,)), "(b)")
    except Exception as e:
        print(f"poe-bar: could not maximize the game again: {e}")


class KWinLayout:
    name = "kwin"

    def __init__(self, settings):
        self.settings = settings  # {"monitor": "primary" or e.g. "DP-3", "bar_height": 160}
        self.loaded = False
        self.output = ""
        self.resolve()

    def resolve(self):
        """(Re)determine the connector name of the main display."""
        mon = str(self.settings.get("monitor") or "primary")
        self.output = primary_output() if mon == "primary" else mon

    @staticmethod
    def available():
        try:
            (has,) = _call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                           "NameHasOwner", GLib.Variant("(s)", ("org.kde.KWin",)), "(b)")
            return bool(has)
        except Exception:
            return False

    def render(self):
        """Fill the two placeholders of the template and write the copy KWin loads."""
        with open(TEMPLATE, encoding="utf-8") as f:
            js = f.read()
        height = int(self.settings.get("bar_height") or 160)
        js = js.replace('"@OUTPUT@"', json.dumps(self.output)).replace("@BAR_HEIGHT@", str(max(40, min(600, height))))
        os.makedirs(os.path.dirname(GENERATED), exist_ok=True)
        with open(GENERATED, "w", encoding="utf-8") as f:
            f.write(js)
        return GENERATED

    def _scripting(self, method, args, reply):
        return scripting(method, args, reply)

    def start(self):
        try:
            path = self.render()
            (old,) = self._scripting("isScriptLoaded", GLib.Variant("(s)", (OLD_INSTALLED,)), "(b)")
            if old:
                print("poe-bar: the old installed KWin script 'poe-layout' is active as well; "
                      "disable it in System Settings > Window Management > KWin Scripts")
            if not load_script(path, SCRIPT_NAME):
                print("poe-bar: KWin refused to load the layout script")
                return False
            self.loaded = True
            return True
        except Exception as e:
            print(f"poe-bar: KWin layout not available: {e}")
            return False

    def stop(self):
        """Unload the layout, then give the game the whole monitor again (poe-restore.js)."""
        if not self.loaded:
            return
        self.loaded = False
        unload_and_restore(SCRIPT_NAME)

    def invoke(self, action):
        """Trigger one of the script's shortcuts (show / hide / toggle / close the browser)."""
        try:
            _call("org.kde.kglobalaccel", "/component/kwin", "org.kde.kglobalaccel.Component",
                  "invokeShortcut", GLib.Variant("(s)", (ACTIONS[action],)))
        except Exception:
            pass

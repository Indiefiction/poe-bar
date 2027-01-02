"""Reads the game's own log file, logs/Client.txt (read only; nothing leaves your computer).

Path of Exile 1 and 2 write zone changes, deaths, level-ups, chat and more to
logs/Client.txt in their install folder. While a game runs, PoE Bar follows that
file to show the current area, its level, a run timer and deaths. Chat lines are
not evaluated.

  * it never sends anything to the game, it only reads the file;
  * it wakes only when the game writes a line (inotify through Gio.FileMonitor,
    plus a cheap size check every 5 s in case the file system has no inotify);
  * it stops following when the game exits.

The parser (LogState) is plain Python without GTK, so it can be tested on its own.
The English texts of the game are matched ("You have entered", "has been slain",
"is now level"); zone changes are recognised in any language.
"""
import os
import re
import time
import urllib.parse

GAME_DIRS = {"poe1": "Path of Exile", "poe2": "Path of Exile 2"}
STEAM_ROOTS = ("~/.local/share/Steam", "~/.steam/steam",
               "~/.var/app/com.valvesoftware.Steam/.local/share/Steam")
REPLAY_BYTES = 4 * 1024 * 1024  # at start, rebuild the session from at most the last 4 MB

LINE = re.compile(r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) (.*)$")
GENERATING = re.compile(r'Generating level (\d+) area "([^"]+)" with seed (\d+)')
SOURCE = re.compile(r"Set Source \[(.+)\]\s*$")
ENTERED = re.compile(r"\] : You have entered (.+?)\.\s*$")
SLAIN = re.compile(r"\] : (\S+) has been slain\.\s*$")
LEVEL = re.compile(r"\] : (\S+) \(([^)]+)\) is now level (\d+)\s*$")
JOINED = re.compile(r"\] : (\S+) has joined the area\.\s*$")
AFK = re.compile(r"\] : AFK mode is now (ON|OFF)")
OPENING = "***** LOG FILE OPENING *****"


def area_kind(code):
    """hideout / town / lab / map / campaign / other, from the internal area code."""
    c = code.lower()
    if c.startswith("map"):  # first: MapWorldsCrimsonTownship and MapHideoutCanal_Claimable are maps
        return "map"
    if "hideout" in c:
        return "hideout"
    if c.endswith("town"):   # "1_1_town", "2_11_endgame_town", "G1_town", "KingsmarchTown"
        return "town"
    if "labyrinth" in c:
        return "lab"
    if re.match(r"^(?:c_)?[a-z]?\d+_\d+", c):  # PoE 1 "1_1_2", "2_6_1"; PoE 2 "G1_1", "C_G1_1"
        return "campaign"
    return "other"


def xp_range(char_level):
    """PoE 1: no experience penalty while |area level - character level| <= this."""
    return 3 + char_level // 16


def wiki_url(game, zone):
    base = "https://www.poe2wiki.net" if game == "poe2" else "https://www.poewiki.net"
    return f"{base}/index.php?search={urllib.parse.quote_plus(zone)}"


def fmt_duration(seconds):
    s = int(max(0, seconds))
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class Run:
    """One instance of an area (same code and seed); the timer pauses in town/hideout."""

    def __init__(self, code, seed, level, kind, t):
        self.code, self.seed, self.level, self.kind = code, seed, level, kind
        self.name = None
        self.elapsed = 0.0
        self.active_since = t
        self.deaths = 0

    def pause(self, t):
        if self.active_since is not None:
            self.elapsed += max(0.0, t - self.active_since)
            self.active_since = None

    def total(self, now):
        return self.elapsed + (max(0.0, now - self.active_since) if self.active_since is not None else 0.0)


class LogState:
    """Everything PoE Bar learns from Client.txt during one game session."""

    def __init__(self, game):
        self.game = game
        self.session_id = 0
        self.reset(None)

    def reset(self, t):
        self.session_id += 1
        # what happened, in order, for the zone guide and the speedrun timer (guide.py):
        # ("session", t), ("area", t, code, level), ("afk", t, on), ("char", t, name, level):
        # a level-up of your character (party members' are left out), so the timer notices
        # a new character
        self.events = []
        # the character is known from its first level-up in the log; until then every
        # death counts that is not a party member's ("has joined the area")
        self.me = self.level = self.char_class = None
        self.session_start = t
        self.area = None        # (code, level, kind)
        self.zone = None        # display name of the current area
        self.run = None         # current or last Run
        self.finished = []      # (kind, seconds, deaths) of finished runs
        self.deaths = 0
        self.others = set()     # party members (they "joined the area")

    # --- derived values
    def in_run(self):
        return self.run is not None and self.area is not None and self.area[2] not in ("town", "hideout")

    def maps(self):
        done = [s for k, s, _d in self.finished if k == "map"]
        current = 1 if self.run is not None and self.run.kind == "map" else 0
        return len(done) + current, (sum(done) / len(done) if done else None)

    # --- parsing
    def feed(self, line):
        """Process one log line. Returns a set of what changed."""
        m = LINE.match(line)
        if not m:
            return set()
        try:
            t = time.mktime(time.strptime(m.group(1), "%Y/%m/%d %H:%M:%S"))
        except ValueError:
            return set()
        rest = m.group(2)
        if OPENING in rest:  # the game was started: a new session
            self.reset(t)
            self.events.append(("session", t))
            return {"session"}
        if self.session_start is None:
            self.session_start = t
        g = GENERATING.search(rest)
        if g:
            return self._area(int(g.group(1)), g.group(2), g.group(3), t)
        s = SOURCE.search(rest) or ENTERED.search(rest)
        if s:
            name = s.group(1).strip()
            if name.startswith("(") or name == self.zone:
                return set()
            self.zone = name
            if self.in_run() and self.run.name is None:
                self.run.name = name
            return {"zone"}
        d = SLAIN.search(rest)
        if d:
            who = d.group(1)
            if (self.me and who != self.me) or (not self.me and who in self.others):
                return set()
            self.deaths += 1
            if self.in_run():
                self.run.deaths += 1
            return {"death"}
        lv = LEVEL.search(rest)
        if lv:
            if lv.group(1) in self.others:
                return set()
            self.me, self.char_class, self.level = lv.group(1), lv.group(2), int(lv.group(3))
            self.events.append(("char", t, self.me, self.level))
            return {"level"}
        j = JOINED.search(rest)
        if j:
            self.others.add(j.group(1))
            return set()
        a = AFK.search(rest)
        if a:
            self.events.append(("afk", t, a.group(1) == "ON"))
            return {"afk"}
        return set()

    def _area(self, level, code, seed, t):
        kind = area_kind(code)
        self.area = (code, level, kind)
        self.events.append(("area", t, code, level))
        self.zone = None
        if kind in ("town", "hideout"):
            if self.run is not None:
                self.run.pause(t)
        elif self.run is not None and (self.run.code, self.run.seed) == (code, seed):
            if self.run.active_since is None:
                self.run.active_since = t  # back through the portal: the run continues
        else:
            if self.run is not None:
                self.run.pause(t)
                if self.run.elapsed >= 5:
                    self.finished.append((self.run.kind, self.run.elapsed, self.run.deaths))
            self.run = Run(code, seed, level, kind, t)
        return {"area"}


def find_log(game, exe_pids=(), override=None):
    """Path of Client.txt for this game, or None.

    Order: the "client_log_<game>" setting; the working directory of the running game
    (Wine/Proton start it in its install folder); the Steam libraries
    (steamapps/libraryfolders.vdf). With several candidates the newest file wins.
    """
    if override:
        p = os.path.expanduser(override)
        return p if os.path.isfile(p) else None
    if os.name == "nt":  # Windows: logs/ lies next to the game's .exe
        from .detect import GAME_PATHS
        for pid in exe_pids:
            exe = GAME_PATHS.get(pid)
            p = os.path.join(os.path.dirname(exe), "logs", "Client.txt") if exe else ""
            if p and os.path.isfile(p):
                return p
        return _windows_default(game)
    for pid in exe_pids:
        try:
            p = os.path.join(os.readlink(f"/proc/{pid}/cwd"), "logs", "Client.txt")
            if os.path.isfile(p):
                return p
        except OSError:
            pass
    libs = []
    for root in STEAM_ROOTS:
        root = os.path.realpath(os.path.expanduser(root))
        if not os.path.isdir(root):
            continue
        libs.append(root)
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
                libs += re.findall(r'"path"\s+"([^"]+)"', f.read())
        except OSError:
            pass
    found = set()
    for lib in libs:
        p = os.path.realpath(os.path.join(lib, "steamapps", "common", GAME_DIRS[game], "logs", "Client.txt"))
        if os.path.isfile(p):
            found.add(p)
    return max(found, key=os.path.getmtime) if found else None


CONFIG_FILES = {"poe1": "production_Config.ini", "poe2": "poe2_production_Config.ini"}
APP_IDS = {"poe1": "238960", "poe2": "2694490"}


def game_config(game, log_path):
    """Path of the game's own settings file (read only), or None.

    Steam/Proton keeps it in the game's Wine prefix next to the library the game is in
    (steamapps/compatdata/<appid>/pfx/…/Documents/My Games/<game>/); on Windows it is in
    Documents/My Games/<game>/."""
    name = os.path.join("My Games", GAME_DIRS[game], CONFIG_FILES[game])
    if os.name == "nt":
        p = os.path.join(os.path.expanduser("~"), "Documents", name)
        return p if os.path.isfile(p) else None
    if not log_path:
        return None
    steamapps = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(log_path))))
    p = os.path.join(steamapps, "compatdata", APP_IDS[game], "pfx", "drive_c", "users", "steamuser",
                     "Documents", name)
    return p if os.path.isfile(p) else None


def display_mode(path):
    """'fullscreen', 'borderless' or 'windowed' from the game's settings file, None if unknown."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read(256 * 1024)
    except (OSError, TypeError):
        return None
    vals = dict(re.findall(r"(?m)^(fullscreen|borderless_windowed_fullscreen)=(\w+)", text))
    if not vals:
        return None
    if vals.get("fullscreen") == "true":
        return "fullscreen"
    if vals.get("borderless_windowed_fullscreen") == "true":
        return "borderless"
    return "windowed"


def _windows_default(game):
    """The usual install folders on Windows (Steam, the standalone client, Epic)."""
    pf = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles")]
    roots = [os.path.join(p, "Steam", "steamapps", "common") for p in pf if p]
    roots += [os.path.join(p, "Grinding Gear Games") for p in pf if p]
    roots += [os.path.join(p, "Epic Games") for p in pf if p]
    found = {os.path.join(r, GAME_DIRS[game], "logs", "Client.txt") for r in roots}
    found = {p for p in found if os.path.isfile(p)}
    return max(found, key=os.path.getmtime) if found else None


class Follower:
    """Follows Client.txt while the game runs and feeds new lines to a LogState."""

    def __init__(self, path, state, on_change):
        self.path, self.state, self.on_change = path, state, on_change
        self.offset, self.partial = 0, b""
        self.monitor = None
        self.timer = None

    def start(self):
        from gi.repository import Gio, GLib
        size = os.path.getsize(self.path)
        start = max(0, size - REPLAY_BYTES)
        with open(self.path, "rb") as f:
            f.seek(start)
            data = f.read(size - start)
        begin = data.rfind(OPENING.encode())
        begin = data.rfind(b"\n", 0, begin) + 1 if begin >= 0 else (data.find(b"\n") + 1 if start else 0)
        self.offset = size
        self._feed(data[begin:], replay=True)
        self.monitor = Gio.File.new_for_path(self.path).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.monitor.set_rate_limit(250)
        self.monitor.connect("changed", lambda *_: self.read_new())
        self.timer = GLib.timeout_add_seconds(5, lambda: (self.read_new(), True)[1])

    def stop(self):
        from gi.repository import GLib
        if self.monitor is not None:
            self.monitor.cancel()
            self.monitor = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def read_new(self):
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return
        if size < self.offset:  # the file was emptied or replaced
            self.offset, self.partial = 0, b""
        if size == self.offset:
            return
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            data = f.read(size - self.offset)
        self.offset = size
        self._feed(data, replay=False)

    def _feed(self, data, replay):
        data = self.partial + data
        lines = data.split(b"\n")
        self.partial = lines.pop()  # an unfinished last line waits for the rest
        changes = set()
        for raw in lines:
            changes |= self.state.feed(raw.decode("utf-8", "replace").rstrip("\r"))
        if changes:
            self.on_change(changes, replay)

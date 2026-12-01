"""Finds a running Path of Exile by looking at /proc, on Windows at the process list (read only)."""
import os
import sys

WINDOWS = sys.platform == "win32"

GAMES = {
    "poe1": {"name": "PoE 1", "appid": b"AppId=238960", "ninja": "poe1"},
    "poe2": {"name": "PoE 2", "appid": b"AppId=2694490", "ninja": "poe2"},
}

# (label, url or callable(league) -> url, tooltip)


def pid_alive(pid):
    """True while the process exists and is not a zombie."""
    if WINDOWS:
        from .win32 import pid_alive as alive
        return alive(pid)
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            return f.read().rsplit(b")", 1)[1][1:2] not in (b"Z", b"X")
    except Exception:
        return False


_CHECKED = {}  # pid -> how often its command line was read without a match


def detect_game():
    """Find a running PoE.

    Returns (game, exe_pids, launcher_pids): game is 'poe1' / 'poe2' or None.
    exe_pids are the game executables themselves (they end the moment the game
    window closes), launcher_pids the Steam/Proton wrappers (they linger for a
    few seconds after the exit, so they only count while the game starts).
    """
    if WINDOWS:
        return _detect_windows()
    game, exe, launcher = None, [], []
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except Exception:
        return None, [], []
    # Cheap repeat scans: a process that did not match is skipped once it was
    # checked twice (the second look catches Wine renaming a fresh process).
    alive = set(pids)
    for p in [p for p in _CHECKED if p not in alive]:
        del _CHECKED[p]
    for pid in pids:
        if _CHECKED.get(pid, 0) >= 2:
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read()
        except Exception:
            continue
        if not cmd or b"Install=1" in cmd:
            _CHECKED[pid] = _CHECKED.get(pid, 0) + 1
            continue
        argv0 = cmd.split(b"\0", 1)[0].replace(b"\\", b"/").rsplit(b"/", 1)[-1].lower()
        if argv0.startswith(b"pathofexile") and argv0.endswith(b".exe"):
            g = "poe2" if b"Path of Exile 2" in cmd else "poe1"
            game = game or g
            exe.append(int(pid))
            continue
        matched = False
        if b"AppId=" in cmd:
            for key, g in GAMES.items():
                if g["appid"] + b"\0" in cmd or cmd.endswith(g["appid"]) or g["appid"] + b" " in cmd:
                    game = game or key
                    launcher.append(int(pid))
                    matched = True
        if not matched:
            _CHECKED[pid] = _CHECKED.get(pid, 0) + 1
    return game, exe, launcher


GAME_PATHS = {}  # Windows: pid -> program file of a running game (its folder holds logs/Client.txt)


def _detect_windows():
    """The game's own .exe (PathOfExile.exe, PathOfExile_x64Steam.exe, …); PoE 2 lives in a
    folder named "Path of Exile 2". There are no launcher processes to wait for."""
    from . import win32
    game, exe = None, []
    running = win32.processes()
    alive = {pid for pid, _n in running}
    for pid in [p for p in GAME_PATHS if p not in alive]:
        del GAME_PATHS[pid]
    for pid, name in running:
        n = name.lower()
        if not (n.startswith("pathofexile") and n.endswith(".exe")):
            continue
        path = GAME_PATHS.get(pid) or win32.image_path(pid)
        GAME_PATHS[pid] = path
        g = "poe2" if "path of exile 2" in path.lower().replace("\\", "/") else "poe1"
        game = game or g
        exe.append(pid)
    return game, exe, []

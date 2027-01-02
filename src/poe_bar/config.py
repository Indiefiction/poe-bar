"""Paths, timings and small JSON helpers shared by all modules."""
import json
import os
import sys

APP_ID = "local.poebar"
UA = "poe-bar/0.2.0 (+https://github.com/Indiefiction/poe-bar)"
if sys.platform == "win32":  # %APPDATA%\poe-bar (settings), %LOCALAPPDATA%\poe-bar (cache)
    CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "poe-bar")
    CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "poe-bar", "cache")
    DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "poe-bar")
else:
    CONFIG_DIR = os.path.expanduser("~/.config/poe-bar")
    CACHE_DIR = os.path.expanduser("~/.cache/poe-bar")
    DATA_DIR = os.path.expanduser("~/.local/share/poe-bar")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
CACHE_PATH = os.path.join(CACHE_DIR, "rates.json")
BROWSER_PROFILE = os.path.join(DATA_DIR, "browser-profile")
BROWSER_CLASS = "local.poebar.browser"
REFRESH_SECONDS = 10 * 60  # poe.ninja aggregates hourly, 10 min is plenty
GAME_POLL_SECONDS = 2    # full process scan (finds a game that starts)
EXIT_POLL_MS = 300       # cheap check of the known game processes (notices the exit)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except Exception:
        pass

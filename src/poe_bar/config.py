"""Paths, timings and small JSON helpers shared by all modules."""
import json
import os

APP_ID = "local.poebar"
UA = "poe-bar/0.2.0 (+https://github.com/Indiefiction/poe-bar)"
CONFIG_PATH = os.path.expanduser("~/.config/poe-bar/config.json")
CACHE_PATH = os.path.expanduser("~/.cache/poe-bar/rates.json")
BROWSER_PROFILE = os.path.expanduser("~/.local/share/poe-bar/browser-profile")
BROWSER_CLASS = "local.poebar.browser"
REFRESH_SECONDS = 10 * 60  # poe.ninja aggregates hourly, 10 min is plenty
GAME_POLL_SECONDS = 2    # full /proc scan (finds a game that starts)
EXIT_POLL_MS = 300       # cheap check of the known game processes (notices the exit)


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except Exception:
        pass

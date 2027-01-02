"""What a thing in PoE 2 does, from the community wiki (poe2wiki.net): its description, its modifiers
and its flavour text, for the market's tooltips and the market window.

No GTK here. One request asks for up to BATCH names at once (the wiki's Cargo API, HTTPS GET only);
what came back is kept a week in ~/.cache/poe-bar/wiki.json, names the wiki does not know too, so they
are not asked for again and again. Loaded in the background; until then a tooltip simply has no text.
"""
import html
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

from .config import CACHE_DIR, UA, load_json, save_json

API = "https://www.poe2wiki.net/w/api.php"
CACHE = os.path.join(CACHE_DIR, "wiki.json")
FRESH = 7 * 86400
BATCH = 40
LINK = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]")
TAG = re.compile(r"<[^>]+>")


def clean(text):
    """The wiki's markup as plain lines: [[Rare]] and [[Martial Weapons|Weapon]] as their words."""
    if not text:
        return ""
    text = html.unescape(html.unescape(text))
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = LINK.sub(r"\1", text)
    text = TAG.sub("", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def query(names):
    """{name: {"desc", "stats", "flavour", "class"}} of these names (one request)."""
    inner = ",".join('"' + n.replace('"', "") + '"' for n in names)
    q = urllib.parse.urlencode({"action": "cargoquery", "format": "json", "tables": "items",
                                "fields": "items.name,items.description,items.stat_text,items.flavour_text,items.class",
                                "where": f"items.name IN ({inner})", "limit": 500})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.load(r).get("cargoquery", [])
    out = {}
    for row in rows:
        t = row.get("title") or {}
        name = html.unescape(t.get("name") or "")     # ("Kalandra&#039;s Touch")
        if not name:
            continue
        e = out.setdefault(name, {"desc": "", "stats": "", "flavour": "", "class": ""})
        for key, field in (("desc", "description"), ("stats", "stat text"), ("flavour", "flavour text"),
                           ("class", "class")):
            e[key] = e[key] or clean(t.get(field))
    return out


class Info:
    def __init__(self):
        self.data = load_json(CACHE, {})
        if not isinstance(self.data.get("items"), dict):
            self.data = {"items": {}, "asked": {}}
        self.busy = False

    def get(self, name):
        """What the wiki says of it, or None (not asked yet, or not known there)."""
        e = self.data["items"].get(name)
        return e if e and any(e.values()) else None

    def load(self, names, done=None):
        """Ask for the names not asked for this week, in the background; done() afterwards."""
        now = time.time()
        asked = self.data.setdefault("asked", {})
        todo = sorted({n for n in names if now - asked.get(n, 0) >= FRESH})
        if not todo or self.busy:
            return
        self.busy = True

        def work():
            try:
                for i in range(0, len(todo), BATCH):
                    part = todo[i:i + BATCH]
                    try:
                        found = query(part)
                    except Exception:
                        continue        # (the next try in a week, or at the next start)
                    self.data["items"].update(found)
                    time.sleep(0.3)     # one request after the other, gently
                    for n in part:
                        asked[n] = now
                save_json(CACHE, self.data)
            finally:
                self.busy = False
                if done:
                    done()
        threading.Thread(target=work, daemon=True).start()


def lines(e, most=8):
    """The wiki's text of one thing as tooltip lines: what it does, then its modifiers."""
    if not e:
        return []
    out = []
    for key in ("desc", "stats"):
        out += e.get(key, "").splitlines()
    return out[:most]

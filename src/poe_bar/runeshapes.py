"""The rewards of Verisium Remnants (PoE 2 Expedition): list, prices, and finding one by its text.

No GTK here. The list (data/expedition/runeshapes.json) comes from the game's own tables, the
prices from poe.ninja's exchange overviews (HTTPS GET only, one request per item group, at most
every ten minutes and only while the cheat sheet or the remnant hint needs them).
"""
import difflib
import json
import os
import re
import time
import urllib.parse

from .config import CACHE_DIR, REFRESH_SECONDS, load_json, save_json

PATH = os.path.join(os.path.dirname(__file__), "data", "expedition", "runeshapes.json")
PRICES = os.path.join(CACHE_DIR, "runeshapes.json")
CATEGORIES = ("Currency", "Runes", "Gems", "Alloys", "Uniques")  # the game's order
GROUPS = ("Currency", "Runes", "Expedition", "Verisium", "Ritual", "UncutGems")
THIN = 1.0      # traded for less than this many Divine a day: the price is a guess
MATCH = 0.84    # how alike a read line and a reward must be

_all = None


def load():
    """Every runeshape: {"id", "name", "n", "cat", "runes", ...} (see tools/update-runeshapes.py)."""
    global _all
    if _all is None:
        with open(PATH, encoding="utf-8") as f:
            _all = json.load(f)
        for e in _all:
            e["waves"] = len(e["runes"]) - 1
            e["boon"] = e["name"].endswith("'s Boon")
    return _all


def by_id(rid):
    return next((e for e in load() if e["id"] == rid), None)


def label(e):
    """The reward as the game writes it."""
    if e.get("text"):
        return e["name"]
    if e.get("gem"):
        return f"{e['name']} (Level {e['gem']})"
    return f"{e['n']}x {e['name']}"


# --- text -> runeshape --------------------------------------------------------------------------
def _norm(t):
    t = t.lower().replace("’", "'").replace("‘", "'").replace("`", "'")
    return re.sub(r"[^a-z0-9]+", " ", t.replace("'", "")).strip()


_index = None
COUNT = re.compile(r"(?:^|[^A-Za-z0-9])([0-9liI|oO]{1,2})\s?[xX×]\s")


def _names():
    """{normal name: [runeshapes]}: one name can be there with several counts or gem levels."""
    global _index
    if _index is None:
        _index = {}
        for e in load():
            _index.setdefault(_norm(e["name"]), []).append(e)
    return _index


def _best_name(text, names):
    """The known name most like the end of the text (rune icons may leave noise before it)."""
    words = text.split()
    best, score, rank = None, 0, 0
    sm = difflib.SequenceMatcher(autojunk=False)
    for name in names:
        sm.set_seq2(name)
        k = len(name.split())
        for n in {k, k + 1, max(1, k - 1)}:
            sm.set_seq1(" ".join(words[-n:]))
            if sm.real_quick_ratio() < MATCH or sm.quick_ratio() < MATCH:
                continue
            r = sm.ratio()
            # "Greater Regal Orb" is not a "Regal Orb": a real word left over before the name counts against it
            left = words[-n - 1] if len(words) > n else ""
            v = r - (0.12 if len(left) >= 4 and left.isalpha() else 0)
            if v > rank:
                best, score, rank = name, r, v
    return best, score


def match(text):
    """The runeshape a line of the list names, or None."""
    level = re.search(r"level\s*([0-9liI|oO]{1,2})", text, re.I)
    plain = _norm(re.sub(r"skill\s+level\s*\w+\s*:?|\(?\s*level\s*\w+\s*\)?", " ", text, flags=re.I))
    if len(plain) < 5:
        return None
    names = _names()
    if level:  # names that differ only in their level: the digits decide, not the likeness
        n = _digits(level[1])
        same = {re.sub(r" level \d+$", "", k): k for k in names if k.endswith(f" level {n}")}
        name, score = _best_name(plain, same)
        if score >= MATCH:
            return names[same[name]][0]
    name, score = _best_name(plain, names)
    if name is None or score < MATCH:
        return None
    found = names[name]
    if level:
        return next((e for e in found if e.get("gem") == n), found[0])
    found = [e for e in found if not e.get("gem")] or found
    count = COUNT.search(" " + text.replace("»", " "))
    if count:
        exact = [e for e in found if e["n"] == _digits(count[1])]
        if exact:
            return exact[0]
    return min(found, key=lambda e: e["n"])


def _digits(t):
    return int(re.sub(r"[oO]", "0", re.sub(r"[liI|]", "1", t)))


# --- prices -----------------------------------------------------------------------------------------
class Prices:
    """Prices in Divine per piece, kept on disk so that the sheet opens at once."""

    def __init__(self, economy):
        self.economy = economy
        self.data = load_json(PRICES, {})

    @property
    def fetched(self):
        return self.data.get("fetched", 0)

    @property
    def exalted(self):
        return self.data.get("exalted")

    def stale(self):
        return time.time() - self.fetched >= REFRESH_SECONDS or self.data.get("v") != 1

    def fetch(self):
        """Blocking; call it in a thread. Keeps the old prices of a group that did not answer."""
        league = self.economy.league("poe2")
        same = self.data.get("league") == league and self.data.get("v") == 1
        items = dict(self.data.get("items", {})) if same else {}
        exalted, answered, error = self.exalted if same else None, 0, None
        for group in GROUPS:
            q = urllib.parse.urlencode({"league": league, "type": group})
            try:
                d = self.economy.get(f"https://poe.ninja/poe2/api/economy/exchange/current/overview?{q}")
            except Exception as e:
                error = e
                continue
            answered += 1
            core = d.get("core", {})
            exalted = (core.get("rates") or {}).get("exalted") or exalted
            names = {i["id"]: i["name"] for i in core.get("items", []) + d.get("items", [])}
            if core.get("primary") == "divine":
                items["Divine Orb"] = [1.0, None]
            for l in d.get("lines", []):
                if l.get("primaryValue") and l["id"] in names:
                    items[names[l["id"]]] = [l["primaryValue"], l.get("volumePrimaryValue")]
        if not answered:
            raise error or RuntimeError("no prices")
        self.data = {"v": 1, "league": league, "exalted": exalted, "items": items, "fetched": time.time()}
        save_json(PRICES, self.data)
        return self.data

    def value(self, e):
        """(Divine for the whole reward, is it a guess?) or None without a market price."""
        if e.get("gem"):
            p = self.data.get("items", {}).get(f"{e['name']} (Level {e['gem']})")
        else:
            p = self.data.get("items", {}).get(e["name"])
        if not p:
            return None
        return p[0] * e["n"], p[1] is not None and p[1] < THIN

    def text(self, div):
        """"26.7 Div" or, below one Divine, "134 Ex"."""
        if div >= 1 or not self.exalted:
            return f"{div:,.0f} Div" if div >= 100 else f"{div:.1f} Div" if div >= 1 else f"{div:.2g} Div"
        ex = div * self.exalted
        return f"{ex:.0f} Ex" if ex >= 10 else f"{ex:.1f} Ex" if ex >= 0.95 else f"{ex:.2f} Ex"

    def rank(self, entries):
        """[(entry, Divine or None, guess)] with the most valuable first, without a price last."""
        out = []
        for e in entries:
            v = self.value(e)
            out.append((e, v[0] if v else None, bool(v and v[1])))
        return sorted(out, key=lambda r: (r[1] is None, -(r[1] or 0), r[0]["name"]))

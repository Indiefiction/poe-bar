"""What everything in PoE 2 is worth: every kind of currency, and the uniques, each with its picture.

No GTK here. Source is poe.ninja (HTTPS GET only): one overview per group of goods, fetched when an
item window of the game is open and the prices are older than half an hour (uniques: three hours).
The pictures (about 1100, 12 MB) are loaded once and kept: gamegrid.py finds the items by them.
"""
import base64
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .config import CACHE_DIR, UA, load_json, save_json

BOOK = os.path.join(CACHE_DIR, "pricebook.json")
PICTURES = os.path.join(CACHE_DIR, "items")
HOSTS = ("https://assets.poe.ninja/", "https://web.poecdn.com/")   # pictures come from nowhere else
API = "https://poe.ninja/poe2/api/economy/"
EXCHANGE = ("Currency", "Fragments", "Abyss", "Essences", "SoulCores", "Idols", "Runes", "Ritual", "Expedition",
            "Delirium", "Breach", "Verisium", "UncutGems", "LineageSupportGems")
UNIQUES = ("UniqueWeapons", "UniqueArmours", "UniqueAccessories", "UniqueFlasks", "UniqueJewels", "UniqueCharms",
           "UniqueTablets", "UniqueSanctumRelics")
FRESH, UNIQUES_FRESH = 30 * 60, 3 * 3600
AT_ONCE = 3        # requests at the same time
THIN = 1.0         # less than this many Divine traded a day: the price is a guess
FEW = 5            # fewer offers of a unique than this: a guess as well
VERSION = 3        # 3: uniques have their number at poe.ninja (for their history)
WROUGHT = ("Runeforged ", "Runemastered ")     # bases of uniques made better at the anvil: rare, and dearer
LEVEL = re.compile(r"\(Level (\d+)\)$")
MARKUP = re.compile(r"\[(?:[^\]|]*\|)?([^\]]*)\]")     # "[Dexterity|Dex]" in poe.ninja's texts
SPAN = re.compile(r"\(-?[\d.]+--?[\d.]+\)")           # "(80-120)": a value that varies
GEN = re.compile(r"/gen/image/([\w=-]+)/")     # address of a picture that says what is on it


def picture(url):
    """Where the picture of this address is kept."""
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
    return os.path.join(PICTURES, hashlib.md5(url.encode()).hexdigest()[:16] + (ext if len(ext) <= 5 else ""))


def _load(url, limit=1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        if not r.headers.get("Content-Type", "").startswith("image/"):
            raise ValueError("no picture")
        return r.read(limit)


def trend(line):
    """How the price of a good changed within seven days, against the Divine Orb, in percent."""
    v = (line.get("sparkline") or line.get("sparkLine") or {}).get("totalChange")
    return round(v) if isinstance(v, (int, float)) else None


def varying(line, always=False):
    """The modifiers of a unique that are not the same on every one: "+(80-120) to maximum Life".
    always: without those that only some of them have."""
    texts = [MARKUP.sub(r"\1", m.get("text") or "") for k in ("implicitModifiers", "explicitModifiers")
             for m in line.get(k) or [] if not (always and m.get("optional"))]
    return [t.strip() for text in texts for t in text.split("\n") if SPAN.search(t)]


def size(url, pixels):
    """(columns, rows) of an item in the inventory: named in the address of its picture, else from the
    picture's size. (A quarterstaff takes two columns, but its picture is only one wide.)"""
    m = GEN.search(url)
    if m:
        try:
            d = json.loads(base64.urlsafe_b64decode(m[1] + "=" * (-len(m[1]) % 4)))[2]
            if 1 <= d["w"] <= 4 and 1 <= d["h"] <= 4:
                return int(d["w"]), int(d["h"])
        except (ValueError, KeyError, IndexError, TypeError):
            pass
    w, h = pixels
    cell = 47 if "web.poecdn.com" in url else 108
    return max(1, round(w / cell)), max(1, round(h / cell))


def pick(names, tier):
    """Several goods share one picture: the Roman numeral on the item tells them apart.
    -> the names that are possible, usually one; [] if the numeral is needed but was not read."""
    levels = {int(m[1]): n for n in names if (m := LEVEL.search(n))}
    if levels:
        return [levels[tier]] if tier in levels else []
    plain = [n for n in names if not n.startswith(("Greater ", "Perfect ", "Lesser "))]
    if len(plain) == 1 and len(names) > 1:
        ranks = {0: plain[0], 1: plain[0], 2: "Greater " + plain[0], 3: "Perfect " + plain[0]}
        if ranks.get(tier) in names:
            return [ranks[tier]]
    return list(names)


class Book:
    """Prices in Divine per piece, kept on disk: they are there at once after the next start."""

    def __init__(self, economy=None):
        self.economy = economy
        self.data = {}
        self.stamp = None
        self.reload()

    def reload(self):
        """Read the file again if it changed (another process writes it). -> did it?"""
        try:
            stamp = os.stat(BOOK).st_mtime_ns
        except OSError:
            return False
        if stamp == self.stamp:
            return False
        d = load_json(BOOK, {})
        if d.get("v") != VERSION:
            return False
        self.data, self.stamp = d, stamp
        self.index()
        return True

    def index(self):
        self.by_name = {}
        for g in self.data.get("goods", []):
            self.by_name.setdefault(g["name"], []).append(g)

    @property
    def exalted(self):
        return self.data.get("exalted")

    @property
    def fetched(self):
        return self.data.get("fetched", 0)

    @property
    def league(self):
        return self.data.get("league", "")

    def stale(self):
        return time.time() - self.fetched >= FRESH

    # --- loading (blocking: call it in a thread) ----------------------------------------------------------
    def fetch(self):
        """The overviews that are due. A group that does not answer keeps its old prices."""
        league = self.economy.league("poe2")
        same = self.data.get("league") == league
        now = time.time()
        due = [("exchange", g) for g in EXCHANGE]
        if not same or now - self.data.get("uniques", 0) >= UNIQUES_FRESH:
            due += [("stash", g) for g in UNIQUES]

        def one(job):
            kind, group = job
            path = "exchange/current/overview" if kind == "exchange" else "stash/current/item/overview"
            try:
                return self.economy.get(API + path + "?" + urllib.parse.urlencode({"league": league, "type": group}))
            except Exception as e:
                return e
        with ThreadPoolExecutor(AT_ONCE) as pool:
            answers = list(pool.map(one, due))
        old = {}
        for g in self.data.get("goods", []) if same else []:
            old.setdefault(g["group"], []).append(g)
        exalted, error, answered = self.exalted if same else None, None, 0
        for (kind, group), d in zip(due, answers):
            if isinstance(d, Exception):
                error = d
                continue
            answered += 1
            core = d.get("core") or {}
            exalted = (core.get("rates") or {}).get("exalted") or exalted
            old[group] = self.exchange(group, d) if kind == "exchange" else self.uniques(group, d)
        if not answered:
            raise error or RuntimeError("no prices")
        got_uniques = any(k == "stash" for k, _g in due)
        self.data = {"v": VERSION, "league": league, "exalted": exalted, "fetched": now,
                     "uniques": now if got_uniques and error is None else self.data.get("uniques", 0) if same else 0,
                     "goods": [g for l in old.values() for g in l]}
        self.index()
        save_json(BOOK, self.data)
        self.stamp = os.stat(BOOK).st_mtime_ns if os.path.exists(BOOK) else None
        return self.data

    @staticmethod
    def exchange(group, d):
        core = d.get("core") or {}
        lines = {l["id"]: l for l in d.get("lines", [])}
        out = []
        for i in {i["id"]: i for i in core.get("items", []) + d.get("items", [])}.values():
            l = lines.get(i["id"]) or {}
            div = 1.0 if i["id"] == core.get("primary") else l.get("primaryValue")
            image = i.get("image") or ""
            image = "https://web.poecdn.com" + image if image.startswith("/gen/image/") else image
            # every overview names the three base currencies: only the group they belong to counts
            if not div or group != "Currency" and i["id"] in ("divine", "exalted", "chaos"):
                continue
            out.append({"name": i["name"], "group": group, "image": image, "div": div, "trend": trend(l),
                        "traded": None if i["id"] == core.get("primary") else l.get("volumePrimaryValue")})
        return out

    @staticmethod
    def uniques(group, d):
        lines = [l for l in d.get("lines", []) if l.get("primaryValue") and l.get("name")]
        whole = {l["name"] for l in lines if not l.get("corrupted")}
        # a few uniques are always corrupted; of all others the corrupted ones have a price of their own
        return [{"name": l["name"], "id": l.get("id"), "base": l.get("baseType") or "", "group": group,
                 "kind": MARKUP.sub(r"\1", l.get("category") or "").strip(), "image": l.get("icon") or "",
                 "div": l["primaryValue"], "offers": l.get("listingCount"), "trend": trend(l), "mods": varying(l),
                 "sure": len(varying(l, always=True))}
                for l in lines if not l.get("corrupted") or l["name"] not in whole]

    def history(self, g, now):
        """[[seconds since 1970, Divine]], oldest first: what a unique was worth day by day (one request)."""
        q = urllib.parse.urlencode({"league": self.league, "type": g["group"], "id": g["id"]})
        days = self.economy.get(f"{API}stash/current/item/history?{q}")
        return sorted([now - int(d["daysAgo"]) * 86400, float(d["value"])] for d in days
                      if d.get("value") and (d.get("count") or 0) >= FEW)

    def missing(self):
        """The addresses of the pictures that are not here yet."""
        urls = {g["image"] for g in self.data.get("goods", []) if g["image"].startswith(HOSTS)}
        try:
            here = set(os.listdir(PICTURES))
        except OSError:
            here = set()
        return sorted(u for u in urls if os.path.basename(picture(u)) not in here)

    def load_pictures(self, tell=None):
        """Load the missing pictures; tell(done, of) after every one. -> how many failed"""
        todo = self.missing()
        if not todo:
            return 0
        os.makedirs(PICTURES, exist_ok=True)
        done = [0, 0]

        def one(url):
            try:
                data = _load(url)
                tmp = picture(url) + ".part"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, picture(url))
            except Exception:
                done[1] += 1
            done[0] += 1
            if tell:
                tell(done[0], len(todo))
        with ThreadPoolExecutor(AT_ONCE * 2) as pool:
            list(pool.map(one, todo))
        return done[1]

    # --- asking -------------------------------------------------------------------------------------------------
    def goods(self):
        """The pictures for gamegrid.Reader: [{"key", "image", "w", "h", "names"}], one per picture."""
        from PIL import Image
        by = {}
        for g in self.data.get("goods", []):
            path = picture(g["image"]) if g["image"].startswith(HOSTS) else None
            if path is None:
                continue
            e = by.get(path)
            if e is None:
                try:
                    with Image.open(path) as p:
                        w, h = size(g["image"], p.size)
                except (OSError, ValueError):
                    continue
                e = by[path] = {"key": os.path.basename(path), "image": path, "w": w, "h": h, "names": []}
            if g["name"] not in e["names"]:
                e["names"].append(g["name"])
        return list(by.values())

    def lines(self, names, base=None):
        """The entries of these goods. base: that of a unique, if it is known; else the ordinary one
        counts, not what somebody made of it at the anvil."""
        found = [g for name in names for g in self.by_name.get(name, ())]
        return base and [g for g in found if g.get("base") == base] or \
            [g for g in found if not g.get("base", "").startswith(WROUGHT)] or found

    def mods(self, names, base=None):
        """The modifiers of a unique that vary."""
        return next((g["mods"] for g in self.lines(names, base) if g.get("mods")), [])

    def sure(self, names, base=None):
        """How many of them every single one has."""
        return next((g.get("sure", 0) for g in self.lines(names, base) if g.get("mods")), 0)

    def price(self, names, n=1, base=None):
        """What n pieces of one of these goods are worth:
        {"div": Divine at least, "top": at most, "guess": hardly traded, "trend": percent in seven days}
        or None without a price."""
        found = self.lines(names, base)
        if not found:
            return None
        low, high = min(found, key=lambda g: g["div"]), max(found, key=lambda g: g["div"])
        guess = low.get("offers", FEW) < FEW if "offers" in low and low["offers"] is not None else \
            low.get("traded") is not None and low["traded"] < THIN
        return {"div": low["div"] * n, "top": high["div"] * n, "guess": guess, "trend": low.get("trend")}

    def text(self, div, short=False):
        """"26.7 Div" or, below one Divine, "134 Ex"."""
        if div is None:
            return "–"
        if div >= 1 or not self.exalted:
            return f"{div:,.0f} Div" if div >= 100 else f"{div:.1f} Div" if div >= 1 else f"{div:.2g} Div"
        ex = div * self.exalted
        if short and ex < 0.095:
            return "<0.1 Ex"
        return f"{ex:.0f} Ex" if ex >= 9.95 else f"{ex:.1f} Ex" if ex >= 0.95 or short else f"{ex:.2f} Ex"


def worth(book, panels):
    """The watcher's panels with prices: every item with one gets "div" (the whole stack), "one" (a
    piece of it), "guess" and "trend", the panel its "sum" and its "best" item. The most valuable
    item first. "vary": a unique whose values differ from one to the next."""
    out = []
    for p in panels:
        items = []
        for i in p["items"]:
            v = book.price(i["names"], base=i.get("base"))
            if v is not None:
                items.append(dict(i, div=v["div"] * i["n"], one=v["div"], trend=v["trend"],
                                  vary=bool(book.mods(i["names"][:1], i.get("base"))),
                                  guess=v["guess"] or v["top"] > v["div"] * 1.25))
        items.sort(key=lambda i: (-i["div"], -i["one"]))
        out.append(dict(p, items=items, sum=sum(i["div"] for i in items), best=items[0] if items else None))
    return out


def tag_text(div, exalted):
    """("3.4", "div") or ("134", "ex"): as short as it can be and still say how much."""
    unit, v = ("div", div) if div >= 0.995 or not exalted else ("ex", div * exalted)
    if v >= 9950:
        return f"{v / 1000:.0f}k", unit
    if v >= 995:
        return f"{v / 1000:.1f}k", unit
    if v >= 9.95:
        return f"{v:.0f}", unit
    if v >= 0.095:
        t = f"{v:.1f}"
        return (t[:-2] if t.endswith(".0") else t), unit
    return "<0.1", unit

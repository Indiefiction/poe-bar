"""Currency rates and price history from poe.ninja (HTTPS GET only)."""
import json
import os
import time
import urllib.parse
import urllib.request

from .config import CACHE_PATH, UA, load_json, save_json
from .detect import GAMES

# Currencies in the price grid: the Divine base rate plus the most valuable
# currencies that actually trade (picked live from poe.ninja). Override per game
# in config.json with e.g. "currencies_poe2": ["mirror-of-kalandra", "hinekoras-lock"].
BASE_SERIES = {"poe1": ("divine-orb", "chaos", "C"), "poe2": ("divine-orb", "exalted", "Ex")}
HIGH_VALUE_COUNT = 11      # up to 12 cards on wide screens; the overview request includes them all
VOLUME_MIN = {"poe1": 100000, "poe2": 300}   # in the primary currency (chaos / divine)
ICON_HOST = "https://web.poecdn.com"
ICON_DIR = os.path.expanduser("~/.cache/poe-bar/icons")


def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def fmt(v):
    if v is None:
        return "–"
    if v >= 1000:
        return f"{v:,.0f}".replace(",", ".")
    if v >= 100:
        return f"{v:.0f}"
    if v >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


LEAGUE_TTL = 6 * 3600      # the league list changes a few times a year
HISTORY_TTL = 3600         # daily history: re-fetch at most once an hour


class Economy:
    """poe.ninja client, kept small on purpose:
    * one request per refresh (the currency overview incl. 7-day trend),
    * the league list at most every 6 hours,
    * a currency's daily history only when it is shown in the chart (then cached for 1 hour).
    """

    def __init__(self, config):
        self.config = config
        self.data = load_json(CACHE_PATH, {})  # game -> {league, series:[...], fetched}; "_leagues"
        self.requests = 0                       # counted for transparency (status tooltip)

    def get(self, url):
        self.requests += 1
        return http_json(url)

    def league(self, game):
        override = self.config.get(f"league_{game}")
        if override:
            return override
        cached = self.data.get("_leagues", {}).get(game)
        if cached and time.time() - cached[1] < LEAGUE_TTL:
            return cached[0]
        ninja = GAMES[game]["ninja"]
        state = self.get(f"https://poe.ninja/{ninja}/api/data/index-state")
        name = "Standard"
        for lg in state.get("economyLeagues", []):
            n = lg.get("name", "")
            if lg.get("hardcore") or n in ("Standard", "Hardcore") or "Ruthless" in n:
                continue
            if n.startswith("HC ") or n.startswith("Hardcore") or n.startswith("SSF"):
                continue
            name = n
            break
        self.data.setdefault("_leagues", {})[game] = [name, time.time()]
        return name

    @staticmethod
    def icon_file(game, det_id, image):
        """Download a currency icon once (official PoE CDN) and return the local path."""
        if not image or not image.startswith("/gen/image/"):
            return None
        path = os.path.join(ICON_DIR, f"{game}-{det_id}.png")
        if os.path.exists(path):
            return path
        try:
            req = urllib.request.Request(ICON_HOST + image, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                if not r.headers.get("Content-Type", "").startswith("image/"):
                    return None
                data = r.read(512 * 1024)
            os.makedirs(ICON_DIR, exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            return path
        except Exception:
            return None

    def fetch(self, game):
        """Current prices and 7-day change of the base rate and the most valuable currencies."""
        ninja = GAMES[game]["ninja"]
        league = self.league(game)
        q = urllib.parse.urlencode({"league": league, "type": "Currency"})
        ov = self.get(f"https://poe.ninja/{ninja}/api/economy/exchange/current/overview?{q}")
        items = {}
        for it in ov.get("core", {}).get("items", []) + ov.get("items", []):
            items[it["detailsId"]] = it
        by_line = {it["id"]: it for it in items.values()}
        lines = {l["id"]: l for l in ov.get("lines", [])}
        primary = ov.get("core", {}).get("primary")

        def price(lid):  # in the overview's primary currency (chaos in PoE 1, divine in PoE 2)
            return 1.0 if lid == primary else (lines.get(lid) or {}).get("primaryValue")

        def change(lid):  # 7-day change in % against the primary currency
            return 0.0 if lid == primary else ((lines.get(lid) or {}).get("sparkline") or {}).get("totalChange")

        def rel(a, b):  # price of a in b, and its 7-day change in %
            pa, pb, ca, cb = price(a), price(b), change(a), change(b)
            if not pa or not pb:
                return None, None
            ch = None if ca is None or cb is None else ((1 + ca / 100) / (1 + cb / 100) - 1) * 100
            return pa / pb, ch

        b_det, b_pair, b_unit = BASE_SERIES[game]
        picks = [(b_det, "divine", b_pair, b_unit)]
        custom = self.config.get(f"currencies_{game}")
        if custom:
            picks += [(c, items[c]["id"], "divine", "Div") for c in custom if c in items]
        else:
            for l in sorted(lines.values(), key=lambda l: -(l.get("primaryValue") or 0)):
                it = by_line.get(l["id"])
                if not it or it["detailsId"] == b_det or (l.get("volumePrimaryValue") or 0) < VOLUME_MIN[game]:
                    continue
                picks.append((it["detailsId"], l["id"], "divine", "Div"))
                if len(picks) > HIGH_VALUE_COUNT:
                    break

        old = {x.get("id"): x for x in (self.data.get(game) or {}).get("series", [])}
        series = []
        for det_id, lid, pair, unit in picks:
            current, ch = rel(lid, pair)
            if current is None:
                continue
            it = items.get(det_id, {})
            entry = {"id": det_id, "pair": pair, "label": it.get("name", det_id), "unit": unit,
                     "current": float(current), "change7": ch, "history": None,
                     "icon": self.icon_file(game, det_id, it.get("image"))}
            prev = old.get(det_id)
            if prev and prev.get("history") and time.time() - prev.get("hist_fetched", 0) < HISTORY_TTL:
                entry.update(history=prev["history"], hist_unit=prev.get("hist_unit", unit),
                             hist_fetched=prev["hist_fetched"])
            series.append(entry)
        if not series:
            raise RuntimeError("keine Kursdaten")
        self.data[game] = {"league": league, "series": series, "fetched": time.time()}
        save_json(CACHE_PATH, self.data)
        return self.data[game]

    def fetch_history(self, game, league, det_id, pair_id, unit):
        """Daily rates of one currency (one request). Returns (history, unit)."""
        ninja = GAMES[game]["ninja"]
        q = urllib.parse.urlencode({"league": league, "type": "Currency", "id": det_id})
        d = self.get(f"https://poe.ninja/{ninja}/api/economy/exchange/current/details?{q}")
        pairs = {p.get("id"): p for p in d.get("pairs", [])}
        pair = pairs.get(pair_id)
        if not pair and pair_id != "chaos" and "chaos" in pairs:
            pair, unit = pairs["chaos"], "C"
        if not pair:
            raise RuntimeError("kein Verlauf")
        hist = sorted([h["timestamp"][:10], float(h["rate"])]
                      for h in pair.get("history", []) if h.get("rate") is not None)
        return hist, unit

    def save(self):
        save_json(CACHE_PATH, self.data)

"""Currency rates and daily history from poe.ninja, hourly history from poe2scout (HTTPS GET only)."""
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from statistics import median

from .config import CACHE_DIR, CACHE_PATH, UA, load_json, save_json
from .detect import GAMES

# Currencies in the price grid: the Divine base rate, then every currency poe.ninja
# lists, most valuable first. Limit it per game in config.json with e.g.
# "currencies_poe2": ["mirror-of-kalandra", "hinekoras-lock"].
BASE_SERIES = {"poe1": ("divine-orb", "chaos", "C"), "poe2": ("divine-orb", "exalted", "Ex")}
# currencies worth less than one Divine are priced in this smaller unit instead
SMALL_UNIT = {"poe1": ("chaos", "C"), "poe2": ("exalted", "Ex")}
DESC_PATH = os.path.join(CACHE_DIR, "descriptions.json")
DESC_TTL = 7 * 24 * 3600   # item texts hardly ever change
WIKI = {"poe1": "https://www.poewiki.net/w/api.php", "poe2": "https://www.poe2wiki.net/w/api.php"}


def wiki_url(game, name):
    """Wiki article of an item, e.g. https://www.poe2wiki.net/wiki/Hinekora's_Lock"""
    base = WIKI[game].replace("/w/api.php", "/wiki/")
    return base + urllib.parse.quote(name.replace(" ", "_"), safe="'")
ICON_HOST = "https://web.poecdn.com"
# icons come from nowhere else: the official PoE CDN and, for PoE 2, poe.ninja's own picture host
ICON_FROM = (ICON_HOST + "/gen/image/", "https://assets.poe.ninja/")
ICON_DIR = os.path.join(CACHE_DIR, "icons")


UA_PLAIN = "price-chart-client/1.0"


def http_json(url, ua=UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/json"})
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
    if v >= 0.1:
        return f"{v:.2f}"
    return f"{v:.2g}"  # 0.012, 0.0031: cheap currencies stay readable


def clean_wiki(text):
    """Wiki markup -> plain text: <br>, [[link|label]], &nbsp; and HTML tags."""
    if not text:
        return ""
    t = html.unescape(html.unescape(text))  # the wiki escapes some fields twice
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"<[^>]+>", "", t)
    return html.unescape(t).strip()


LEAGUE_TTL = 6 * 3600      # the league list changes a few times a year
HISTORY_KIND = 2           # with hours; one kept by an older version has only days: fetch it again
HISTORY_TTL = 3600         # a currency's history: re-fetch at most once an hour

# poe.ninja has one price per day; poe2scout.com keeps one per hour
SCOUT = "https://api.poe2scout.com/poe2/Leagues/"      # (PoE 2 only: it does not follow PoE 1's leagues any more)
SCOUT_UNIT = {"Div": "divine", "Ex": "exalted", "C": "chaos"}
SCOUT_POINTS = 24 * 200     # more than a league has hours
SCOUT_NEAR = 1.35           # its last price may differ from poe.ninja's by this factor (else: hardly traded)
RISE_DAYS = 3
# rising(): traded for at least so much (Divine in PoE 2, Chaos in PoE 1), or one sale makes a price
RISE_VOLUME = {"poe1": 1000, "poe2": 100}


def change_days(data, days=RISE_DAYS):
    """Change in % in the last days, from poe.ninja's sparkline: one value per day, each the
    change in % since the day before the first. None if a day is missing."""
    if len(data or []) <= days or data[-1] is None or data[-1 - days] is None or data[-1 - days] <= -100:
        return None
    return ((1 + data[-1] / 100) / (1 + data[-1 - days] / 100) - 1) * 100


def rising(game, series, most=12):
    """The currencies that rose most in the last three days, the most first."""
    out = [s for s in series if (s.get("change3") or 0) >= 0.5
           and ((s.get("flip") or {}).get("vol") or 0) >= RISE_VOLUME[game]]
    return sorted(out, key=lambda s: -s["change3"])[:most]


def log_points(logs):
    """[[seconds since 1970, price]], oldest first, from poe2scout's price log. Single points far off
    their neighbours (one odd sale) are left out."""
    pts = []
    for p in logs or []:
        if p and p.get("Price") and p.get("Time"):
            at = datetime.strptime(p["Time"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            pts.append([int(at.timestamp()), float(p["Price"])])
    pts.sort()
    mid = [median(v for _t, v in pts[max(0, i - 2):i + 3]) for i in range(len(pts))]
    return [p for p, m in zip(pts, mid) if m / 2 < p[1] < m * 2]


def league_start(stats):
    """The day a league began, from poe2scout's daily numbers of the Divine Orb: the first on which
    it was really traded. None without one."""
    return next((date.fromisoformat(x["Time"][:10]) for x in sorted(stats, key=lambda x: x["Time"])
                 if (x.get("Volume") or 0) > 1000), None)


def hourly(logs, current):
    """The same for the chart; None if it does not fit poe.ninja's price."""
    pts = log_points(logs)
    if len(pts) < 24 or not current or not 1 / SCOUT_NEAR < pts[-1][1] / current < SCOUT_NEAR:
        return None
    return pts


class Economy:
    """poe.ninja client, kept small on purpose:
    * one request per refresh (the currency overview incl. 7-day trend),
    * the league list at most every 6 hours,
    * a currency's history only when it is shown in the chart (then cached for 1 hour).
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
        """Download a currency icon once (see ICON_FROM) and return the local path."""
        url = ICON_HOST + image if (image or "").startswith("/") else image or ""
        if not url.startswith(ICON_FROM):
            return None
        path = os.path.join(ICON_DIR, f"{game}-{det_id}.png")
        if os.path.exists(path):
            return path
        if urllib.parse.urlparse(url).path.lower().endswith(".webp"):
            path = path[:-4] + ".webp"
            if os.path.exists(path):
                return path
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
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
        small, small_unit = SMALL_UNIT[game]

        def unit_for(lid):
            v, _ = rel(lid, "divine")
            return ("divine", "Div") if v is None or v >= 1 else (small, small_unit)

        picks = [(b_det, "divine", b_pair, b_unit)]
        custom = self.config.get(f"currencies_{game}")
        if custom:
            picks += [(c, items[c]["id"], *unit_for(items[c]["id"])) for c in custom if c in items]
        else:
            for l in sorted(lines.values(), key=lambda l: -(price(l["id"]) or 0)):
                it = by_line.get(l["id"])
                if not it or it["detailsId"] == b_det or l["id"] == small:
                    continue
                picks.append((it["detailsId"], l["id"], *unit_for(l["id"])))

        old = {x.get("id"): x for x in (self.data.get(game) or {}).get("series", [])}
        series = []
        for det_id, lid, pair, unit in picks:
            current, ch = rel(lid, pair)
            if current is None:
                continue
            it = items.get(det_id, {})
            entry = {"id": det_id, "pair": pair, "label": it.get("name", det_id), "unit": unit,
                     "category": it.get("category", ""),
                     "current": float(current), "change7": ch, "history": None, "fine": None,
                     "change3": change_days(((lines.get(lid) or {}).get("sparkline") or {}).get("data")),
                     "icon": self.icon_file(game, det_id, it.get("image"))}
            # flip data for the hover text: price in the two trade currencies,
            # traded volume (in the primary currency) and the item's own 7-day trend
            line = lines.get(lid) or {}
            entry["flip"] = {"in_small": rel(lid, small)[0], "small_unit": small_unit,
                             "in_chaos": rel(lid, "chaos")[0] if small != "chaos" else None,
                             "vol": line.get("volumePrimaryValue"), "trend": change(lid)}
            prev = old.get(det_id)
            if prev and prev.get("history") and prev.get("hist_kind") == HISTORY_KIND and time.time() - prev.get("hist_fetched", 0) < HISTORY_TTL:
                entry.update(history=prev["history"], fine=prev.get("fine"), hist_kind=HISTORY_KIND, hist_unit=prev.get("hist_unit", unit),
                             hist_fetched=prev["hist_fetched"])
            series.append(entry)
        if not series:
            raise RuntimeError("no rate data")
        try:
            texts = self.descriptions(game, [e["label"] for e in series])
            for e in series:
                e["desc"], e["help"] = texts.get(e["label"], ["", ""])
        except Exception:
            pass  # prices still work without the wiki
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
            raise RuntimeError("no history")
        hist = sorted([h["timestamp"][:10], float(h["rate"])]
                      for h in pair.get("history", []) if h.get("rate") is not None)
        return hist, unit

    def fetch_hourly(self, game, league, label, unit, current):
        """Hourly prices of one currency from poe2scout (one request; once a day another one for
        its numbers of the items), or None: then the chart shows poe.ninja's days."""
        if game != "poe2":
            return None
        item = self.scout_ids(league).get(label)
        if item is None or unit not in SCOUT_UNIT:
            return None
        return hourly(self.scout_log(league, item, unit), current)

    def scout_ids(self, league):
        """{name: number} of what the Currency Exchange trades at poe2scout (PoE 2), asked for once a day."""
        game, base = "poe2", f"{SCOUT}{urllib.parse.quote(league)}/Items"
        ids = self.data.get("_scout", {}).get(game)
        if not ids or ids["league"] != league or time.time() - ids["fetched"] > 24 * 3600:
            self.requests += 1
            ids = {"league": league, "fetched": time.time(), "items": {}}
            for it in http_json(base, UA_PLAIN):
                if it.get("ApiId") and it.get("Text"):
                    ids["items"].setdefault(it["Text"], it["ItemId"])
            self.data.setdefault("_scout", {})[game] = ids
        return ids["items"]

    def scout_log(self, league, item, unit, points=SCOUT_POINTS):
        """poe2scout's price log of one of them, hour by hour."""
        self.requests += 1
        q = urllib.parse.urlencode({"logCount": points, "referenceCurrency": SCOUT_UNIT[unit]})
        return http_json(f"{SCOUT}{urllib.parse.quote(league)}/Items/{int(item)}/History?{q}", UA_PLAIN).get("PriceHistory")

    def league_day(self, league):
        """How many days old a PoE 2 league is (day 0: the first); its start is asked for once."""
        known = self.data.setdefault("_starts", {})
        if league not in known:
            self.requests += 1
            q = urllib.parse.urlencode({"dayCount": 250})
            item = self.scout_ids(league)["Divine Orb"]
            d = http_json(f"{SCOUT}{urllib.parse.quote(league)}/Items/{int(item)}/DailyStatsHistory?{q}", UA_PLAIN)
            start = league_start([x for x in d.get("DailyStats", []) if x])
            if start is None:
                raise RuntimeError("no start of the league")
            known[league] = start.isoformat()
        return (datetime.now(timezone.utc).date() - date.fromisoformat(known[league])).days

    def descriptions(self, game, names):
        """Official item texts from the PoE wiki: {name: (description, help text)}.
        One batched request per game, cached for a week; missing names are retried with it."""
        cache = load_json(DESC_PATH, {})
        entry = cache.get(game) or {}
        known = entry.get("items", {})
        if time.time() - entry.get("fetched", 0) < DESC_TTL and all(n in known for n in names):
            return known
        items = {}
        todo = list(names)
        while todo:  # the wiki accepts long OR lists; keep URLs modest
            chunk, todo = todo[:40], todo[40:]
            where = "items.name IN (" + ",".join('"' + n.replace('"', '') + '"' for n in chunk) + ")"
            q = urllib.parse.urlencode({"action": "cargoquery", "tables": "items",
                                        "fields": "items.name,items.description,items.help_text",
                                        "where": where, "limit": 500, "format": "json"})
            for row in self.get(f"{WIKI[game]}?{q}").get("cargoquery", []):
                t = row.get("title", {})
                n, d = html.unescape(t.get("name") or ""), clean_wiki(t.get("description"))
                if n and (d or n not in items):
                    items.setdefault(n, [d, clean_wiki(t.get("help text"))])
        for n in names:
            items.setdefault(n, ["", ""])
        cache[game] = {"items": items, "fetched": time.time()}
        save_json(DESC_PATH, cache)
        return items

    def save(self):
        save_json(CACHE_PATH, self.data)

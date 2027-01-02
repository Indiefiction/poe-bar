"""What rose most in PoE 2, of everything that is traded: currencies, runes, omens, gems, uniques …

No GTK here. What there is and what it is worth now comes from poe.ninja (pricebook.py), how it got
there from poe2scout.com for what the Currency Exchange trades (every hour) and from poe.ninja for
uniques (every day; poe2scout asks for those too seldom, and its single samples jump).
One log per good covers every span, so another span only sorts anew. Loaded while the layer is shown.
Prices are in Divine Orbs, so a good does not seem to rise only because the Exalted Orb falls.
"""
import time
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from statistics import median

from .economy import RISE_VOLUME, SCOUT_NEAR, log_points
from .pricebook import AT_ONCE, UNIQUES, WROUGHT

SPANS = (1, 3, 7, 10)           # days
MOST = 30
FRESH = 3600                    # the logs get a new price once an hour
POINTS = 24 * 11                # enough for the longest span
LEAST = 0.5                     # percent: less is no rise
# uniques: offered at least so often, or one seller makes the price, and worth so much (Divine): cheap
# ones are priced in whole Chaos Orbs, where one more is a jump
UNIQUE_OFFERS, UNIQUE_WORTH = 20, 0.5
OLD = 2 * 86400                 # no price for so long: not traded any more


def candidates(goods):
    """The goods of the price book that are traded enough for their price to mean something."""
    out = []
    for g in goods:
        if g["group"] in UNIQUES:
            if (g.get("offers") or 0) >= UNIQUE_OFFERS and g["div"] >= UNIQUE_WORTH \
                    and not g.get("base", "").startswith(WROUGHT):
                out.append(g)
        elif (g.get("traded") or 0) >= RISE_VOLUME["poe2"]:
            out.append(g)
    return out


def at(pts, t):
    """The price at a time, between two points on the line that joins them."""
    i = bisect_left(pts, [t])
    if i == 0:
        return pts[0][1]
    if i == len(pts):
        return pts[-1][1]
    (t0, v0), (t1, v1) = pts[i - 1], pts[i]
    return v0 + (v1 - v0) * (t - t0) / max(1, t1 - t0)


def cut(pts, days):
    """The points of the last days, beginning exactly then; [] if the log is shorter than that."""
    if len(pts) < 2:
        return []
    start = pts[-1][0] - days * 86400
    if pts[0][0] > start + days * 86400 * 0.1:
        return []
    return [[max(start, pts[0][0]), at(pts, start)]] + [p for p in pts if p[0] > start]


def last(pts):
    """The newest price; of hourly ones, which jump, the middle one of the last five."""
    hourly = len(pts) > 1 and pts[-1][0] - pts[-2][0] < 43200
    return median(v for _t, v in pts[-5:]) if hourly else pts[-1][1]


def change(pts, days):
    """The change in % within the last days, or None. Hourly prices jump: there both ends are the
    middle one of the five prices nearest to them."""
    part = cut(pts, days)
    if not part:
        return None
    first = part[0][1]
    if len(part) > 12 * days:
        i = max(0, min(bisect_left(pts, [part[0][0]]) - 2, len(pts) - 5))
        first = median(v for _t, v in pts[i:i + 5])
    return (last(pts) / first - 1) * 100 if first > 0 else None


def top(goods, days, most=MOST):
    """The goods that rose most within the last days, the most first."""
    found = [(g["change"].get(days), g) for g in goods]
    found = [f for f in found if f[0] is not None and f[0] >= LEAST]
    return [g for _c, g in sorted(found, key=lambda f: (-f[0], f[1]["name"]))[:most]]


class Risers:
    """The logs of all candidates, loaded in one go and kept for an hour."""

    def __init__(self, economy, book):
        self.economy, self.book = economy, book
        self.goods, self.fetched, self.league, self.day = [], 0, "", None

    def stale(self):
        return time.time() - self.fetched >= FRESH

    def points(self, g, league=None, ids=None, now=None):
        """[[seconds since 1970, Divine]] of one good, oldest first, or None (blocking: call it in a thread).
        Those of the last fetch are used if it has them."""
        for o in self.goods:
            if o["name"] == g["name"] and o.get("base", "") == g.get("base", "") and o["group"] == g["group"]:
                return o["points"]
        league = league or self.book.league
        now = now or time.time()
        if g["group"] in UNIQUES:
            return self.book.history(g, now) if g.get("id") is not None else None
        ids = self.economy.scout_ids(league) if ids is None else ids
        return log_points(self.economy.scout_log(league, ids[g["name"]], "Div", POINTS)) if g["name"] in ids else None

    def fetch(self, tell=None):
        """Load them (blocking: call it in a thread); tell(done, of) after every one."""
        self.book.reload()          # (the prices in the game's windows use the same file)
        if self.book.stale():
            self.book.fetch()
        league = self.book.league
        ids = self.economy.scout_ids(league)
        todo = [g for g in candidates(self.book.data.get("goods", [])) if g["group"] in UNIQUES or g["name"] in ids]
        done, now = [0, 0], time.time()

        def one(g):
            pts = None
            try:
                if g["group"] in UNIQUES:
                    pts = self.book.history(g, now)
                else:
                    pts = log_points(self.economy.scout_log(league, ids[g["name"]], "Div", POINTS))
            except Exception:
                done[1] += 1
            done[0] += 1
            if tell:
                tell(done[0], len(todo))
            # the two sources must mean the same thing, and the price must still be one
            if not pts or pts[-1][0] < now - OLD or not 1 / SCOUT_NEAR < last(pts) / g["div"] < SCOUT_NEAR:
                return None
            return dict(g, points=pts, change={d: change(pts, d) for d in SPANS})
        with ThreadPoolExecutor(AT_ONCE) as pool:
            goods = [g for g in pool.map(one, todo) if g]
        if done[1] * 2 > len(todo) or not goods:
            raise RuntimeError("no price histories")
        try:
            self.day = self.economy.league_day(league)
        except Exception:
            self.day = None     # (only the picks for holding need it)
        self.goods, self.fetched, self.league = goods, now, league
        return goods

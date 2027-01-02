"""What is worth holding for a month in PoE 2, judged by past leagues and by the price of this one.

No GTK here. data/poe-bar/leagues.json (tools/build-leagues.py) says what goods were worth in past
leagues. A good qualifies if it gained from this very league day on in the past leagues that had it, and
if its price rises now, too. The steadier the gain over the leagues, the better.

Tried on each past league with what the other ones know (tools/try-holding.py): bought between league
days 12 and 29 and held for 30 days, about nine in ten of the picks for crafting gained, and their mean
beat that of all goods in every league. From day 30 on they did no better than goods taken at random,
so then there are no picks. An estimate, no promise: a patch can change what a good is worth.
Everything is measured in Divine Orbs: zero is as good as keeping the Divine Orbs.
"""
import json
import math
import os
import re
from statistics import fmean, median, pstdev

from .pricebook import UNIQUES

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "poe-bar", "leagues.json")
HOLD = 30               # days
FIRST, LAST = 12, 29    # league days between which the past says something
LEAGUES = 3             # so many past leagues must know the good
BEST = 5
RISING = 10             # days: the price must be higher than then
GAIN = 0.10             # at least so much in the middle league


# what one crafts items with, by poe.ninja's group; of the others only names that fit
CRAFT = {"Currency": r"(?!Cryptic Key)", "Essences": r"", "Abyss": r".*(Jawbone|Rib|Collarbone|Cranium|Vertebrae)$",
         "Breach": r".*Catalyst$", "Verisium": r".*Alloy$",
         "Ritual": r"Omen of (the )?(Abyssal|Ancients|Blackblooded|Blessed|Catalysing|Corruption|Dextral|Greater|Homogenising|"
                   r"Liege|Light|Putrefaction|Sanctification|Sinistral|Sovereign|Whittling)"}


def crafting(g):
    """Is it something to craft with (and so of use even if its price does not rise)?"""
    return g["group"] in CRAFT and re.match(CRAFT[g["group"]], g["name"]) is not None


def key(g):
    return f"{g['name']}|{g['base']}" if g["group"] in UNIQUES else g["name"]


def load(path=PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def price(row, step, day):
    """The price on a league day, between two known ones; None outside or next to a gap."""
    i, part = divmod(day, step)
    if day < 0 or i >= len(row) or row[i] is None:
        return None
    if not part:
        return row[i]
    if i + 1 >= len(row) or row[i + 1] is None:
        return None
    return math.exp(math.log(row[i]) + (math.log(row[i + 1]) - math.log(row[i])) * part / step)


def gains(table, name, day, hold=HOLD, without=None):
    """{league: gain} of holding a good from this league day on, in every past league that knows it."""
    out = {}
    for league, d in table["leagues"].items():
        row = d["goods"].get(name)
        if row is None or league == without:
            continue
        a, b = price(row, table["step"], day), price(row, table["step"], day + hold)
        if a and b:
            out[league] = b / a - 1
    return out


def steady(found):
    """How good and how sure: the mean growth less its spread over the leagues."""
    logs = [math.log(1 + g) for g in found.values()]
    return fmean(logs) - pstdev(logs)


def in_time(day):
    return day is not None and FIRST <= day <= LAST


def best(table, goods, day, most=BEST, leagues=LEAGUES, without=None, hold=HOLD):
    """The goods worth holding, the best first: [(good, {league: gain})]. goods: risers.Risers.goods."""
    out = []
    for g in goods:
        if (g["change"].get(RISING) or 0) <= 0:
            continue
        found = gains(table, key(g), day, hold, without)
        if len(found) >= leagues and median(found.values()) >= GAIN and steady(found) > 0:
            out.append((steady(found), g, found))
    return [(g, found) for _s, g, found in sorted(out, key=lambda x: (-x[0], x[1]["name"]))[:most]]

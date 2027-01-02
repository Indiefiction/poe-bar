"""PoE 2's Ritual: which favours to buy, which to defer and which to leave.

No GTK, no numpy, no network: plain numbers in, plain data out (used by panelview.py). Values are in
Exalted Orbs, costs in Tribute.

What the game does (1.0; its own words and numbers, seen in the window):
  - "Pay 10% of an item's original cost to defer that item. This item will reappear in a later area,
    discounted by 6% of its original cost." Atlas tree and tablets lower the 10 %, not the 6 %. So a
    round costs 4 % of the original cost without them, and next to nothing with 40 % less
  - it can be put off again and again. Left alone when it is back, it gets dearer
  - Tribute stays in the map. What is not spent can only be offered to the King
  - a reroll (1,000 Tribute, less with tablets) takes everything away that was not bought or deferred

What follows from that:
  - what one can pay for is bought, not deferred, unless its Tribute does more good elsewhere
  - deferring is for what is too dear now. It pays if the good is worth more than the same Tribute
    brings otherwise, over all the rounds it takes
  - "otherwise" is measured by the small omens that are always to be had, at today's prices (the going
    rate). How strict to be was found by simulation, against rules of thumb: see the numbers below
"""
import math
import time

from .config import load_json, save_json

FEE, OFF = 0.10, 0.06           # of the original cost: what deferring takes, and what it is cheaper after
REROLL = 1000                   # Tribute for a reroll
DEAR = 12000                    # a dear favour's cost: its fee is what one keeps for the next page
PER_MAP = 5000                  # Tribute a map brings, as long as none was seen
CAP = 46000                     # no favour costs more
RATE = 20.0                     # the going rate without prices: Exalted for 1,000 Tribute

# In going rates. Found by simulation: twelve kinds of maps (much or little Tribute, 0 to 10 rerolls, few
# or many favours, dear omens more or less often), each many times. Against three rules of thumb ("defer
# from half a Divine, from one, from two") this brought 16 % more than the best of them on average and at
# least as much; at worst 6 % less if favours often come back within the same map. How often dear omens
# come and what they cost was assumed there, nobody publishes it
STRICT = 5.0                    # Tribute of maps to come: what was deferred before waits for it, too ...
PER_GOOD, BEND = 185, 0.5       # ... with so much Tribute per favour one sees; with less one has to be choosier
LEAST, MOST = 2.5, 10.0         # and that has limits
MARGIN = 1.25                   # so much better than that a favour has to be to defer it
LATER, LATEST = 0.8, 3.0        # Tribute that is not spent: the more new pages are to come, the better
KING = 0.25                     # and without any: it is offered to the King
RESERVE = 0.75                  # so much of a dear favour's fee should be left after a reroll
PAGE = 5.0                      # a new page, for 1,000 Tribute: dear omens are rare but pay a lot
WAIT = 0.97                     # a round later a good is worth this much of it: prices move, some are never paid
BOTHER = 0.05                   # Divine: nothing below is worth a place among the deferred

# What favours cost, without discount. Guides give ranges, the game's own prices (some are 15 % dearer
# by a tablet) lie in them; every cost read in the game takes their place.
TOP, HIGH, MID, LOW = (10000, 20700), (3500, 7500), (700, 2200), (90, 600)
USUAL = {
    "Omen of Chance": TOP, "Omen of Sanctification": TOP,
    "Omen of Sinistral Erasure": TOP, "Omen of Dextral Erasure": TOP,
    "Omen of Sinistral Annulment": TOP, "Omen of Dextral Annulment": TOP,
    "Omen of Whittling": HIGH, "Omen of the Blessed": HIGH,
    "Omen of Sinistral Crystallisation": HIGH, "Omen of Dextral Crystallisation": HIGH,
    "Omen of Catalysing Exaltation": (2000, 3400),
    "Omen of Amelioration": MID, "Omen of Sinistral Exaltation": MID, "Omen of Dextral Exaltation": MID,
    "Omen of Greater Exaltation": LOW, "Omen of Resurgence": LOW, "Omen of Refreshment": LOW,
    "Omen of the Ancients": LOW, "Omen of Bartering": LOW, "Omen of Gambling": LOW,
}
CHASE = {"Mageblood": (29000, CAP), "Headhunter": (25000, CAP)}
UNIQUE = (700, 20700)           # any other unique: the rarer, the dearer
ANY = (90, 20700)
# always to be had: what they bring for their Tribute is the going rate
COMMON = [n for n, c in USUAL.items() if c in (MID, LOW) or n == "Omen of Catalysing Exaltation"]


# --- one favour -------------------------------------------------------------------------------------
def rounds(cost, full, per_map):
    """So many times it has to be deferred until a map's Tribute pays for it: at least once."""
    return max(1, math.ceil((cost - per_map) / (OFF * full) - 1e-9))


def total(cost, full, n, fee=FEE):
    """All the Tribute it takes with n rounds of deferring: the fees and what is left to pay then."""
    return cost + n * (fee - OFF) * full


def strict(per_map, seen=27):
    """How many going rates a favour has to bring. seen: so many favours one sees in a map."""
    return min(MOST, max(LEAST, STRICT * (PER_GOOD * max(1, seen) / max(1, per_map)) ** BEND))


def pays(value, cost, full, per_map, rate, fee=FEE, by=STRICT):
    """Is it worth deferring at all, whatever else there is? by: see strict()"""
    n = rounds(cost, full, per_map)
    return value * WAIT ** n * 1000 >= MARGIN * by * rate * total(cost, full, n, fee)


def up_to(value, per_map, rate, fee=FEE, by=STRICT):
    """The highest original cost at which deferring still pays."""
    lo, hi = 0, 400000
    while hi - lo > 10:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if pays(value, mid, mid, per_map, rate, fee, by) else (lo, mid)
    return int(lo)


def going_rate(value, known=None):
    """What 1,000 Tribute bring with the omens that are always to be had: the middle one of them, in
    Exalted. value(name): today's price or None; known(name): (lowest, highest) cost read in the game."""
    rates = []
    for name in COMMON:
        v = value(name)
        if v:
            lo, hi = known and known(name) or USUAL[name]
            rates.append(v * 1000 / ((lo + hi) / 2))
    rates.sort()
    k = len(rates)
    return (rates[k // 2] + rates[(k - 1) // 2]) / 2 if k >= 4 else RATE


# --- the whole page ---------------------------------------------------------------------------------
def behind(fee):
    """The Tribute one should have on a new page: a dear favour's fee."""
    return max(300.0, fee * DEAR)


def more(left, rolls, roll, fee=FEE):
    """So many rerolls still make sense with that much Tribute."""
    return rolls if not roll else min(rolls, max(0, int((left - RESERVE * behind(fee)) // roll)))


def later(pages):
    """What Tribute is worth that stays in hand, in going rates."""
    return min(LATEST, LATER * math.sqrt(pages)) if pages else KING


def kept(left, rolls, roll, fee, rate):
    """What Tribute that is not spent is still worth: new pages, best with the Tribute for a dear
    favour's fee behind them; the rest is for the King."""
    n = more(left, rolls, roll, fee)
    v = later(n) * rate * left / 1000
    for j in range(1, n + 1):
        v += PAGE * rate * (0.15 + 0.85 * min(1.0, (left - j * roll) / behind(fee)))
    return v


def plan(goods, have=None, rolls=0, fee=FEE, roll=REROLL, per_map=PER_MAP, rate=RATE, by=STRICT, least=1.0, bother=20.0):
    """What to do with every favour on the page.

    goods: [{"value": Exalted, "cost": as read or None, "low", "high": what it can cost otherwise,
             "full": its original cost, if known; "sure": nothing more can be read about it}]
    have: Tribute in hand, None if it could not be read; rolls: rerolls left; by: see strict()
    least, bother: Exalted from which on buying and deferring are worth the clicks
    -> ([{"do": "buy" | "defer" | "skip" | "look", "cost", "fee", "rounds", "total", "guess", "up_to"}],
        {"buy", "fees", "left", "roll", "guess"})     look: its cost decides, the mouse has to be on it once
    """
    per_map = max(per_map, have or 0)
    spare = 2 * later(more(have or 0, rolls, roll, fee)) * rate / 1000      # below that the Tribute is better kept
    rows, options, sure = [], [], []
    for g in goods:
        v, cost, known = g["value"], g.get("cost"), g.get("full") or 0
        lo, hi = (cost, cost) if cost is not None else (g.get("low", ANY[0]), g.get("high", ANY[1]))
        c = cost if cost is not None else (lo + hi) / 2

        def buys(x, v=v):
            return have is not None and x <= have and v >= max(least, spare * x)

        def defers(x, v=v, known=known):
            return v >= bother and pays(v, x, max(x, known), per_map, rate, fee, by)
        full, opts = max(c, known), []
        n = rounds(c, full, per_map)
        good = buys(lo) or defers(lo), buys(hi) or defers(hi)
        if any(good):
            if buys(c):
                opts.append(("buy", c, v))
            if defers(c) and (have is None or fee * full <= have):
                rest = total(c, full, n, fee) - fee * full      # to pay in maps to come
                opts.append(("defer", fee * full, v * WAIT ** n - by * rate * rest / 1000))
        rows.append({"do": "skip", "cost": round(c), "fee": round(fee * full), "rounds": n,
                     "total": round(total(c, full, n, fee)), "guess": cost is None,
                     "up_to": up_to(v, per_map, rate, fee, by)})
        options.append(opts)
        sure.append(good)
    for r, do, opts, good, g in zip(rows, _choose(options, have, rolls, roll, fee, rate), options, sure, goods):
        r["do"] = do
        if r["guess"] and not g.get("sure") and good[0] and not good[1] and g["value"] >= bother:
            r["do"] = "look"                # a good one if it is cheap, not if it is dear
        elif do == "skip" and have is not None and r["fee"] > have and r["up_to"] >= r["cost"] and g["value"] >= bother:
            r["short"] = True               # worth deferring, but there is not even the fee
    buy = sum(r["cost"] for r in rows if r["do"] == "buy")
    fees = sum(r["fee"] for r in rows if r["do"] == "defer")
    left = None if have is None else max(0, have - buy - fees)
    return rows, {"buy": buy, "fees": fees, "left": left, "roll": more(left, rolls, roll, fee) if left else 0,
                  "guess": any(r["guess"] for r in rows if r["do"] in ("buy", "defer"))}


def _choose(options, have, rolls, roll, fee, rate):
    """The best of all combinations: ["buy" | "defer" | "skip"]."""
    if have is None:                        # nothing to count with: every one for itself
        return [max(o, key=lambda x: x[2])[0] if o else "skip" for o in options]
    states = [(0, 0.0, ())]                 # Tribute spent, gain, [(which one, what)]: only the best ones stay
    for i, opts in enumerate(options):
        if not opts:
            continue
        new = list(states)
        for do, cost, gain in opts:
            new += [(s + cost, v + gain, d + ((i, do),)) for s, v, d in states if s + cost <= have]
        new.sort(key=lambda x: (x[0], -x[1]))
        step = have / 400 if len(new) > 400 else 0
        states, top = [], -1.0
        for x in new:
            if x[1] > top:
                if states and x[0] - states[-1][0] < step and x[1] < top * 1.002:
                    continue
                states.append(x)
                top = x[1]
    best = max(states, key=lambda x: (x[1] + kept(have - x[0], rolls, roll, fee, rate), -x[0]))
    did = dict(best[2])
    return [did.get(i, "skip") for i in range(len(options))]


def floor(rate, fee=FEE, by=STRICT):
    """Exalted for 1,000 Tribute of the original cost: from here on deferring pays, if one round does it."""
    return MARGIN * by * rate * (1 + fee - OFF) / WAIT


# --- what was read in the game ----------------------------------------------------------------------
class Ledger:
    """Remembers costs, the fee, the price of a reroll and what maps bring. All of it was read off the
    screen; it stays on this computer."""
    KEEP = 8                    # costs per name
    MAPS = 12                   # and pages
    ROLLS = 5                   # prices of rerolls: the middle one counts, a fee may have been paid as well
    SPREAD = (0.35, 0.28, 0.20, 0.15)       # how far off the next cost can be, after one, two, three and more

    def __init__(self, path=None):
        self.path = path
        try:
            self.take(load_json(path, {}) if path else {})
        except (AttributeError, TypeError, ValueError):     # not what it wrote: start anew
            self.take({})
        self.last = None        # (Tribute, rerolls, area) of the last look
        self.at = None          # (rerolls, area) of the page counted last
        self.dirty = False

    def take(self, d):
        """What was saved."""
        self.costs = {k: [int(c) for c in v][-self.KEEP:] for k, v in d.get("costs", {}).items()}
        self.maps = [int(m) for m in d.get("maps", [])][-self.MAPS:]
        self.goods = [int(n) for n in d.get("goods", [])][-self.MAPS:]
        self.paid = [int(r) for r in d.get("rolls", [])][-self.ROLLS:]
        self.fee = min(FEE, max(0.0, float(d.get("fee", FEE))))
        self.area = d.get("area")
        self.pages = int(d.get("pages", 3))     # one sees in a map: the rerolls at its start, and the first one

    def save(self):
        if self.path and self.dirty:
            save_json(self.path, {"costs": self.costs, "maps": self.maps, "goods": self.goods, "fee": self.fee,
                                  "rolls": self.paid, "pages": self.pages, "area": self.area,
                                  "time": round(time.time())})
        self.dirty = False

    def cost(self, name, full):
        """An original cost, as read in the game: rounded, if it comes from the discount."""
        seen = self.costs.setdefault(name, [])
        if all(abs(full - c) > 0.012 * c for c in seen):
            seen.append(int(full))
            del seen[:-self.KEEP]
            self.dirty = True

    def terms(self, off, pay):
        """What the game wants for deferring: the discount to come, and all that is to pay for it."""
        if off < 60:                        # the numbers are rounded: too small to tell
            return
        share = round(OFF * pay / off, 4)
        if share <= FEE * 1.03 and abs(share - self.fee) > 0.0015:
            self.fee = min(FEE, share)
            self.dirty = True

    def range(self, name, unique=False, back=False, dear=False):
        """(lowest, highest) cost of a favour nothing was read about on this page. back: it was deferred
        before, so it is cheaper by now; dear: one of the most valuable uniques."""
        seen = self.costs.get(name)
        if seen:
            k = self.SPREAD[min(len(seen), len(self.SPREAD)) - 1]
            lo, hi = min(seen) * (1 - k), max(seen) * (1 + k)
        elif unique:
            lo, hi = CHASE.get(name) or ((18000, CAP) if dear else UNIQUE)
        else:
            lo, hi = USUAL.get(name, ANY)
        return (round(lo * 0.3), round(hi * (1 - OFF))) if back else (round(lo), round(hi))

    def known(self, name):
        """The same for the going rate, or None if nothing was read yet."""
        return self.range(name) if self.costs.get(name) else None

    def look(self, tribute, rolls, area=None):
        """The head of the window as it is now: learns the price of a reroll and what a map brings."""
        if tribute is None:
            return
        if self.last and self.last[2] == area and rolls is not None and self.last[1] == rolls + 1:
            paid = self.last[0] - tribute
            if 0.2 * REROLL <= paid <= 1.3 * REROLL:        # a free one says nothing about the next
                self.paid = (self.paid + [paid])[-self.ROLLS:]
                self.dirty = True
        new = not self.maps or area != self.area
        if rolls is not None and (rolls >= self.pages or new and rolls + 1 != self.pages):
            self.pages = rolls + 1
            self.dirty = True
        if new:
            self.maps = (self.maps + [tribute])[-self.MAPS:]
            self.area = area
            self.dirty = True
        elif tribute > self.maps[-1]:
            self.maps[-1] = tribute
            self.dirty = True
        self.last = tribute, rolls, area

    def page(self, n):
        """So many new favours are on this page; a tooltip may cover some, so the most seen counts."""
        at = self.last and self.last[1:]
        if at is None or not n:
            return
        if at != self.at:
            self.goods, self.at, self.dirty = (self.goods + [n])[-self.MAPS:], at, True
        elif n > self.goods[-1]:
            self.goods[-1], self.dirty = n, True

    def roll(self):
        """What a reroll costs."""
        return sorted(self.paid)[(len(self.paid) - 1) // 2] if self.paid else REROLL

    def seen(self):
        """So many favours one sees in a map."""
        return self.pages * (sum(self.goods) / len(self.goods) if self.goods else 9)

    def usual(self):
        """The Tribute an ordinary map brings."""
        return sum(self.maps) / len(self.maps) if self.maps else PER_MAP

    def per_map(self):
        """What a good map brings: with a favour that was deferred one can wait for one."""
        if len(self.maps) < 3:
            return max(self.maps, default=PER_MAP)
        return sorted(self.maps)[-(len(self.maps) // 4 + 1)]


# --- both together ----------------------------------------------------------------------------------
def learn(panel, ledger, area=None):
    """Take over what the watcher read in a Ritual window (gamewatch.py)."""
    ledger.look(panel.get("tribute"), panel.get("rerolls"), area)
    for i in panel["items"]:
        name = i["names"][0]
        if "off" in i and "pay" in i:
            ledger.terms(i["off"], i["pay"])
            ledger.cost(name, round(i["off"] / OFF))
        elif i.get("cost") and not i.get("back"):
            ledger.cost(name, i["cost"])
    if not panel.get("deferring"):
        ledger.page(sum(1 for i in panel["items"] if not i.get("back")) + len(panel.get("unknown", ())))


def advise(panel, ledger, exalted, value, unique):
    """What to do with the favours of a Ritual window. panel: with prices, see pricebook.worth(); exalted:
    so many for a Divine; value(name): in Exalted or None; unique(name): is it one?

    -> (what plan() says about each of its items,
        {"have", "rolls", "fee", "from": deferring pays from so many Exalted for 1,000 Tribute on, "buy",
         "fees", "left", "roll", "guess"}; "have" and "rolls" are None if they could not be read)
    """
    goods = []
    for i in panel["items"]:
        name, back = i["names"][0], bool(i.get("back"))
        v = i["div"] * exalted
        lo, hi = ledger.range(name, unique(name), back, i["div"] >= 20)
        g = {"value": v, "low": lo, "high": hi}
        if "off" in i:                      # the discount is always the same share of the original cost
            full = round(i["off"] / OFF)
            g["full"] = full
            if back:
                g.update(low=round(full * 0.3), high=round(full * (1 - OFF)), sure=True)
            else:
                g["cost"] = full
        if i.get("cost"):
            g["cost"] = i["cost"]
            if back:                        # its original cost is somewhere above that
                a, b = ledger.range(name, unique(name))
                g.setdefault("full", round(max(i["cost"] / (1 - OFF), min((a + b) / 2, i["cost"] / 0.4))))
        goods.append(g)
    have, rolls = panel.get("tribute"), panel.get("rerolls")
    rate = going_rate(value, ledger.known)
    by = strict(max(ledger.usual(), have or 0), ledger.seen())
    # not read: as many as usual, else small things would be bought as if this were the last page
    rows, all_ = plan(goods, have, max(0, ledger.pages - 1) if rolls is None else rolls, ledger.fee, ledger.roll(),
                      ledger.per_map(), rate, by, least=1.0, bother=BOTHER * exalted)
    all_.update({"have": have, "rolls": rolls, "fee": ledger.fee, "from": floor(rate, ledger.fee, by)})
    return rows, all_

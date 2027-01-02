"""Watches the PoE 2 window for open windows with items in them and says which goods lie where.

Stash (normal, quad and special tabs), inventory, Ritual favours, War Spoils, merchants: whatever
has the game's golden title plate above a grid; and the Currency Exchange's list of goods. Is the
mouse on an item, the game's tooltip is read as well (tooltip.py): the values of a unique, and the name
of what no picture was found for. Read only, like remnantwatch.py: it copies pixels of the game's own window (from the X server; on Windows see wingrab.py), never
sends a key or a click and never touches the game's memory or files. The pictures stay in this
process.

Runs as a process of its own:
    python3 -m poe_bar.gamewatch             one JSON object per line on stdout, on every change
    {"win": [w, h], "pointed": is the mouse on an item?,
     "panels": [{"id", "kind", "tab", "box", "items": [{"names", "n", "box"}, ...],
                 "unknown": [boxes of a Ritual window's items nothing is known about]}, ...]}
    a unique whose tooltip was read also has "base", "identified", "at": 0..1 (how good its values are)
    and "rolls": [{"text", "at"}, ...]
    a Ritual window (favours.py) also has "tribute", "rerolls" and "deferring", as far as they were read; its
    items have "back" (deferred before) and, once the mouse was on them, "cost" or "off" and "pay"
    {"load": [done, of]}                     while the item pictures are prepared
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from . import favours, gamegrid, ocr, tooltip
from .pricebook import PICTURES, UNIQUES, Book, pick
from .remnantwatch import game_window, modest

IDLE, ACTIVE = 0.35, 0.25      # seconds between two looks: nothing open / a window open
QUICK = 0.07                   # in between only the title plates are looked at: is it still open?
UPPER = 0.45                   # title plates are in this upper part of the window
# goods of these groups lie in stacks: there is always a number on them. If it cannot be read
# (a tooltip covers it), nothing is said about the stack
STACKS = ("Currency", "Essences", "Abyss", "SoulCores", "Idols", "Runes", "Ritual", "Expedition", "Delirium",
          "Breach", "Verisium")
GEMS = ("LineageSupportGems", "UncutGems")     # the gems with a price, read in the stash's Gems tab
MID_INVENTORY = 0.62           # the inventory stands at the right side of the window
KEEP = 20 * 60                 # so long the watcher remembers what a tooltip said
ENOUGH = 0.7                   # so many of a unique's values have to be read to say how good it is
TRIES = 3                      # a tooltip fades in: read so often at most
SAME = 0.90                    # so much alike: still the item whose tooltip was read
CLOSED = 4                      # a window not seen for so many seconds was closed: its head is read anew
AGAIN = 0.4                    # seconds until a window without anything to read is tried again
COSTS = ("cost", "off", "pay")  # what a favour's tooltip says about Tribute, see favours.cost()


def kind_of(g, plate, img_h, img_w):
    """What window a grid belongs to, from its shape and its place below the title plate."""
    u = img_h / gamegrid.CELLS
    down = (g.y - plate[1]) / u
    if g.cols > 12:
        return "stash"
    if g.rows <= 5:
        return "inventory" if (plate[0] + plate[2]) / 2 > img_w * MID_INVENTORY else "other"
    if g.rows == 10:
        return "ritual"
    if g.rows == 11 or g.rows == 12 and 1.47 < down < 1.61:      # a merchant, another player's shop
        return "vendor"
    if abs(down - 1.297) < 0.12:
        return "stash"
    if 1.85 < down < 2.24:
        return "merchant"
    return "other"


def near(p, q):
    """Do two title plates stand at the same place?"""
    return abs(p[0] + p[2] - q[0] - q[2]) < 40 and abs(p[1] - q[1]) < 20


def inside(p, q):
    """Does the middle of box p lie in box q?"""
    x, y = (p[0] + p[2]) / 2, (p[1] + p[3]) / 2
    return q[0] < x < q[2] and q[1] < y < q[3]


def cut(img, box):
    return img[box[1]:box[3], box[0]:box[2]].copy()


class Watch:
    def __init__(self, book=None, say=None):
        self.book = book or Book()
        self.say = say or (lambda o: None)
        self.reader = None
        self.goods = {}             # key of a picture -> {"names", "group"}
        self.pictures = None        # when the folder of pictures changed last
        self.open = []              # panels of the last look: [{"plate", "grid", "tab"}]
        self.counts = {}            # (panel, cell) -> (key, count): for numbers under a tooltip
        self.nothing = []           # windows without anything to read: [{"plate", "pixels", "time"}]
        self.told = {}              # panel -> {cells: what the tooltip of the item there said}
        self.layout = {}            # panel -> {(cells, names)}: is it still the same content?
        self.unknown = {}           # panel -> boxes of unknown items, seen without a tooltip
        self.pointing, self.tries, self.job = None, 0, None
        self.heads = {}             # Ritual window -> what its head says: {"tribute", "rerolls", "mode", ...}
        self.head_job = None
        self.back = {}              # panel -> cells of the favours that were deferred before
        self.pool = ThreadPoolExecutor(1) if ocr.program() else None
        self.load()

    # --- the pictures -------------------------------------------------------------------------------
    def load(self):
        """Take over new prices and pictures. -> is there anything to compare with?"""
        try:
            pictures = os.stat(PICTURES).st_mtime_ns
        except OSError:
            pictures = None
        changed = self.book.reload()
        if self.reader is not None and not changed and pictures == self.pictures:
            return True
        self.pictures = pictures
        goods = self.book.goods()
        if not goods:
            self.reader = None
            return False
        group = {g["name"]: g["group"] for g in self.book.data.get("goods", [])}
        self.goods = {g["key"]: {"names": g["names"], "group": group.get(g["names"][0], "")} for g in goods}
        self.group = group
        if self.reader is None or {g["key"] for g in goods} != {g["key"] for g in self.reader.goods}:
            known = self.reader.known if self.reader else {}
            self.reader = gamegrid.Reader(goods)
            self.reader.known = known
        else:
            self.reader.by_name = {n: g["key"] for g in goods for n in g["names"]}
        self.reader.gem_keys = {k for k, g in self.goods.items() if g["group"] in GEMS}
        return True

    # --- one look -------------------------------------------------------------------------------------
    def look(self, img, plates=None):
        """The open windows in a picture of the whole game window."""
        H, W = img.shape[:2]
        plates = gamegrid.plates(img) if plates is None else plates
        panels = [p for p in (self.panel(img, plate) for plate in plates) if p is not None]
        # a tooltip may cover the title plate of a window that is still open
        for old in self.open:
            if old["plate"] is None or any(near(old["plate"], q) for q in plates):
                continue
            if old["grid"] is not None and gamegrid.stands(img, old["grid"]) <= 0:
                continue
            p = self.panel(img, old["plate"], old) if old["plate"] else None
            if p is not None:
                panels.append(p)
        # a golden tab below the title may pass for a second title plate: the upper one counts
        panels.sort(key=lambda p: p["plate"][1])
        panels = [p for i, p in enumerate(panels) if not any(inside(p["box"], q["box"]) for q in panels[:i])]
        if panels and all(p["kind"] == "inventory" for p in panels):
            p = self.exchange(img)          # its list has another title; the inventory is open beside it
            if p is not None:
                panels.append(p)
        self.open = panels
        ids = {p["id"] for p in panels}
        self.counts = {k: v for k, v in self.counts.items() if k[0] in ids}
        for p in panels:
            if p["kind"] == "ritual":
                self.head(img, p)
        self.tooltip(img, panels)
        return {"win": [W, H], "pointed": any(p["pointed"] for p in panels),
                "panels": [self.public(p, img) for p in panels]}

    def panel(self, img, plate, old=None):
        """{"id", "kind", "tab", "plate", "grid", "box", "items"} of the window below a plate, or None."""
        H, W = img.shape[:2]
        r = self.reader
        for p in self.open:                 # nothing in it has changed since the last look?
            if p["plate"] and near(p["plate"], plate) and np.array_equal(cut(img, p["box"]), p["pixels"]) and \
                    not (p["kind"] == "other" and p["grid"].rows == 10 and favours.is_head(img, p["grid"])):
                return p
        # many windows have such a title plate but no items: do not search them over and over
        u, mid = H / gamegrid.CELLS, (plate[0] + plate[2]) / 2
        below = img[plate[3]:round(plate[3] + 12 * u):9, max(0, round(mid - 6 * u)):round(mid + 6 * u):9].copy()
        for n in self.nothing:
            if near(n["plate"], plate) and (time.time() - n["time"] < AGAIN or np.array_equal(n["pixels"], below)):
                return None
        g = old["grid"] if old else r.place(img, plate)
        # the same window keeps its name, even if its title plate is seen a pixel further left
        at = next((p["at"] for p in self.open if p["plate"] and near(p["plate"], plate)), None)
        at = pid = at or f"{round((plate[0] + plate[2]) / 2 / W * 40)}-{round(plate[1] / H * 40)}"
        if g is not None:
            pid += f"-{g.cols}x{g.rows}"
            box = list(g.box(0, 0, g.cols, g.rows))
            items = self.name(pid, r.grid(img, g))
            kind = kind_of(g, plate, H, W)
            if kind == "ritual" and not favours.is_head(img, g) and \
                    not any(p["at"] == at and p["kind"] == "ritual" for p in self.open):
                kind = "other"              # as many rows, but neither Tribute nor dice above them
            p = {"id": pid, "at": at, "kind": kind, "tab": None, "plate": plate, "grid": g,
                 "box": box, "pixels": cut(img, box), "items": items, "pointed": r.pointed, "under": r.under,
                 "left": r.left}
            if not r.pointed:
                self.settle(p, img)
            return p
        tab, found = r.slots(img, plate)
        if tab is None:
            gems, found = r.gems(img, plate)
            if gems is not None:
                box = list(gems.box(0, 0, gems.cols, gems.rows))
                return {"id": pid + "-gems", "at": at, "kind": "stash", "tab": "gems", "plate": plate, "grid": None,
                        "box": box, "pixels": cut(img, box), "items": self.name(pid + "-gems", found),
                        "pointed": r.pointed}
        self.nothing = [n for n in self.nothing if not near(n["plate"], plate)][-5:]
        if tab is None:
            self.nothing.append({"plate": plate, "pixels": below, "time": time.time()})
            return None
        pid += "-" + tab
        k = H / r.tab_height
        dx, dy = (plate[0] + plate[2]) / 2 - gamegrid.STASH[0] * k, plate[1] - gamegrid.STASH[1] * k
        box = [max(0, round(20 * k + dx)), round(158 * k + dy), round(868 * k + dx), min(H, round(1010 * k + dy))]
        return {"id": pid, "at": at, "kind": "stash", "tab": tab, "plate": plate, "grid": None, "box": box,
                "pixels": cut(img, box), "items": self.name(pid, found), "pointed": r.pointed}

    def exchange(self, img):
        """The Currency Exchange's open list as a panel, or None."""
        found = self.reader.exchange(img)
        if not found:
            return None
        b = np.array([i["box"] for i in found])
        return {"id": "exchange", "kind": "exchange", "tab": None, "plate": None, "grid": None, "pointed": False,
                "box": [int(b[:, 0].min()), int(b[:, 1].min()), int(b[:, 2].max()), int(b[:, 3].max())],
                "items": self.name("exchange", found)}

    def name(self, pid, found):
        """[{"names", "n", "box"}]: what is certain about the items found."""
        out = []
        for i in found:
            if "name" in i:
                names, group = [i["name"]], self.group.get(i["name"], "")
            else:
                g = self.goods.get(i["key"])
                if g is None:
                    continue
                names, group = pick(g["names"], i["tier"]), g["group"]
            if not names:
                continue
            at, n = (pid, tuple(i["box"][:2])), i["count"]
            if n is None and group in STACKS and pid != "exchange":
                last = self.counts.get(at)
                if last is None or last[0] != names:
                    continue
                n = last[1]
            elif n is not None:
                self.counts[at] = (names, n)
            # the Currency Exchange lists goods one does not have, too: without a number
            n = n or (0 if pid == "exchange" else 1)
            out.append({"names": names, "n": n, "box": [int(v) for v in i["box"]], "cell": i.get("cell")})
        return out

    # --- the head of a Ritual window ------------------------------------------------------------------
    def head(self, img, p):
        """The Tribute in hand, the rerolls left, and whether one is deferring: while all of it is in plain
        sight. After a reroll the Tribute runs to its new value: both change only together, when it stands
        still. So one can see what a reroll costs."""
        h = self.heads.get(p["at"])
        if h is None or time.time() - h["seen"] > CLOSED:       # another map: its Tribute is another one
            h = self.heads[p["at"]] = {}
        h["seen"] = time.time()
        if self.head_job is not None and self.head_job[3].done():
            of, was, dice, job = self.head_job
            self.head_job = None
            of.update(read=was, tribute=None if job.exception() else job.result())
            if dice is not None:
                of["rerolls"] = dice
        g = p["grid"]
        mode = favours.mode(img, g)
        if p["pointed"] or mode is None or not favours.is_head(img, g):
            return
        h["mode"] = mode
        dice = favours.rerolls(img, g, self.reader.labels)
        bar = favours.part(img, g, favours.BAR)
        now = favours.written(bar)
        still = h.get("last") is not None and np.array_equal(now, h["last"]) and dice == h["dice"]
        h["last"], h["dice"] = now, dice
        if not still:
            return
        if h.get("read") is not None and np.array_equal(now, h["read"]):
            if dice is not None:            # it was free
                h["rerolls"] = dice
        elif self.head_job is None and self.pool is not None:
            self.head_job = h, now, dice, self.pool.submit(favours.tribute, bar.copy(), g.u)

    # --- what the tooltips say ------------------------------------------------------------------------
    def settle(self, p, img):
        """A panel in plain sight, without a tooltip: is it still what it was, and what is unknown in it?"""
        pid = p["id"]
        now = {(i["cell"], tuple(i["names"])) for i in p["items"]}
        old = self.layout.get(pid, now)
        if len(now & old) < 0.5 * len(old):     # another tab, a new offer: what was read is about others
            self.told.pop(pid, None)
        less = now < old and len(now) > 0.5 * len(old)      # something was taken, or something covers a part
        if not less:
            self.layout[pid] = now
        before, self.unknown[pid] = self.unknown.get(pid, ()), []
        if p["kind"] != "ritual":
            return
        g = p["grid"]
        # while one defers, the chosen ones have such a frame as well: then what was seen before counts
        if favours.mode(img, g) != "defer":
            back = {i["cell"] for i in p["items"] if favours.frame(img, i["box"], g.u) == "back"}
            self.back[pid] = back | self.back.get(pid, set()) if less else back
        # a window of something else may look like a Ritual: there nothing is known about anything
        if len(p["items"]) >= max(2, 0.06 * len(p["left"])):
            self.unknown[pid] = [b for b in blocks(p["left"]) if (b in before or not less) and
                                 favours.frame(img, g.box(*b), g.u) != "off"]

    def tooltip(self, img, panels):
        """Is the mouse on a unique or on something unknown? Then read the tooltip, in the background."""
        if self.job is not None:
            at, was, look, job = self.job
            if not job.done():
                return
            self.job = None
            said = None if job.exception() else job.result()
            if said is not None:
                known = self.told.setdefault(at[0], {})
                old = known.get(at[1])
                if old is not None and old["was"] == was:
                    if len(said.get("rolls", ())) < len(old.get("rolls", ())):
                        said = dict(old, **{k: said[k] for k in COSTS if k in said})
                    else:                   # the cost is read in one mode of the window, the fee in the other
                        said = dict({k: old[k] for k in COSTS if k in old}, **said)
                known[at[1]] = dict(said, was=was, look=look, time=time.time())
        p = next((p for p in panels if p.get("under")), None)
        at = p and (p["id"], p["under"])
        if at != self.pointing:             # only when the mouse stays: the tooltip has to be there
            self.pointing, self.tries = at, 0
            return
        if at is None or self.pool is None or self.tries >= TRIES:
            return
        item = next((i for i in p["items"] if i["cell"] == at[1]), None)
        unique = item is not None and self.group.get(item["names"][0]) in UNIQUES
        # in a Ritual window every tooltip counts: it says what the favour costs, or what deferring it takes
        cost = None if p["kind"] != "ritual" else \
            "off" if self.heads.get(p["at"], {}).get("mode") == "defer" else "cost"
        if item is not None and not unique and cost is None:
            return
        said = self.told.get(at[0], {}).get(at[1])
        if said is not None and not said.get("more") and (cost is None or cost in said):
            return
        self.tries += 1
        names = item["names"] if item else None
        box = p["grid"].box(*at[1])
        self.job = at, names, face(img, box), self.pool.submit(
            self.read, img.copy(), names, (box[0] + box[2]) / 2, cost is not None, item is None or unique)

    def read(self, img, names, mid, cost=False, unique=True):
        """What the tooltip in the picture says about an item. names: known from its picture, or None;
        mid: its middle. With Shift the game shows what the character wears beside it, that is not it.
        cost: a favour, there is a cost at the end; unique: can it be one?"""
        goods = [g for g in self.book.data.get("goods", []) if g["group"] in UNIQUES]
        for bar in sorted(tooltip.find(img), key=lambda b: max(b[0] - mid, mid - b[2], 0)) if unique else ():
            r = tooltip.read(img, bar)
            name, base = tooltip.who(r["title"], goods)
            if name is None and base is None:
                continue
            if names is not None and name not in names and \
                    (name is not None or not any(g["base"] == base for g in goods if g["name"] in names)):
                continue
            if name is not None:
                names = [name]
            elif names is None:             # not identified: it can be any unique of this base
                names = sorted({g["name"] for g in goods if g["base"] == base})
            out = {"names": names, "identified": r["identified"] and name is not None, "rolls": []}
            if base is not None:
                out["base"] = base
            if out["identified"]:
                mods = self.book.mods(names, base)
                out["rolls"] = tooltip.rolls(r["mods"], mods)
                out["more"] = len(out["rolls"]) < len(mods)
                out["part"] = len(out["rolls"]) < ENOUGH * self.book.sure(names, base)
            return dict(out, **(cost and favours.cost(img, bar) or {}))
        if names is None or not unique:
            plain = names or [g["name"] for g in self.book.data.get("goods", []) if g["group"] not in UNIQUES]
            for bar in tooltip.plain(img)[:4]:
                name = tooltip.plain_name(img, bar, plain)
                if name is not None:
                    return dict({"names": names or [name]}, **(cost and favours.cost(img, bar) or {}))
        return None

    def public(self, p, img):
        """The panel for the outside, with what the tooltips of its items said."""
        out = {k: p[k] for k in ("id", "kind", "tab", "box")}
        ritual = p["kind"] == "ritual"
        if ritual:
            h = self.heads.get(p["at"], {})
            out.update({k: h[k] for k in ("tribute", "rerolls") if h.get(k) is not None},
                       deferring=h.get("mode") == "defer")
            if h.get("tribute") is None and (self.pool is None or h.get("read") is not None):
                out["blind"] = True         # it was looked at, but it cannot be read
        known, back = self.told.get(p["id"], {}), self.back.get(p["id"], ())
        for cells in [c for c, t in known.items() if time.time() - t["time"] > KEEP]:
            del known[cells]
        items, seen = [], set()
        for i in p["items"]:
            said = known.get(i.get("cell"))
            if ritual and i["cell"] in back:
                i = dict(i, back=True)
            i = {k: v for k, v in i.items() if k != "cell"}
            if said is not None and said["was"] == i["names"]:
                i.update(told(said))
            items.append(i)
        left = set(p.get("left", ()))
        for cells, said in known.items():
            c, r, w, h = cells
            block = {(c + x, r + y) for x in range(w) for y in range(h)}
            if said["was"] is None and block <= left and alike(said["look"], face(img, p["grid"].box(*cells))):
                seen |= block
                items.append(dict({"n": 1, "box": [int(v) for v in p["grid"].box(*cells)]}, **told(said)))
        out["items"] = items
        out["unknown"] = [[int(v) for v in p["grid"].box(*b)] for b in self.unknown.get(p["id"], ())
                          if not seen & {(b[0] + x, b[1] + y) for x in range(b[2]) for y in range(b[3])}] \
            if p["grid"] is not None else []
        return out


def told(said):
    """The part of a tooltip's content that goes to the outside."""
    out = {k: said[k] for k in ("names", "base", "identified") + COSTS if k in said}
    if said.get("rolls") and not said.get("part"):
        out.update(rolls=said["rolls"], at=tooltip.quality(said["rolls"]))
    return out


def face(img, box):
    """A small grey picture of an item, to know it again: also on the green ground under the mouse."""
    pic = Image.fromarray(cut(img, box)).convert("L")
    return np.asarray(pic.resize((16, 24), Image.BOX)).astype(np.float32)


def alike(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6)) >= SAME


def blocks(cells):
    """(column, row, width, height) around each group of cells that touch each other; if that cannot be
    one item, every cell on its own."""
    todo, out = set(cells), []
    while todo:
        group, edge = set(), [todo.pop()]
        while edge:
            c, r = edge.pop()
            group.add((c, r))
            for n in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                if n in todo:
                    todo.remove(n)
                    edge.append(n)
        cs, rs = [c for c, _ in group], [r for _, r in group]
        w, h = max(cs) - min(cs) + 1, max(rs) - min(rs) + 1
        out += [(min(cs), min(rs), w, h)] if w <= 2 and h <= 4 and w * h == len(group) else \
            [(c, r, 1, 1) for c, r in group]
    return sorted(out)


def closed(game, panels):
    """Did one of the open windows go away? A look at a few pixels of their title plates."""
    for p in panels:
        if p["plate"] is None:
            continue
        x0, y0, x1, y1 = p["plate"]
        now = game.piece(x0, y0, x1 - x0, y1 - y0)
        if now is None:
            return True
        old = p.get("face")
        if old is None or old.shape != now.shape:
            p["face"] = now
        elif np.abs(old.astype(np.int16) - now).mean() > 12:
            return True
    return False


def main():
    modest()
    last = None

    def say(o):
        nonlocal last
        if o != last:
            last = o
            print(json.dumps(o, ensure_ascii=False), flush=True)

    game, watch = game_window(say), Watch(say=say)
    checked = time.time()
    while True:
        t = time.time()
        if t - checked > (5 if watch.reader is None else 20) and not watch.open:
            checked = t
            watch.load()
        shot = plates = None
        if watch.reader is not None:
            if watch.open:
                shot = game.grab()
            else:                           # most of the time nothing is open: a look at the upper part does
                upper = game.grab(down=UPPER)
                plates = gamegrid.plates(upper[0], upper[2]) if upper else []
                shot = game.grab() if plates else None
        now = watch.look(shot[0]) if shot is not None else {"panels": []}
        if shot is None:
            watch.open = []
        say(now if now["panels"] else {"win": None, "panels": []})
        for p in watch.open:
            p.pop("face", None)             # the plates as they look now, also under a tooltip
        end = t + (ACTIVE if watch.open else IDLE)
        time.sleep(0.03)
        while time.time() < end:
            if watch.open and closed(game, watch.open):
                break
            time.sleep(max(0.01, min(QUICK if watch.open else IDLE, end - time.time())))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        sys.exit(0)

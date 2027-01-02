"""PoE 2: what the things in the open windows are worth, shown right there.

gamewatch.py says which goods lie where in the stash, the inventory, Ritual, War Spoils and at the
merchants; here they get their price. A unique also gets a badge with how good its values are, as
soon as the mouse was on it once: only then the game shows them. In a Ritual window the favours are
marked: which to defer, which to buy (ritualplan.py). Windows, placed over the game by
kwin/poe-layout.js (on Windows by winover.py):
  "PoE Bar Prices N @X,Y"    a tag on every item, one window per open window of the game. They take
                             no click and no keyboard: the game below stays usable as before
  "PoE Bar Panel @X,Y"       a card in the free space beside them: the sum, the most valuable things
                             and buttons. The keyboard stays with the game
  "PoE Bar Switch"           a small button at the experience bar: starts and stops the price check,
                             here and beside a remnant's list (expeditionview.py)
"""
import os
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402

from . import ritualplan  # noqa: E402
from .config import CACHE_DIR  # noqa: E402
from .economy import wiki_url  # noqa: E402
from .i18n import T  # noqa: E402
from .overlay import TagWindow, Watcher, all_input, game_scale, layout, missing, no_input, rounded  # noqa: E402
from .pricebook import UNIQUES, Book, tag_text, worth  # noqa: E402

TAGS, CARD, SWITCH = "PoE Bar Prices", "PoE Bar Panel", "PoE Bar Switch"  # titles the KWin script knows: not translated
WINDOWS = 3                     # so many windows of the game can have tags at the same time
RETRY = 60                      # seconds until prices are asked for again after an error
STEPS = (0, 1, 5, 20, 100)      # "show from": Exalted per stack
ROWS = 6                        # goods named on the card
WIDTH = 318                     # of the card, at a game window 1280 pixels high
CARD_Y = 190                    # its upper edge there: below the area's name, level and league

CHOICE = ("ritual", "vendor")   # windows to choose from: every price counts, the best thing stands out
BACK = 350                      # ms until the card returns when the mouse left an item
MOVED = 20                      # percent in seven days from which on the card shows a trend

KINDS = {"inventory": "Inventory", "stash": "Stash", "merchant": "Your shop", "vendor": "Merchant",
         "ritual": "Ritual", "exchange": "Currency Exchange", "other": "Items"}
STASH_TABS = {"currency": "Currency", "essence": "Essences", "delirium": "Delirium", "breach": "Breach",
              "ritual": "Ritual", "abyss": "Abyss", "expedition": "Expedition", "fragment": "Fragments",
              "runes": "Runes", "runes2": "Runes 2", "soulcores": "Soul Cores", "idols": "Idols",
              "augment5": "Augments", "gems": "Gems"}

CSS = """
window.pricetags, window.pricetags.background { background-color: transparent; box-shadow: none; }
window.pricecard, window.pricecard.background { background-color: transparent; box-shadow: none; }
.pc-box { background-color: rgba(20,21,24,0.94); border: 1px solid #3b3f46; border-radius: 7px; padding: 9px 11px; }
.pc-box label, .pc-pill label { font-family: "Noto Sans", "Segoe UI", sans-serif; }
.pc-kind { font-size: 13px; color: #aeb3ba; }
.pc-sum { font-size: 16px; font-weight: 700; color: #ff9c3a; font-feature-settings: "tnum"; }
.pc-sum.low { color: #c9ced5; }
.pc-line { min-height: 1px; background-color: #34373d; margin: 6px 0; }
.pc-row { padding: 2px 6px; border-radius: 4px; background: none; border: none; box-shadow: none; min-height: 0;
          outline: none; }
.pc-row:hover { background-color: rgba(255,136,20,0.18); }
.pc-name { font-size: 13px; color: #c9ced5; font-weight: 400; }
.pc-price { font-size: 13px; font-weight: 700; color: #c9ced5; font-feature-settings: "tnum"; }
.pc-up { font-size: 11px; color: #ff9c3a; }
.pc-down { font-size: 11px; color: #8b9098; }
.pc-row.mid .pc-price { color: #ffa64d; }
.pc-row.top .pc-name { color: #ffffff; }
.pc-row.top .pc-price { color: #17181b; background-color: #f1f2f4; border-radius: 3px; padding: 0 5px; }
.pc-row.rich .pc-name, .pc-row.crown .pc-name { color: #ffffff; font-weight: 700; }
.pc-row.rich .pc-price { color: #140d05; background-color: #ff8814; border-radius: 3px; padding: 0 5px; }
.pc-row.crown .pc-price { color: #ffffff; background-color: #db120d; border-radius: 3px; padding: 0 5px; }
.pc-do { font-size: 10.5px; font-weight: 700; border-radius: 3px; padding: 0 4px; color: #ffffff; }
.pc-do.defer { background-color: #2169e0; }
.pc-do.buy { background-color: #1a8f45; }
.pc-do.look { background-color: #26282d; color: #99c4ff; }
.pc-do.skip { background-color: #26282d; color: #f2807a; }
.pc-plan { font-size: 12.5px; color: #c9ced5; }
.pc-next { font-size: 12.5px; font-weight: 700; color: #ffffff; }
.pc-note { font-size: 11.5px; color: #7e838b; }
.pc-note.warn { color: #e0a06a; }
.pc-btn { font-size: 12.5px; color: #d5d9de; padding: 2px 8px; min-height: 0; min-width: 0; border-radius: 4px;
          background: #26282d; border: 1px solid #3b3f46; box-shadow: none; text-shadow: none; outline: none; }
.pc-btn:hover { background: #34373d; color: #ffffff; }
.pc-btn.on { border-color: #ff8814; color: #ffb36b; }
.pc-pill { background-color: rgba(20,21,24,0.92); border: 1px solid #3b3f46; border-radius: 12px; padding: 3px 12px;
           box-shadow: none; min-height: 0; outline: none; }
.pc-pill:hover { border-color: #ff8814; }
.pc-switch { background: rgba(20,21,24,0.88); border: 1px solid #3b3f46; border-radius: 4px; padding: 2px 9px;
             box-shadow: none; text-shadow: none; min-height: 0; min-width: 0; outline: none; }
.pc-switch label { font-family: "Noto Sans", "Segoe UI", sans-serif; font-size: 13px; color: #8b9098; }
.pc-switch.on label { color: #ffb36b; }
.pc-switch:hover { border-color: #ff8814; }
"""

# (background, letters, edge) of a tag by what the stack is worth; the look of the item filter:
# graphite, orange letters from 10 Exalted, white from one Divine, filled orange from 10 and red from 50
RICH, CROWN = 10, 50            # Divine; from here on the whole item gets a frame too
LOOKS = {"crown": ((0.86, 0.07, 0.05, 1.0), (1.0, 1.0, 1.0), (1.0, 0.80, 0.35)),
         "rich": ((1.0, 0.53, 0.08, 1.0), (0.08, 0.05, 0.02), (1.0, 0.86, 0.62)),
         "top": ((0.95, 0.95, 0.96, 0.97), (0.08, 0.09, 0.10), None),
         "mid": ((0.08, 0.085, 0.095, 0.92), (1.0, 0.65, 0.30), None),
         "low": ((0.08, 0.085, 0.095, 0.86), (0.86, 0.88, 0.90), None),
         "bit": ((0.08, 0.085, 0.095, 0.70), (0.58, 0.60, 0.63), None)}
BEST = (1.0, 0.53, 0.08)        # edge around the tag of the best thing in a window
FRAMES = {"rich": ((1.0, 0.53, 0.08), 1.0), "crown": ((1.0, 0.16, 0.10), 1.5)}     # colour, strength
LARGER = {"rich": 1.12, "crown": 1.25}
CALM = {"currency"}             # stash tabs where dear things are the rule: no price, only a fine frame
LINES = ((100, (0.86, 0.27, 0.22)), (10, (0.88, 0.52, 0.18)), (1, (0.36, 0.68, 0.40)))     # from so many Divine on


def line(div):
    """The colour of that fine frame, or None."""
    return next((colour for least, colour in LINES if div >= least), None)


def step(div, exalted):
    """Which of the looks above something worth so many Divine gets."""
    ex = div * (exalted or 0)
    return "crown" if div >= CROWN else "rich" if div >= RICH else "top" if div >= 1 else \
        "mid" if ex >= 10 else "low" if ex >= 1 else "bit"


# the badge over the price of a unique: how good its values are, from the least (0) to the most (1)
FINE, GREAT = 0.75, 0.90        # from here on it can be worth more than others of its name
BADGES = {"great": LOOKS["rich"], "fine": LOOKS["mid"], "poor": LOOKS["bit"], "ask": LOOKS["bit"]}


# what to do with a favour, at the upper right of its picture: (letters, background)
DOING = {"defer": ((1.0, 1.0, 1.0), (0.13, 0.41, 0.88, 0.97)), "buy": ((1.0, 1.0, 1.0), (0.10, 0.56, 0.27, 0.97)),
         "look": ((0.60, 0.77, 1.0), (0.08, 0.085, 0.095, 0.94)), "skip": ((0.95, 0.50, 0.45), (0.08, 0.085, 0.095, 0.88))}
FIRST = {"defer": 0, "buy": 1, "look": 2}       # their order on the card


def doing(what):
    """The word for it."""
    return {"defer": T("DEFER"), "buy": T("BUY"), "look": "?", "skip": "✕"}[what]


def asked(item):
    """Is the answer worth showing? Nobody asks whether to defer something worth nothing."""
    return item.get("do") in FIRST or item.get("do") == "skip" and item["div"] >= ritualplan.BOTHER * item.get("n", 1)


def number(n):
    """20701 -> "20,701", in German "20.701"."""
    return f"{n:,}".replace(",", T("thousands,")[-1])


def badge(item, ask=False):
    """(text, look) of the badge on an item, or None. ask: also when its values were not read yet."""
    at = item.get("at")
    if at is None:
        return ("% ?", "ask") if ask and item.get("vary") and "identified" not in item else None
    text = f"{at * 100:.0f} %"
    return ("★ " + text, "great" if at >= GREAT else "fine") if at >= FINE else (text, "poor")


class PanelView:
    def __init__(self, app):
        self.app = app
        self.book = Book(app.economy)
        self.watcher = Watcher("gamewatch", self.on_message, lambda: self.on_message(None), app.over)
        self.tags, self.card, self.switch = [], None, None
        self.holds = [None] * WINDOWS   # which kind of window each of the tag windows belongs to
        self.now = None             # the last message of the watcher with an open window
        self.panels = []            # the same with prices: see pricebook.worth()
        self.tab_sums = {}          # special stash tab -> Divine, as seen last
        self.before = None          # the inventory's worth when the map was entered
        self.busy, self.error, self.next_try = False, None, 0
        self.progress = None        # pictures loaded: (done, of)
        self.missing = None
        self.copied = None
        self.css_done = False
        self.ledger = None          # what was read about Tribute, see ritualplan.py

    # --- when to watch -------------------------------------------------------------------------
    def supported(self):
        """None if prices in the game's windows can be shown here, else what is missing."""
        if self.missing is None:
            self.missing = missing(self.app) or ""
        return self.missing or None

    def on(self):
        """The price check as a whole: the remnant's list (expeditionview.py) follows it too."""
        return bool(self.app.config.get("item_prices", True))

    def wanted(self):
        app = self.app
        if app.detected != "poe2" or not self.on() or self.supported():
            return False
        return not app.demo or bool(os.environ.get("POEBAR_DEMO_PID"))

    def update(self):
        """Called every second while a game runs and whenever the bar's state changes."""
        if self.watcher.update(self.wanted()):
            self.open_windows()
            if not self.book.data or self.book.missing():
                self.load()         # the first time: ready before the first window opens
        self.update_switch()

    def switch_wanted(self):
        """The button over the game: also while the price check is off, it is the way back."""
        app = self.app
        return (app.detected == "poe2" and bool(app.config.get("price_switch", True)) and not self.supported()
                and (not app.demo or bool(os.environ.get("POEBAR_DEMO_PID"))))

    def update_switch(self):
        if self.switch_wanted():
            if self.switch is None:
                self.load_css()
                self.switch = Switch(self.app)
            self.switch.show(self.on())
        elif self.switch is not None:
            self.switch.hide()

    def toggle(self):
        """The price check on or off: from the button over the game, the bar, the tray or the hotkey."""
        self.app.config["item_prices"] = not self.on()
        self.app.save_config()
        self.watcher.next_start = 0
        self.update()

    def stop(self, wait=False):
        self.watcher.stop(wait)

    # --- prices and pictures ---------------------------------------------------------------------
    def load(self, force=False):
        if self.busy or (not force and time.time() < self.next_try):
            return
        self.busy = True

        def tell(done, of):
            self.progress = (done, of)
            if done % 25 == 0 or done == of:
                GLib.idle_add(lambda: (self.fill_note(), False)[1])

        def work():
            err = None
            try:
                if force or self.book.stale():
                    self.book.fetch()
                if self.book.load_pictures(tell):
                    err = RuntimeError(T("some pictures did not load"))
            except Exception as e:
                err = e
            GLib.idle_add(self.loaded, err)
        threading.Thread(target=work, daemon=True).start()
        self.fill_note()

    def loaded(self, err):
        self.busy, self.error, self.progress = False, err, None
        self.next_try = time.time() + (RETRY if err else 0)
        self.refresh()
        return False

    # --- what is open ------------------------------------------------------------------------------
    def on_message(self, msg):
        self.now = msg if msg and msg.get("panels") else None
        if self.now is not None and self.book.stale():
            self.load()
        self.refresh()

    def in_map(self):
        area = getattr(self.app.runlog, "area", None)
        return area is not None and area[2] not in ("town", "hideout")

    def refresh(self):
        """Prices for what is open, then tags and card."""
        off = self.app.config.get("item_prices_not", [])
        self.panels = worth(self.book, self.now["panels"]) if self.now else []
        for p in self.panels:
            p["hidden"] = p["kind"] in off
            if p["tab"]:
                self.tab_sums[p["tab"]] = p["sum"]
            if p["kind"] == "inventory" and not self.in_map():
                self.before = p["sum"]
            # a mark that changes once the Tribute is known would mislead: wait the half second
            if p["kind"] == "ritual" and self.advising() and self.book.exalted and ("tribute" in p or p.get("blind")):
                self.advise(p)
        self.show_tags()
        self.show_card()

    def advising(self):
        """Is the advice wanted: what to defer in a Ritual?"""
        return bool(self.app.config.get("ritual_plan", True))

    def advise(self, p):
        """Every favour of a Ritual window gets "do" and "plan", the panel "plan": see ritualplan.py."""
        if self.ledger is None:
            self.ledger = ritualplan.Ledger(os.path.join(CACHE_DIR, "tribute.json"))
        run = getattr(self.app.runlog, "run", None)
        ritualplan.learn(p, self.ledger, f"{run.code}-{run.seed}" if run else None)
        self.ledger.save()
        ex = self.book.exalted

        def value(name):
            v = self.book.price([name])
            return v and v["div"] * ex

        def unique(name):
            return any(g["group"] in UNIQUES for g in self.book.by_name.get(name, ()))
        rows, p["plan"] = ritualplan.advise(p, self.ledger, ex, value, unique)
        for i, r in zip(p["items"], rows):
            i.update(do=r["do"], plan=r)

    def least(self):
        v = self.app.config.get("item_prices_from", 1)
        return v if isinstance(v, (int, float)) else 1

    # --- the windows -----------------------------------------------------------------------------------
    def open_windows(self):
        if self.tags:
            return
        self.load_css()
        self.tags = [TagWindow(self.app, f"{TAGS} {i + 1}", "pricetags") for i in range(WINDOWS)]
        self.card = Card(self)

    def load_css(self):
        if self.css_done:
            return
        self.css_done = True
        prov = Gtk.CssProvider()
        prov.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

    def scale(self):
        """Logical pixels of the screen for one pixel of the game window."""
        return game_scale(self.app, self.now["win"][0])

    def is_best(self, item, panel):
        """Is it the one thing in this window that stands out?"""
        return item is panel.get("best") and (item["div"] * (self.book.exalted or 0) >= 5 or
                                              panel["kind"] in CHOICE and len(panel["items"]) > 1)

    def show_tags(self):
        # a window of the game keeps its window with tags: else they would jump when another one opens
        shown = {}
        for p in self.panels:
            if not p["hidden"]:
                shown[p["kind"] if p["kind"] not in shown else p["id"]] = p
        self.holds = [kind if kind in shown else None for kind in self.holds]
        for kind in shown:
            if kind not in self.holds and None in self.holds:
                self.holds[self.holds.index(None)] = kind
        for win, kind in zip(self.tags, self.holds):
            p = shown.get(kind)
            tags = self.panel_tags(p) if p else []
            if not tags:
                win.clear()
                continue
            k = self.scale()
            x0, y0, x1, y1 = p["box"]
            win.show(round(x0 * k), round(y0 * k), round((x1 - x0) * k), round((y1 - y0) * k),
                     lambda cr, _w, _h, tags=tags: self.paint(cr, tags))

    def panel_tags(self, p):
        """[(x, y, width and height of the cell, text, unit, look, in a list?, badge, the best?, what to do,
        colour of the fine frame that stands for all of this or None)] relative to the panel."""
        k, out = self.scale(), []
        price = p["kind"] == "exchange"     # what one piece costs; everywhere else: what the stack is worth
        least = 0 if price or p["kind"] in CHOICE else self.least()
        if p["kind"] == "stash" and p.get("tab") in CALM:
            for i in p["items"]:
                if line(i["div"]):
                    x0, y0, x1, y1 = (v * k for v in i["box"])
                    out.append((x0 - p["box"][0] * k, y0 - p["box"][1] * k, x1 - x0, y1 - y0, "", "", "bit", False,
                                None, False, None, line(i["div"])))
            return out
        for i in p["items"]:
            best = self.is_best(i, p)
            i = dict(i, div=i["one"]) if price else i
            mark = badge(i, ask=p["kind"] in CHOICE)
            if i["div"] * (self.book.exalted or 0) < least and i["div"] < 1 and i.get("at", 0) < FINE:
                continue
            amount, unit = tag_text(i["div"], self.book.exalted)
            x0, y0, x1, y1 = (v * k for v in i["box"])
            do = i.get("do") if asked(i) else None
            out.append((x0 - p["box"][0] * k, y0 - p["box"][1] * k, x1 - x0, y1 - y0, ("~" if i["guess"] else "") + amount,
                        unit, step(i["div"], self.book.exalted), price, mark, best, do, None))
        for box in p.get("unknown", ()):    # no picture fits: the mouse on it, and its name is read
            x0, y0, x1, y1 = (v * k for v in box)
            out.append((x0 - p["box"][0] * k, y0 - p["box"][1] * k, x1 - x0, y1 - y0, "?", "", "bit", False, None,
                        False, None, None))
        return out

    @staticmethod
    def paint(cr, tags):
        for x, y, w, h, amount, unit, look, right, mark, best, do, fine in tags:
            if fine:
                PanelView.paint_line(cr, x, y, w, h, fine)
                continue
            back, fore, edge = LOOKS[look]
            small = min(w, h) < 40          # quad tab: no room for the unit, the colour says it
            unit = "" if small else unit
            size = 9.6 if small else max(10.0, min(14.0, min(w, h) * 0.205)) * LARGER.get(look, 1)
            if look in FRAMES and not right:
                PanelView.paint_frame(cr, x, y, w, h, *FRAMES[look])
            if do:
                PanelView.paint_doing(cr, do, x, y, w, h)
            a = layout(cr, amount, size)
            b = layout(cr, unit, size * 0.74) if unit else None
            aw, ah = a.get_pixel_size()
            bw = b.get_pixel_size()[0] + size * 0.18 if b else 0
            pad = size * (0.18 if small else 0.30)
            tw, th = aw + bw + 2 * pad, ah * 0.86
            tx, ty = x + (1 if small else 2), y + h - th - (1 if small else 2)
            if right:                       # a list: at the end of the row, half below it (names are long)
                tx, ty = x + w - tw - 3, y + h - th * 0.62
            rounded(cr, tx, ty, tw, th, 2.5)
            cr.set_source_rgba(*back)
            cr.fill_preserve()
            if edge or best:
                cr.set_source_rgb(*(edge or BEST))
                cr.set_line_width(1.4 if edge else 2)
                cr.stroke()
            cr.new_path()
            cr.set_source_rgb(*fore)
            top = ty + (th - ah) / 2
            cr.move_to(tx + pad, top)
            PangoCairo.show_layout(cr, a)
            if b:
                base = a.get_baseline() / Pango.SCALE - b.get_baseline() / Pango.SCALE
                cr.move_to(tx + pad + aw + size * 0.18, top + base)
                PangoCairo.show_layout(cr, b)
            if mark:
                PanelView.paint_badge(cr, mark, tx, ty - 1.5, size * 0.86, w)

    @staticmethod
    def paint_line(cr, x, y, w, h, colour):
        """One fine, dim line around the item."""
        rounded(cr, x + 2, y + 2, w - 4, h - 4, 3)
        cr.set_source_rgba(*colour, 0.70)
        cr.set_line_width(1.5)
        cr.stroke()

    @staticmethod
    def paint_frame(cr, x, y, w, h, colour, strength):
        """A glowing frame around the whole item: worth a lot."""
        line = max(1.5, min(w, h) * 0.035) * strength
        for wide, alpha in ((4.0, 0.07), (3.4, 0.08), (2.8, 0.10), (2.2, 0.13), (1.6, 0.18), (1.0, 1.0)):
            d = line * wide / 2 + 0.5
            rounded(cr, x + d, y + d, w - 2 * d, h - 2 * d, 3)
            cr.set_source_rgba(*colour, alpha)
            cr.set_line_width(line * wide)
            cr.stroke()
        if strength > 1:                    # the dearest: a thin golden line inside
            d = line + 2
            rounded(cr, x + d, y + d, w - 2 * d, h - 2 * d, 2)
            cr.set_source_rgba(1.0, 0.80, 0.35, 0.95)
            cr.set_line_width(max(1.0, line * 0.4))
            cr.stroke()

    @staticmethod
    def paint_doing(cr, what, x, y, w, h):
        """What to do with a favour, at the upper right: the size of the stack stands at the left."""
        fore, back = DOING[what]
        word = what in ("defer", "buy")
        if word:                            # to be seen at once: a frame around the item, too
            for wide, alpha in ((5.0, 0.22), (2.0, 1.0)):
                rounded(cr, x + 1.5, y + 1.5, w - 3, h - 3, 3)
                cr.set_source_rgba(*back[:3], alpha)
                cr.set_line_width(wide)
                cr.stroke()
        size = max(9.0, min(12.5, min(w, h) * 0.175)) * (1 if word else 1.3)
        a = layout(cr, doing(what), size)
        aw, ah = a.get_pixel_size()
        pad = size * 0.36
        tw, th = max(aw + 2 * pad, ah * 0.92), ah * 0.92
        pad = (tw - aw) / 2
        left, top = x + w - tw - 2, y + 2
        rounded(cr, left, top, tw, th, 3)
        cr.set_source_rgba(*back)
        cr.fill_preserve()
        cr.set_source_rgba(*fore, 0.55 if what != "skip" else 0.35)
        cr.set_line_width(1)
        cr.stroke()
        cr.set_source_rgb(*fore)
        cr.move_to(left + pad, top + (th - ah) / 2)
        PangoCairo.show_layout(cr, a)

    @staticmethod
    def paint_badge(cr, mark, x, bottom, size, room):
        """The badge stands on the price tag."""
        text, look = mark
        back, fore, _edge = BADGES[look]
        a = layout(cr, text, size)
        aw, ah = a.get_pixel_size()
        pad = size * 0.30
        if aw + 2 * pad > room - 4:         # a quad tab's cell: the star or the number is enough
            a = layout(cr, text.split()[0] if text[0] == "★" else text.replace(" ", ""), size)
            aw, ah = a.get_pixel_size()
        th = ah * 0.86
        rounded(cr, x, bottom - th, aw + 2 * pad, th, 2.5)
        cr.set_source_rgba(*back)
        cr.fill()
        cr.set_source_rgb(*fore)
        cr.move_to(x + pad, bottom - th + (th - ah) / 2)
        PangoCairo.show_layout(cr, a)

    # --- the card ----------------------------------------------------------------------------------------
    def show_card(self):
        if self.card is None:
            return
        if not self.panels or not self.app.config.get("item_prices_card", True):
            self.card.clear()
            return
        self.card.fill(self.panels)

    def free_spot(self, width):
        """Upper left corner for a card this wide: beside the windows, where the game shows its world."""
        k = self.scale()
        w, h = (v * k for v in self.now["win"])
        u = h / 1280
        edge = 32 * u                       # the frame around a window's grid
        left = max((p["box"][2] * k + edge for p in self.panels if (p["box"][0] + p["box"][2]) * k / 2 < w * 0.55),
                   default=None)
        right = min((p["box"][0] * k - edge for p in self.panels if (p["box"][0] + p["box"][2]) * k / 2 >= w * 0.55),
                    default=None)
        if right is not None:
            x = right - width
            if left is not None and x < left:
                return None
        else:                               # the list of stash tabs opens right beside the stash
            x = left + 175 * u
            if x + width > w:
                return None
        return round(x), round(CARD_Y * u)

    def fill_note(self):
        if self.card is not None and self.panels:
            self.card.fill_note()

    def cycle_least(self):
        now = self.least()
        self.app.config["item_prices_from"] = next((s for s in STEPS if s > now), STEPS[0])
        self.app.save_config()
        self.refresh()

    def fold(self):
        self.app.config["item_prices_folded"] = not self.app.config.get("item_prices_folded", False)
        self.app.save_config()
        self.refresh()


class Switch:
    """The button over the game that starts and stops the price check. kwin/poe-layout.js puts it on
    the game's experience bar, above the map timer, and hands the keyboard back to the game. No tooltip:
    it would cover the experience bar."""

    def __init__(self, app):
        self.state = None
        self.win = w = Gtk.Window(application=app, title=SWITCH)
        w.add_css_class("pricecard")
        w.set_decorated(False)
        w.set_resizable(False)
        w.set_hide_on_close(True)
        self.button = Gtk.Button()
        self.button.add_css_class("pc-switch")
        self.button.set_can_focus(False)
        self.label = Gtk.Label()
        self.button.set_child(self.label)
        self.button.connect("clicked", lambda *_: app.toggle_item_prices())
        w.set_child(self.button)
        self.over = app.over
        self.wanted = False
        if self.over is not None:       # Windows
            from .winover import Held
            self.over.add(Held("switch", w, lambda g, size: self.over.switch_spot(g, size) if self.wanted else None))

    def show(self, on):
        self.wanted = True
        if on != self.state:
            self.state = on
            self.label.set_label("● " + T("Prices on") if on else "○ " + T("Prices off"))
            (self.button.add_css_class if on else self.button.remove_css_class)("on")
        if not self.win.get_visible():
            self.win.set_visible(True)

    def hide(self):
        self.wanted = False
        if self.over is None and self.win.get_visible():
            self.win.set_visible(False)


class Card:
    """The clickable card. Only its buttons react; the keyboard goes back to the game at once
    (kwin/poe-layout.js, focusGame)."""

    def __init__(self, view):
        self.view = view
        self.at = None
        self.aside = False          # out of the way of the game's tooltip
        self.win = w = Gtk.Window(application=view.app, title=f"{CARD} @0,0")
        w.add_css_class("pricecard")
        w.set_decorated(False)
        w.set_resizable(False)
        w.set_hide_on_close(True)
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.dot = Gtk.DrawingArea()
        self.dot.set_content_width(1)
        self.dot.set_content_height(1)
        self.dot.set_draw_func(lambda *_: None)     # something to draw: else the window is not mapped at the start
        outer = Gtk.Box()
        outer.append(self.dot)
        outer.append(self.root)
        self.root.set_visible(False)
        w.set_child(outer)
        self.over = view.app.over
        if self.over is None:
            w.connect("map", lambda *_: no_input(w))
        else:                       # Windows
            from .winover import Held
            self.over.add(Held("card", w, self.spot))
        self.build()
        w.set_visible(True)

    def build(self):
        self.pill = Gtk.Button()
        self.pill.add_css_class("pc-pill")
        self.pill_sum = Gtk.Label()
        self.pill_sum.add_css_class("pc-sum")
        self.pill.set_child(self.pill_sum)
        self.pill.set_halign(Gtk.Align.END)
        self.pill.set_tooltip_text(T("Show the card with the most valuable things"))
        self.pill.connect("clicked", lambda *_: self.view.fold())
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.box.add_css_class("pc-box")
        self.heads = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.advice = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.advice.set_margin_top(4)
        self.plan, self.next, self.rule = (Gtk.Label(xalign=0, wrap=True) for _ in range(3))
        for w, css in ((self.plan, "pc-plan"), (self.next, "pc-next"), (self.rule, "pc-note")):
            w.add_css_class(css)
            w.set_max_width_chars(20)       # long lines wrap, they do not make the card wider
            self.advice.append(w)
        # folded away, the card still says what to do in a Ritual
        self.brief = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.brief.add_css_class("pc-box")
        self.brief.set_margin_top(4)
        self.brief_next, self.brief_sums = (Gtk.Label(xalign=0, wrap=True) for _ in range(2))
        for w, css in ((self.brief_next, "pc-next"), (self.brief_sums, "pc-note")):
            w.add_css_class(css)
            w.set_max_width_chars(20)
            self.brief.append(w)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.info = Gtk.Label(xalign=0, wrap=True)
        self.info.add_css_class("pc-note")
        self.note = Gtk.Label(xalign=0)
        self.note.add_css_class("pc-note")
        self.note.set_ellipsize(Pango.EllipsizeMode.END)
        buttons = Gtk.Box(spacing=5)
        buttons.set_margin_top(6)
        self.least = self.button("", T("Tags only on stacks worth at least this much. Click: next step"),
                                 lambda *_: self.view.cycle_least())
        self.eye = self.button(T("Tags"), "", lambda *_: self.toggle_tags())
        again = self.button("⟳", T("Refresh the prices now"), lambda *_: self.view.load(
            force=time.time() - self.view.book.fetched > RETRY))
        fold = self.button("–", T("Fold the card away"), lambda *_: self.view.fold())
        self.note.set_hexpand(True)
        for b in (self.least, self.eye, again, fold):
            buttons.append(b)
        for w in (self.heads, self.advice, self.line(), self.rows, self.info, buttons, self.note):
            self.box.append(w)
        for w in (self.pill, self.brief, self.box):
            self.root.append(w)

    @staticmethod
    def line():
        w = Gtk.Box()
        w.add_css_class("pc-line")
        return w

    @staticmethod
    def button(label, tip, cb):
        b = Gtk.Button(label=label)
        b.add_css_class("pc-btn")
        b.set_can_focus(False)
        b.set_tooltip_text(tip)
        b.connect("clicked", cb)
        return b

    def clear(self):
        if self.root.get_visible():
            self.root.set_visible(False)
            self.dot.set_visible(True)
            self.place(0, 0)
            self.region()

    def spot(self, game, _size):
        """Windows: where it belongs on the screen."""
        if not self.root.get_visible() or not self.at:
            return None
        s = self.over.scale()
        return game[0] + self.at[0] * s, game[1] + self.at[1] * s

    def region(self):
        """Shown, the card takes the mouse; put away, not even its one pixel does."""
        if self.over is not None:   # there it is put away beside the screen
            self.over.tick()
            return
        def now():
            return (all_input if self.root.get_visible() else no_input)(self.win)
        now()
        GLib.timeout_add(60, now)

    def place(self, x, y):
        if (x, y) != self.at:
            self.at = (x, y)
            self.win.set_title(f"{CARD} @{x},{y}")

    def fill(self, panels):
        v = self.view
        # the game's own tooltip needs the room: away while the mouse is on an item, and back only
        # when it stays off them (it often moves on to the next one)
        if v.now.get("pointed"):
            self.aside = True
            self.clear()
            return
        if self.aside:
            self.aside = False
            GLib.timeout_add(BACK, lambda: (v.show_card(), False)[1])
            return
        folded = bool(v.app.config.get("item_prices_folded", False))
        k = v.scale() * v.now["win"][1] / 1280
        width = round(max(280, min(400, WIDTH * k)))
        spot = v.free_spot(width)
        if spot is None:
            self.clear()
            return
        self.pill.set_visible(folded)
        self.box.set_visible(not folded)
        total = sum(p["sum"] for p in panels)
        self.fill_advice(panels)
        self.brief.set_visible(folded and bool(self.brief_next.get_label()))
        if folded:
            self.pill_sum.set_label("◂ " + v.book.text(total, short=True))
        else:
            self.fill_heads(panels)
            self.fill_rows(panels)
            self.fill_info(panels)
            self.least.set_label(T("from {n} Ex", n=v.least()) if v.least() else T("all"))
            hidden = all(p["hidden"] for p in panels)
            (self.eye.remove_css_class if hidden else self.eye.add_css_class)("on")
            self.eye.set_tooltip_text(T("Price tags on the items: show them again in this window") if hidden else
                                      T("Price tags on the items: hide them in this window"))
            self.fill_note()
        self.root.set_size_request(width, -1)
        fresh = not self.root.get_visible()
        self.dot.set_visible(False)
        self.root.set_visible(True)
        self.place(*spot)
        if fresh:
            self.region()

    def fill_heads(self, panels):
        self.empty(self.heads)
        for p in panels:
            row = Gtk.Box(spacing=8)
            name = T(KINDS[p["kind"]]) + (" · " + T(STASH_TABS[p["tab"]]) if p["tab"] else "")
            a = Gtk.Label(label=name, xalign=0, hexpand=True)
            b = Gtk.Label(label=self.view.book.text(p["sum"], short=True) if p["sum"] else "–")
            a.add_css_class("pc-kind")
            b.add_css_class("pc-sum")
            if p["sum"] < 1:
                b.add_css_class("low")
            if p["kind"] == "exchange":
                row.set_tooltip_text(T("Your goods in the part of the list that is in view"))
            row.append(a)
            row.append(b)
            self.heads.append(row)

    def fill_advice(self, panels):
        """Ritual: the Tribute, what is to be done now, and from what on deferring pays."""
        p = next((p for p in panels if p.get("plan")), None)
        self.advice.set_visible(p is not None)
        if p is None:
            self.brief_next.set_label("")
            return
        v, a = self.view, p["plan"]
        did = {i["do"] for i in p["items"]}
        lines, sums = [], ""
        if a["have"] is None:
            lines.append(T("The Tribute could not be read"))
        else:
            lines.append(T("{n} Tribute · {r} rerolls", n=number(a["have"]), r="?" if a["rolls"] is None else a["rolls"]))
            if a["fees"] or a["buy"]:
                fees, buy, left = (("~" if a["guess"] else "") + number(a[k]) for k in ("fees", "buy", "left"))
                sums = " · ".join([T("fees {n}", n=fees)] * bool(a["fees"]) +
                                  [T("purchases {n}", n=buy)] * bool(a["buy"]) + [T("{n} left", n=left)])
                lines.append(sums)
        self.plan.set_label("\n".join(lines))
        for w in (self.next, self.brief_next):
            w.set_label(self.advise_next(a, did))
        self.brief_sums.set_label(sums)
        self.brief_sums.set_visible(bool(sums))
        self.rule.set_label(T("Deferring pays from about {price} per 1,000 Tribute of the original cost",
                              price=v.book.text(a["from"] / v.book.exalted)))
        why = T("Deferring takes {fee} % of the original cost and makes a favour 6 % of it cheaper the next time. All in all "
                "it costs as much Tribute as buying, only in parts: that pays for what brings more than the same Tribute "
                "does elsewhere. The small omens are the measure, at today's prices.", fee=f"{a['fee'] * 100:.1f}") + "\n"
        why += T("Finish all the altars of a map first: their Tribute adds up, and what is left is lost with the map.")
        self.advice.set_tooltip_text(why)
        self.brief.set_tooltip_text(self.rule.get_label() + ".\n" + why)

    @staticmethod
    def advise_next(a, did):
        """The next step, in one sentence."""
        if "look" in did:
            return T("Point at the ones with “?” once: their cost decides")
        if a["have"] is None:
            return ""
        todo = {"defer", "buy"} & did
        if a["roll"] and a["rolls"] is not None:
            return T("Do what is marked, then reroll") if todo else T("Nothing here is worth it: reroll")
        if a["rolls"]:
            return T("Do what is marked, no more reroll") if todo else T("Too little Tribute for another reroll")
        return "" if todo else T("Nothing here is worth it")

    def fill_rows(self, panels):
        v = self.view
        self.empty(self.rows)
        goods = {}
        for p in panels:
            for i in p["items"]:
                if not i["n"]:
                    continue
                # two of the same unique with different values are two things
                g = goods.setdefault((" / ".join(i["names"]), i.get("base"), i.get("at"), i.get("do")),
                                     {"names": i["names"], "n": 0, "div": 0.0, "guess": i["guess"], "trend": i["trend"],
                                      "at": i.get("at"), "rolls": i.get("rolls", ()), "do": i.get("do"), "plans": []})
                g["n"] += i["n"]
                g["div"] += i["div"]
                g["plans"] += [i["plan"]] if "plan" in i else []
        # what is to be done comes first; in a Ritual that can be more than the most valuable things
        todo = sum(g["do"] in ("defer", "buy") for g in goods.values())
        best = sorted(goods.values(), key=lambda g: (FIRST.get(g["do"], 3), -g["div"]))[:min(ROWS + 4, max(ROWS, todo + 2))]
        for g in best:
            b = Gtk.Button()
            b.add_css_class("pc-row")
            b.set_can_focus(False)
            b.add_css_class(step(g["div"], v.book.exalted))
            row = Gtk.Box(spacing=8)
            name = Gtk.Label(label=(f"{g['n']}× " if g["n"] > 1 else "") + " / ".join(g["names"]), xalign=0, hexpand=True)
            name.add_css_class("pc-name")
            name.set_ellipsize(Pango.EllipsizeMode.END)
            price = Gtk.Label(label=("~" if g["guess"] else "") + v.book.text(g["div"], short=True))
            price.add_css_class("pc-price")
            if asked(g):
                do = Gtk.Label(label=doing(g["do"]), valign=Gtk.Align.CENTER)
                do.add_css_class("pc-do")
                do.add_css_class(g["do"])
                row.append(do)
            row.append(name)
            if g["at"] is not None:
                mark = badge(g)
                share = Gtk.Label(label=mark[0])
                share.add_css_class("pc-down" if mark[1] == "poor" else "pc-up")
                row.append(share)
            t = g["trend"]
            if t is not None and abs(t) >= MOVED:
                move = Gtk.Label(label=f"{'▲' if t > 0 else '▼'} {abs(t)} %")
                move.add_css_class("pc-up" if t > 0 else "pc-down")
                row.append(move)
            row.append(price)
            b.set_child(row)
            tip = [" / ".join(g["names"]), T("one piece: {price}", price=v.book.text(g["div"] / g["n"]))]
            if t is not None:
                tip.append(T("within 7 days, against the Divine Orb: {n} %", n=f"{t:+d}"))
            tip += [self.reason(r) for r in g["plans"][:3]]
            tip += [f"{r['text']}: {r['at'] * 100:.0f} %" for r in g["rolls"]]
            if g["at"] is not None and g["at"] >= FINE:
                tip.append(T("Good values: this one can be worth more than the usual price shown here"))
            b.set_tooltip_text("\n".join(tip + [T("Click: copy the name · right-click: wiki")]))
            b.connect("clicked", self.copy, g["names"][0], name)
            wiki = Gtk.GestureClick(button=3)
            wiki.connect("pressed", lambda *_a, n=g["names"][0]: v.app.open_external(wiki_url("poe2", n)))
            b.add_controller(wiki)
            self.rows.append(b)
        if not best:
            a = Gtk.Label(label=T("Nothing with a price in here"), xalign=0)
            a.add_css_class("pc-note")
            self.rows.append(a)

    @staticmethod
    def reason(r):
        """Why a favour is marked as it is."""
        cost = number(r["cost"])
        out = [T("costs about {n} Tribute, not read yet", n=cost) if r["guess"] else T("costs {n} Tribute", n=cost)]
        if r["do"] == "defer":
            out.append(T("fee now {n}, {all} in all after {r} times", n=number(r["fee"]), all=number(r["total"]), r=r["rounds"])
                       if r["rounds"] > 1 else T("fee now {n}", n=number(r["fee"])))
        elif r.get("short"):
            out.append(T("the fee of {n} is more than you have", n=number(r["fee"])))
        out.append(T("deferring pays up to {n}", n=number(r["up_to"])))
        return " · ".join(out)

    def fill_info(self, panels):
        """Sums over what is not in view right now."""
        v, parts = self.view, []
        if any(p["tab"] for p in panels) and len(v.tab_sums) > 1:
            parts.append(T("{n} special tabs seen: {sum}", n=len(v.tab_sums),
                           sum=v.book.text(sum(v.tab_sums.values()), short=True)))
        inv = next((p for p in panels if p["kind"] == "inventory"), None)
        if inv is not None and v.in_map() and v.before is not None and inv["sum"] > v.before:
            parts.append(T("found since the last town or hideout: +{sum}",
                           sum=v.book.text(inv["sum"] - v.before, short=True)))
        self.info.set_label("\n".join(parts))
        self.info.set_visible(bool(parts))

    def fill_note(self):
        v = self.view
        self.note.remove_css_class("warn")
        if v.progress:
            t = T("Item pictures: {n} of {of}", n=v.progress[0], of=v.progress[1])
        elif v.busy:
            t = T("Prices are being fetched …")
        elif v.error and not v.book.fetched:
            t = T("No prices: {error}", error=v.error)
            self.note.add_css_class("warn")
        else:
            t = T("poe.ninja, {time}", time=time.strftime("%H:%M", time.localtime(v.book.fetched)))
            if v.book.exalted:
                t += f"  ·  1 Div = {v.book.exalted:.0f} Ex"
            if v.error:
                t += "  ·  " + T("last refresh failed")
                self.note.add_css_class("warn")
        self.note.set_label(t)

    def toggle_tags(self):
        """The tags of the windows that are open now: off for this kind of window, or on again."""
        v = self.view
        hidden = all(p["hidden"] for p in v.panels)
        off = set(v.app.config.get("item_prices_not", []))
        kinds = {p["kind"] for p in v.panels}
        v.app.config["item_prices_not"] = sorted(off - kinds if hidden else off | kinds)
        v.app.save_config()
        v.refresh()

    def copy(self, _b, name, label):
        self.view.app.copy_text(name)
        old = label.get_label()
        label.set_label("✓ " + T("copied"))
        GLib.timeout_add(900, lambda: (label.set_label(old), False)[1])

    @staticmethod
    def empty(box):
        while (c := box.get_first_child()) is not None:
            box.remove(c)

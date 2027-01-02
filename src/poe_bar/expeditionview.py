"""PoE 2 Expedition: the cheat sheet with live prices, and the price hint beside a Verisium Remnant.

Two windows, both placed over the game by the KWin script (kwin/poe-layout.js; on Windows winover.py):
  "PoE Bar Expedition"        every reward a remnant can offer, in the game's five categories, the
                              most valuable first; opened with the bar's button or `--expedition`
  "PoE Bar Remnant @X,Y"      a price beside every row of the open "Runeshape Combinations" list, the
                              best one marked. X,Y is where it belongs in the game window: the script
                              reads it from the title. It takes no clicks and no keyboard
The rows come from remnantwatch.py (a process of its own that only looks at the game's window).
"""
import os
import threading
import time

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402

from . import runeshapes  # noqa: E402
from .i18n import T  # noqa: E402
from .overlay import TagWindow, Watcher, game_scale, layout, missing  # noqa: E402

SHEET = "PoE Bar Expedition"      # titles the KWin script knows: not translated
HINT = "PoE Bar Remnant"
RETRY = 60                        # seconds until prices are asked for again after an error

CSS = """
window.expsheet, window.expsheet.background { background-color: #101114; }
.expsheet { border: 1px solid #555a62; }
.expsheet label { font-family: "Noto Sans", "Segoe UI", sans-serif; }
.exp-title { font-size: 20px; font-weight: 700; color: #eef1f4; }
.exp-status, .exp-note { font-size: 13px; color: #8e939a; }
.exp-status.warn { color: #e0a06a; }
.exp-now { background-color: #1a1c20; border: 1px solid #34373d; border-radius: 6px; padding: 8px 12px; }
.exp-now.found { border-color: #ff8814; }
.exp-best { font-size: 20px; font-weight: 700; color: #ff9c3a; }
.exp-rest { font-size: 14px; color: #c9ced5; }
.exp-head { font-size: 16px; font-weight: 700; color: #b3dbf5; padding: 0 6px 4px 6px; }
.exp-row { padding: 3px 8px; border-radius: 4px; border-left: 3px solid transparent; }
.exp-row:nth-child(even) { background-color: rgba(255,255,255,0.03); }
.exp-row.here { background-color: rgba(255,136,20,0.20); }
.exp-name { font-size: 14px; color: #aeb3ba; }
.exp-price { font-size: 14px; font-weight: 700; font-feature-settings: "tnum"; color: #aeb3ba; }
.exp-row.good .exp-name, .exp-row.good .exp-price { color: #eef1f4; }
.exp-row.top { border-left-color: #ff140a; }
.exp-row.top .exp-name, .exp-row.top .exp-price { color: #ff9c3a; }
.exp-row.boon .exp-name, .exp-row.boon .exp-price { color: #8fd0ff; }
.exp-row.none .exp-name, .exp-row.none .exp-price { color: #6c7178; font-weight: 400; }
.expsheet button { font-size: 14px; padding: 4px 12px; }
window.exphint, window.exphint.background { background-color: transparent; box-shadow: none; }
"""


class ExpeditionView:
    def __init__(self, app):
        self.app = app
        self.prices = runeshapes.Prices(app.economy)
        self.win = self.hint = None
        self.watcher = Watcher("remnantwatch", self.on_message, lambda: self.on_rows(None), app.over)
        self.busy, self.error, self.next_try = False, None, 0
        self.now = None             # what the watcher sees: {"win", "rows"} or None
        self.seen = []              # runeshapes of the open list, also those scrolled out of view
        self.css_done = False
        self.missing = None         # "" once everything the watcher needs was found

    # --- when to watch -------------------------------------------------------------------------
    def supported(self):
        """What the hint needs: a place over the game, the pixels of its window, and tesseract."""
        if self.missing is None:
            self.missing = missing(self.app, ocr=True) or ""
        return self.missing or None

    def hint_on(self):
        """Its own setting, and the switch for the whole price check (panelview.py)."""
        return bool(self.app.config.get("remnant_hint", True)) and self.app.itemprices.on()

    def switched(self):
        """The price check was started or stopped."""
        self.watcher.next_start = 0
        self.update()
        if self.win is not None:
            if self.auto.get_sensitive():
                self.auto.handler_block_by_func(self.on_auto)
                self.auto.set_active(self.hint_on())
                self.auto.handler_unblock_by_func(self.on_auto)
            self.fill_now()

    def wanted(self):
        """Watch while PoE 2 runs and you are not in a town or hideout."""
        app = self.app
        if app.detected != "poe2" or not self.hint_on() or self.supported():
            return False
        if app.demo and not os.environ.get("POEBAR_DEMO_PID"):
            return False
        area = getattr(app.runlog, "area", None)
        return area is None or area[2] not in ("town", "hideout")

    def update(self):
        """Called every second while a game runs and whenever the bar's state changes."""
        if self.watcher.update(self.wanted()):
            self.show_hint_window()
            self.load_prices()
        if self.app.detected != "poe2":
            if self.win is not None and self.win.get_visible():
                self.win.set_visible(False)
            if self.hint is not None:
                self.hint.set_visible(False)

    def stop(self, wait=False):
        """The bar quits, or starts anew."""
        self.watcher.stop(wait)

    def on_message(self, msg):
        self.on_rows(msg if msg.get("open") else None)

    # --- prices ------------------------------------------------------------------------------------
    def load_prices(self, force=False):
        if self.busy or (not force and (not self.prices.stale() or time.time() < self.next_try)):
            return
        self.busy = True
        self.fill_status()

        def work():
            err = None
            try:
                self.prices.fetch()
            except Exception as e:
                err = e
            GLib.idle_add(self.prices_done, err)
        threading.Thread(target=work, daemon=True).start()

    def prices_done(self, err):
        self.busy, self.error = False, err
        self.next_try = time.time() + (RETRY if err else 0)
        self.fill()
        self.draw_hint()
        return False

    # --- the open remnant -----------------------------------------------------------------------------
    def on_rows(self, msg):
        old = self.now
        self.now = msg
        if msg is None:
            if old is not None:
                self.draw_hint()
                self.fill_now()     # the last remnant stays in the sheet
            return
        ids = [r["id"] for r in msg["rows"] if r["id"]]
        known = [e["id"] for e in self.seen]
        if old is None or not set(ids) & set(known):
            self.seen = []          # another remnant
            known = []
        self.seen += [runeshapes.by_id(i) for i in dict.fromkeys(ids) if i not in known]
        self.load_prices()
        self.draw_hint()
        self.fill()

    def ranking(self):
        return self.prices.rank(self.seen)

    # --- hint window --------------------------------------------------------------------------------------
    def show_hint_window(self):
        self.load_css()
        if self.hint is None:
            self.hint = TagWindow(self.app, HINT, "exphint")
        self.tags = []
        self.hint.set_visible(True)

    def draw_hint(self):
        """Place one tag beside every row that is in view."""
        if self.hint is None:
            return
        self.tags = []
        rows = [r for r in (self.now or {}).get("rows", []) if r["id"]]
        if not rows:
            self.hint.clear()
        else:
            s = game_scale(self.app, self.now["win"][0])
            rows = [dict(r, box=[v * s for v in r["box"]]) for r in rows]
            H = self.now["win"][1] * s
            k = H / 1280
            rank = self.ranking()
            best = next((e["id"] for e, v, _g in rank if v is not None), None)
            values = {e["id"]: (v, g) for e, v, g in rank}
            x = max(r["box"][2] for r in rows)              # on the book's edge: the game shows its own
            #                                                  tooltip of a row right of it
            top = min(r["box"][1] for r in rows)
            size = max(11, 17 * k)
            first = 0
            if best and best not in [r["id"] for r in rows]:  # scrolled out of view
                e = runeshapes.by_id(best)
                self.tags.append((0, 0, "best", "↕ " + T("Better, scroll: {what}", what=runeshapes.label(e)) + "  "
                                  + self.prices.text(values[best][0]), size))
                first = size * 2.3
            for r in rows:
                e = runeshapes.by_id(r["id"])
                v, guess = values.get(r["id"], (None, False))
                y0, y1 = r["box"][1], r["box"][3]
                if y1 - y0 > H * 0.05:                       # two lines: the text is in the lower one
                    y0 = y0 + (y1 - y0) * 0.52
                if e["boon"]:
                    kind, text = "boon", T("permanent bonus")
                elif v is None:
                    kind, text = "none", T("no price")
                elif r["id"] == best:
                    kind, text = "best", "★ " + self.price_text(v, guess)
                else:
                    kind, text = "row", self.price_text(v, guess)
                self.tags.append((0, (y0 + y1) / 2 - top + first, kind, text, size))
            surf = cairo.ImageSurface(cairo.FORMAT_A8, 1, 1)
            cr = cairo.Context(surf)
            sizes = [self.tag_size(cr, t, z) for _x, _y, _k, t, z in self.tags]
            w = int(max(z[0] for z in sizes) + 4)
            h = int(max(y + z[1] for (_x, y, _k, _t, _s), z in zip(self.tags, sizes)) + 4)
            self.hint.show(round(x), round(top - first), w, h, self.paint)

    def price_text(self, v, guess):
        return ("~" if guess else "") + self.prices.text(v)

    def tag_size(self, cr, text, size):
        tw, th = layout(cr, text, size).get_pixel_size()
        return tw + size * 1.2, th + size * 0.45

    def paint(self, cr, _w, _h):
        colours = {"best": ((1.0, 0.53, 0.08, 0.97), (0.05, 0.04, 0.03)),
                   "row": ((0.07, 0.07, 0.08, 0.90), (0.90, 0.92, 0.94)),
                   "boon": ((0.07, 0.16, 0.24, 0.94), (0.60, 0.84, 1.0)),
                   "none": ((0.07, 0.07, 0.08, 0.70), (0.55, 0.57, 0.60))}
        for x, y, kind, text, size in self.tags:
            back, fore = colours[kind]
            w, h = self.tag_size(cr, text, size)
            y = y - h / 2 if kind != "best" or not text.startswith("↕") else y
            y = max(0, y)
            r = h * 0.22
            cr.new_sub_path()
            for cx, cy, a in ((x + w - r, y + r, -0.5), (x + w - r, y + h - r, 0), (x + r, y + h - r, 0.5),
                              (x + r, y + r, 1)):
                cr.arc(cx, cy, r, a * 3.14159265, (a + 0.5) * 3.14159265)
            cr.close_path()
            cr.set_source_rgba(*back)
            cr.fill()
            cr.set_source_rgb(*fore)
            cr.move_to(x + size * 0.6, y + size * 0.22)
            PangoCairo.show_layout(cr, layout(cr, text, size))

    # --- cheat sheet ------------------------------------------------------------------------------------------
    def load_css(self):
        if self.css_done:
            return
        self.css_done = True
        prov = Gtk.CssProvider()
        prov.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

    def toggle(self):
        if self.win is not None and self.win.get_visible():
            self.win.set_visible(False)
            return
        self.load_css()
        if self.win is None:
            self.build()
        mw, mh = self.app.monitor_size()
        self.win.set_default_size(min(1560, int(mw * 0.94)), int((mh - self.app.bar_height(mh)) * 0.84))
        self.fill()
        self.win.present()
        if self.app.over is not None:
            self.app.over.tick()
        self.load_prices()

    def build(self):
        self.win = win = Gtk.Window(application=self.app, title=SHEET)
        win.add_css_class("expsheet")
        win.set_decorated(False)
        win.set_hide_on_close(True)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _c, key, *_: key == Gdk.KEY_Escape and (win.set_visible(False), True)[1])
        win.add_controller(keys)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("top", "bottom", "start", "end"):
            getattr(root, f"set_margin_{side}")(14)
        head = Gtk.Box(spacing=12)
        title = Gtk.Label(label=T("Expedition: what is a remnant worth?"), xalign=0)
        title.add_css_class("exp-title")
        self.status = Gtk.Label(xalign=0, hexpand=True)
        self.status.add_css_class("exp-status")
        self.auto = Gtk.CheckButton(label=T("Prices beside the remnant's list"))
        why = self.supported()
        self.auto.set_active(self.hint_on() and not why)
        self.auto.set_sensitive(not why)
        self.auto.set_tooltip_text(T("Not available here: {what} is missing", what=why) if why else
                                   T("Looks at the game window only, about once a second; never clicks or types"))
        self.auto.connect("toggled", self.on_auto)
        refresh = Gtk.Button(label="⟳")
        refresh.set_tooltip_text(T("Refresh the rates now"))
        refresh.connect("clicked", lambda *_: self.load_prices(force=time.time() - self.prices.fetched > RETRY))
        close = Gtk.Button(label="✕")
        close.set_tooltip_text(T("Close (Esc)"))
        close.connect("clicked", lambda *_: win.set_visible(False))
        for w in (title, self.status, self.auto, refresh, close):
            head.append(w)
        self.nowbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.nowbox.add_css_class("exp-now")
        self.best = Gtk.Label(xalign=0)
        self.best.add_css_class("exp-best")
        self.best.set_ellipsize(Pango.EllipsizeMode.END)
        self.rest = Gtk.Label(xalign=0, wrap=True)
        self.rest.add_css_class("exp-rest")
        self.nowbox.append(self.best)
        self.nowbox.append(self.rest)
        cols = Gtk.Box(spacing=12, homogeneous=True, vexpand=True)
        self.cols = {}
        for cat in runeshapes.CATEGORIES:
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            h = Gtk.Label(label=cat, xalign=0)  # the game's own word
            h.add_css_class("exp-head")
            sc = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            sc.set_child(box)
            col.append(h)
            col.append(sc)
            cols.append(col)
            self.cols[cat] = box
        note = Gtk.Label(xalign=0, wrap=True, label=T(
            "Price of the whole reward. Red edge: worth 1 Divine or more. ~ hardly traded, a guess. "
            "The number after the name: waves of monsters."))
        note.add_css_class("exp-note")
        for w in (head, self.nowbox, cols, note):
            root.append(w)
        win.set_child(root)
        over = self.app.over
        if over is not None:        # Windows; closed, the keyboard goes back to the game
            from .winover import Held
            over.add(Held("sheet", win, over.sheet_spot, keyboard=True))
            win.connect("unmap", lambda *_: over.back_to_game())

    def on_auto(self, b):
        self.app.config["remnant_hint"] = b.get_active()
        self.app.save_config()
        if b.get_active() and not self.app.itemprices.on():
            self.app.toggle_item_prices()   # the price check as a whole was off
        self.watcher.next_start = 0
        self.update()

    def fill(self):
        if self.win is None:
            return
        here = {e["id"] for e in self.seen} if self.now else set()
        rank = self.prices.rank(runeshapes.load())
        ex = self.prices.exalted
        for cat, box in self.cols.items():
            while (c := box.get_first_child()) is not None:
                box.remove(c)
            # permanent bonuses first: they have no price but are worth the most to a character without them
            for e, v, guess in sorted((r for r in rank if r[0]["cat"] == cat), key=lambda r: not r[0]["boon"]):
                row = Gtk.Box(spacing=8)
                row.add_css_class("exp-row")
                name = Gtk.Label(label=runeshapes.label(e), xalign=0, hexpand=True)
                name.set_ellipsize(Pango.EllipsizeMode.END)
                name.add_css_class("exp-name")
                waves = Gtk.Label(label=str(e["waves"]))
                waves.add_css_class("exp-note")
                price = Gtk.Label(label=T("bonus") if e["boon"] else "–" if v is None else self.price_text(v, guess))
                price.add_css_class("exp-price")
                for w in (name, waves, price):
                    row.append(w)
                kind = "boon" if e["boon"] else "none" if v is None else "top" if v >= 1 else \
                    "good" if ex and v * ex >= 20 else ""
                if kind:
                    row.add_css_class(kind)
                if e["id"] in here:
                    row.add_css_class("here")
                row.set_tooltip_text(f"{runeshapes.label(e)}\n" + T("{n} waves", n=e["waves"]) + "\n"
                                     + " · ".join(e["runes"]))
                box.append(row)
        self.fill_now()
        self.fill_status()

    def fill_now(self):
        if self.win is None:
            return
        rank = self.ranking()
        priced = [r for r in rank if r[1] is not None]
        boons = [e for e in self.seen if e["boon"]]
        if not rank:
            self.nowbox.remove_css_class("found")
            self.best.set_label(T("No remnant read yet"))
            self.rest.set_label(T("Open a remnant in the game: its rewards are read and compared here by themselves.")
                                if self.auto.get_active() else "")
            return
        self.nowbox.add_css_class("found")
        head = T("This remnant") if self.now else T("Last remnant")
        if priced:
            e, v, guess = priced[0]
            self.best.set_label(f"★ {head}: {runeshapes.label(e)}  ·  {self.price_text(v, guess)}")
        else:
            self.best.set_label(f"{head}: " + T("no reward with a price"))
        rest = [f"{runeshapes.label(e)} {self.price_text(v, g) if v is not None else T('no price')}"
                for e, v, g in rank[1 if priced else 0:] if not e["boon"]]
        text = "  ·  ".join(rest)
        if boons:
            text = T("Permanent bonus: {what}. Take it if your character does not have it yet.",
                     what=", ".join(e["name"] for e in boons)) + ("\n" + text if text else "")
        self.rest.set_label(text)

    def fill_status(self):
        if self.win is None:
            return
        self.status.remove_css_class("warn")
        if self.busy:
            t = T("Prices are being fetched …")
        elif self.error and not self.prices.fetched:
            t = T("No prices: {error}", error=self.error)
            self.status.add_css_class("warn")
        else:
            t = T("poe.ninja, {time}", time=time.strftime("%H:%M", time.localtime(self.prices.fetched)))
            if self.prices.exalted:
                t += f"  ·  1 Div = {self.prices.exalted:.0f} Ex"
            if self.error:
                t += "  ·  " + T("last refresh failed")
                self.status.add_css_class("warn")
        self.status.set_label(t)

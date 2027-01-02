"""The market: tiles of what is traded in PoE 2, beside the chart in the main layer.

The buttons at its right choose what the tiles show: your currencies (the price cards, in both games),
what rose most in 1, 3, 7 or 10 days (risers.py, with its price history behind each tile) or what is
worth holding for a month (holding.py). At its left a search finds anything poe.ninja prices
(finder.py), by name or by tag; while it is used, the tiles show what was found, the most valuable
first. A click on a tile puts it into the chart."""
import threading
import time
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import finder  # noqa: E402
from .gfx import grey_icon  # noqa: E402
from . import holding, wikiinfo  # noqa: E402
from .i18n import T  # noqa: E402
from .pricebook import UNIQUES, Book, picture  # noqa: E402
from .risers import MOST, SPANS, Risers, cut, top  # noqa: E402

ROWS = 3
GAP = 4
LEAST = 150             # px: a narrower tile would not show its name; then the tiles scroll sideways
CHECK = 300             # seconds: while the layer is shown, look whether the prices are due
AGAIN = 300             # seconds until the next try after one that failed
ICON = 24
GREEN = (0.37, 0.75, 0.37)
RED = (0.84, 0.35, 0.29)
LEAST_RISE = 0.5        # percent: less is neither up nor down
SEARCH_WIDTH = 250      # px: the search field and its categories (the tier may say otherwise, see fit)
MODES = ("mine", "rise", "hold")
BIG_LEAST, BIG_ROW = 230, 58    # px: tiles in the market window


class Curve(Gtk.DrawingArea):
    """The way of the price behind a tile's text."""

    def __init__(self, pts):
        super().__init__()
        self.pts = pts
        self.colour = RED if len(pts) > 1 and pts[-1][1] < pts[0][1] else GREEN
        self.set_can_target(False)
        self.set_draw_func(self.on_draw)

    def on_draw(self, _a, cr, w, h):
        import cairo
        if len(self.pts) < 2 or w < 10 or h < 10:
            return
        t0, t1 = self.pts[0][0], self.pts[-1][0]
        vals = [v for _t, v in self.pts]
        lo, hi = min(vals), max(vals)
        high = (hi - lo) or 1

        def path():
            for i, (t, v) in enumerate(self.pts):
                (cr.line_to if i else cr.move_to)(w * (t - t0) / max(1, t1 - t0), h - 3 - (h - 7) * (v - lo) / high)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        path()
        cr.line_to(w, h)
        cr.line_to(0, h)
        cr.close_path()
        fill = cairo.LinearGradient(0, 0, 0, h)
        fill.add_color_stop_rgba(0, *self.colour, 0.20)
        fill.add_color_stop_rgba(1, *self.colour, 0.02)
        cr.set_source(fill)
        cr.fill()
        path()
        cr.set_source_rgba(*self.colour, 0.42)
        cr.set_line_width(1.2)
        cr.stroke()


def percent(v):
    """"+4.2 %", "+84 %", "+1.050 %" (the bar's way of writing thousands): short enough for a tile."""
    return f"{v:+.1f} %" if abs(v) < 10 else f"{v:+,.0f} %".replace(",", ".")


class Tiles(Gtk.ScrolledWindow):
    """Scrolls sideways; tells when its width changed, so the tiles can fill it with whole columns."""

    def __init__(self, changed):
        super().__init__()
        self.changed, self.width = changed, (0, 0)

    def do_size_allocate(self, w, h, baseline):
        Gtk.ScrolledWindow.do_size_allocate(self, w, h, baseline)
        if (w, h) != self.width:
            self.width = (w, h)
            GLib.idle_add(self.changed)


class TopView(Gtk.Box):
    def __init__(self, app, big=None):
        """big: the market window (marketwindow.py) this one is in; it shares the bar's histories, its tiles
        are not three rows but as many as there are, and a click shows them in the window's own chart."""
        super().__init__(spacing=6)
        self.app, self.big = app, big
        self.risers = big.bar.risers if big else Risers(app.economy, Book(app.economy))
        self.wiki = big.bar.wiki if big else wikiinfo.Info()
        self.days = app.config.get("top_days")
        if self.days not in SPANS:
            self.days = 3
        self.mode = app.config.get("top_mode")
        if self.mode not in MODES:
            self.mode = "mine"
        self.loading, self.tried, self.state = False, 0, ""
        self.query, self.tag, self.quiet = "", None, False
        self.set_hexpand(True)
        self.finder = self.build_search()
        self.append(self.finder)
        self.grid = Gtk.Grid(row_spacing=3, column_spacing=GAP, row_homogeneous=True, column_homogeneous=True)
        self.grid.set_valign(Gtk.Align.START)
        self.grid.set_hexpand(True)
        self.grid.set_vexpand(True)
        self.scroll = sc = Tiles(self.fit_tiles)
        # whole columns, rows scroll down; EXTERNAL: the tiles' width never widens the room (and the bar)
        sc.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.AUTOMATIC)
        sc.set_propagate_natural_width(False)
        sc.set_hexpand(True)
        sc.set_child(self.grid)
        self.cols = 2
        self.append(sc)
        self.finder.insert_child_after(self.build_modes(), self.drop)   # under the categories: no room left idle
        from .holdview import HoldView
        self.hold = HoldView(self)
        if not big:
            GLib.timeout_add_seconds(CHECK, self.check)

    # --- what the tiles show
    def build_modes(self):
        """Your currencies; what rose in 1, 3, 7, 10 days; worth holding: one of them at a time."""
        grid = Gtk.Grid(row_spacing=3, column_spacing=3, row_homogeneous=True, column_homogeneous=True)
        grid.add_css_class("modes")
        grid.set_vexpand(not self.big)      # in the bar they fill the column, in the window they stay small
        first, self.spans, self.mode_btns = None, [], {}

        def add(label, tip, mode, days, col, row, width):
            nonlocal first
            b = Gtk.ToggleButton(label=label)
            b.add_css_class("range")
            b.add_css_class("mode")
            b.set_tooltip_text(tip)
            if first:
                b.set_group(first)
            else:
                first = b
            b.set_active(mode == self.mode and (days is None or days == self.days))
            b.connect("toggled", self.on_mode, mode, days)
            b.connect("clicked", lambda *_: self.searching() and self.clear_search())
            b.days = days
            grid.attach(b, col, row, width, 1)
            return b
        # [Currencies][Hold 30 d] above [↑ 1 d][↑ 3 d][↑ 7 d][↑ 10 d]
        self.mode_btns["mine"] = add(T("Currencies"), T("Your currencies: price, change in 7 days. Click: chart"),
                                     "mine", None, 0, 0, 2)
        for i, days in enumerate(SPANS):
            tip = T("What rose most in the last day") if days == 1 else \
                T("What rose most in the last {days} days", days=days)
            self.spans.append(add(T("↑ {days} d", days=days), tip, "rise", days, i, 1, 1))
        self.mode_btns["hold"] = add(T("Hold {n} d", n=holding.HOLD),
                                     T("Worth holding for {n} days: what gained from this league day on in past "
                                       "leagues and rises now (an estimate, no promise)", n=holding.HOLD),
                                     "hold", None, 2, 0, 2)
        return grid

    def on_mode(self, btn, mode, days):
        if not btn.get_active() or (mode, days or self.days) == (self.mode, self.days) and not self.searching():
            return
        self.mode = mode
        if days is not None:
            self.days = days
        if not self.big:                # the window's choice is its own
            self.app.config["top_mode"] = mode
            self.app.config["top_days"] = self.days
            self.app.save_config()
        if mode != "mine":
            self.load()
        if not self.searching():
            self.render()
            self.scroll.get_vadjustment().set_value(0)

    def put(self, w, i):
        """The i-th tile: left to right, then the next row; three rows are in sight, the wheel scrolls down."""
        self.grid.attach(w, i % self.cols, i // self.cols, 1, 1)

    def fit_tiles(self):
        """As many whole columns as the room takes, each at least LEAST wide, three rows high."""
        room, high = self.scroll.get_width(), self.scroll.get_height()
        if room <= 0:
            return False
        least = BIG_LEAST if self.big else LEAST
        child = self.grid.get_first_child()
        while child:                    # a card whose content needs more (a long value) sets the width
            if isinstance(child, Gtk.Button):
                child.set_size_request(-1, -1)
                least = max(least, child.measure(Gtk.Orientation.HORIZONTAL, -1)[0])
            child = child.get_next_sibling()
        cols = max(1, (room + GAP) // (least + GAP))
        if cols != self.cols:
            self.cols = cols
            self.fill()
        w = least       # at least: homogeneous columns spread them over the room. More would widen the
        #                 room itself, as the scroller only scrolls down, and with it the whole bar
        h = BIG_ROW if self.big else max(20, (high - 3 * (ROWS - 1)) // ROWS) if high > 0 else -1
        child = self.grid.get_first_child()
        while child:
            child.set_size_request(w, h)
            child = child.get_next_sibling()
        return False

    def fit(self, width):
        """The tier's width for the search and its tags."""
        self.finder.set_size_request(max(160, width), -1)

    def rates_changed(self, err=None):
        """The bar has new rates or another currency is chosen: the price cards follow."""
        if self.mode == "mine" and not self.searching():
            self.render()

    def refresh(self):
        """The refresh button: the price histories too, if they are shown."""
        if self.mode != "mine" or self.searching():
            self.load(force=True)

    # --- the search
    def build_search(self):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.add_css_class("finder")
        col.set_size_request(SEARCH_WIDTH, -1)
        self.entry = e = Gtk.SearchEntry(placeholder_text=T("Search everything on poe.ninja…"))
        e.add_css_class("find-entry")
        e.set_tooltip_text(T("A name or a part of it, or a kind: omen, essence, body armour, ring …"))
        e.connect("search-changed", self.on_query)
        e.connect("stop-search", lambda *_: self.clear_search())
        col.append(e)
        # the categories: one drop-down, so the tiles keep the room
        self.tag_ids = [None] + [t[0] for t in finder.TAGS]
        names = [T("All categories")] + [T(t[1]) for t in finder.TAGS]
        self.drop = d = Gtk.DropDown.new_from_strings(names)
        d.add_css_class("find-drop")
        d.set_tooltip_text(T("Show everything of one kind: currency, omens, essences, body armour, rings …"))
        d.connect("notify::selected", self.on_drop)
        col.append(d)
        if not self.big:
            more = Gtk.Button(label=T("⤢ Market window"))
            more.add_css_class("range")
            more.add_css_class("find-more")
            more.set_valign(Gtk.Align.END)
            more.set_tooltip_text(T("The market in a window of its own: more tiles, a large chart and every detail"))
            more.connect("clicked", lambda *_: self.app.open_market())
            col.append(more)
        return col

    def searching(self):
        return bool(self.query or self.tag)

    def on_query(self, e):
        self.query = e.get_text().strip()
        self.show_search()

    def on_drop(self, d, _p):
        if self.quiet:
            return
        i = d.get_selected()
        self.tag = self.tag_ids[i] if 0 <= i < len(self.tag_ids) else None
        self.show_search()

    def set_tag(self, tid):
        """A category as if chosen in the drop-down (None: all)."""
        self.drop.set_selected(self.tag_ids.index(tid) if tid in self.tag_ids else 0)

    def clear_search(self):
        self.quiet = True
        self.drop.set_selected(0)
        self.quiet = False
        self.tag, self.query = None, ""
        if self.entry.get_text():
            self.entry.set_text("")
        self.show_search()

    def show_search(self):
        self.risers.book.reload()
        self.render()
        self.scroll.get_vadjustment().set_value(0)

    # --- when
    def shown(self):
        return self.get_mapped() and self.app.win.get_visible() and self.app.layers.get_visible_child() is not None \
            and self.is_ancestor(self.app.layers.get_visible_child())

    def check(self):
        if self.shown() and self.mode != "mine":        # the histories only while they are shown
            self.load()
        return True

    def open(self):
        """The layer came to the front."""
        self.render()
        self.hold.render()
        if self.mode != "mine":
            self.load()

    def load(self, force=False):
        """Fetch the prices in the background if they are due."""
        if self.big:                    # the bar's view loads them for both
            self.big.bar.load(force)
            return
        if self.loading or self.app.game != "poe2":
            return
        if not force and not (self.risers.stale() and time.time() - self.tried >= AGAIN):
            return
        self.loading, self.tried = True, time.time()
        self.say(T("Loading price histories…"))

        def tell(done, of):
            if done % 10 == 0 or done == of:
                GLib.idle_add(self.say, T("Loading price histories… {n} of {of}", n=done, of=of))

        def work():
            err = None
            try:
                self.risers.fetch(tell)
                self.risers.book.load_pictures()
            except Exception as e:
                err = str(e)
            GLib.idle_add(self.done, err)
        threading.Thread(target=work, daemon=True).start()

    def done(self, err):
        self.loading = False
        self.state = T("No price histories: {error}", error=err) if err else ""
        self.app.economy.save()
        self.render()
        self.hold.render()
        self.window_too()
        return False

    def window_too(self):
        """The market window shows the same histories."""
        win = getattr(self.app, "market_win", None)
        if win is not None and win.get_visible():
            win.view.state = self.state
            win.view.render()

    def say(self, text):
        self.state = text
        if not self.risers.goods:
            self.render()
            self.hold.render()
            self.window_too()
        return False

    # --- what
    def render(self):
        self.fill()
        self.fit_tiles()
        if not self.big and self.app.game == "poe2":      # what each thing does, once a week from the wiki
            names = [g["name"] for g in self.risers.book.data.get("goods", [])]
            self.wiki.load(names, lambda: GLib.idle_add(self.wiki_arrived))

    def wiki_arrived(self):
        if self.searching() or self.mode != "mine":
            self.render()
        self.window_too()
        return False

    def fill(self):
        child = self.grid.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.grid.remove(child)
            child = nxt
        poe2 = self.app.game == "poe2"
        self.finder.set_visible(poe2)       # the price book, the histories and the picks are PoE 2's
        for b in self.spans + [self.mode_btns["hold"]]:
            b.set_sensitive(poe2)
        if self.searching() and poe2:
            self.render_found()
            return
        if self.mode == "mine" or not poe2:
            self.render_mine()
            return
        if self.mode == "hold":
            self.render_hold()
            return
        found = top(self.risers.goods, self.days)
        for i, g in enumerate(found):
            self.put(self.tile(g, i + 1), i)
        if not found:
            self.note(self.state or T("Nothing rose in this time"))

    def render_mine(self):
        """Your currencies as the bar's price cards: the chosen one is framed, a click puts it into the chart."""
        series = (self.app.economy.data.get(self.app.game) or {}).get("series", [])
        for i, s in enumerate(series):
            b = self.app.rate_widget(s, on_click=self.big.show_currency if self.big else None)
            b.set_size_request(LEAST, -1)
            b.set_hexpand(True)
            self.put(b, i)
        if not series:
            self.note(T("Loading rates…"))

    def render_hold(self):
        """What is worth holding for a month, for crafting first, then the rest; the gain in the middle league."""
        from statistics import median
        day, goods = self.risers.day, self.risers.goods
        note = self.hold.note(day)
        if note:
            self.note(note)
            return
        self.hold.table = self.hold.table or holding.load()
        picks = [p for crafting in (True, False)
                 for p in holding.best(self.hold.table, [g for g in goods if holding.crafting(g) == crafting], day)]
        for i, (g, found) in enumerate(picks):
            self.put(self.tile(g, None, gain=median(found.values()) * 100, tip=self.hold.tooltip(g, found, day)), i)
        if not picks:
            self.note(T("Nothing fits today"))

    def render_found(self):
        found, n = finder.find(self.risers.book.data.get("goods", []), self.query, self.tag)
        logs = {(g["group"], g["name"], g.get("base", "")): g for g in self.risers.goods}
        for i, g in enumerate(found):
            riser = logs.get((g["group"], g["name"], g.get("base", "")))
            g = dict(g, points=riser["points"], change=riser["change"]) if riser else dict(g, points=[], change={})
            self.put(self.tile(g, None), i)
        if n > len(found):
            lbl = Gtk.Label(label=T("{n} more: type more to narrow it down", n=n - len(found)), wrap=True)
            lbl.add_css_class("status")
            lbl.set_size_request(LEAST, -1)
            self.put(lbl, len(found))
        if not found:
            self.note(T("Nothing found") if self.risers.book.data.get("goods") else
                      self.state or T("No prices yet: they are loading"))

    def note(self, text):
        lbl = Gtk.Label(label=text)
        lbl.add_css_class("status")
        lbl.set_hexpand(True)
        self.grid.attach(lbl, 0, 0, 1, 1)

    def tile(self, g, rank, gain=None, tip=None):
        b = Gtk.Button()
        b.add_css_class("rate")
        b.add_css_class("tile")
        b.set_overflow(Gtk.Overflow.HIDDEN)
        b.set_size_request(LEAST, -1)
        b.set_hexpand(True)
        over = Gtk.Overlay()
        over.set_child(Curve(cut(g["points"], self.days)))
        box = Gtk.Box(spacing=5, margin_start=5, margin_end=5)
        box.set_can_target(False)
        img = self.icon(g, ICON)
        if img is not None:
            box.append(img)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        text.set_hexpand(True)
        name = Gtk.Label(label=f"{rank}. {g['name']}" if rank else g["name"], xalign=0)
        name.add_css_class("rate-title")
        name.set_ellipsize(3)
        name.set_width_chars(4)
        row = Gtk.Box(spacing=4)
        price = Gtk.Label(label=self.risers.book.text(g["div"]), xalign=0)
        price.add_css_class("rate-value")
        price.set_hexpand(True)
        c, span = (gain, "") if gain is not None else (g["change"].get(self.days), "")
        if c is None and g.get("trend") is not None:     # no log of it: the price book's seven days
            c, span = g["trend"], " " + T("7 d")
        rise = Gtk.Label(label=(percent(c) + span) if c is not None else "", xalign=1)
        rise.add_css_class("up" if c is None or c >= LEAST_RISE else "down" if c <= -LEAST_RISE else "flat")
        row.append(price)
        row.append(rise)
        text.append(name)
        text.append(row)
        box.append(text)
        over.add_overlay(box)
        over.set_measure_overlay(box, True)
        b.set_child(over)
        b.set_tooltip_markup(tip or self.tooltip(g))
        self.wire(b, g)
        return b

    @staticmethod
    def icon(g, size):
        pb = grey_icon(picture(g["image"]), size, True)
        if pb is None:
            return None
        img = Gtk.Image.new_from_paintable(Gdk.Texture.new_for_pixbuf(pb))
        img.set_pixel_size(size)
        return img

    def wire(self, b, g):
        """Click: the good in the chart, right-click: its wiki page."""
        b.connect("clicked", lambda *_: self.chart(g))
        rc = Gtk.GestureClick(button=3)
        rc.connect("pressed", lambda *_: self.app.open_wiki(g["name"]))
        b.add_controller(rc)

    def chart(self, g):
        """The good in the chart; a good found by the search may first need its price history."""
        show = self.big.show_good if self.big else self.app.show_good
        if g.get("points"):
            show(self.series(g), g)
            return

        def work():
            try:
                pts = self.risers.points(g)
            except Exception:
                pts = None
            GLib.idle_add(lambda: show(self.series(dict(g, points=pts or [])), g) and False)
        threading.Thread(target=work, daemon=True).start()

    def tooltip(self, g):
        esc = GLib.markup_escape_text
        head = f"<b>{esc(g['name'])}</b>  ·  {esc(self.risers.book.text(g['div']))}"
        if g.get("base"):
            head += f"  <small>({esc(g['base'])})</small>"
        lines = [head]
        kind = g.get("kind") or finder.kind_of(g)
        if kind:
            lines.append(f"<small>{esc(T(kind))}</small>")
        for line in wikiinfo.lines(self.wiki.get(g["name"])):      # what it does
            lines.append(f"<span foreground='#b3dbf5'>{esc(line)}</span>")
        for v in g.get("variants", ()):
            what = v.get("base") or ""
            lines.append(f"<small>{esc(what + (' · ' if what else ''))}{esc(self.risers.book.text(v['div']))}</small>")
        if g["change"]:
            spans = []
            for d in SPANS:
                c = g["change"].get(d)
                part = f"{esc(T(f'{d} d'))}: {'–' if c is None else percent(c)}"
                spans.append(f"<b>{part}</b>" if d == self.days else part)
            lines.append("  ·  ".join(spans))
        elif g.get("trend") is not None:
            lines.append(f"{esc(T('7 d'))}: {percent(g['trend'])}")
        if g["group"] in UNIQUES:
            much = T("{n} offers", n=g.get("offers") or 0)
        else:
            much = T("Volume {vol} Div", vol=f"{g.get('traded') or 0:,.0f}")
        when = datetime.fromtimestamp(self.risers.fetched or self.risers.book.fetched).strftime("%H:%M")
        lines += [f"<small>{esc(much)}  ·  {esc(T('as of {when}', when=when))}</small>",
                  f"<small>{esc(T('Change measured in Divine Orbs'))}</small>",
                  f"<small>{esc(T('Click: chart · Right-click: wiki'))}</small>"]
        return "\n".join(lines)

    @staticmethod
    def series(g):
        """The good as the chart wants it."""
        days = g["group"] in UNIQUES
        return {"id": f"top:{g['name']}:{g.get('base', '')}", "label": g["name"], "unit": "Div", "hist_unit": "Div",
                "icon": picture(g["image"]), "current": g["div"], "change7": g["change"].get(7),
                "history": [[datetime.fromtimestamp(t).strftime("%Y-%m-%d"), v] for t, v in g["points"]] if days else [],
                "fine": None if days else g["points"]}

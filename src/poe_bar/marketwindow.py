"""The market window: the bar's market (topview.py) with room to spare.

Above, the same search, categories and modes with as many tiles as there are, scrolling down; below,
a card with every detail of the chosen thing beside a large price chart. It is a window of its own
(title "PoE Bar Market"): the bar's layout script leaves it alone, it can be moved and resized, and
closing it only hides it. It shares the bar's prices and histories, so it loads nothing twice.
"""
import threading
import urllib.parse
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import finder, wikiinfo  # noqa: E402
from .chart import PALETTES, Chart  # noqa: E402
from .gfx import DECO  # noqa: E402
from .i18n import T  # noqa: E402
from .pricebook import UNIQUES  # noqa: E402
from .risers import SPANS  # noqa: E402
from .topview import TopView, percent  # noqa: E402

TITLE = "PoE Bar Market"
SIZE = (1500, 860)
CARD = 340          # px: the details beside the chart
CHART = 250         # px: the height of the lower half: the tiles get the rest


class MarketWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(title=TITLE)
        self.app, self.bar = app, app.topview
        self.set_default_size(*SIZE)
        self.set_hide_on_close(True)
        self.add_css_class("poebar")
        self.add_css_class("market-window")
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.add_css_class("barroot")
        for side in ("top", "bottom", "start", "end"):
            getattr(root, f"set_margin_{side}")(0)
        bar = Gtk.Box(spacing=8)            # no frame over the game: its own title and close button
        bar.set_margin_start(12)
        bar.set_margin_end(10)
        bar.set_margin_top(8)
        title = Gtk.Label(label=T("Market"), xalign=0)
        title.add_css_class("g-head")
        title.set_hexpand(True)
        bar.append(title)
        close = Gtk.Button(label=T("✕ Close"))
        close.add_css_class("range")
        close.set_tooltip_text(T("Back to the game (Esc)"))
        close.connect("clicked", lambda *_: self.hide())
        bar.append(close)
        root.append(bar)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _c, key, _code, _m: key == 0xff1b and (self.hide() or True))
        self.add_controller(keys)
        self.view = TopView(app, big=self)
        self.view.set_vexpand(True)
        self.view.set_margin_start(10)
        self.view.set_margin_end(10)
        self.view.set_margin_top(2)
        root.append(self.view)

        low = Gtk.Box(spacing=10)
        low.set_size_request(-1, CHART)
        low.set_vexpand(False)          # the tiles take what the window has beyond it
        low.set_margin_start(10)
        low.set_margin_end(10)
        low.set_margin_bottom(10)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        card.add_css_class("runcard")
        card.set_size_request(CARD, -1)
        self.head = Gtk.Label(xalign=0)
        self.head.add_css_class("g-head")
        self.head.set_ellipsize(3)
        self.name = Gtk.Label(xalign=0)
        self.name.add_css_class("run-zone")
        self.name.set_ellipsize(3)
        self.value = Gtk.Label(xalign=0)
        self.value.add_css_class("run-time")
        self.facts = Gtk.Label(xalign=0, yalign=0, wrap=True)
        self.facts.add_css_class("market-facts")
        self.facts.set_vexpand(True)
        facts = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        facts.set_vexpand(True)
        facts.set_child(self.facts)
        links = Gtk.Box(spacing=4, homogeneous=True)       # more about it, in the browser over the game
        self.wiki_btn = Gtk.Button(label=T("Wiki"))
        self.db_btn = Gtk.Button(label="poe2db")
        for b, site in ((self.wiki_btn, "wiki"), (self.db_btn, "db")):
            b.add_css_class("range")
            b.set_sensitive(False)
            b.connect("clicked", lambda _b, w=site: self.more(w))
            links.append(b)
        for w in (self.head, self.name, self.value, facts, links):
            card.append(w)
        low.append(card)
        self.chart = Chart()
        low.append(self.chart)
        ranges = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, homogeneous=True)
        first = None
        for label, days in (("3 d", 3), ("7 d", 7), ("14 d", 14), ("30 d", 30), ("All", 0)):
            b = Gtk.ToggleButton(label=T(label))
            b.add_css_class("range")
            b.set_tooltip_text(T("the whole league") if days == 0 else T("the last {days} days", days=days))
            if first:
                b.set_group(first)
            else:
                first = b
            b.set_active(days == 30)
            b.connect("toggled", lambda btn, d=days: btn.get_active() and self.chart.set_days(d))
            ranges.append(b)
        low.append(ranges)
        root.append(low)
        self.set_child(root)
        self.loading, self.chosen = set(), None
        self.say(T("Click a tile: its price history and every detail"), "", "", "")
        self.chosen = None

    # --- shown
    def open(self):
        g = self.app.game
        for k in ("poe1", "poe2"):
            self.remove_css_class(f"theme-{k}")
        self.add_css_class(f"theme-{g}")
        self.chart.pal = PALETTES.get(g, PALETTES["poe2"])
        self.chart.glow = DECO[g]["glow"]
        self.view.render()
        if self.view.mode != "mine":
            self.bar.load()
        self.present()

    def more(self, site):
        """The chosen thing's page at the wiki or at poe2db."""
        if not self.chosen:
            return
        if site == "wiki":
            self.app.open_wiki(self.chosen)
        else:
            self.app.on_link(None, "https://poe2db.tw/us/" + urllib.parse.quote(self.chosen.replace(" ", "_")))

    def fluff(self, name):
        """The wiki's lines of it: what it does, its modifiers, its flavour text (in italics)."""
        esc = GLib.markup_escape_text
        e = self.bar.wiki.get(name)
        if not e:
            return []
        out = [f"<span foreground='#b3dbf5'>{esc(line)}</span>" for line in wikiinfo.lines(e, most=20)]
        if e.get("flavour"):
            out.append(f"<i>{esc(e['flavour'])}</i>")
        return out + [""]

    def say(self, head, name, value, facts):
        self.chosen = name or None
        for b in (self.wiki_btn, self.db_btn):
            b.set_sensitive(bool(name))
        self.head.set_label(head)
        self.name.set_label(name)
        self.value.set_label(value)
        self.facts.set_markup(facts)

    # --- a tile was clicked
    def show_good(self, series, g=None):
        """A good of the price book: its history in the chart, all the book and the logs know beside it."""
        esc = GLib.markup_escape_text
        book = self.bar.risers.book
        self.chart.set_series(series)
        if g is None:
            self.say("", series["label"], "", "")
            return False
        kind = g.get("kind") or finder.kind_of(g)
        head = " · ".join(x for x in (T(kind) if kind else "", g.get("base") or "") if x)
        lines = self.fluff(g["name"])
        change = g.get("change") or {}
        if change:
            lines.append("  ·  ".join(f"{esc(T(f'{d} d'))}: <b>{'–' if change.get(d) is None else percent(change[d])}</b>"
                                      for d in SPANS))
        if g.get("trend") is not None:
            lines.append(esc(T("poe.ninja, 7 days: {change}", change=percent(g["trend"]))))
        if g["group"] in UNIQUES:
            lines.append(esc(T("{n} offers", n=g.get("offers") or 0)))
        elif g.get("traded") is not None:
            lines.append(esc(T("Volume {vol} Div", vol=f"{g['traded']:,.0f}")))
        for v in g.get("variants", ()):
            lines.append(esc(f"{v.get('base') or v['name']}: {book.text(v['div'])}"))
        if not self.bar.wiki.get(g["name"]):       # the wiki's modifiers stand above; else poe.ninja's
            for m in g.get("mods") or ():
                lines.append(f"<small>{esc(m)}</small>")
        when = self.bar.risers.fetched or book.fetched
        if when:
            lines.append(f"<small>{esc(T('as of {when}', when=datetime.fromtimestamp(when).strftime('%H:%M')))}</small>")
        lines.append(f"<small>{esc(T('Change measured in Divine Orbs'))}</small>")
        self.say(head, g["name"], book.text(g["div"]), "\n".join(lines))
        return False

    def show_currency(self, s):
        """One of your currencies: its days and hours in the chart, fetched if the bar has not yet."""
        esc = GLib.markup_escape_text
        unit = s.get("unit", "")
        lines = self.fluff(s["label"])
        from .app import change7, flip_text, fmt
        ch = change7(s)
        if ch is not None:
            lines.append(esc(T("Change in 7 days")) + f": <b>{ch:+.1f} %</b>")
        for k in ("desc", "help"):
            if s.get(k) and not (k == "desc" and self.bar.wiki.get(s["label"])):    # (the wiki said it above)
                lines.append(esc(s[k]))
        flip = flip_text(s)
        if flip:
            lines.append(flip)
        self.say(s.get("category") or "", s["label"], f"{fmt(s['current'])} {unit}", "\n".join(lines))
        self.chart.set_series(s)
        if s.get("history"):
            return
        key = s.get("id")
        if key in self.loading:
            return
        self.loading.add(key)
        game, d = self.app.game, self.app.economy.data.get(self.app.game) or {}

        def work():
            fine = hist = hunit = None
            try:
                hist, hunit = self.app.economy.fetch_history(game, d.get("league"), key, s.get("pair", "divine"), unit)
                try:
                    fine = self.app.economy.fetch_hourly(game, d.get("league"), s["label"], unit, s["current"])
                except Exception:
                    fine = None
            except Exception:
                hist = None
            GLib.idle_add(done, hist, unit if fine else hunit, fine)

        def done(hist, hunit, fine):
            self.loading.discard(key)
            if hist:
                self.chart.set_series(dict(s, history=hist, fine=fine, hist_unit=hunit))
            return False
        threading.Thread(target=work, daemon=True).start()

"""The card "Worth holding" in the layer Top 30: what to buy and keep for a month (holding.py), on the
left what one can craft with, on the right everything else."""
from statistics import median

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import holding  # noqa: E402
from .i18n import T  # noqa: E402
from .topview import percent  # noqa: E402

ICON = 16


class HoldView(Gtk.Box):
    def __init__(self, top):
        super().__init__(spacing=10, homogeneous=True)
        self.top = top
        self.add_css_class("runcard")
        self.set_hexpand(False)
        self.table = None
        self.columns = []
        for head in (T("Hold {n} d: crafting", n=holding.HOLD), T("Hold {n} d: other", n=holding.HOLD)):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            title = Gtk.Label(label=head, xalign=0)
            title.add_css_class("g-head")
            title.set_ellipsize(3)
            title.set_max_width_chars(12)
            rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, homogeneous=True)
            rows.set_vexpand(True)
            col.append(title)
            col.append(rows)
            self.append(col)
            self.columns.append(rows)

    def note(self, day):
        """Why there are no picks, or None."""
        r = self.top.risers
        if not r.goods:
            return self.top.state or T("Loading price histories…")
        if day is None:
            return T("The start of the league is not known")
        if day < holding.FIRST:
            return T("Picks from league day {n} on, today is day {day}", n=holding.FIRST, day=day)
        if day > holding.LAST:
            return T("From league day {n} on, past leagues say nothing reliable any more", n=holding.LAST + 1)
        return None

    def render(self):
        day, goods = self.top.risers.day, self.top.risers.goods
        note = self.note(day)
        for i, rows in enumerate(self.columns):
            while (child := rows.get_first_child()) is not None:
                rows.remove(child)
            picks = []
            if note is None:
                self.table = self.table or holding.load()
                picks = holding.best(self.table, [g for g in goods if holding.crafting(g) == (i == 0)], day)
            for g, found in picks:
                rows.append(self.row(g, found, day))
            if not picks and (i == 0 or note is None):
                text = Gtk.Label(label=note or T("Nothing fits today"), xalign=0)
                text.add_css_class("status")
                text.set_wrap(True)
                text.set_max_width_chars(20)
                rows.append(text)

    def row(self, g, found, day):
        b = Gtk.Button()
        b.add_css_class("hold")
        box = Gtk.Box(spacing=5)
        img = self.top.icon(g, ICON)
        if img is not None:
            box.append(img)
        name = Gtk.Label(label=g["name"], xalign=0)
        name.add_css_class("rate-title")
        name.set_ellipsize(3)
        name.set_max_width_chars(10)
        name.set_hexpand(True)
        gain = Gtk.Label(label=percent(median(found.values()) * 100), xalign=1)
        gain.add_css_class("up")
        box.append(name)
        box.append(gain)
        b.set_child(box)
        b.set_tooltip_markup(self.tooltip(g, found, day))
        self.top.wire(b, g)
        return b

    def tooltip(self, g, found, day):
        esc = GLib.markup_escape_text
        lines = [f"<b>{esc(g['name'])}</b>  ·  {esc(self.top.risers.book.text(g['div']))}",
                 esc(T("In past leagues, bought on day {day} and held for {n} days:", day=day, n=holding.HOLD))]
        lines += [f"  {esc(league)}: <b>{percent(gain * 100)}</b>" for league, gain in found.items()]
        lines += [esc(T("This league, last {n} days: {change}", n=holding.RISING,
                        change=percent(g["change"][holding.RISING]))),
                  "<small>" + esc(T("Shown is the middle league, measured in Divine Orbs. An estimate, no promise: "
                                    "a patch can change everything.")) + "</small>",
                  f"<small>{esc(T('Click: chart · Right-click: wiki'))}</small>"]
        return "\n".join(lines)

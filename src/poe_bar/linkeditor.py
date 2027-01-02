"""Link editor (settings → Links): your own links per game, after the bar's own ones.

Config: "extra_links_poe1" / "extra_links_poe2", lists of [name, url]. A row has a grip to
drag it to another place, the name, the URL, up / down and delete. Changes are saved as you
type (debounced) and the bar's links are built anew. A URL must start with http:// or
https://; a row with a wrong one is marked and not saved until it is right.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, GObject, Gtk  # noqa: E402

from .i18n import T  # noqa: E402

GAMES = (("poe1", "Path of Exile 1"), ("poe2", "Path of Exile 2"))


def valid_url(url):
    u = url.strip().lower()
    return (u.startswith("https://") or u.startswith("http://")) and len(u) > 10 and " " not in u


class LinkEditor(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.app = app
        self.pending = None
        top = Gtk.Box(spacing=10)
        self.games = [g for g, _n in GAMES]
        self.game_dd = Gtk.DropDown.new_from_strings([n for _g, n in GAMES])
        self.game = app.current_game() if app.current_game() in self.games else "poe2"
        self.game_dd.set_selected(self.games.index(self.game))
        self.game_dd.connect("notify::selected", self.on_game)
        add = Gtk.Button(label=T("+ Add link"))
        add.connect("clicked", lambda *_: self.add_row("", "", focus=True))
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        top.append(self.game_dd)
        top.append(spacer)
        top.append(add)
        self.append(top)
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.list.add_css_class("boxed-list")
        empty = Gtk.Label(label=T("No links of your own yet."))
        empty.add_css_class("status")
        empty.set_margin_top(10)
        empty.set_margin_bottom(10)
        self.list.set_placeholder(empty)
        drop = Gtk.DropTarget.new(GObject.TYPE_INT, Gdk.DragAction.MOVE)
        drop.connect("drop", self.on_drop)
        self.list.add_controller(drop)
        self.append(self.list)
        self.load()

    # --- rows
    def links(self):
        return [list(x)[:2] for x in self.app.config.get(f"extra_links_{self.game}", []) if len(x) >= 2]

    def load(self):
        child = self.list.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            if isinstance(child, Gtk.ListBoxRow):
                self.list.remove(child)
            child = nxt
        for name, url in self.links():
            self.add_row(name, url)

    def rows(self):
        out, child = [], self.list.get_first_child()
        while child:
            if isinstance(child, Gtk.ListBoxRow) and hasattr(child, "name_e"):
                out.append(child)
            child = child.get_next_sibling()
        return out

    def add_row(self, name, url, focus=False):
        row = Gtk.ListBoxRow()
        b = Gtk.Box(spacing=6)
        for m in (b.set_margin_start, b.set_margin_end, b.set_margin_top, b.set_margin_bottom):
            m(4)
        grip = Gtk.Image.new_from_icon_name("list-drag-handle-symbolic")
        grip.set_tooltip_text(T("Drag to change the order"))
        grip.set_cursor_from_name("grab")
        row.name_e = Gtk.Entry(text=name, placeholder_text=T("Name"))
        row.name_e.set_width_chars(14)
        row.url_e = Gtk.Entry(text=url, placeholder_text="https://…")
        row.url_e.set_hexpand(True)
        for e in (row.name_e, row.url_e):
            e.connect("changed", lambda *_: self.changed())
        up = Gtk.Button.new_from_icon_name("go-up-symbolic")
        up.set_tooltip_text(T("Further up (further left on the bar)"))
        up.connect("clicked", lambda *_: self.shift(row, -1))
        down = Gtk.Button.new_from_icon_name("go-down-symbolic")
        down.set_tooltip_text(T("Further down (further right on the bar)"))
        down.connect("clicked", lambda *_: self.shift(row, 1))
        rm = Gtk.Button.new_from_icon_name("user-trash-symbolic")
        rm.set_tooltip_text(T("Delete this link"))
        rm.connect("clicked", lambda *_: (self.list.remove(row), self.changed()))
        for w in (grip, row.name_e, row.url_e, up, down, rm):
            b.append(w)
        row.set_child(b)
        drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        drag.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value(
            GObject.Value(GObject.TYPE_INT, self.rows().index(row))))
        drag.connect("drag-begin", lambda src, _d: src.set_icon(Gtk.WidgetPaintable.new(row), 20, 12))
        grip.add_controller(drag)
        self.list.append(row)
        self.check(row)
        if focus:
            row.name_e.grab_focus()
        return row

    def check(self, row):
        ok = not row.url_e.get_text().strip() or valid_url(row.url_e.get_text())
        if ok:
            row.url_e.remove_css_class("error")
            row.url_e.set_tooltip_text(None)
        else:
            row.url_e.add_css_class("error")
            row.url_e.set_tooltip_text(T("A link starts with https:// (or http://)"))

    # --- changes
    def shift(self, row, delta):
        rows = self.rows()
        i = rows.index(row)
        j = i + delta
        if 0 <= j < len(rows):
            self.list.remove(row)
            self.list.insert(row, j)
            self.changed()

    def on_drop(self, _t, value, _x, y):
        rows = self.rows()
        if not isinstance(value, int) or not 0 <= value < len(rows):
            return False
        row = rows[value]
        target = self.list.get_row_at_y(int(y))
        j = rows.index(target) if target in rows else len(rows) - 1
        if target is not None:
            alloc = target.get_allocation()
            if y > alloc.y + alloc.height / 2 and j < value:
                j += 1
        self.list.remove(row)
        self.list.insert(row, max(0, min(j, len(rows) - 1)))
        self.changed()
        return True

    def on_game(self, dd, _p):
        self.flush()
        self.game = self.games[dd.get_selected()]
        self.load()

    def changed(self):
        for row in self.rows():
            self.check(row)
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(400, self.save)

    def flush(self):
        if self.pending:
            GLib.source_remove(self.pending)
            self.save()

    def save(self):
        self.pending = None
        out = []
        for row in self.rows():
            name, url = row.name_e.get_text().strip(), row.url_e.get_text().strip()
            if name and valid_url(url):
                out.append([name, url])
        key = f"extra_links_{self.game}"
        if out:
            self.app.config[key] = out
        else:
            self.app.config.pop(key, None)
        self.app.save_config()
        if self.game == self.app.game:
            self.app.render_game()
        return False

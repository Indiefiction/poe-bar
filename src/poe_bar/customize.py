"""Customize window: the bar's modules (app.MODULES) arranged by the user.

Four columns: the three layers (main, chart, guide) and "Hidden". A column lists its modules
from left to right as they stand in the bar. A module moves by drag and drop (within a
column: other place; onto another column: other layer, or hidden), with its ◀ ▶ buttons, or
with its layer menu. Its size is a factor on the automatic width (50-200 %). Locked modules
stay in their layer and cannot be hidden: every layer keeps its way back and to the settings.

Every change is applied to the bar at once and saved (config "layout", "module_size",
"statues").
"""
import gi

from .i18n import T

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, GObject, Gtk  # noqa: E402

HIDDEN = "hidden"


class CustomizeWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(title=T("PoE Bar – Customize"))
        from .app import LAYERS, MODULES, SIZE_MAX, SIZE_MIN
        self.app, self.MODULES, self.LAYERS = app, MODULES, LAYERS
        self.SIZE_MIN, self.SIZE_MAX = SIZE_MIN, SIZE_MAX
        self.add_css_class("settings")
        self.set_default_size(1180, -1)
        self.columns = [(key, T("{layer} layer", layer=T(label))) for key, label in LAYERS] + [(HIDDEN, T("Hidden"))]
        self.short = [T(label) for _k, label in LAYERS] + [T("Hidden")]  # for the layer menus
        self.lay = {k: list(v) for k, v in app.bar_layout().items()}
        self.lay[HIDDEN] = app.hidden_modules()
        self.sizes = {mid: app.module_size(mid) for mid in MODULES}
        self.pending = None

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in (box.set_margin_start, box.set_margin_end, box.set_margin_top, box.set_margin_bottom):
            m(20)
        self.set_child(box)
        title = Gtk.Label(label=T("Customize the bar"), xalign=0)
        title.add_css_class("set-title")
        box.append(title)
        hint = Gtk.Label(xalign=0, wrap=True, label=T(
            "Each layer lists its parts from left to right. Drag a part to another place, into "
            "another layer or to Hidden; or use ◀ ▶ and its layer menu. Size: wider or narrower than "
            "the automatic width. Parts marked “stays” keep their layer. Changes apply at once."))
        hint.add_css_class("status")
        box.append(hint)

        cols = Gtk.Box(spacing=12, homogeneous=True)
        box.append(cols)
        self.lists = {}
        for key, label in self.columns:
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            head = Gtk.Label(label=label, xalign=0)
            head.add_css_class("set-label")
            col.append(head)
            lb = Gtk.ListBox()
            lb.set_selection_mode(Gtk.SelectionMode.NONE)
            lb.add_css_class("boxed-list")
            lb.set_vexpand(True)
            lb.set_size_request(-1, 220)
            placeholder = Gtk.Label(label="drop parts here", xalign=0.5)
            placeholder.add_css_class("status")
            placeholder.set_margin_top(12)
            placeholder.set_margin_bottom(12)
            lb.set_placeholder(placeholder)
            drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
            drop.connect("drop", self.on_drop, key, lb)
            lb.add_controller(drop)
            col.append(lb)
            cols.append(col)
            self.lists[key] = lb

        foot = Gtk.Box(spacing=12)
        self.statues = Gtk.Switch(active=bool(app.config.get("statues", True)))
        self.statues.set_valign(Gtk.Align.CENTER)
        self.statues.connect("notify::active", lambda *_: self.apply())
        sl = Gtk.Label(label=T("Statues at both ends (on wide screens)"), xalign=0)
        sl.set_hexpand(True)
        reset = Gtk.Button(label=T("Reset to default"))
        reset.add_css_class("range")
        reset.connect("clicked", self.on_reset)
        close = Gtk.Button(label=T("Close"))
        close.add_css_class("range")
        close.connect("clicked", lambda *_: self.close())
        for w in (self.statues, sl, reset, close):
            foot.append(w)
        box.append(foot)
        self.fill()

    # --- the lists
    def fill(self):
        for key, lb in self.lists.items():
            child = lb.get_first_child()
            while child:
                nxt = child.get_next_sibling()
                if isinstance(child, Gtk.ListBoxRow):
                    lb.remove(child)
                child = nxt
            for i, mid in enumerate(self.lay[key]):
                lb.append(self.row(key, mid, i))

    def row(self, key, mid, index):
        m = self.MODULES[mid]
        locked = m.get("locked")
        row = Gtk.ListBoxRow()
        row.mid = mid
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for mm in (outer.set_margin_start, outer.set_margin_end, outer.set_margin_top, outer.set_margin_bottom):
            mm(6)
        top = Gtk.Box(spacing=6)
        name = Gtk.Label(label=T(m["name"]), xalign=0, wrap=True)
        name.set_hexpand(True)
        name.set_tooltip_text(T("Drag to move; stays in this layer") if locked else T("Drag to move"))
        top.append(name)
        if locked:
            st = Gtk.Label(label=T("stays"))
            st.add_css_class("status")
            top.append(st)
        outer.append(top)
        b = Gtk.Box(spacing=6)
        outer.append(b)
        if key != HIDDEN:
            left = Gtk.Button(label="◀")
            left.set_tooltip_text(T("Further left"))
            left.set_sensitive(index > 0)
            left.connect("clicked", lambda *_: self.shift(key, mid, -1))
            right = Gtk.Button(label="▶")
            right.set_tooltip_text(T("Further right"))
            right.set_sensitive(index < len(self.lay[key]) - 1)
            right.connect("clicked", lambda *_: self.shift(key, mid, 1))
            size = Gtk.SpinButton.new_with_range(self.SIZE_MIN * 100, self.SIZE_MAX * 100, 10)
            size.set_value(round(self.sizes.get(mid, 1.0) * 100))
            size.set_tooltip_text(T("Width in % of the automatic width"))
            size.connect("value-changed", lambda sp: self.on_size(mid, sp.get_value()))
            pct = Gtk.Label(label="%")
            pct.add_css_class("status")
            for w in (left, right, size, pct):
                w.set_valign(Gtk.Align.CENTER)
                b.append(w)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        b.append(spacer)
        if not locked:
            dd = Gtk.DropDown.new_from_strings(self.short)
            dd.set_selected([k for k, _l in self.columns].index(key))
            dd.set_tooltip_text(T("Layer"))
            dd.set_valign(Gtk.Align.CENTER)
            dd.connect("notify::selected",
                       lambda d, _p: self.move(mid, self.columns[d.get_selected()][0], None))
            b.append(dd)
        row.set_child(outer)

        drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        drag.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value(mid))
        drag.connect("drag-begin", lambda src, _d: src.set_icon(Gtk.WidgetPaintable.new(row), 20, 12))
        row.add_controller(drag)
        row.set_cursor_from_name("grab")
        return row

    # --- changes
    def key_of(self, mid):
        for key, ids in self.lay.items():
            if mid in ids:
                return key
        return None

    def move(self, mid, to, index):
        """mid into column `to` at `index` (None: at the end)."""
        locked = self.MODULES[mid].get("locked")
        if locked and to != locked:
            return False
        frm = self.key_of(mid)
        if frm is None:
            return False
        old = self.lay[frm].index(mid)
        if frm == to and index is not None and index > old:
            index -= 1
        self.lay[frm].remove(mid)
        dest = self.lay[to]
        dest.insert(len(dest) if index is None else max(0, min(index, len(dest))), mid)
        GLib.idle_add(lambda: (self.fill(), False)[1])  # not from inside the row's own signal
        self.apply()
        return True

    def shift(self, key, mid, delta):
        ids = self.lay[key]
        i = ids.index(mid)
        j = i + delta
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            GLib.idle_add(lambda: (self.fill(), False)[1])  # not from inside the button's own signal
            self.apply()

    def on_drop(self, _target, value, _x, y, key, lb):
        mid = value if isinstance(value, str) else None
        if mid not in self.MODULES:
            return False
        row = lb.get_row_at_y(int(y))
        if row is None:
            index = None
        else:
            index = row.get_index()
            alloc = row.get_allocation()
            if y > alloc.y + alloc.height / 2:
                index += 1
        return self.move(mid, key, index)

    def on_size(self, mid, percent):
        self.sizes[mid] = percent / 100
        self.apply(delay=200)

    def on_reset(self, *_):
        from .app import DEFAULT_LAYOUT
        self.lay = {k: [m for m in v if not (self.MODULES[m].get("pc") and self.app.standalone)]
                    for k, v in DEFAULT_LAYOUT.items()}
        placed = {m for v in self.lay.values() for m in v}
        self.lay[HIDDEN] = [m for m, d in self.MODULES.items()
                            if m not in placed and not (d.get("pc") and self.app.standalone)]
        self.sizes = {m: 1.0 for m in self.MODULES}
        self.statues.set_active(True)
        self.fill()
        self.apply()

    def apply(self, delay=0):
        """To the bar (debounced for the size spinners)."""
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = None

        def go():
            self.pending = None
            lay = {k: list(v) for k, v in self.lay.items() if k != HIDDEN}
            self.app.set_bar_layout(lay, self.sizes, self.statues.get_active())
            return False

        if delay:
            self.pending = GLib.timeout_add(delay, go)
        else:
            go()

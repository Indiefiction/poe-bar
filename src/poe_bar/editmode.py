"""Edit mode: arrange the bar's modules directly on the bar.

An EditOverlay lies over the layers (in the same Gtk.Overlay as the frieze) while editing;
the modules themselves are not changed, the overlay reads where they are (compute_bounds)
and draws over them: a dashed frame and the name per module, × to hide it (a lock on the
ones that stay), a handle on the right edge for its width. Dragging a module shows a
translucent copy under the pointer and a glowing line where it will land: between modules,
on a layer tab (hovering a tab half a second shows that layer), or on the "Hidden" tray.
The EditToolbar on top has the layer tabs, the hidden modules as chips (drag one into the
bar, or click it to add it at the end), Undo (Ctrl+Z), Default, statues, the list window
and Done (Esc). Right-click on a module: hide, move to a layer, reset its width.

All changes go through the shared LayoutModel (layoutmodel.py) and are applied and saved
by app.set_bar_layout.
"""
import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Graphene, Gtk, Pango, PangoCairo  # noqa: E402

from .i18n import T  # noqa: E402
from .layoutmodel import HIDDEN  # noqa: E402

GRIP = 10          # px at a module's right edge that resize it
DRAG_START = 5     # px the pointer must travel before a press becomes a drag
TAB_HOVER_MS = 500  # hovering a layer tab this long while dragging shows that layer
ACCENT = {"poe1": (1.0, 0.70, 0.40), "poe2": (0.70, 0.86, 0.96)}


def _rect(widget, target):
    ok, r = widget.compute_bounds(target)
    if not ok:
        return None
    return (r.origin.x, r.origin.y, r.size.width, r.size.height)


def _inside(pt, rect):
    return rect is not None and rect[0] <= pt[0] < rect[0] + rect[2] and rect[1] <= pt[1] < rect[1] + rect[3]


class EditOverlay(Gtk.Widget):
    """Draws the edit frames over the shown layer and handles moving and resizing."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.set_visible(False)
        self.add_css_class("edit-overlay")
        self.hover = None        # module under the pointer
        self.press = None        # {"mid", "x", "y", "mode": move | resize | hide, "from"}
        self.drag = None         # the press once it moved: + "px", "py", "paint", "w0", "base"
        self.target = None       # where a drop would go: ("layer", key, index, line_x) | ("tab", key) | ("hidden",)
        self.tab_timer = None
        self.apply_src = None
        self.toolbar = None      # EditToolbar, set by the app

        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.on_motion)
        motion.connect("leave", lambda *_: self.set_hover(None))
        self.add_controller(motion)
        drag = Gtk.GestureDrag(button=1)
        drag.connect("drag-begin", self.on_begin)
        drag.connect("drag-update", self.on_update)
        drag.connect("drag-end", self.on_end)
        self.add_controller(drag)
        menu = Gtk.GestureClick(button=3)
        menu.connect("pressed", self.on_menu)
        self.add_controller(menu)
        self.actions = Gio.SimpleActionGroup()
        for name, fn in (("hide", self.act_hide), ("move", self.act_move), ("resetw", self.act_reset_width)):
            a = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            a.connect("activate", fn)
            self.actions.add_action(a)
        self.insert_action_group("edit", self.actions)

    # --- where things are
    def layer(self):
        return self.app.layers.get_visible_child_name()

    def module_rects(self):
        """[(mid, (x, y, w, h))] of the shown layer's modules, left to right."""
        out = []
        for mid in self.app.bar_layout().get(self.layer(), []):
            w = self.app.modules.get(mid)
            if w is None or w.get_parent() is None or not w.get_mapped():
                continue
            r = _rect(w, self)
            if r and r[2] > 2:
                out.append((mid, r))
        return out

    def hit(self, x, y):
        """(mid, rect, part) under the point; part: "close", "grip" or "body"."""
        for mid, r in self.module_rects():
            if _inside((x, y), r):
                cx, cy = self.close_center(r)
                if math.hypot(x - cx, y - cy) <= (10 if not self.small(r) else 8):
                    return mid, r, "close"
                if self.resizable(mid) and x >= r[0] + r[2] - GRIP:
                    return mid, r, "grip"
                return mid, r, "body"
        return None, None, None

    def resizable(self, mid):
        """Cards with a width of their own have a width handle (buttons follow their block)."""
        m = self.app.MODULES.get(mid, {})
        return m.get("kind") == "card" and not m.get("flex")

    def small(self, r):
        """Too small for its name and × all the time: only under the pointer."""
        return r[2] < 110 or r[3] < 60

    @staticmethod
    def close_center(r):
        d = 13 if r[2] >= 40 and r[3] >= 40 else 8
        return (r[0] + r[2] - d, r[1] + r[3] - d)

    def accent(self):
        return ACCENT.get(self.app.game, ACCENT["poe2"])

    # --- pointer
    def set_hover(self, mid):
        if mid != self.hover:
            self.hover = mid
            self.queue_draw()

    def on_motion(self, _c, x, y):
        if self.drag:
            return
        mid, _r, part = self.hit(x, y)
        self.set_hover(mid)
        self.set_cursor_from_name("ew-resize" if part == "grip" else "pointer" if part == "close"
                                  else "grab" if mid else None)

    def on_begin(self, g, x, y):
        mid, r, part = self.hit(x, y)
        if mid is None:
            g.set_state(Gtk.EventSequenceState.DENIED)
            return
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        mode = {"close": "hide", "grip": "resize"}.get(part, "move")
        self.press = {"mid": mid, "x": x, "y": y, "mode": mode, "from": self.layer(), "rect": r}

    def start_drag_from_tray(self, mid, x, y):
        """A chip of the Hidden tray is being dragged (x, y in overlay coordinates)."""
        self.press = {"mid": mid, "x": x, "y": y, "mode": "move", "from": HIDDEN, "rect": None}

    def on_update(self, g, dx, dy):
        ok, sx, sy = g.get_start_point()
        self.pointer(sx + dx, sy + dy)

    def pointer(self, x, y):
        p = self.press
        if p is None:
            return
        if self.drag is None:
            if math.hypot(x - p["x"], y - p["y"]) < DRAG_START or p["mode"] == "hide":
                return
            self.begin_drag()
        self.drag["px"], self.drag["py"] = x, y
        if self.drag["mode"] == "resize":
            self.resize_to(x)
        else:
            self.update_target(x, y)
        self.queue_draw()

    def begin_drag(self):
        p = self.press
        d = dict(p)
        w = self.app.modules[p["mid"]]
        if p["mode"] == "move":
            # a module on the bar: a copy of it; one from the Hidden tray: its name
            d["paint"] = Gtk.WidgetPaintable.new(w) if w.get_mapped() and w.get_width() > 0 else None
            d["size"] = (w.get_width(), w.get_height())
            self.set_cursor_from_name("grabbing")
        else:  # resize: from the module's width now; the factor is new width / automatic width
            self.app.layout_model().remember()
            d["w0"] = p["rect"][2]
            d["base"] = max(1.0, self.app.module_base_width(p["mid"]))
            d["f0"] = self.app.layout_model().sizes.get(p["mid"], 1.0)
        self.drag = d

    def on_end(self, g, dx, dy):
        ok, sx, sy = g.get_start_point()
        self.finish(sx + dx, sy + dy)

    def finish(self, x, y):
        p, d = self.press, self.drag
        self.press, self.drag = None, None
        self.stop_tab_timer()
        model = self.app.layout_model()
        if p is not None and d is None:  # a click
            if p["mode"] == "hide":
                model.hide(p["mid"])
            elif p["from"] == HIDDEN:  # a chip clicked: to the end of the shown layer
                model.move(p["mid"], self.layer(), None)
        elif d is not None and d["mode"] == "resize":
            if self.apply_src:
                GLib.source_remove(self.apply_src)
                self.apply_src = None
            model.changed()
        elif d is not None:
            t = self.target
            if t and t[0] == "layer":
                model.move(d["mid"], t[1], t[2])
            elif t and t[0] == "tab":
                model.move(d["mid"], t[1], None)
            elif t and t[0] == "hidden":
                model.hide(d["mid"])
        self.target = None
        self.set_cursor_from_name(None)
        self.queue_draw()

    # --- dropping
    def update_target(self, x, y):
        mid = self.drag["mid"]
        model = self.app.layout_model()
        tb = self.toolbar
        t = None
        if tb is not None:
            for key, btn in tb.tabs.items():
                if _inside((x, y), _rect(btn, self)):
                    t = ("tab", key) if model.can_move(mid, key) else ("bad",)
                    if key != self.layer():
                        self.start_tab_timer(key)
                    break
            else:
                self.stop_tab_timer()
                if _inside((x, y), _rect(tb.tray, self)):
                    t = ("hidden",) if model.can_move(mid, HIDDEN) else ("bad",)
        if t is None and (tb is None or y > _rect(tb, self)[3] - 2):
            layer = self.layer()
            if not model.can_move(mid, layer):
                t = ("bad",)
            else:
                rects = [(m, r) for m, r in self.module_rects() if m != mid]
                ids = model.lay[layer]
                if not rects:
                    t = ("layer", layer, len(ids), (self.get_width() / 2, 6, self.get_height() - 6))
                else:
                    def dist(r):
                        dx = max(r[0] - x, 0, x - (r[0] + r[2]))
                        dy = max(r[1] - y, 0, y - (r[1] + r[3]))
                        return dx * dx + dy * dy
                    near, r = min(rects, key=lambda mr: dist(mr[1]))
                    after = x > r[0] + r[2] / 2
                    index = ids.index(near) + (1 if after else 0)
                    lx = r[0] + r[2] + 3 if after else r[0] - 3
                    lx = max(4, min(self.get_width() - 4, lx))
                    t = ("layer", layer, index, (lx, r[1] + 2, r[1] + r[3] - 2))
        self.target = t

    def start_tab_timer(self, key):
        if self.tab_timer and self.tab_timer[0] == key:
            return
        self.stop_tab_timer()

        def go():
            self.tab_timer = None
            self.app.show_layer(key)
            if self.toolbar:
                self.toolbar.sync()
            self.queue_draw()
            return False

        self.tab_timer = (key, GLib.timeout_add(TAB_HOVER_MS, go))

    def stop_tab_timer(self):
        if self.tab_timer:
            GLib.source_remove(self.tab_timer[1])
            self.tab_timer = None

    # --- width
    def resize_to(self, x):
        d = self.drag
        new_w = max(20.0, d["w0"] + x - d["x"])
        factor = d["f0"] * new_w / max(1.0, d["w0"])
        model = self.app.layout_model()
        if model.set_size(d["mid"], factor, record=False, notify=False):
            if not self.apply_src:  # the bar follows live, at most every 120 ms
                self.apply_src = GLib.timeout_add(120, self.apply_live)

    def apply_live(self):
        self.apply_src = None
        self.app.apply_layout_model(self.app.layout_model())
        return False

    # --- right-click menu
    def on_menu(self, g, _n, x, y):
        mid, r, _part = self.hit(x, y)
        if mid is None:
            return
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        model = self.app.layout_model()
        menu = Gio.Menu()
        if model.can_move(mid, HIDDEN):
            menu.append(T("Hide"), f"edit.hide::{mid}")
            sub = Gio.Menu()
            for key, label in self.app.LAYERS:
                if key != model.key_of(mid):
                    sub.append(T(label), f"edit.move::{mid}|{key}")
            menu.append_submenu(T("Move to layer"), sub)
        if abs(model.sizes.get(mid, 1.0) - 1.0) > 0.001:
            menu.append(T("Reset width"), f"edit.resetw::{mid}")
        if menu.get_n_items() == 0:
            menu.append(T("This part stays in its layer"), "edit.none")
        pop = Gtk.PopoverMenu.new_from_model(menu)
        pop.set_parent(self)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
        pop.set_pointing_to(rect)
        pop.set_has_arrow(False)
        pop.connect("closed", lambda p: GLib.idle_add(lambda: (p.unparent(), False)[1]))
        pop.popup()

    def act_hide(self, _a, v):
        self.app.layout_model().hide(v.get_string())

    def act_move(self, _a, v):
        mid, _, key = v.get_string().partition("|")
        self.app.layout_model().move(mid, key, None)

    def act_reset_width(self, _a, v):
        self.app.layout_model().set_size(v.get_string(), 1.0)

    # --- drawing
    def do_snapshot(self, snapshot):
        w, h = self.get_width(), self.get_height()
        if w <= 0 or h <= 0:
            return
        acc = self.accent()
        rects = self.module_rects()
        cr = snapshot.append_cairo(Graphene.Rect().init(0, 0, w, h))
        cr.set_source_rgba(0.02, 0.02, 0.03, 0.42)  # dim the bar: this is the editor now
        cr.paint()
        dragging = self.drag["mid"] if self.drag and self.drag["mode"] == "move" else None
        model = self.app.layout_model()
        for mid, r in rects:
            x, y, rw, rh = r
            hot = mid == self.hover or (self.drag and self.drag["mid"] == mid)
            if mid == dragging:  # its old place, hollow
                cr.set_source_rgba(1, 1, 1, 0.05)
                cr.rectangle(x + 1, y + 1, rw - 2, rh - 2)
                cr.fill()
            cr.set_line_width(2 if hot else 1.2)
            cr.set_dash([6, 4] if not hot else [])
            cr.set_source_rgba(*acc, 0.95 if hot else 0.55)
            cr.rectangle(x + 1.5, y + 1.5, rw - 3, rh - 3)
            cr.stroke()
            cr.set_dash([])
            if hot and mid != dragging:
                cr.set_source_rgba(*acc, 0.08)
                cr.rectangle(x + 2, y + 2, rw - 4, rh - 4)
                cr.fill()
            tiny = self.small(r)
            if not tiny or hot:
                self.draw_label(cr, mid, r, acc, model)
            if self.resizable(mid):  # width handle: a grip on the right edge
                gx = x + rw - 5
                cr.set_source_rgba(*acc, 0.9 if hot else 0.45)
                for dy in (-8, -3, 2, 7):
                    cr.rectangle(gx - 1.5, y + rh / 2 + dy, 3, 3)
                cr.fill()
            cx, cy = self.close_center(r)
            if tiny and not hot:
                continue
            if self.app.MODULES[mid].get("locked"):
                self.draw_lock(cr, cx, cy, acc)
            else:
                cr.set_source_rgba(0.08, 0.08, 0.10, 0.85)
                cr.arc(cx, cy, 9, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(*acc, 0.95 if hot else 0.7)
                cr.set_line_width(1.6)
                for s in (1, -1):
                    cr.move_to(cx - 4, cy - 4 * s)
                    cr.line_to(cx + 4, cy + 4 * s)
                cr.stroke()
        t = self.target if self.drag and self.drag["mode"] == "move" else None
        if t and t[0] == "layer":  # where it lands: a glowing line beside its new neighbour
            lx, y0, y1 = t[3]
            for width, alpha in ((9, 0.18), (5, 0.35), (2.5, 1.0)):
                cr.set_source_rgba(*acc, alpha)
                cr.set_line_width(width)
                cr.move_to(lx, y0)
                cr.line_to(lx, y1)
                cr.stroke()
        if self.drag and self.drag["mode"] == "resize":
            mid = self.drag["mid"]
            r = next((rr for m, rr in rects if m == mid), None)
            if r:
                self.draw_pill(cr, f"{round(model.sizes.get(mid, 1.0) * 100)} %", r[0] + r[2] - 8, r[1] + r[3] / 2,
                               acc, align_right=True)
        del cr
        if dragging:  # a translucent copy under the pointer (or the name, from the tray)
            d = self.drag
            gw, gh = d["size"]
            scale = min(1.0, 320 / max(1, gw))
            if d["paint"] is not None:
                snapshot.save()
                snapshot.translate(Graphene.Point().init(d["px"] - gw * scale / 2, d["py"] - gh * scale / 2))
                snapshot.scale(scale, scale)
                snapshot.push_opacity(0.6)
                d["paint"].snapshot(snapshot, gw, gh)
                snapshot.pop()
                snapshot.restore()
            else:
                gh, scale = 0, 1
                cr = snapshot.append_cairo(Graphene.Rect().init(0, 0, w, h))
                self.draw_pill(cr, "+ " + T(self.app.MODULES[dragging]["name"]), d["px"], d["py"], acc)
                del cr
            if t and t[0] == "bad":
                cr = snapshot.append_cairo(Graphene.Rect().init(0, 0, w, h))
                self.draw_pill(cr, T("stays in its layer"), d["px"], d["py"] + gh * scale / 2 + 12,
                               (0.9, 0.45, 0.40))
                del cr

    def draw_label(self, cr, mid, r, acc, model):
        name = T(self.app.MODULES[mid]["name"])
        size = model.sizes.get(mid, 1.0)
        if abs(size - 1.0) > 0.001:
            name += f"  ·  {round(size * 100)} %"
        x, y, rw, rh = r
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription.from_string("Noto Sans, Segoe UI, sans 9"))
        layout.set_text(name, -1)
        tiny = self.small(r)
        layout.set_width(int((260 if tiny else max(20, rw - 44)) * Pango.SCALE))
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        tw, th = layout.get_pixel_size()
        if tiny:  # a small button: its name above it (or below, at the top edge), not inside it
            bx = max(4, min(self.get_width() - tw - 16, x))
            by = y - th - 10 if y - th - 10 > 30 else y + rh + 6
        else:
            bx, by = x + 6, y + rh - th - 10
        cr.set_source_rgba(0.06, 0.06, 0.08, 0.88)
        self.round_rect(cr, bx - 2, by - 2, tw + 12, th + 6, 4)
        cr.fill()
        cr.set_source_rgba(*acc, 1.0)
        cr.move_to(bx + 4, by + 1)
        PangoCairo.show_layout(cr, layout)

    def draw_pill(self, cr, text, x, y, colour, align_right=False):
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription.from_string("Noto Sans, Segoe UI, sans bold 10"))
        layout.set_text(text, -1)
        tw, th = layout.get_pixel_size()
        bx = x - tw - 12 if align_right else x - tw / 2 - 6
        by = y - th / 2 - 3
        cr.set_source_rgba(0.06, 0.06, 0.08, 0.92)
        self.round_rect(cr, bx, by, tw + 12, th + 6, 5)
        cr.fill()
        cr.set_source_rgb(*colour)
        cr.move_to(bx + 6, by + 3)
        PangoCairo.show_layout(cr, layout)

    @staticmethod
    def draw_lock(cr, cx, cy, acc):
        cr.set_source_rgba(0.08, 0.08, 0.10, 0.85)
        cr.arc(cx, cy, 9, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(*acc, 0.75)
        cr.set_line_width(1.4)
        cr.arc(cx, cy - 1.5, 2.6, math.pi, 2 * math.pi)
        cr.stroke()
        cr.rectangle(cx - 4, cy - 1.5, 8, 6)
        cr.fill()

    @staticmethod
    def round_rect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()


class EditToolbar(Gtk.Box):
    """The strip on top while editing: layer tabs, the Hidden tray, undo, default, statues,
    the list window, done."""

    def __init__(self, app, overlay):
        super().__init__(spacing=6)
        self.app, self.overlay = app, overlay
        overlay.toolbar = self
        self.add_css_class("edit-toolbar")
        self.set_valign(Gtk.Align.START)
        self.set_visible(False)
        title = Gtk.Label(label=T("Edit the bar"))
        title.add_css_class("edit-title")
        self.append(title)

        self.tabs = {}
        tabs = Gtk.Box(spacing=0)
        tabs.add_css_class("linked")
        first = None
        for key, label in app.LAYERS:
            b = Gtk.ToggleButton(label=T(label))
            b.add_css_class("edit-tab")
            if first:
                b.set_group(first)
            else:
                first = b
            b.connect("toggled", self.on_tab, key)
            tabs.append(b)
            self.tabs[key] = b
        self.append(tabs)

        self.tray = Gtk.Box(spacing=4)
        self.tray.add_css_class("edit-tray")
        self.tray.set_hexpand(True)
        tray_label = Gtk.Label(label=T("Hidden:"))
        tray_label.add_css_class("edit-tray-label")
        self.tray.append(tray_label)
        self.chips = Gtk.Box(spacing=4)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        sc.set_hexpand(True)
        sc.set_child(self.chips)
        self.tray.append(sc)
        self.append(self.tray)

        self.undo_btn = self.button(T("Undo"), T("Undo the last change (Ctrl+Z)"), lambda *_: app.layout_model().undo())
        self.button(T("Default"), T("The default arrangement, all widths 100 %"), lambda *_: app.layout_model().reset())
        self.statues = Gtk.CheckButton(label=T("Statues"))
        self.statues.add_css_class("edit-check")
        self.statues_handler = self.statues.connect(
            "toggled", lambda c: app.layout_model().set_statues(c.get_active()))
        self.append(self.statues)
        self.button(T("List…"), T("The same as a list, in a window"), lambda *_: app.open_customize())
        done = self.button(T("Done"), T("Finish editing (Esc)"), lambda *_: app.end_edit())
        done.add_css_class("edit-done")

    def button(self, label, tip, cb):
        b = Gtk.Button(label=label)
        b.add_css_class("edit-btn")
        b.set_tooltip_text(tip)
        b.connect("clicked", cb)
        self.append(b)
        return b

    def on_tab(self, b, key):
        if b.get_active() and self.app.layers.get_visible_child_name() != key:
            self.app.show_layer(key)
            self.overlay.queue_draw()

    def sync(self, *_):
        """Tabs, chips, undo and statues as the model and the shown layer stand now."""
        model = self.app.layout_model()
        shown = self.app.layers.get_visible_child_name()
        for key, b in self.tabs.items():
            if b.get_active() != (key == shown):
                b.set_active(key == shown)
        child = self.chips.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.chips.remove(child)
            child = nxt
        hidden = model.lay.get(HIDDEN, [])
        if not hidden:
            none = Gtk.Label(label=T("nothing hidden"))
            none.add_css_class("edit-tray-label")
            self.chips.append(none)
        for mid in hidden:
            self.chips.append(self.chip(mid))
        self.undo_btn.set_sensitive(model.can_undo())
        self.statues.handler_block(self.statues_handler)
        self.statues.set_active(model.statues)
        self.statues.handler_unblock(self.statues_handler)

    def chip(self, mid):
        lbl = Gtk.Label(label="+ " + T(self.app.MODULES[mid]["name"]))
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        lbl.set_max_width_chars(22)
        lbl.add_css_class("edit-chip")
        lbl.set_tooltip_text(T("Drag into the bar, or click to add it at the end of this layer"))
        lbl.set_cursor_from_name("grab")
        g = Gtk.GestureDrag(button=1)

        def to_overlay(x, y):
            ok, p = lbl.compute_point(self.overlay, Graphene.Point().init(x, y))
            return (p.x, p.y) if ok else (x, y)

        def begin(_g, x, y):
            _g.set_state(Gtk.EventSequenceState.CLAIMED)
            self.overlay.start_drag_from_tray(mid, *to_overlay(x, y))

        def update(_g, dx, dy):
            ok, sx, sy = _g.get_start_point()
            self.overlay.pointer(*to_overlay(sx + dx, sy + dy))

        def end(_g, dx, dy):
            ok, sx, sy = _g.get_start_point()
            self.overlay.finish(*to_overlay(sx + dx, sy + dy))

        g.connect("drag-begin", begin)
        g.connect("drag-update", update)
        g.connect("drag-end", end)
        lbl.add_controller(g)
        return lbl

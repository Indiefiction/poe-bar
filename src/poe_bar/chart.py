"""Price-history chart drawn with cairo on a slate tablet."""
import math
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from .economy import fmt
from .gfx import TAU, anim_time, diamond, grey_icon, marble_pattern

# Chart colours (r, g, b) / (r, g, b, a) – grey-silver for both games
_SILVER_CHART = {"bg": (0.050, 0.052, 0.060), "muted": (0.42, 0.44, 0.47), "grid": (1, 1, 1, 0.06),
                 "axis": (0.56, 0.58, 0.62), "line": (0.78, 0.80, 0.84), "fill": (0.78, 0.80, 0.84, 0.10),
                 "title": (0.85, 0.87, 0.90), "hover": (1.0, 1.0, 1.0), "tip": (0.07, 0.075, 0.085, 0.94),
                 "font": "Noto Serif Display"}
PALETTES = {"poe1": _SILVER_CHART, "poe2": _SILVER_CHART}


class Chart(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.series = None
        self.days = 30
        self.pal = PALETTES["poe2"]
        self.glow = (0.70, 0.86, 0.96)
        self.hover_x = None
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_draw_func(self.on_draw)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.on_motion)
        motion.connect("leave", self.on_leave)
        self.add_controller(motion)

    def set_series(self, series):
        self.series = series
        self.queue_draw()

    def set_days(self, days):
        self.days = days
        self.queue_draw()

    def on_motion(self, _c, x, _y):
        self.hover_x = x
        self.queue_draw()

    def on_leave(self, _c):
        self.hover_x = None
        self.queue_draw()

    def points(self):
        if not self.series:
            return []
        hist = self.series.get("history") or []
        if self.days:
            hist = hist[-self.days:]
        return hist

    def on_draw(self, _area, cr, w, h):
        import cairo
        P = self.pal
        t = anim_time()
        # slate tablet: dark marble, shaded, with an engraved double frame
        cr.rectangle(0, 0, w, h)
        pat = marble_pattern("bg")
        if pat is not None:
            cr.set_source(pat)
            cr.fill_preserve()
        shade = cairo.LinearGradient(0, 0, 0, h)
        shade.add_color_stop_rgba(0, 0.11, 0.115, 0.13, 0.60)
        shade.add_color_stop_rgba(0.5, 0.05, 0.053, 0.06, 0.70)
        shade.add_color_stop_rgba(1, 0.02, 0.021, 0.026, 0.86)
        cr.set_source(shade)
        cr.fill()
        cr.set_line_width(1)
        cr.set_source_rgba(0.72, 0.75, 0.80, 0.45)
        cr.rectangle(0.5, 0.5, w - 1, h - 1)
        cr.stroke()
        cr.set_source_rgba(0, 0, 0, 0.7)
        cr.rectangle(2.5, 2.5, w - 5, h - 5)
        cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.06)
        cr.rectangle(3.5, 3.5, w - 7, h - 7)
        cr.stroke()
        pts = self.points()
        cr.select_font_face(P["font"])
        if len(pts) < 2:
            cr.set_source_rgb(*P["muted"])
            cr.set_font_size(13)
            cr.move_to(14, h / 2)
            loading = self.series and self.series.get("history") is None
            cr.show_text("Loading history…" if loading else "No history yet" if self.series else "Loading rates…")
            return
        left, right, top, bottom = 56, 12, 24, 19
        pw, ph = w - left - right, h - top - bottom
        vals = [v for _, v in pts]
        lo, hi = min(vals), max(vals)
        if hi - lo < 1e-9:
            hi, lo = hi * 1.01 + 0.01, lo * 0.99
        pad = (hi - lo) * 0.08
        lo, hi = lo - pad, hi + pad

        def X(i):
            return left + pw * i / (len(pts) - 1)

        def Y(v):
            return top + ph * (1 - (v - lo) / (hi - lo))

        # engraved grid: dark groove with a light lip below, y labels
        cr.set_font_size(10)
        for frac in (0, 0.5, 1):
            v = lo + (hi - lo) * frac
            y = round(Y(v)) + 0.5
            cr.set_source_rgba(0, 0, 0, 0.60)
            cr.move_to(left, y)
            cr.line_to(w - right, y)
            cr.stroke()
            cr.set_source_rgba(1, 1, 1, 0.07)
            cr.move_to(left, y + 1)
            cr.line_to(w - right, y + 1)
            cr.stroke()
            cr.set_source_rgb(*P["axis"])
            cr.move_to(8, y + 3)
            cr.show_text(fmt(v))
        # x labels (first / last date)
        for i in (0, len(pts) - 1):
            d = datetime.strptime(pts[i][0], "%Y-%m-%d").strftime("%d.%m.")
            ext = cr.text_extents(d)
            x = X(i) - (0 if i == 0 else ext.width)
            cr.move_to(x, h - 6)
            cr.show_text(d)

        def line_path():
            cr.move_to(X(0), Y(vals[0]))
            for i, v in enumerate(vals[1:], 1):
                cr.line_to(X(i), Y(v))

        # area: silver fading into the slate
        line_path()
        cr.line_to(X(len(vals) - 1), top + ph)
        cr.line_to(X(0), top + ph)
        cr.close_path()
        fill = cairo.LinearGradient(0, top, 0, top + ph)
        fill.add_color_stop_rgba(0, *P["line"], 0.22)
        fill.add_color_stop_rgba(1, *P["line"], 0.0)
        cr.set_source(fill)
        cr.fill()
        # line: soft glow underneath, crisp silver on top
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        line_path()
        cr.set_source_rgba(*P["line"], 0.10)
        cr.set_line_width(6)
        cr.stroke()
        line_path()
        cr.set_source_rgb(*P["line"])
        cr.set_line_width(1.8)
        cr.stroke()
        cr.set_line_width(1)
        # last price: a small gem in the trend colour, gently pulsing
        rising = vals[-1] >= vals[0]
        col = (0.37, 0.75, 0.37) if rising else (0.84, 0.35, 0.29)
        gx, gy = X(len(vals) - 1), Y(vals[-1])
        pulse = 0.5  # static glow: the chart never redraws on its own
        rad = 8 + 4 * pulse
        halo = cairo.RadialGradient(gx, gy, 0, gx, gy, rad)
        halo.add_color_stop_rgba(0, *col, 0.30 + 0.25 * pulse)
        halo.add_color_stop_rgba(1, *col, 0.0)
        cr.set_source(halo)
        cr.arc(gx, gy, rad, 0, TAU)
        cr.fill()
        diamond(cr, gx, gy, 4.2)
        cr.set_source_rgb(*col)
        cr.fill()
        diamond(cr, gx - 0.8, gy - 1.2, 1.6)
        cr.set_source_rgba(1, 1, 1, 0.75)
        cr.fill()
        # title
        cr.set_font_size(12)
        change = (vals[-1] / vals[0] - 1) * 100 if vals[0] else 0
        unit = self.series.get("hist_unit") or self.series.get("unit", "")
        title = f"{self.series['label']} in {unit}  ·  {len(pts)} days  ·  {change:+.1f} %"
        tx = left
        icon = self.series.get("icon")
        pb = grey_icon(icon, 16, True, self.glow) if icon else None
        if pb is not None:
            try:
                Gdk.cairo_set_source_pixbuf(cr, pb, left, 3)
                cr.paint()
                tx = left + 20
            except Exception:
                pass
        room = w - right - tx
        for cand in (title, f"{self.series['label']}  ·  {change:+.1f} %"):
            title = cand
            if cr.text_extents(cand).x_advance <= room:
                break
        cr.set_source_rgba(0, 0, 0, 0.8)
        cr.move_to(tx, 17)
        cr.show_text(title)
        cr.set_source_rgb(*P["title"])
        cr.move_to(tx, 16)
        cr.show_text(title)
        # hover
        if self.hover_x is not None and left <= self.hover_x <= w - right:
            i = round((self.hover_x - left) / pw * (len(pts) - 1))
            i = max(0, min(len(pts) - 1, i))
            x, y = X(i), Y(vals[i])
            cr.set_source_rgba(1, 1, 1, 0.25)
            cr.set_line_width(1)
            cr.move_to(x, top)
            cr.line_to(x, top + ph)
            cr.stroke()
            cr.set_source_rgb(*P["hover"])
            cr.arc(x, y, 4, 0, TAU)
            cr.fill()
            d = datetime.strptime(pts[i][0], "%Y-%m-%d").strftime("%d.%m.")
            txt = f"{d}  {fmt(vals[i])}"
            cr.set_font_size(12)
            ext = cr.text_extents(txt)
            bx = min(max(x - ext.width / 2 - 6, left), w - right - ext.width - 12)
            by = max(y - 26, top)
            cr.set_source_rgba(*P["tip"])
            cr.rectangle(bx, by, ext.width + 12, 18)
            cr.fill_preserve()
            cr.set_source_rgba(0.75, 0.78, 0.83, 0.6)
            cr.stroke()
            cr.set_source_rgb(*P["hover"])
            cr.move_to(bx + 6, by + 13)
            cr.show_text(txt)

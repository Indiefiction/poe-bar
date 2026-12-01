"""The Salon gallery: two statues in lit niches, fluted pilasters and a classical frieze."""
import math
import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Graphene", "1.0")
from gi.repository import GdkPixbuf, Graphene, Gtk  # noqa: E402

from .gfx import (ANIM, DECO, TAU, anim_time, diamond, engrave, marble_pattern, metal,  # noqa: F401
                  mix, sparkle)

STATUES = {
    "venus.png": {
        "title": "Vénus", "year": "1889", "mirror": False, "crop_bottom": 0,
        "every": 16.0, "dur": 1.0, "offset": 0.0,  # a short glint every 16 s
        "glint": (179, 141),  # the earring (source-image pixels)
        "tip": "<b>Vénus</b> · Charles Georges Ferville-Suan (1847–1925), 1889\n"
               "Venus leans on a chariot with a wheel and scrollwork,\n"
               "clouds or waves surge beneath her feet.\n"
               "Ferville-Suan studied under François Jouffroy at the École des Beaux-Arts\n"
               "and exhibited at the Paris Salon from 1872 to 1909.\n"
               "Whereabouts of the statue: unknown.\n"
               "<small>Photo: ketrin1407 (Flickr), CC BY 2.0</small>",
    },
    "diane.png": {
        "title": "Diane", "year": "1895", "mirror": True, "crop_bottom": 34,
        "every": 19.0, "dur": 1.6, "offset": 7.0,
        "bow": ((10, 39), (176, 10), (342, 50)),  # quadratic curve along the bow
        "tip": "<b>Diane</b> · Henri-Édouard Lombard (1855–1929)\n"
               "Marble version at the Paris Salon of 1895 (no. 3284), whereabouts unknown.\n"
               "The plaster model was made in 1886 at the Villa Medici in Rome,\n"
               "as the required work of a Prix de Rome laureate (envoi de Rome).\n"
               "Shown at the Salon of 1887 and at the world's fairs in Paris 1889 and Chicago 1893.\n"
               "In 1937 its base was to be shortened so that it would fit under a wall lamp.\n"
               "In 1938 the plaster went to Chantilly and probably burned on 8 February 1941\n"
               "in the fire in the attic of the riding hall of the Grandes Écuries.\n"
               "<small>Photo: ketrin1407 (Flickr), CC BY 2.0 · Data: Académie des beaux-arts</small>",
    },
}


class Niche(Gtk.DrawingArea):
    """A photographed statue in a lit gallery niche.

    Arched recess with a small wall lamp, a light cone with drifting dust, the
    statue in grey stone tones with the game's accent on its highlights, and a
    marble plinth with an engraved label. Venus gets sea mist at her feet and a
    glinting earring, Diana a crescent moon, twinkling stars and a glint running
    along her bow. Hovering the niche turns the lamp up; the tooltip tells the
    statue's story.

    Photos by ketrin1407 via Wikimedia Commons, licensed CC BY 2.0
    (https://creativecommons.org/licenses/by/2.0/):
      venus.png – Charles Georges Ferville-Suan, "Venus" (1889)
      diane.png – Henri-Édouard Lombard, "Diane" (1895)
    """

    WIDTH = 130
    ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    _src = {}
    _cache = {}

    def __init__(self, name):
        super().__init__()
        import random
        self.name = name
        self.info = STATUES[name]
        self.mirror = self.info["mirror"]
        self.deco = DECO["poe2"]
        self.light = self.light_target = 0.0
        self.clock, self.was_busy, self.kick = 0.0, False, (lambda: None)
        self._layers = {}
        rnd = random.Random(len(name) * 7 + (1 if self.mirror else 0))
        # dust motes: (lateral position, phase, fall speed, wobble phase, size)
        self.motes = [(rnd.random(), rnd.random(), 0.015 + rnd.random() * 0.03, rnd.random() * TAU,
                       0.5 + rnd.random() * 0.9) for _ in range(18)]
        self.set_size_request(self.WIDTH, -1)
        self.set_has_tooltip(True)
        self.set_tooltip_markup(self.info["tip"])
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_: self.set_light(1.0))
        motion.connect("leave", lambda *_: self.set_light(0.0))
        self.add_controller(motion)
        self.set_draw_func(self.on_draw)

    def set_light(self, v):
        self.light_target = v
        if ANIM["on"]:
            self.kick()
        else:
            self.light = v
            self.queue_draw()

    def event_u(self, t):
        """Progress 0..1 of the current short effect, >= 1 while none runs."""
        i = self.info
        return ((t + i["offset"]) % i["every"]) / i["dur"]

    def until_next(self, t):
        i = self.info
        return i["every"] - ((t + i["offset"]) % i["every"])

    def tick(self, dt):
        """Advance one frame. Returns True while this niche needs frames."""
        busy = (self.event_u(anim_time()) < 1 or self.light_target > 0
                or abs(self.light - self.light_target) > 0.005)
        if busy:
            self.clock += min(dt, 0.1)          # dust, mist and stars move only while animating
            d = self.light_target - self.light
            self.light = self.light_target if abs(d) < 0.01 else self.light + d * min(1.0, dt * 5)
        if busy or self.was_busy:
            self.queue_draw()                   # one more frame after an effect clears it away
        self.was_busy = busy
        return busy

    # --- statue image
    def source(self):
        """Original photo cropped to the statue's bounding box -> (pixbuf, left, top)."""
        import re
        if self.name in self._src:
            return self._src[self.name]
        pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(self.ASSETS, self.name))
        w, h = pb.get_width(), pb.get_height() - self.info["crop_bottom"]
        px, rs, nc = pb.get_pixels(), pb.get_rowstride(), pb.get_n_channels()
        bright = re.compile(rb"[\x3c-\xff]")
        top, bottom, left, right = h, 0, w, 0
        for y in range(h):
            row = px[y * rs: y * rs + w * nc][0::nc]
            m = bright.search(row)
            if not m:
                continue
            top, bottom = min(top, y), y
            left = min(left, m.start())
            last = len(row) - 1 - bright.search(row[::-1]).start()
            right = max(right, last)
        if bottom <= top:
            top, bottom, left, right = 0, h - 1, 0, w - 1
        res = (pb.new_subpixbuf(left, top, right - left + 1, bottom - top + 1), left, top)
        self._src[self.name] = res
        return res

    def surface(self, height, glow):
        """Statue cut out of its black background, in stone greys with accent highlights."""
        import cairo
        key = (self.name, height, glow)
        if key in self._cache:
            return self._cache[key]
        src = self.source()[0]
        scale = height / src.get_height()
        width = max(1, round(src.get_width() * scale))
        pb = src.scale_simple(width, height, GdkPixbuf.InterpType.HYPER)
        if self.mirror:
            pb = pb.flip(True)
        px, rs, nc = pb.get_pixels(), pb.get_rowstride(), pb.get_n_channels()
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, width)
        out = bytearray(stride * height)
        gr, gg, gb = glow
        for y in range(height):
            row = px[y * rs: y * rs + width * nc]
            o = y * stride
            for x in range(width):
                lum = row[x * nc]
                a = (lum - 40) / 50.0
                if a <= 0:
                    o += 4
                    continue
                a = 1.0 if a > 1 else a
                g = 0.15 + 0.68 * (lum / 255.0)           # marble -> stone grey
                t = (lum - 205) / 50.0                      # brightest highlights
                t = 0.0 if t < 0 else (1.0 if t > 1 else t) * 0.40
                r_ = g * (1 - t) + gr * t
                g_ = g * (1 - t) + gg * t
                b_ = g * (1 - t) + gb * t
                out[o] = int(b_ * a * 255)
                out[o + 1] = int(g_ * a * 255)
                out[o + 2] = int(r_ * a * 255)
                out[o + 3] = int(a * 255)
                o += 4
        surf = cairo.ImageSurface.create_for_data(out, cairo.FORMAT_ARGB32, width, height, stride)
        self._cache[key] = (surf, out, scale)
        return self._cache[key]

    def to_screen(self, pt, sx, sy, sw, scale):
        """Source-image pixel -> widget coordinates of the drawn statue."""
        _pb, left, top = self.source()
        x = (pt[0] - left) * scale
        if self.mirror:
            x = sw - x
        return sx + x, sy + (pt[1] - top) * scale

    # --- drawing
    def geometry(self, w, h):
        g = {"cx": w / 2, "nx0": 12.5, "nx1": w - 12.5, "top": 5.5,
             "base_y": h - 8, "pl_h": 19}                # base_y: the bar's base moulding stays visible
        g["r"] = (g["nx1"] - g["nx0"]) / 2
        g["spring"] = g["top"] + g["r"]
        g["py"] = g["base_y"] - g["pl_h"]               # top of the plinth = the statue's floor
        g["lx"], g["ly"] = g["cx"], g["top"] + 10        # the wall lamp
        g["half"] = (g["nx1"] - g["nx0"]) * 0.47         # half width of the light cone at the floor
        return g

    def niche_path(self, cr, g, closed=True):
        cr.new_path()
        cr.move_to(g["nx0"], g["py"])
        cr.line_to(g["nx0"], g["spring"])
        cr.arc(g["cx"], g["spring"], g["r"], math.pi, TAU)
        cr.line_to(g["nx1"], g["py"])
        if closed:
            cr.close_path()

    def layer(self, name, w, h, paint):
        """Static parts are painted once into a cached surface (keeps each frame cheap)."""
        import cairo
        sc = max(1, self.get_scale_factor())
        key = (name, w, h, sc, self.deco["glow"])
        surf = self._layers.get(key)
        if surf is None:
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * sc), int(h * sc))
            surf.set_device_scale(sc, sc)
            c = cairo.Context(surf)
            c.select_font_face("Noto Serif Display", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            paint(c, self.geometry(w, h))
            self._layers = {k: v for k, v in self._layers.items() if k[0] != name}
            self._layers[key] = surf
        return surf

    def paint_back(self, cr, g):
        """The dark recess: deepest under the arch, concave side walls."""
        import cairo
        self.niche_path(cr, g)
        grad = cairo.LinearGradient(0, g["top"], 0, g["py"])
        grad.add_color_stop_rgba(0, 0.012, 0.013, 0.016, 0.94)
        grad.add_color_stop_rgba(0.55, 0.030, 0.032, 0.038, 0.84)
        grad.add_color_stop_rgba(1, 0.065, 0.068, 0.076, 0.80)
        cr.set_source(grad)
        cr.fill_preserve()
        sg = cairo.LinearGradient(g["nx0"], 0, g["nx1"], 0)
        sg.add_color_stop_rgba(0, 0, 0, 0, 0.60)
        sg.add_color_stop_rgba(0.28, 0, 0, 0, 0.0)
        sg.add_color_stop_rgba(0.72, 0, 0, 0, 0.0)
        sg.add_color_stop_rgba(1, 0, 0, 0, 0.60)
        cr.set_source(sg)
        cr.fill()

    def paint_front(self, cr, g):
        """Silver rim with keystone, the lamp fixture and the plinth with its engraved label."""
        import cairo
        cx, top, py, base_y, pl_h = g["cx"], g["top"], g["py"], g["base_y"], g["pl_h"]
        self.niche_path(cr, g, closed=False)
        rim = cairo.LinearGradient(g["nx0"], top, g["nx1"], py)
        rim.add_color_stop_rgba(0, 0.90, 0.92, 0.95, 0.95)
        rim.add_color_stop_rgba(0.5, 0.55, 0.57, 0.61, 0.85)
        rim.add_color_stop_rgba(1, 0.25, 0.26, 0.29, 0.85)
        cr.set_source(rim)
        cr.set_line_width(1.6)
        cr.stroke()
        cr.save()                                        # inner shadow along the rim
        self.niche_path(cr, g)
        cr.clip()
        self.niche_path(cr, g, closed=False)
        cr.set_source_rgba(0, 0, 0, 0.55)
        cr.set_line_width(4.5)
        cr.stroke()
        cr.restore()
        cr.move_to(cx - 4, top - 2)                      # keystone
        cr.line_to(cx + 4, top - 2)
        cr.line_to(cx + 2.8, top + 4)
        cr.line_to(cx - 2.8, top + 4)
        cr.close_path()
        cr.set_source(metal(top - 2, top + 4))
        cr.fill()
        lx, ly = g["lx"], g["ly"]                        # the wall lamp ("applique")
        cr.set_source_rgba(0.75, 0.77, 0.81, 1)
        cr.set_line_width(1)
        cr.move_to(lx, top + 4)
        cr.line_to(lx, ly - 3)
        cr.stroke()
        cr.arc(lx, ly, 4, math.pi, TAU)
        cr.close_path()
        cr.set_source(metal(ly - 4, ly))
        cr.fill()
        px0, px1 = cx - 46, cx + 46                      # plinth: cornice, marble body, base
        cr.rectangle(px0 - 3, py, px1 - px0 + 6, 3)
        cr.set_source(metal(py, py + 3))
        cr.fill()
        cr.rectangle(px0, py + 3, px1 - px0, pl_h - 5)
        pat = marble_pattern("plaque")
        if pat is not None:
            cr.set_source(pat)
            cr.fill_preserve()
        pg = cairo.LinearGradient(0, py + 3, 0, base_y - 2)
        pg.add_color_stop_rgba(0, 0, 0, 0, 0.15)
        pg.add_color_stop_rgba(1, 0, 0, 0, 0.55)
        cr.set_source(pg)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.16)
        cr.rectangle(px0, py + 3, 1, pl_h - 5)
        cr.fill()
        cr.set_source_rgba(0, 0, 0, 0.6)
        cr.rectangle(px1 - 1, py + 3, 1, pl_h - 5)
        cr.fill()
        cr.rectangle(px0 - 3, base_y - 2, px1 - px0 + 6, 2)
        cr.set_source(metal(base_y - 2, base_y))
        cr.fill()
        engrave(cr, f"{self.info['title'].upper()} · {self.info['year']}", cx, py + 13.0, 8.8, 1.0)

    def on_draw(self, _a, cr, w, h):
        import cairo
        t = anim_time()
        gl = self.deco["glow"]
        lamp = 0.70 + 0.30 * self.light
        lc = mix((1.0, 0.98, 0.95), gl, 0.22)         # lamp light, faintly tinted
        g = self.geometry(w, h)
        cx, top, py, lx, ly, half = g["cx"], g["top"], g["py"], g["lx"], g["ly"], g["half"]

        cr.set_source_surface(self.layer("back", w, h, self.paint_back), 0, 0)
        cr.paint()

        # light cone from the wall lamp, soft-edged (nested layers), clipped to the niche
        cr.save()
        self.niche_path(cr, g)
        cr.clip()
        cg = cairo.LinearGradient(0, ly, 0, py)
        cg.add_color_stop_rgba(0, *lc, 0.070 * lamp)
        cg.add_color_stop_rgba(0.6, *lc, 0.022 * lamp)
        cg.add_color_stop_rgba(1, *lc, 0.012 * lamp)
        cr.set_source(cg)
        for k in range(5):
            f = 0.55 + k * 0.12
            cr.move_to(lx - 2.5, ly)
            cr.line_to(lx + 2.5, ly)
            cr.line_to(cx + half * f, py)
            cr.line_to(cx - half * f, py)
            cr.close_path()
            cr.fill()
        # pool of light on the floor of the niche
        cr.save()
        cr.translate(cx, py)
        cr.scale(1, 0.22)
        pool = cairo.RadialGradient(0, 0, 0, 0, 0, half * 1.15)
        pool.add_color_stop_rgba(0, *lc, 0.30 * lamp)
        pool.add_color_stop_rgba(1, *lc, 0.0)
        cr.set_source(pool)
        cr.arc(0, 0, half * 1.15, 0, TAU)
        cr.fill()
        cr.restore()

        c = self.clock

        def dust(front):
            for i, (bx, ph, sp, wob, sz) in enumerate(self.motes):
                if (i % 2 == 0) != front:
                    continue
                f = (ph + c * sp) % 1.0                 # slowly sinking through the beam
                y = ly + 6 + f * (py - ly - 8)
                spread = 3 + (half - 3) * (y - ly) / (py - ly)
                x = cx + (bx * 2 - 1) * spread * 0.85 + math.sin(c * 0.55 + wob) * 2.5
                a = (0.20 + 0.40 * (0.5 + 0.5 * math.sin(c * 1.6 + wob * 3))) * lamp * math.sin(f * math.pi)
                cr.set_source_rgba(*lc, a)
                cr.arc(x, y, sz * 0.6, 0, TAU)
                cr.fill()

        dust(False)
        cr.restore()

        # statue
        sh = int(py - (top + 12)) + 1
        try:
            surf, _buf, scale = self.surface(sh, gl)
        except Exception:
            return
        sw = surf.get_width()
        sx = round(cx - sw / 2)
        sy = py - sh + 1
        cr.save()                                        # contact shadow
        cr.translate(cx, py)
        cr.scale(1, 0.18)
        cs = cairo.RadialGradient(0, 0, 0, 0, 0, sw * 0.55)
        cs.add_color_stop_rgba(0, 0, 0, 0, 0.75)
        cs.add_color_stop_rgba(1, 0, 0, 0, 0)
        cr.set_source(cs)
        cr.arc(0, 0, sw * 0.55, 0, TAU)
        cr.fill()
        cr.restore()
        cr.set_source_surface(surf, sx, sy)
        cr.paint()
        # lamp light on the stone: strongest on the head, fading towards the feet
        lit = cairo.LinearGradient(0, sy, 0, py)
        lit.add_color_stop_rgba(0, *lc, 0.10 + 0.20 * self.light)
        lit.add_color_stop_rgba(0.6, *lc, 0.03 + 0.08 * self.light)
        lit.add_color_stop_rgba(1, *lc, 0.0)
        cr.set_source(lit)
        cr.mask_surface(surf, sx, sy)

        if "glint" in self.info:
            self.draw_venus(cr, t, sx, sy, sw, scale, py, lc, gl)
        if "bow" in self.info:
            self.draw_diana(cr, t, sx, sy, sw, scale, g["nx0"], g["nx1"], g["spring"], gl)

        cr.save()
        self.niche_path(cr, g)
        cr.clip()
        dust(True)
        cr.restore()

        # glow of the lamp, then the static rim / lamp fixture / plinth on top
        glow = cairo.RadialGradient(lx, ly + 1, 0, lx, ly + 1, 9)
        glow.add_color_stop_rgba(0, *lc, 0.85 * lamp)
        glow.add_color_stop_rgba(0.35, *lc, 0.25 * lamp)
        glow.add_color_stop_rgba(1, *lc, 0.0)
        cr.set_source(glow)
        cr.arc(lx, ly + 1, 9, 0, TAU)
        cr.fill()
        cr.set_source_surface(self.layer("front", w, h, self.paint_front), 0, 0)
        cr.paint()

    def draw_venus(self, cr, t, sx, sy, sw, scale, py, lc, gl):
        import cairo
        # sea mist drifting around the cloud base (Aphrodite, "the foam-born")
        for i in range(5):
            mx = sx + sw * (0.15 + 0.18 * i) + math.sin(self.clock * 0.22 + i * 1.7) * 6
            my = py - 4 - (i % 2) * 5
            a = 0.10 + 0.06 * math.sin(self.clock * 0.4 + i * 2.1)
            cr.save()
            cr.translate(mx, my)
            cr.scale(1, 0.38)
            m = cairo.RadialGradient(0, 0, 0, 0, 0, 15)
            m.add_color_stop_rgba(0, *lc, a)
            m.add_color_stop_rgba(1, *lc, 0.0)
            cr.set_source(m)
            cr.arc(0, 0, 15, 0, TAU)
            cr.fill()
            cr.restore()
        # the earring catches the light every few seconds
        u = self.event_u(t)
        if u < 1:
            ex, ey = self.to_screen(self.info["glint"], sx, sy, sw, scale)
            k = math.sin(u * math.pi)
            sparkle(cr, ex, ey, 4.5 * k, mix((1, 1, 1), gl, 0.5), k)

    def draw_diana(self, cr, t, sx, sy, sw, scale, nx0, nx1, spring, gl):
        import cairo
        moon_col = mix((0.86, 0.88, 0.92), gl, 0.45)
        # crescent moon (Diana's emblem) on the side of her head, softly breathing
        mx = nx0 + 15 if self.mirror else nx1 - 15
        my = spring - 14
        pulse = 0.5 + 0.5 * math.sin(self.clock * 0.8)
        halo = cairo.RadialGradient(mx, my, 0, mx, my, 13)
        halo.add_color_stop_rgba(0, *moon_col, 0.22 + 0.14 * pulse)
        halo.add_color_stop_rgba(1, *moon_col, 0.0)
        cr.set_source(halo)
        cr.arc(mx, my, 13, 0, TAU)
        cr.fill()
        side = 1 if self.mirror else -1
        cr.push_group()
        cr.arc(mx, my, 5.2, 0, TAU)
        cr.set_source_rgba(*moon_col, 0.95)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_DEST_OUT)
        cr.arc(mx + side * 2.6, my - 1.2, 4.6, 0, TAU)
        cr.set_source_rgba(0, 0, 0, 1)
        cr.fill()
        cr.pop_group_to_source()
        cr.paint()
        # a few stars twinkling around it
        for i, (dx, dy) in enumerate(((-side * 9, -9), (side * 11, 7), (-side * 2, 19))):
            k = max(0.0, math.sin(self.clock * (1.9 + 0.6 * i) + i * 2.3))
            sparkle(cr, mx + dx, my + dy, 1.2 + 1.6 * k, moon_col, 0.25 + 0.65 * k)
        # a glint runs along the bow now and then
        u = self.event_u(t)
        if u < 1:
            p0, p1, p2 = (self.to_screen(p, sx, sy, sw, scale) for p in self.info["bow"])
            q = u if not self.mirror else 1 - u
            bx = (1 - q) ** 2 * p0[0] + 2 * (1 - q) * q * p1[0] + q * q * p2[0]
            by = (1 - q) ** 2 * p0[1] + 2 * (1 - q) * q * p1[1] + q * q * p2[1]
            k = math.sin(u * math.pi)
            sparkle(cr, bx, by, 3.2 * k, mix((1, 1, 1), gl, 0.4), k)


class Pilaster(Gtk.DrawingArea):
    """Fluted silver pilaster between the sections of the bar."""

    def __init__(self):
        super().__init__()
        self.set_size_request(12, -1)
        self.set_can_target(False)
        self.set_draw_func(self.on_draw)

    def on_draw(self, _a, cr, w, h):
        import cairo
        x0, x1 = 2.5, w - 2.5
        sg = cairo.LinearGradient(x0, 0, x1, 0)
        sg.add_color_stop_rgba(0, 0.30, 0.31, 0.35, 0.60)
        sg.add_color_stop_rgba(0.35, 0.66, 0.68, 0.72, 0.60)
        sg.add_color_stop_rgba(1, 0.15, 0.16, 0.18, 0.60)
        cr.set_source(sg)
        cr.rectangle(x0 + 1, 9, x1 - x0 - 2, h - 20)
        cr.fill()
        for fx in (x0 + 2.5, w / 2, x1 - 2.5):           # flutes
            cr.set_source_rgba(0, 0, 0, 0.50)
            cr.rectangle(fx - 0.5, 11, 1, h - 24)
            cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.12)
            cr.rectangle(fx + 0.5, 11, 0.6, h - 24)
            cr.fill()
        cr.set_source(metal(2, 9))                       # capital: abacus + echinus
        cr.rectangle(x0 - 1.5, 3, x1 - x0 + 3, 3)
        cr.rectangle(x0, 6, x1 - x0, 3)
        cr.fill()
        cr.set_source(metal(h - 11, h - 3))              # base: torus + plinth
        cr.rectangle(x0, h - 11, x1 - x0, 3)
        cr.rectangle(x0 - 1.5, h - 8, x1 - x0 + 3, 4)
        cr.fill()


class Frieze(Gtk.DrawingArea):
    """Classical frieze along the top: silver fillets with a running Greek key,
    rosettes above the pilasters and a laurel wreath (the Prix de Rome emblem)
    with a gem above the middle one. Every few seconds a soft sheen runs along
    the metal."""

    SWEEP_EVERY, SWEEP_DUR = 31.0, 2.6

    def __init__(self, pilasters):
        super().__init__()
        self.pilasters = pilasters
        self.deco = DECO["poe2"]
        self.was_sweeping = False
        self.set_can_target(False)
        self.set_valign(Gtk.Align.START)
        self.set_size_request(-1, 18)
        self.set_draw_func(self.on_draw)

    def until_next(self, t):
        return self.SWEEP_EVERY - (t % self.SWEEP_EVERY)

    def tick(self, _dt):
        sweeping = (anim_time() % self.SWEEP_EVERY) < self.SWEEP_DUR
        if sweeping or self.was_sweeping:
            self.queue_draw()
        self.was_sweeping = sweeping
        return sweeping

    def ornament_xs(self):
        xs = []
        for p in self.pilasters:
            if not p.get_mapped():  # hidden, or on the layer that is not shown
                continue
            try:
                res = p.compute_point(self, Graphene.Point().init(p.get_width() / 2, 0))
                ok, pt = res if isinstance(res, tuple) else (True, res)
                if ok:
                    xs.append(pt.x)
            except Exception:
                pass
        return xs

    def on_draw(self, _a, cr, w, h):
        import cairo
        t = anim_time()
        tr, gl = self.deco["trim"], self.deco["glow"]
        xs = self.ornament_xs()
        mid = xs[len(xs) // 2] if xs else w / 2
        y0, y1 = 3.5, 9.5
        u = 9

        def frieze_path():
            cr.new_path()
            cr.move_to(0, 1.5)
            cr.line_to(w, 1.5)
            cr.move_to(0, 11.5)
            cr.line_to(w, 11.5)
            # running Greek key, interrupted under the ornaments
            x = 2
            while x + u < w:
                if all(abs(x + u / 2 - ox) > 11 for ox in xs):
                    cr.move_to(x, y1)
                    cr.line_to(x + u, y1)
                    cr.move_to(x + 0.5, y1)
                    cr.line_to(x + 0.5, y0)
                    cr.line_to(x + 6.5, y0)
                    cr.line_to(x + 6.5, y0 + 4)
                    cr.line_to(x + 3.5, y0 + 4)
                    cr.line_to(x + 3.5, y0 + 2)
                x += u

        cr.set_line_width(1)
        frieze_path()
        cr.set_source_rgba(*tr, 0.55)
        cr.stroke()
        cr.move_to(0, 1.5)
        cr.line_to(w, 1.5)
        cr.set_source_rgba(*tr, 0.95)
        cr.stroke()

        # rosettes above the pilasters
        for ox in xs:
            if abs(ox - mid) < 1:
                continue
            cr.save()
            cr.translate(ox, 6.5)
            for k in range(8):
                cr.save()
                cr.rotate(k * TAU / 8)
                cr.translate(2.6, 0)
                cr.scale(2.0, 1.0)
                cr.arc(0, 0, 1, 0, TAU)
                cr.restore()
            cr.set_source(metal(-4, 4))
            cr.fill()
            cr.arc(0, 0, 1.3, 0, TAU)
            cr.set_source_rgba(0.08, 0.08, 0.1, 1)
            cr.fill()
            cr.restore()

        # laurel wreath with a gem above the middle pilaster
        cx, cy, R = mid, 9.0, 7.0
        cr.set_line_width(0.8)
        for side in (-1, 1):
            cr.new_path()
            cr.arc(cx, cy, R, math.pi / 2 + 0.25, math.pi / 2 + 2.6) if side > 0 else \
                cr.arc_negative(cx, cy, R, math.pi / 2 - 0.25, math.pi / 2 - 2.6)
            cr.set_source_rgba(*tr, 0.8)
            cr.stroke()
            for i in range(6):
                a = math.pi / 2 + side * (0.45 + i * 0.40)
                lx, ly = cx + math.cos(a) * R, cy + math.sin(a) * R
                cr.save()
                cr.translate(lx, ly)
                cr.rotate(a + side * math.pi / 2 - side * 0.5)
                cr.scale(2.5, 1.05)
                cr.arc(0, 0, 1, 0, TAU)
                cr.restore()
                cr.set_source(metal(ly - 2, ly + 2))
                cr.fill()
        gem = cairo.RadialGradient(cx, cy, 0, cx, cy, 7)
        gem.add_color_stop_rgba(0, *gl, 0.55)
        gem.add_color_stop_rgba(1, *gl, 0.0)
        cr.set_source(gem)
        cr.arc(cx, cy, 7, 0, TAU)
        cr.fill()
        diamond(cr, cx, cy, 3.2)
        cr.set_source(metal(cy - 3.2, cy + 3.2))
        cr.fill()
        diamond(cr, cx, cy, 2.0)
        cr.set_source_rgba(*gl, 1)
        cr.fill()

        # sheen running along the metal
        p = (t % self.SWEEP_EVERY) / self.SWEEP_DUR
        if p < 1:
            sx = -150 + (w + 300) * p
            sh = cairo.LinearGradient(sx - 110, 0, sx + 110, 0)
            sh.add_color_stop_rgba(0, 1, 1, 1, 0)
            sh.add_color_stop_rgba(0.5, 1, 1, 1, 0.85)
            sh.add_color_stop_rgba(1, 1, 1, 1, 0)
            cr.set_line_width(1)
            frieze_path()
            cr.set_source(sh)
            cr.stroke()
            if abs(sx - cx) < 60:
                k = 1 - abs(sx - cx) / 60
                sparkle(cr, cx, cy, 5 * k, mix((1, 1, 1), gl, 0.5), k)

"""Drawing helpers: animation clock, silver gradients, sparkles, engraved text,
procedurally generated marble textures and grey currency icons."""
import base64
import os
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Graphene", "1.0")
from gi.repository import GdkPixbuf, GLib  # noqa: E402

from .config import CACHE_DIR  # noqa: E402

DECO = {
    # trim = silver lines; glow = small accent (statue highlights, gems, lamp tint)
    "poe1": {"trim": (0.76, 0.78, 0.82), "glow": (1.0, 0.70, 0.40)},
    "poe2": {"trim": (0.76, 0.78, 0.82), "glow": (0.70, 0.86, 0.96)},
}
TAU = 6.283185307179586
ANIM = {"on": True, "fps": 15}
TEX_DIR = os.path.join(CACHE_DIR, "textures")
# name: (width, height, noise cell sizes, base grey, contrast, vein strength, seed, turbulence)
MARBLE = {
    "bg": (640, 160, (80, 40, 20, 10), 19, 8, 0.26, 7, (3.6, 5.0)),
    "plaque": (480, 120, (60, 30, 15), 42, 12, 0.40, 3, (4.2, 5.5)),
}


def anim_time():
    """Animation clock. With animations off, a calm moment (no glint, no sheen).
    ANIM["freeze"] pins it to a fixed time (used for screenshots)."""
    if ANIM.get("freeze") is not None:
        return ANIM["freeze"]
    return time.monotonic() if ANIM["on"] else 3.0


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def diamond(cr, x, y, r):
    cr.move_to(x, y - r)
    cr.line_to(x + r, y)
    cr.line_to(x, y + r)
    cr.line_to(x - r, y)
    cr.close_path()


def sparkle(cr, x, y, size, col, alpha):
    """Four-pointed star with a soft glow (glints on pearl, bow and stars)."""
    import cairo
    if alpha <= 0.01 or size <= 0.1:
        return
    g = cairo.RadialGradient(x, y, 0, x, y, size * 1.4)
    g.add_color_stop_rgba(0, *col, 0.55 * alpha)
    g.add_color_stop_rgba(1, *col, 0.0)
    cr.set_source(g)
    cr.arc(x, y, size * 1.4, 0, TAU)
    cr.fill()
    cr.set_source_rgba(*mix(col, (1, 1, 1), 0.6), alpha)
    for dx, dy in ((1, 0), (0, 1)):
        cr.move_to(x - dx * size, y - dy * size)
        cr.curve_to(x, y, x, y, x + dx * size, y + dy * size)
        cr.curve_to(x, y, x, y, x - dx * size, y - dy * size)
        cr.close_path()
        cr.set_line_width(0.6)
        cr.stroke()
    cr.arc(x, y, 0.9, 0, TAU)
    cr.fill()


def draw_app_icon(cr, s):
    """App and tray icon: a dark marble plaque in a silver frame with the bar
    along its lower edge and an amber gem in it."""
    import cairo
    r, m = s * 0.16, max(1.0, s * 0.06)

    def plaque(inset, radius):
        x0, y0, x1, y1 = inset, inset, s - inset, s - inset
        cr.new_sub_path()
        cr.arc(x1 - radius, y0 + radius, radius, -TAU / 4, 0)
        cr.arc(x1 - radius, y1 - radius, radius, 0, TAU / 4)
        cr.arc(x0 + radius, y1 - radius, radius, TAU / 4, TAU / 2)
        cr.arc(x0 + radius, y0 + radius, radius, TAU / 2, TAU * 3 / 4)
        cr.close_path()

    plaque(0, r)
    cr.set_source(metal(0, s))
    cr.fill()
    plaque(m, max(0.5, r - m))
    g = cairo.LinearGradient(0, 0, 0, s)
    g.add_color_stop_rgb(0, 0.20, 0.21, 0.24)
    g.add_color_stop_rgb(1, 0.06, 0.06, 0.08)
    cr.set_source(g)
    cr.fill()
    # the bar: a silver moulding along the bottom
    y = s * 0.64
    cr.rectangle(m * 1.6, y, s - m * 3.2, s * 0.17)
    cr.set_source(metal(y, y + s * 0.17))
    cr.fill()
    # amber gem in the middle of the bar
    diamond(cr, s / 2, y + s * 0.085, s * 0.11)
    cr.set_source_rgb(1.0, 0.70, 0.40)
    cr.fill_preserve()
    cr.set_source_rgba(0.35, 0.20, 0.08, 0.9)
    cr.set_line_width(max(0.6, s * 0.02))
    cr.stroke()


def metal(y0, y1, alpha=1.0):
    """Vertical silver gradient for mouldings (light from above)."""
    import cairo
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, 0.86, 0.88, 0.91, alpha)
    g.add_color_stop_rgba(0.45, 0.52, 0.54, 0.58, alpha)
    g.add_color_stop_rgba(1, 0.20, 0.21, 0.24, alpha)
    return g


def marble_texture(name):
    """Seamless dark marble with silver veins, generated once and cached as PNG."""
    w, h, cells, base, contrast, vein, seed, (turb1, turb2) = MARBLE[name]
    path = os.path.join(TEX_DIR, f"marble-{name}-v2.png")
    if os.path.exists(path):
        return path
    import math
    import random
    rnd = random.Random(seed)
    layers = []
    weight = 0.5
    for c in cells:
        gw, gh = w // c, h // c
        layers.append((c, gw, gh, [[rnd.random() for _ in range(gw)] for _ in range(gh)], weight))
        weight *= 0.5
    total = sum(L[4] for L in layers)

    def fbm(x, y):
        s = 0.0
        for c, gw, gh, g, wt in layers:
            fx, fy = x / c, y / c
            x0, y0 = int(fx), int(fy)
            tx, ty = fx - x0, fy - y0
            tx = tx * tx * (3 - 2 * tx)
            ty = ty * ty * (3 - 2 * ty)
            x0 %= gw
            y0 %= gh
            x1, y1 = (x0 + 1) % gw, (y0 + 1) % gh
            a = g[y0][x0] + (g[y0][x1] - g[y0][x0]) * tx
            b = g[y1][x0] + (g[y1][x1] - g[y1][x0]) * tx
            s += (a + (b - a) * ty) * wt
        return s / total

    out = bytearray(w * h * 3)
    o = 0
    for y in range(h):
        for x in range(w):
            n = fbm(x, y)
            n2 = fbm((x + w // 2) % w, (y + h // 2) % h)
            # main veins with a soft halo + fine hairline veins; whole periods per
            # tile keep the texture seamless
            v1 = abs(math.sin(TAU * (2 * x / w + y / h) + turb1 * n))
            v2 = abs(math.sin(TAU * (-3 * x / w + 2 * y / h) + turb2 * n2))
            core = max(0.0, 1 - v1 / 0.05) ** 1.5
            halo = max(0.0, 1 - v1 / 0.45) ** 3
            hair = max(0.0, 1 - v2 / 0.025)
            lum = base + contrast * ((n - 0.5) * 1.2 + (n2 - 0.5) * 0.8) + rnd.uniform(-1.4, 1.4)
            lum += halo * (95 - lum) * 0.55 * vein
            lum += core * (185 - lum) * vein + hair * (140 - lum) * vein * 0.4
            out[o] = max(0, min(255, int(lum)))
            out[o + 1] = max(0, min(255, int(lum + 1)))
            out[o + 2] = max(0, min(255, int(lum + 4)))
            o += 3
    os.makedirs(TEX_DIR, exist_ok=True)
    pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(out)), GdkPixbuf.Colorspace.RGB,
                                         False, 8, w, h, w * 3)
    pb.savev(path, "png", [], [])
    return path


_PATTERNS = {}


def marble_pattern(name):
    import cairo
    if name not in _PATTERNS:
        try:
            surf = cairo.ImageSurface.create_from_png(marble_texture(name))
            pat = cairo.SurfacePattern(surf)
            pat.set_extend(cairo.EXTEND_REPEAT)
        except Exception:
            pat = None
        _PATTERNS[name] = pat
    return _PATTERNS[name]


def engrave(cr, text, cx, y, size, spacing, col=(0.80, 0.82, 0.86)):
    """Letter-spaced capitals, cut into the stone and filled with silver."""
    cr.set_font_size(size)
    widths = [cr.text_extents(ch).x_advance for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    for colour, dy in (((0, 0, 0, 0.85), 0.9), ((*col, 1.0), 0.0)):
        x = cx - total / 2
        cr.set_source_rgba(*colour)
        for ch, wd in zip(text, widths):
            cr.move_to(x, y + dy)
            cr.show_text(ch)
            x += wd + spacing


_WEBP = ("UklGRlwAAABXRUJQVlA4WAoAAAAQAAAAAQAAAQAAQUxQSAUAAAAAAP///wBWUDggMAAAAPABAJ0BKgIAAgABQCYloAJ0ugH4AARMAAD+6mX//PzO7cX9Vv/sHf0rH0rH69AAAA==")


def reads_webp():
    """Can gdk-pixbuf open WebP here? poe.ninja's PoE 2 icons are; on Windows its loader has to be in the package."""
    try:
        loader = GdkPixbuf.PixbufLoader()
        loader.write(base64.b64decode(_WEBP))
        loader.close()
        pb = loader.get_pixbuf()
        return (pb.get_width(), pb.get_height()) == (2, 2) and pb.get_has_alpha()
    except Exception as e:
        print(f"poe-bar: WebP: {e}")
        return False


_ICON_CACHE = {}


def grey_icon(path, size, selected=False, glow=(0.70, 0.86, 0.96)):
    """Currency icon in grey tones with small colour accents.

    The most colourful ~10 % of each icon (gems, glows, gilded edges) keep and
    slightly boost their own colour, everything else turns grey. Icons that are
    grey by nature get a light tint of the game's accent colour on their
    brightest highlights instead.
    """
    key = (path, size, selected, glow)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    out = None
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
        if not pb.get_has_alpha():
            pb = pb.add_alpha(False, 0, 0, 0)
        w, h, rs, nc = pb.get_width(), pb.get_height(), pb.get_rowstride(), pb.get_n_channels()
        px = bytearray(pb.get_pixels())

        def sat_of(o):
            mx = max(px[o], px[o + 1], px[o + 2])
            return (mx - min(px[o], px[o + 1], px[o + 2])) / mx if mx > 30 else 0.0

        sats = sorted(sat_of(y * rs + x * nc) for y in range(h) for x in range(w)
                      if px[y * rs + x * nc + 3] >= 128)
        if not sats:
            sats = [0.0]
        thr = max(0.12, sats[int(len(sats) * 0.90)])   # top 10 % most colourful pixels
        greyish = sats[int(len(sats) * 0.98)] < 0.18
        keep = 1.0 if selected else 0.85
        boost = 1.35
        gr, gg, gb = (c * 255 for c in glow)
        for y in range(h):
            for x in range(w):
                o = y * rs + x * nc
                if px[o + 3] == 0:
                    continue
                r, g, b = px[o], px[o + 1], px[o + 2]
                lum = 0.30 * r + 0.59 * g + 0.11 * b
                k = (sat_of(o) - thr * 0.85) / 0.12
                k = (0.0 if k < 0 else 1.0 if k > 1 else k) * keep * boost
                if selected:
                    k = max(k, 0.25)
                nr, ng, nb = lum + (r - lum) * k, lum + (g - lum) * k, lum + (b - lum) * k
                if greyish:
                    t = (lum - 160) / 95.0
                    t = (0.0 if t < 0 else 1.0 if t > 1 else t) * (0.60 if selected else 0.45)
                    nr, ng, nb = nr + (gr - nr) * t, ng + (gg - ng) * t, nb + (gb - nb) * t
                px[o] = 0 if nr < 0 else 255 if nr > 255 else int(nr)
                px[o + 1] = 0 if ng < 0 else 255 if ng > 255 else int(ng)
                px[o + 2] = 0 if nb < 0 else 255 if nb > 255 else int(nb)
        out = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(px)), GdkPixbuf.Colorspace.RGB,
                                              True, 8, w, h, rs)
    except Exception:
        out = None
    _ICON_CACHE[key] = out
    return out

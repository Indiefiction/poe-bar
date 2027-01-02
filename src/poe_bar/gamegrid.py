"""Finds the open windows of PoE 2 that hold items in a grid, and says which item lies where.

No GTK and no network here: pictures in, plain data out (used by gamewatch.py). How it works:

  plates()   every such window (Ritual favours, War Spoils, inventory, stash, merchants) wears the
             same golden title plate, and its grid stands centred below it
  grid()     the grid by its own lines: their distance is the same in every window and grows with
             the height of the game window, so no window has to be measured on its own
  Matcher    compares each cell with the item pictures poe.ninja names; digits (stack size) and
             the Roman numeral (tier, gem level) are read from the item's corners

Everything is measured in cells ("u"), so it works at every window height.
"""
import hashlib
import json
import os
from collections import OrderedDict

import numpy as np
from PIL import Image, ImageFilter

CELLS = 20.52              # the game window's height in cells
S = 24                     # a cell is compared as S x S pixels
T = 8                      # and once more in tiles of T x T
GLYPHS = os.path.join(os.path.dirname(__file__), "data", "gamegrid", "glyphs.json")

# How alike a cell and a picture must be, and how far ahead of the next picture. Measured on 700
# cells: items on the price list 0.76 to 0.96; rings, amulets and jewels that are not on it reach
# 0.82, but then something else is just as near (at most 0.12 behind).
ENOUGH = ((0.86, 0.05), (0.80, 0.12), (0.76, 0.14), (0.70, 0.17))
CLOSE = 0.80               # from here on relatives are told apart by the pixels that differ
# Items over several cells (uniques): as a whole, or by the share of tiles that fit when sockets
# cover the rest. Ordinary gear, which is not on the list, must not pass. CLEAR: so sure that the lines
# around the item do not matter. In the Ritual window they also shine through inside of an item.
CLEAR = (0.80, 0.22)
LARGE = (0.76, 0.15)
ROUGH, MAYBE = 8, 0.5      # first look at large items: pixels per cell; less alike than this: no
SHARE = (0.35, 0.20)
# An item under a tooltip still shines through it, but dark: 0.20 to 0.32 of its own brightness.
# One that lies open has 0.63 at least. The ground of a cell with an item is 28 to 30 bright, in
# every window; a part of it under a tooltip at most 19.
DARK = 0.5
GROUND = 23


# --- title plates ---------------------------------------------------------------------------------
def _gold(a):
    a = a.astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gold = (r > 105) & (g > 80) & (r - b > 45) & (r >= g) & (r - g < 75) & (g - b > 18)
    # the plate of the Ritual window shines: nearly white in its middle
    return gold | (r > 200) & (g > 185) & (b > 100) & (r - b > 3) & (np.abs(r - g) < 16)


def plates(img, height=None):
    """[(x0, y0, x1, y1)] of the golden title plates.

    img: the game window or its upper part; height: that of the whole window."""
    H = height or img.shape[0]
    f = max(1, round(H / 640))
    m = _gold(img[:int(H * 0.45):f, ::f])
    u = H / CELLS / f
    k = int(u * 1.2) | 1
    c = np.cumsum(np.pad(m.astype(np.float32), ((0, 0), (k // 2 + 1, k // 2))), axis=1)
    full = (c[:, k:] - c[:, :-k]) / k > 0.55
    found = []
    for y in np.flatnonzero(full.any(1)):
        e = np.flatnonzero(np.diff(np.concatenate(([0], full[y].astype(np.int8), [0]))))
        for s, t in zip(e[::2], e[1::2]):
            if not u * 2.2 <= t - s <= u * 6.5:
                continue
            for p in found:                 # goes on the plate begun in the rows above?
                if y - p["last"] <= max(2, u * 0.17) and abs((s + t) / 2 - p["mid"]) < u * 0.35:
                    p["last"] = y
                    p["runs"].append((s, t))
                    break
            else:
                found.append({"first": y, "last": y, "mid": (s + t) / 2, "runs": [(s, t)]})
    out = []
    for p in found:
        h = p["last"] - p["first"] + 1
        if u * 0.40 <= h <= u * 0.92 and len(p["runs"]) > h * 0.6:
            s, t = np.median(np.array(p["runs"]), axis=0)
            box = (int(s) * f, int(p["first"]) * f, int(t) * f, (int(p["last"]) + 1) * f)
            if _framed(img, box, H / CELLS):
                out.append(box)
    return out


def _framed(img, box, u):
    """A plate sits in a dark frame; fire or a heap of gold goes on above and below it.
    Measured: a plate is at least 80 grey levels lighter than its frame, a scene at most 20."""
    x0, y0, x1, y1 = box
    if y1 + 0.32 * u >= img.shape[0]:       # at the end of what was copied: no title plate is so low
        return False

    def mean(a, b):
        return float(img[max(0, int(a)):max(1, int(b)), x0:x1].mean())
    return mean(y0, y1) - max(mean(y0 - 0.32 * u, y0 - 0.12 * u), mean(y1 + 0.12 * u, y1 + 0.32 * u)) > 45


# --- the grid below a plate ------------------------------------------------------------------------
def _lines(gray, axis, d):
    """How much a pixel is lighter than both sides d pixels away: the thin lines between cells."""
    g = gray
    a, b = np.roll(g, d, axis), np.roll(g, -d, axis)
    return np.clip(g - np.maximum(a, b), 0, 24)


def _comb(profile, start, step, n):
    """Strength of n lines at start + i * step, each the best of three neighbouring pixels."""
    at = np.round(start + np.arange(n) * step).astype(int)
    ok = (at >= 1) & (at < len(profile) - 1)
    out = np.zeros(n)
    out[ok] = np.max([profile[at[ok] - 1], profile[at[ok]], profile[at[ok] + 1]], axis=0)
    return out


def _settle(profile, start, step, n):
    """The start of n lines as exact as the picture allows: from the middle of each one that shows."""
    off = []
    for i in range(n):
        at = int(round(start + i * step))
        if at < 3 or at + 4 > len(profile):
            continue
        w = profile[at - 3:at + 4].astype(np.float64)
        w = np.where(w > max(0.25, w.max() * 0.5), w, 0)
        if w.sum() > 0:
            off.append(at + (w * np.arange(-3, 4)).sum() / w.sum() - (start + i * step))
    return start + (float(np.median(off)) if off else 0.0)


class Grid:
    """x, y: upper left corner; u: size of a cell (all in pixels of the game window)."""

    def __init__(self, x, y, u, cols, rows):
        self.x, self.y, self.u, self.cols, self.rows = x, y, u, cols, rows

    def box(self, c, r, w=1, h=1):
        x0, y0 = round(self.x + c * self.u), round(self.y + r * self.u)
        return x0, y0, round(self.x + (c + w) * self.u), round(self.y + (r + h) * self.u)

    def near(self, o, d=3):
        return o is not None and (self.cols, self.rows) == (o.cols, o.rows) and \
            abs(self.x - o.x) <= d and abs(self.y - o.y) <= d

    def __repr__(self):
        return f"Grid({self.x:.1f}, {self.y:.1f}, {self.u:.2f}, {self.cols}x{self.rows})"


def grid(img, plate, cols=12):
    """The grid centred below a title plate, or None. A quad stash tab has cells of half the size."""
    H, W = img.shape[:2]
    u = H / CELLS
    mid = (plate[0] + plate[2]) / 2
    x0, x1 = int(mid - 6.35 * u), int(mid + 6.35 * u)
    y0, y1 = int(plate[3] + 0.2 * u), min(H, int(plate[3] + 15.5 * u))
    if x0 < -0.4 * u or x1 > W + 0.4 * u or y1 - y0 < 4 * u:
        return None
    x0, x1 = max(0, x0), min(W, x1)
    gray = img[y0:y1, x0:x1].astype(np.float32).mean(2)
    d = max(2, round(u / 20))
    across = _lines(gray, 0, d)[:, int(0.5 * u):-int(0.5 * u)]
    # a line runs over the whole width: count the share of columns where it shows, not its brightness
    rows = (across > 3).mean(1)
    best = None
    for step, n in ((u, cols), (u / 2, cols * 2)):
        for p in np.arange(0, step, 1.0):
            k = int((len(rows) - 2 - p) // step) + 1
            v = _comb(rows, p, step, k)
            on = v > 0.42
            i = 0
            while i < k:                    # the longest run of lines at this phase
                j = i
                while j < k and on[j]:
                    j += 1
                if j - i >= 5:
                    score = v[i:j].sum()
                    if best is None or score > best[0] * (1.6 if step < u and best[1] == u else 1):
                        best = (score, step, n, p + i * step, j - i - 1)
                i = max(j, i + 1)
    if best is None or best[4] < 4:
        return None
    _score, step, n, top, count = best
    # the same for the upright lines, within the rows just found
    part = gray[int(top):int(top + count * step) + 1]
    up = (_lines(part, 1, d) > 3).mean(0)
    left = None
    for q in np.arange(-0.35 * u, 0.35 * u, 0.5):
        v = _comb(up, mid - x0 - 6 * u + q, step, n + 1)
        if left is None or v.sum() > left[0]:
            left = (v.sum(), mid - x0 - 6 * u + q, (v > 0.3).sum())
    if left[2] < (n + 1) * 0.6:
        return None
    # both starts to a fraction of a pixel: the middle of every line found, on average
    x_first = _settle(up, left[1], step, n + 1)
    top = _settle(rows, top, step, count + 1)

    def upright(i):
        """Does the row of cells i (counted from the first line found) have upright lines?"""
        y0, y1 = int(top + i * step) + d, int(top + (i + 1) * step) - d
        if y0 < 0 or y1 > gray.shape[0]:
            return False
        v = _comb((_lines(gray[y0:y1], 1, d) > 3).mean(0), x_first, step, n + 1)
        return (v > 0.3).sum() >= (n + 1) * 0.35

    def line(i):
        v = _comb(rows, top + i * step, step, 1)[0]
        return v > 0.2

    # an edge of the frame may look like one more row, and a row full of items like none
    a, b = 0, count
    while a < b and not upright(a):
        a += 1
    while b > a and not upright(b - 1):
        b -= 1
    if a == b:
        return None
    while line(a - 1) and upright(a - 1):
        a -= 1
    while line(b + 1) and upright(b):
        b += 1
    if b - a > n:                           # no window has more rows than columns
        strong = [_comb(rows, top + i * step, step, n + 1).sum() for i in range(a, b - n + 1)]
        a += int(np.argmax(strong))
        b = a + n
    return Grid(x0 + x_first, y0 + top + a * step, step, n, b - a)


# --- what lies in a cell -----------------------------------------------------------------------------
def occupied(cell):
    """Does something lie here? Empty cells are grey and dark, an item brings a tinted ground."""
    a = cell[3:-3, 3:-3].astype(np.int16)
    v = a.max(2)
    s = v - a.min(2)
    return float(((s > 22) | (v > 95)).mean()) > 0.30


def pointed(cell):
    """Is the mouse on this item (the game gives it a green ground) or is it being used on another
    one (yellow)? In both cases a tooltip is open."""
    k = max(2, cell.shape[0] // 16)
    ring = np.concatenate([cell[k:2 * k, k:-k].reshape(-1, 3), cell[-2 * k:-k, k:-k].reshape(-1, 3)])
    r, g, b = ring.astype(np.int16).T       # measured: 0.48 and more of it is green, else at most 0.08
    if ((g > r + 10) & (g > b + 10) & (g > 24)).mean() > 0.3:
        return True
    return bool(((np.minimum(r, g) > b + 20) & (abs(r - g) < 16) & (g > 30)).mean() > 0.5)      # 0.85; else 0.19


def sides(a, u):
    """The colour of the frame a favour of a Ritual has, at the four sides of its picture: "gold" (it was
    deferred before), "grey" (put off in this map already) or None each. u: a cell's width."""
    lo, hi, off = max(1, round(0.015 * u)), max(4, round(0.10 * u)), max(4, round(0.16 * u))
    out = []
    for b in (a, a[::-1], a.transpose(1, 0, 2), a[:, ::-1].transpose(1, 0, 2)):
        b = b[lo:hi, off:-off].astype(np.float32)
        if not b.size:
            return [None] * 4
        r, g, b = np.median(b[b.max(2).argmax(0), np.arange(b.shape[1])], axis=0)
        out.append("gold" if r > 90 and 0.62 * r < g < 0.92 * r and b < 0.62 * r else
                   "grey" if r > 42 and max(r, g, b) - min(r, g, b) < 0.12 * r + 3 else None)
    return out


def pointed_gold(cell):
    """The same as pointed() for a favour with a golden frame: that covers the ground at the edge."""
    if "gold" not in sides(cell, cell.shape[0]):
        return False
    k = max(2, cell.shape[0] // 16)
    a = cell[2 * k:-2 * k, 2 * k:-2 * k].astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    ring = np.ones(r.shape, bool)
    ring[2 * k:-2 * k, 2 * k:-2 * k] = False
    return bool(((g > r + 10) & (g > b + 10) & (g > 24))[ring].mean() > 0.18)      # 0.34 and more; else 0


def _dots(x, m):
    """x @ m.T. Without a tuned BLAS (Arch's plain "cblas") matmul takes ten times as long as this."""
    return np.einsum("ij,kj->ik", x, m)


class Glyphs:
    """Finds characters of the font PoE 2 writes on items: white, with a black edge."""

    def __init__(self, d, kind):
        self.names = sorted(d[kind])
        g = np.array([d[kind][k] for k in self.names], np.float32)
        m = np.array([[[c == "#" for c in row] for row in d["mask"][k]] for k in self.names], np.float32)
        self.span = [d["span"][k] for k in self.names]
        self.h, self.w = g.shape[1:]
        g, m = g.reshape(len(g), -1), m.reshape(len(m), -1)
        self.mask, self.n = m, m.sum(1)
        self.c = (g - ((g * m).sum(1) / self.n)[:, None]) * m
        self.norm = np.sqrt((self.c ** 2).sum(1))
        ink = (g > 170).astype(np.float32)
        self.ink = ink / ink.sum(1)[:, None]
        self.at = 0                         # the row of the line read last

    def line(self, a, alike):
        """[(left, right, character, likeness)] of the best line of characters in a (float32, brightness)."""
        win = np.lib.stride_tricks.sliding_window_view(a, (self.h, self.w))
        ny, nx = win.shape[:2]
        x = win.reshape(ny * nx, -1)
        white = _dots(x, self.ink)
        light = white.max(1) >= 135
        if not light.any():
            return []
        x, white = x[light], white[light]
        v = np.zeros((ny * nx, len(self.names)), np.float32)
        s1, s2 = _dots(x, self.mask), _dots(x * x, self.mask)
        r = _dots(x, self.c) / (np.sqrt(np.maximum(s2 - s1 * s1 / self.n, 1.0)) * self.norm)
        # the characters are really white, not only lighter than what is around them
        v[light] = np.where(white < 135, 0, r)
        v = v.reshape(ny, nx, -1)
        self.at = y = int(np.argmax(v.max(axis=(1, 2))))
        v = v[max(0, y - 1):y + 2].max(0)   # all characters stand on one line
        hits = []
        for i in np.argsort(-v, axis=None)[:300]:
            at, z = divmod(int(i), v.shape[1])
            if v[at, z] < alike:
                break
            a0, a1 = at + self.span[z][0], at + self.span[z][1]
            if all(a1 <= b[0] + 2 or a0 >= b[1] - 2 for b in hits):
                hits.append((a0, a1, self.names[z], v[at, z]))
        return sorted(hits)


class Labels:
    """Reads what the game writes on an item: the stack size and the Roman numeral."""

    CELL = 111                              # a grid's cell at the glyphs' scale
    LIST = 96                               # the same for the smaller pictures of a list
    SMALL = 72                              # and for a cell of a quad stash tab

    def __init__(self):
        with open(GLYPHS, encoding="utf-8") as f:
            d = json.load(f)
        self.digits, self.numerals = Glyphs(d, "digits"), Glyphs(d, "numerals")

    @staticmethod
    def _part(cell, scale, x0, y0, x1, y1):
        """A part of the cell at the glyphs' scale; white means that every channel is light."""
        k = cell.shape[1] / scale
        size = (round(x1 - x0), round(y1 - y0))
        pic = Image.fromarray(cell).transform(size, Image.AFFINE, (k, 0, x0 * k, 0, k, y0 * k), Image.BICUBIC)
        return np.asarray(pic).min(2).astype(np.float32)

    def count(self, cell, scale=CELL):
        """The stack size at the upper left, or None if there is none to be read for certain."""
        # the number always starts at the same place: that allows for a faint edge on a light item
        top, lo, hi = (4, 17, 28) if scale > self.LIST else (-4, 8, 20) if scale == self.LIST else (4, 24, 33)
        a = self._part(cell, scale, -8, top, scale * 0.8 + 12, top + 37)
        found = self.digits.line(a, 0.55)
        k = next((f for f in found if f[2] == "K"), None)
        if k is not None:
            n = self._thousands(a, [f for f in found if f[1] <= k[0] + 2], k[0], lo, hi)
            if n is not None or k[3] >= 0.66:
                return n
        text, end = "", None
        for a0, a1, z, score in found:
            if score < 0.66 or z == "K":
                continue
            if end is None and a0 < lo:
                continue
            if end is None and a0 > hi:
                break
            if end is not None and a0 - end > 9:
                break
            text, end = text + z, a1
        return int(text) if text and text[0] != "0" else None

    def _thousands(self, a, found, k, lo, hi):
        """The digits found before the K at column k: "17.9" -> 17900. They stand close together."""
        row, text, end = self.digits.at, "", None
        for a0, a1, z, _score in found:
            if end is None and not lo <= a0 <= hi:
                continue
            if end is not None and a0 - end > 4:    # room for a dot: is there one?
                gap = a[row + 17:row + 27, end - 1:a0 + 1]
                if np.lib.stride_tricks.sliding_window_view(gap, (3, 3)).mean((2, 3)).max() > 130:
                    text += "."
                elif a0 - end > 9:
                    return None
            text, end = text + z, a1
        if end is None or k - end > 9 or text.count(".") > 1 or "." in text[:-2]:
            return None
        return round(float(text) * 1000)

    def tier(self, cell, scale=CELL):
        """The Roman numeral at the lower right as a number, 0 if there is none."""
        a = self._part(cell, scale, scale - 91, scale - 45, scale + 9, scale - 3)
        text, end = "", None
        for a0, a1, z, _score in reversed(self.numerals.line(a, 0.80)):
            if end is None and not 74 <= a1 <= 88 or end is not None and end - a1 > 9:
                break
            text, end = z + text, a0
        return ROMAN.get(text, 0)


ROMAN = {a + b: 10 * i + j for i, a in enumerate(("", "X", "XX"))
         for j, b in enumerate(("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"))}


def enough(score, lead):
    """Is the best picture of a cell certainly the right one?"""
    return any(score >= a and lead >= b for a, b in ENOUGH)


def placed(pic, w, h):
    """A picture in w x h pixels as the game draws it: as large as it fits, in the middle. Some are
    smaller than the cells their item takes (quarterstaves, foci)."""
    k = min(w / pic.width, h / pic.height)
    size = max(1, round(pic.width * k)), max(1, round(pic.height * k))
    pic = pic.resize(size, Image.LANCZOS)
    if w - size[0] < 3 and h - size[1] < 3:
        return pic if size == (w, h) else pic.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(pic, ((w - size[0]) // 2, (h - size[1]) // 2))
    return out


class Matcher:
    """The item pictures, ready to compare. goods: [{"key", "image": path, "w", "h"}].

    small: for the cells of a quad stash tab, half as wide. There the game draws the pictures
    softer, and the writing covers more of them."""

    def __init__(self, goods, small=False):
        self.sizes = {}
        by = {}
        for g in goods:
            by.setdefault((g["w"], g["h"]), []).append(g)
        for (w, h), l in by.items():
            t, m, keys, ground = [], [], [], []
            for g in l:
                try:
                    p = Image.open(g["image"]).convert("RGBA")
                except (OSError, ValueError):
                    continue
                p = placed(p, w * S, h * S)
                alpha = np.asarray(p.getchannel("A"))
                k = (alpha > 200).astype(np.float32)
                p = p.convert("RGB")
                a = np.asarray(p.filter(ImageFilter.GaussianBlur(0.7)) if small else p).astype(np.float32)
                k[:int(S * (0.54 if small else 0.34)), :int(S * (0.62 if small else 0.55))] = 0   # stack size
                if w == h == 1 and not small:
                    k[int(S * 0.66):, int(S * 0.45):] = 0   # Roman numeral
                    k[:int(S * 0.32), int(S * 0.70):] = 0   # mark of a mechanic (Ritual)
                if k.sum() < S * S * (0.06 if w == h == 1 else 0.2):      # too thin to be told apart
                    continue
                t.append(a.reshape(-1))
                m.append(np.repeat(k.reshape(-1), 3))
                keys.append(g["key"])
                ground.append(alpha < 12)
            if not keys:
                continue
            t, m = np.stack(t), np.stack(m)
            n = m.sum(1)
            mean = (t * m).sum(1) / n
            c = (t - mean[:, None]) * m
            rough = None
            if (w, h) != (1, 1):
                f = S // ROUGH
                cut = (len(t), h * ROUGH, f, w * ROUGH, f, 3)
                rm = m.reshape(cut).mean((2, 4))
                rt = (t * m).reshape(cut).mean((2, 4)) / np.maximum(rm, 1e-6)
                rm = (rm > 0.6).astype(np.float32).reshape(len(t), -1)
                rn = np.maximum(rm.sum(1), 1)
                rt = rt.reshape(len(t), -1)
                rc = (rt - ((rt * rm).sum(1) / rn)[:, None]) * rm
                rough = {"c": rc, "mask": rm, "n": rn, "norm": np.sqrt((rc * rc).sum(1)) + 1e-6}
            self.sizes[(w, h)] = {"rough": rough, "keys": keys, "at": {k: i for i, k in enumerate(keys)}, "t": t, "mask": m, "n": n, "c": c,
                                  "norm": np.sqrt((c * c).sum(1)) + 1e-6, "tiles": self._tiles(t, m, w, h),
                                  "ground": ground}

    @staticmethod
    def _cut(a, w, h):
        """Pictures (n, pixels) cut into tiles a third of a cell wide -> (n, tiles, pixels)."""
        return a.reshape(-1, h * S // T, T, w * S // T, T, 3).transpose(0, 1, 3, 2, 4, 5).reshape(len(a), -1, T * T * 3)

    def _tiles(self, t, m, w, h):
        t, m = self._cut(t, w, h), self._cut(m, w, h)
        n = np.maximum(m.sum(2), 1)
        mean = (t * m).sum(2) / n
        c = (t - mean[..., None]) * m
        norm = np.sqrt((c * c).sum(2))
        ok = (n > T * T * 3 * 0.5) & (norm / np.sqrt(n) > 7)    # enough of the item, and something to see
        return {"m": m, "n": n, "mean": mean, "c": c, "norm": np.maximum(norm, 1e-3), "ok": ok}

    def share(self, x, size, only=None):
        """The share of an item's tiles that fit, for each picture (or for those in only). Sockets, a
        rune in one of them or a tooltip cover some tiles; the others still have to be the same."""
        d = self.sizes[size]["tiles"]
        if only is not None:
            d = {k: v[only] for k, v in d.items()}
        y = self._cut(x, *size)
        s1 = np.einsum("sbp,tbp->stb", y, d["m"])
        s2 = np.einsum("sbp,tbp->stb", y * y, d["m"])
        r = np.einsum("sbp,tbp->stb", y, d["c"])
        gain = r / d["norm"] ** 2
        r = r / (np.sqrt(np.maximum(s2 - s1 * s1 / d["n"], 30.0)) * d["norm"])
        # the game draws a picture as it is: neither much lighter nor with more contrast
        fit = (r > 0.7) & (gain > 0.6) & (gain < 1.5) & (np.abs(s1 / d["n"] - d["mean"]) < 20) & d["ok"]
        return (fit.sum(2) / np.maximum(d["ok"].sum(1), 4)).max(0)

    def likely(self, img, box, size):
        """A quick look at a few pixels: can one of the pictures be in this box at all?"""
        d, (x0, y0, x1, y1) = self.sizes[size]["rough"], box
        pic = Image.fromarray(img[y0:y1, x0:x1]).resize((size[0] * ROUGH, size[1] * ROUGH), Image.BOX)
        x = np.asarray(pic).astype(np.float32).reshape(1, -1)
        return float(self._alike(x, d["c"], d["mask"], d["n"], d["norm"]).max()) >= MAYBE

    def shaded(self, x, size, i):
        """Is picture i drawn much darker here than it is? Then it lies under a tooltip, at least a
        quarter of it."""
        d = self.sizes[size]["tiles"]
        gain = np.einsum("bp,bp->b", self._cut(x, *size)[0], d["c"][i]) / d["norm"][i] ** 2
        ok = d["ok"][i]
        return bool(ok.any() and np.percentile(gain[ok], 25) + 0.1 < DARK)

    @staticmethod
    def _crops(img, box, w, h):
        """The box brought to the pictures' size, in nine copies shifted by up to a pixel or two."""
        x0, y0, x1, y1 = box
        d = max(1, round((x1 - x0) / w / 45))
        H, W = img.shape[:2]
        if x0 < d or y0 < d or x1 + d > W or y1 + d > H:
            return None
        pic = Image.fromarray(img[y0 - d:y1 + d, x0 - d:x1 + d])
        return [np.asarray(pic.resize((w * S, h * S), Image.BOX, (dx, dy, dx + x1 - x0, dy + y1 - y0)))
                for dx in (0, d, 2 * d) for dy in (0, d, 2 * d)]

    @staticmethod
    def _alike(x, c, mask, n, norm):
        s1, s2 = _dots(x, mask), _dots(x * x, mask)
        return _dots(x, c) / (np.sqrt(np.maximum(s2 - s1 * s1 / n, 1.0)) * norm)

    def look(self, img, boxes, size=(1, 1)):
        """[(key, score, lead over the next other picture)] of the items in these boxes."""
        d = self.sizes.get(size)
        if d is None:
            return [(None, 0.0, 0.0)] * len(boxes)
        crops = [self._crops(img, b, *size) for b in boxes]
        ok = [c for c in crops if c is not None]
        if not ok:
            return [(None, 0.0, 0.0)] * len(boxes)
        x = np.stack([p for c in ok for p in c]).astype(np.float32).reshape(len(ok) * 9, -1)
        v = self._alike(x, d["c"], d["mask"], d["n"], d["norm"]).reshape(len(ok), 9, -1)
        x = x.reshape(len(ok), 9, -1)
        out, j = [], 0
        for c in crops:
            if c is None:
                out.append((None, 0.0, 0.0))
                continue
            top = v[j].max(0)
            i = int(np.argmax(top))
            score = float(top[i])
            near = [int(k) for k in np.argsort(-top)[1:13] if top[k] > score - 0.13]
            lead = score - float(np.partition(top, -2)[-2]) if len(top) > 1 else score
            if near and score >= CLOSE:     # relatives (all runes share one stone): look where they differ
                i, lead = self._apart(x[j], d, i, near, lead)
            out.append((d["keys"][i], score, lead))
            j += 1
        return out

    @staticmethod
    def _apart(x, d, best, rivals, lead):
        """(index, lead) after comparing much alike pictures two by two, only where the two differ."""
        def duel(i, j):
            t, m = d["t"][[i, j]], d["mask"][i] * d["mask"][j]
            gap = np.abs(t[0] - t[1]) * m
            if not m.any():
                return None
            k = (gap >= max(24, np.percentile(gap[m > 0], 85))).astype(np.float32)
            few = k.sum() < 40              # e.g. the sparks of two omens: only a clear answer counts
            if k.sum() < 10:
                return None                 # nothing to tell them apart by
            k = np.stack([k, k])
            n = k.sum(1)
            c = (t - ((t * k).sum(1) / n)[:, None]) * k
            v = Matcher._alike(x, c, k, n, np.sqrt((c * c).sum(1)) + 1e-6).max(0)
            return None if few and abs(v[0] - v[1]) < 0.3 else float(v[0] - v[1])
        first, rivals = best, list(rivals)
        least, i = 1.0, 0
        for _ in range(3 * len(rivals)):
            if i == len(rivals):            # nobody beats it
                return best, max(least, lead) if best == first else least
            v = duel(best, rivals[i])
            if v is None:
                v = lead if best == first else 0.0
            if v < 0:                       # the rival fits better: it has to stand up to all others
                best, rivals[i] = rivals[i], best
                least, i = 1.0, 0
            else:
                least, i = min(least, v), i + 1
        return first, 0.0


# --- a whole window ------------------------------------------------------------------------------------
TABS = os.path.join(os.path.dirname(__file__), "data", "gamegrid", "stashtabs.json")
STASH = (444, 76)          # middle and upper edge of the stash's title plate, window 1440 pixels high


def borders(img, g):
    """How much of the thin line shows on the right and on the lower side of each cell
    (two arrays rows x cols, grey levels). An item's picture covers the lines inside it."""
    gray = img[:, :, 1].astype(np.float32)
    k, d = max(2, int(g.u * 0.12)), max(2, round(g.u / 20))
    out = np.zeros((2, g.rows, g.cols))
    H, W = gray.shape
    for r in range(g.rows):
        for c in range(g.cols):
            x0, y0, x1, y1 = g.box(c, r)
            if x1 + d + 2 > W or y1 + d + 2 > H or y0 < 0 or x0 < 0:
                continue
            for i, m in enumerate((gray[y0 + k:y1 - k, x1 - d - 2:x1 + d + 3].mean(0),
                                   gray[y1 - d - 2:y1 + d + 3, x0 + k:x1 - k].mean(1))):
                out[i, r, c] = max(m[j] - max(m[j - d], m[j + d]) for j in range(d, len(m) - d))
    return out


def showing(img, g):
    """How much of a grid's lines can be seen, upright and across (0..1 each)."""
    x0, y0, x1, y1 = g.box(0, 0, g.cols, g.rows)
    if x0 < 4 or y0 < 4 or x1 + 5 > img.shape[1] or y1 + 5 > img.shape[0]:
        return 0.0, 0.0
    gray = img[y0 - 4:y1 + 5, x0 - 4:x1 + 5, 1].astype(np.float32)
    d = max(2, round(g.u / 20))
    share = []
    for axis, n, m, off in ((1, g.rows, g.cols, g.x - x0 + 4), (0, g.cols, g.rows, g.y - y0 + 4)):
        on = _lines(gray, axis, d) > 3
        on = on if axis else on.T           # lines run downwards
        seen = np.array([_comb(on[int(4 + (i + 0.15) * g.u):int(4 + (i + 0.85) * g.u)].mean(0), off, g.u, m + 1)
                         for i in range(n)]) > 0.3
        share.append(seen.mean())
    return share[0], share[1]


def stands(img, g):
    """How well a window with this grid stands here, also when a tooltip covers a part of it; 0 if not.
    Measured (both directions, the weaker one): 0.66 to 1 where it does, at most 0.33 elsewhere."""
    a, b = showing(img, g)
    if g.cols > 12:                         # a normal tab shows every second line of a quad tab
        return a + b if min(a, b) > 0.65 else 0.0
    if min(a, b) < 0.25 or a + b < 0.8:     # large items hide the lines inside them
        return 0.0
    half = showing(img, Grid(g.x + g.u / 2, g.y + g.u / 2, g.u, g.cols - 1, g.rows - 1))
    return a + b if min(half) < 0.5 else 0.0


def settled(img, g):
    """The same grid, its corner moved to where the lines really are (up to three pixels)."""
    x0, y0, x1, y1 = g.box(0, 0, g.cols, g.rows)
    if x0 < 8 or y0 < 8 or x1 + 8 > img.shape[1] or y1 + 8 > img.shape[0]:
        return g
    gray = img[y0 - 8:y1 + 8, x0 - 8:x1 + 8].astype(np.float32).mean(2)
    d = max(2, round(g.u / 20))
    x = _settle((_lines(gray, 1, d) > 3).mean(0), g.x - x0 + 8, g.u, g.cols + 1)
    y = _settle((_lines(gray, 0, d) > 3).mean(1), g.y - y0 + 8, g.u, g.rows + 1)
    return Grid(x + x0 - 8, y + y0 - 8, g.u, g.cols, g.rows)


# Windows measured: from the plate's upper edge to the grid, in cells; columns, rows
SEEDS = ((1.297, 24, 24),       # quad stash tab
         (1.297, 12, 12),       # stash
         (1.965, 12, 12),       # the player's own merchant tabs
         (2.122, 12, 12),       # what the merchant earned
         (1.535, 12, 12),       # another player's shop
         (1.580, 12, 11),       # buying from and selling to a merchant
         (10.12, 12, 5),        # inventory
         (2.453, 12, 10))       # Ritual favours


# The Currency Exchange's list of goods ("I Have", "I Want"): three columns of boxes, each with an
# icon at its left end. In cells: left edges from the window's middle, width and height of a box
LIST_X, LIST_W, LIST_H = (-10.55, -6.316, -2.084), 4.09, 0.753


def list_boxes(img):
    """[(x0, y0, x1, y1)] of what may be boxes of that list: darker than the stone around them along
    the whole upper and the whole lower edge, and with a fine light line around them."""
    H, W = img.shape[:2]
    u = H / CELLS
    high, d = round(LIST_H * u), max(1, round(u / 60))
    out = []
    for off in LIST_X:
        x0 = W / 2 + off * u
        if x0 < 0:
            continue
        g = img[:int(H * 0.93), round(x0 + 0.95 * u):round(x0 + 3.95 * u)].astype(np.float32).mean(2)
        step = (g[:-7 * d] + g[d:-6 * d] - g[5 * d:-2 * d] - g[6 * d:-d]) / 2
        n = len(step) - high
        s = np.minimum((step > 5).mean(1)[:n], (step < -5).mean(1)[high:high + n])
        row = np.median(g, axis=1)
        line = row[:-d] - row[d:]           # how much darker it gets from a row to the next
        while s.max(initial=0) > 0.8:
            y = int(np.argmax(s))
            s[max(0, y - int(0.8 * high)):y + int(0.8 * high)] = 0
            a = max(0, y - 2 * d)
            top = a + int(np.argmax(line[a:y + 8 * d]))     # the last row of the light line
            if line[top] > 25:
                out.append((round(x0), top + d, round(x0 + LIST_W * u), top + d + high))
    return sorted(out, key=lambda b: (b[1], b[0]))


# The stash's Gems tab lists its gems in cells smaller than a stash's, below a row of buttons, and
# scrolls by the pixel: its rows may stand anywhere. Measured in cells (u): a cell of the list, and the
# part of the window the list may take (left and right of the title plate's middle, below its lower edge)
GEM_CELL = 0.8094
GEM_AREA = (-5.8, 6.8, 1.3, 11.8)


def gem_list(img, plate):
    """The Gems tab's whole cells in sight as a Grid, or None. Only the lines between its cells are
    looked for, at their own distance: a tooltip may cover the list's right part or its lower rows."""
    H, W = img.shape[:2]
    u = H / CELLS
    step = GEM_CELL * u
    mid = (plate[0] + plate[2]) / 2
    x0, x1 = max(0, int(mid + GEM_AREA[0] * u)), min(W, int(mid + GEM_AREA[1] * u))
    y0, y1 = int(plate[3] + GEM_AREA[2] * u), min(H, int(plate[3] + GEM_AREA[3] * u))
    if x1 - x0 < 8 * step or y1 - y0 < 6 * step:
        return None
    gray = img[y0:y1, x0:x1].astype(np.float32).mean(2)
    d = max(2, round(u / 20))
    found = []
    for axis in (1, 0):                     # upright lines first, then those across
        profile = (_lines(gray, axis, d) > 3).mean(1 - axis)
        n = int(len(profile) // step) + 1
        best = None
        for p in np.arange(0, step, 0.5):
            v = _comb(profile, p, step, n)
            s = v[v > 0.3].sum()
            if best is None or s > best[0]:
                best = (s, p, v > 0.3)
        _s, p, on = best
        idx = np.flatnonzero(on)
        # the list's lines show over its whole length, other windows' lines don't at this distance
        if len(idx) < 7 or len(idx) < 0.8 * (idx[-1] - idx[0] + 1):
            return None
        start = _settle(profile, p, step, n)
        found.append((start + idx[0] * step, int(idx[-1] - idx[0])))
    (x, cols), (y, rows) = found
    return Grid(x0 + x, y0 + y, step, cols, rows) if cols >= 6 and rows >= 4 else None


class Reader:
    """Reads the items of the open windows. A cell that looks exactly as before is not read again."""

    def __init__(self, goods):
        self.goods = goods
        self.by_name = {n: g["key"] for g in goods for n in g.get("names", ())}
        self.normal, self._small = Matcher(goods), None
        self.labels = Labels()
        self.cells = OrderedDict()          # pixels of a cell -> (key or None, count, tier)
        self.large = OrderedDict()          # pixels of a larger item's box -> key or None
        self.known = {}                     # place of a title plate -> grids seen below it
        with open(TABS, encoding="utf-8") as f:
            d = json.load(f)
        self.tabs, self.tab_height = d["tabs"], d["height"]
        self.tab = None                     # the special stash tab seen last
        self.pointed = False                # was the mouse on an item in the window read last?
        self.under = None                   # its cells: (column, row, width, height)
        self.left = []                      # cells of the grid read last with something unknown in them
        self.gem_keys = set()               # pictures of the gems with a price: only these in the Gems tab
        self._gems = None                   # (keys, Matcher) for them

    @property
    def gem_matcher(self):
        """The pictures of the priced gems alone: most gems of the Gems tab have no price and no picture
        here, so they must not come near the other goods' pictures."""
        keys = frozenset(self.gem_keys)
        if self._gems is None or self._gems[0] != keys:
            self._gems = keys, Matcher([g for g in self.goods if g["key"] in keys])
        return self._gems[1]

    @property
    def small(self):
        if self._small is None:
            self._small = Matcher(self.goods, small=True)
        return self._small

    @staticmethod
    def _keep(cache, key, value, n):
        cache[key] = value
        while len(cache) > n:
            cache.popitem(last=False)
        return value

    # --- where the cells are ---------------------------------------------------------------------------
    def place(self, img, plate):
        """The grid below a title plate, or None."""
        at = (round(plate[0] / 12), round(plate[1] / 12), img.shape[:2])
        near = [g for (x, y, size), l in self.known.items()
                if size == at[2] and abs(x - at[0]) <= 1 and abs(y - at[1]) <= 1 for g in l]
        best = max(((stands(img, g), i) for i, g in enumerate(near)), default=(0, 0))
        if best[0] > 1.3:
            return near[best[1]]
        u = img.shape[0] / CELLS
        seeds = [settled(img, Grid((plate[0] + plate[2]) / 2 - 6.04 * u, plate[1] + top * u, u * 12 / cols, cols, rows))
                 for top, cols, rows in SEEDS]
        fits = [stands(img, g) for g in seeds]
        i = int(np.argmax(fits))
        if fits[i] <= 1.3:
            other = grid(img, plate)
            v = stands(img, other) if other is not None else 0.0
            if v > fits[i]:
                seeds.append(other)
                fits.append(v)
                i = -1
        if best[0] >= fits[i]:
            return near[best[1]] if best[0] else None
        g = seeds[i]
        l = self.known.setdefault(at, [])
        for o in list(l):                   # the same grid with fewer rows: it was partly covered then
            shift = (o.y - g.y) / g.u
            if o.cols == g.cols and abs(o.x - g.x) < 4 and abs(shift - round(shift)) < 0.12:
                if o.rows > g.rows:
                    return o if stands(img, o) else g
                l.remove(o)
        l.append(g)
        return g

    # --- what lies in them -------------------------------------------------------------------------------
    def one_cell(self, img, boxes, small=False):
        """[(key or None, count, tier, dark)] for boxes that hold one cell each."""
        keys = [img[b[1]:b[3], b[0]:b[2]].tobytes() for b in boxes]
        todo = {}
        for k, b in zip(keys, boxes):
            if k in self.cells:
                self.cells.move_to_end(k)   # in use: must not make room for the new ones below
            else:
                todo.setdefault(k, b)
        if todo:
            m = self.small if small else self.normal
            boxes = list(todo.values())
            for (k, b), (key, score, lead) in zip(todo.items(), m.look(img, boxes)):
                hit = (None, None, 0, False)
                if key is not None and enough(score, lead):
                    cell = img[b[1]:b[3], b[0]:b[2]]
                    light = self.light(cell, m, key, small=small)
                    dark = light < (DARK * 0.8 if small else DARK)
                    if dark:                # the writing is as dark as the picture: undo that
                        cell = np.clip(cell.astype(np.float32) / max(light, 0.15), 0, 255).astype(np.uint8)
                    scale = Labels.SMALL if small else Labels.CELL
                    hit = key, self.labels.count(cell, scale), self.labels.tier(cell, scale), dark
                self._keep(self.cells, k, hit, 3000)
        for k in keys:
            self.cells.move_to_end(k)
        return [self.cells[k] for k in keys]

    @staticmethod
    def light(cell, m, key, ground=True, small=False):
        """How bright an item is drawn here, compared with its picture (1: just like it): the darkest
        part of it counts, since a tooltip may cover only a strip of the cell."""
        d = m.sizes[(1, 1)]
        i = d["at"][key]
        x = np.asarray(Image.fromarray(cell).resize((S, S), Image.BOX)).astype(np.float32)
        flat = x.reshape(-1)
        light = float((flat * d["c"][i]).sum() / d["norm"][i] ** 2)
        if not small:                       # half a cell is too few pixels to judge its parts
            t = d["tiles"]
            y = m._cut(flat[None], 1, 1)[0]
            for j in np.flatnonzero(t["ok"][i]):
                light = min(light, float((y[j] * t["c"][i, j]).sum() / t["norm"][i, j] ** 2) + 0.15)
        if ground:                          # what lies around the item, at each of the four sides
            v = x.max(2)
            free = d["ground"][i].copy()
            free[:2], free[-2:], free[:, :2], free[:, -2:] = False, False, False, False
            free[:int(S * 0.38), :int(S * 0.58)] = False    # stack size
            sides = [np.percentile(v[part][free[part]], 35) >= GROUND
                     for part in (np.s_[:7], np.s_[-7:], np.s_[:, :7], np.s_[:, -7:]) if free[part].sum() >= 8]
            if any(sides) and not all(sides):       # (uncut gems have a black ground all around)
                return 0.0
        return light

    def grid(self, img, g):
        """[{"key", "count", "tier", "cell": (column, row, width, height), "box"}] of a grid."""
        small = g.cols > 12
        occ = np.zeros((g.rows, g.cols), bool)
        H, W = img.shape[:2]
        green = np.zeros((g.rows, g.cols), bool)
        for r in range(g.rows):
            for c in range(g.cols):
                x0, y0, x1, y1 = g.box(c, r)
                occ[r, c] = x0 >= 0 and x1 <= W and y1 <= H and occupied(img[y0:y1, x0:x1])
                green[r, c] = occ[r, c] and (pointed(img[y0:y1, x0:x1]) or
                                             g.rows == 10 and pointed_gold(img[y0:y1, x0:x1]))
        self.pointed = bool(green.any())
        at = [(c, r) for r in range(g.rows) for c in range(g.cols) if occ[r, c]]
        items = []
        rest = occ.copy()
        read = self.one_cell(img, [g.box(c, r) for c, r in at], small)
        known = [h[3] for h in read if h[0] is not None]
        # a tooltip covers a part of the window; the game also dims all of it at times
        dimmed = g.rows > 5 and sum(known) > 0.6 * len(known)
        for (c, r), (key, count, tier, dark) in zip(at, read):
            if key is not None:
                rest[r, c] = False
                if not dark or dimmed:
                    items.append({"key": key, "count": count, "tier": tier, "cell": (c, r, 1, 1), "box": g.box(c, r)})
        if rest.any():
            items += self.larger(img, g, rest, small, dimmed)
        self.left = [(int(c), int(r)) for r, c in np.argwhere(rest)]
        self.under = self.beneath(green, occ, items) if self.pointed else None
        return items

    @staticmethod
    def beneath(green, occ, items):
        """The cells (column, row, width, height) of the item under the mouse, or None. A large item hides
        a part of its green ground: then the item found there counts, else what lies around the green."""
        rs, cs = np.flatnonzero(green.any(1)), np.flatnonzero(green.any(0))
        c, r, w, h = int(cs[0]), int(rs[0]), int(cs[-1] - cs[0] + 1), int(rs[-1] - rs[0] + 1)
        for i in items:
            x, y, iw, ih = i["cell"]
            if x <= c and y <= r and c + w <= x + iw and r + h <= y + ih:
                return i["cell"]
        n = int(green.sum())
        whole = n == w * h or 2 * n >= w * h and bool(occ[r:r + h, c:c + w].all())
        return (c, r, w, h) if whole and w * h <= 8 else None

    def larger(self, img, g, rest, small, dimmed=False):
        """Items over several cells (uniques). Where a picture fits beyond doubt, the lines between the
        cells do not matter; else the outer lines show and at least one inner line does not."""
        m = self.small if small else self.normal
        right, low = borders(img, g)
        line = max(6.0, 0.45 * float(np.median(np.concatenate([right[~rest], low[~rest]]))) if (~rest).any() else 12.0)
        line = min(line, 13.0)

        def outlined(c, r, w, h):
            edge = [right[r:r + h, c + w - 1], low[r + h - 1, c:c + w]]
            edge += [right[r:r + h, c - 1]] if c else []
            edge += [low[r - 1, c:c + w]] if r else []
            inner = np.concatenate([right[r:r + h, c:c + w - 1].ravel(), low[r:r + h - 1, c:c + w].ravel()])
            return np.concatenate(edge).min() >= line and inner.min() <= line

        mark = {}
        for r, c in np.argwhere(rest):
            x0, y0, x1, y1 = g.box(c, r)
            mark[c, r] = hashlib.blake2b(img[y0:y1, x0:x1].tobytes(), digest_size=12).digest()
        found = []
        for w, h in m.sizes:
            if (w, h) == (1, 1):
                continue
            for r in range(g.rows - h + 1):
                for c in range(g.cols - w + 1):
                    if not rest[r:r + h, c:c + w].all():
                        continue
                    pix = (w, h, small) + tuple(mark[c + i, r + j] for j in range(h) for i in range(w))
                    key, score, clear, dark = self.one_large(img, g.box(c, r, w, h), (w, h), m, pix)
                    if key is not None and (clear or outlined(c, r, w, h)):
                        found.append((clear, score, c, r, w, h, key, dark))
        out = []
        for _clear, _score, c, r, w, h, key, dark in sorted(found, key=lambda f: f[:2], reverse=True):
            if not rest[r:r + h, c:c + w].all():
                continue                    # lies on one that fits better
            rest[r:r + h, c:c + w] = False
            if not dark or dimmed:
                out.append({"key": key, "count": 1, "tier": 0, "cell": (c, r, w, h), "box": g.box(c, r, w, h)})
        return out

    def one_large(self, img, box, size, m, pix):
        """(key or None, likeness, beyond doubt?, under a tooltip?)"""
        if pix in self.large:
            self.large.move_to_end(pix)
            return self.large[pix]
        hit = None, 0.0, False, False
        crops = m._crops(img, box, *size) if m.likely(img, box, size) else None
        if crops is not None:
            d = m.sizes[size]
            x = np.stack(crops).astype(np.float32).reshape(9, -1)
            for v, (need, ahead) in ((m._alike(x, d["c"], d["mask"], d["n"], d["norm"]).max(0), LARGE),
                                     (m.share(x, size), SHARE)):
                i = int(np.argmax(v))
                # the same picture may stand for several variants of one item: they share a key
                lead = float(v[i] - (np.delete(v, i).max() if len(v) > 1 else 0))
                if v[i] >= need and lead >= ahead:
                    clear = need == LARGE[0] and v[i] >= CLEAR[0] and lead >= CLEAR[1]
                    hit = d["keys"][i], float(v[i]), clear, m.shaded(x[4:5], size, i)
                    break
        return self._keep(self.large, pix, hit, 4000)

    # --- the Currency Exchange's list -----------------------------------------------------------------------
    def exchange(self, img):
        """The goods in the open list of the Currency Exchange; [] if it is not open."""
        out = []
        for b in list_boxes(img):
            icon = (b[0], b[1], b[0] + b[3] - b[1], b[3])
            cell = img[icon[1]:icon[3], icon[0]:icon[2]]
            pix = ("list", cell.tobytes())
            if pix not in self.cells:
                key, score, lead = self.normal.look(img, [icon])[0]
                hit = None
                if key is not None and enough(score, lead) and self.light(cell, self.normal, key, ground=False) >= DARK:
                    hit = key, self.labels.count(cell, Labels.LIST), self.labels.tier(cell, Labels.LIST)
                self._keep(self.cells, pix, hit, 3000)
            self.cells.move_to_end(pix)
            if self.cells[pix] is not None:
                key, count, tier = self.cells[pix]
                out.append({"key": key, "count": count, "tier": tier, "box": b})
        return out if len(out) >= 2 else []

    # --- special stash tabs: every item has its own place ----------------------------------------------------
    def slots(self, img, plate):
        """(kind of tab, items) of an open special stash tab, or (None, [])."""
        k = img.shape[0] / self.tab_height
        dx, dy = (plate[0] + plate[2]) / 2 - STASH[0] * k, plate[1] - STASH[1] * k
        if abs(dx) > 420 * k or abs(dy) > 90 * k:
            return None, []
        best = None
        order = sorted(self.tabs, key=lambda t: t["kind"] != self.tab)
        for tab in order:
            fit, n, found = self._slots_fit(img, tab, k, dx, dy)
            if fit >= max(1, 0.6 * n) and (best is None or fit > best[0]):
                best = (fit, tab["kind"], found)
                if tab["kind"] == self.tab or fit >= 6:
                    break                   # no other tab has the same items at the same places
        if best is None:
            return None, []
        self.tab = best[1]
        self.pointed = any(pointed(img[b[1]:b[3], b[0]:b[2]]) for b, _name in best[2])
        out = []
        free = [(b, None) for b, name in best[2] if name is None]
        read = iter(self.one_cell(img, [b for b, _ in free]))
        for b, name in best[2]:
            cell = img[b[1]:b[3], b[0]:b[2]]
            if name is None:
                key, count, tier, dark = next(read)
                if key is not None and not dark:
                    out.append({"key": key, "count": count, "tier": tier, "box": b})
                continue
            pix = (name, cell.tobytes())
            if pix not in self.cells:
                scale = Labels.CELL * (b[2] - b[0]) / (img.shape[0] / CELLS)
                self._keep(self.cells, pix, self.labels.count(cell, scale if scale > 97 else Labels.CELL), 3000)
            self.cells.move_to_end(pix)
            out.append({"name": name, "count": self.cells[pix], "tier": 0, "box": b})
        return best[1], out

    def gems(self, img, plate):
        """(Grid, items) of an open Gems tab, or (None, []): the gems in it that have a price."""
        g = gem_list(img, plate)
        if g is None or not self.gem_keys:
            return None, []
        m = self.gem_matcher
        boxes = [g.box(c, r) for r in range(g.rows) for c in range(g.cols)]
        self.pointed = any(pointed(img[b[1]:b[3], b[0]:b[2]]) for b in boxes)
        keys = [("gems",) + (img[b[1]:b[3], b[0]:b[2]].tobytes(),) for b in boxes]
        todo = [(k, b) for k, b in zip(keys, boxes) if k not in self.cells]
        if todo:
            for (k, b), (key, score, lead) in zip(todo, m.look(img, [b for _, b in todo])):
                hit = None
                if key is not None and enough(score, lead):
                    cell = img[b[1]:b[3], b[0]:b[2]]
                    if self.light(cell, m, key, ground=False) >= DARK:     # not under a tooltip
                        scale = Labels.CELL * (b[2] - b[0]) / (img.shape[0] / CELLS)
                        hit = key, self.labels.tier(cell, scale)
                self._keep(self.cells, k, hit, 3000)
        out = []
        for k, b in zip(keys, boxes):
            self.cells.move_to_end(k)
            if self.cells[k] is not None:
                key, tier = self.cells[k]
                out.append({"key": key, "count": None, "tier": tier, "box": b})
        return g, out

    def _slots_fit(self, img, tab, k, dx, dy):
        """(slots that show their item, slots that show anything, [(box, name)] of these)"""
        d = self.normal.sizes.get((1, 1))
        fit = n = 0
        found = []
        for x, y, w, h, name in tab["slots"]:
            if w != h:
                continue
            r = min(w, 70) * k / 2          # a large slot holds the picture of one cell in its middle
            b = (round(x * k + dx - r), round(y * k + dy - r), round(x * k + dx + r), round(y * k + dy + r))
            if b[0] < 2 or b[1] < 2 or b[3] + 2 > img.shape[0] or not occupied(cell := img[b[1]:b[3], b[0]:b[2]]):
                continue
            if name is None:
                found.append((b, None))
                continue
            n += 1
            key = self.by_name.get(name)
            pix = (tab["kind"], name, cell.tobytes())
            if pix not in self.cells:
                ok = light = 0
                if key is not None and d is not None and key in d["at"]:
                    i = [d["at"][key]]
                    crops = np.stack(self.normal._crops(img, b, 1, 1)).astype(np.float32).reshape(9, -1)
                    ok = float(self.normal._alike(crops, d["c"][i], d["mask"][i], d["n"][i], d["norm"][i]).max()) > 0.7
                    light = self.light(cell, self.normal, key, ground=False)
                self._keep(self.cells, pix, (ok, light), 3000)
            ok, light = self.cells[pix]
            if ok:                          # an empty slot shows its item dark: the right tab, but nothing in it
                fit += 1
                if light >= DARK:
                    found.append((b, name))
        return fit, n, found

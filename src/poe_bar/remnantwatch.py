"""Watches the PoE 2 window for the "Runeshape Combinations" list of a Verisium Remnant.

Read only, and only the game's own window: about once a second it copies the left part of that
window from the X server (Proton games are X11 windows, also under Wayland; on Windows see
wingrab.py), looks for the light parchment rows of the list and, when there are some, lets tesseract read them. It never
sends a key or a click and never touches the game's memory or files.

Runs as a process of its own (a slow or broken read must not hold up the bar):
    python3 -m poe_bar.remnantwatch            one JSON object per line on stdout
    {"open": true, "win": [w, h], "rows": [{"id", "text", "box": [x0, y0, x1, y1]}, ...]}
    {"open": false}
"""
import ctypes as C
import json
import os
import re
import sys
import tempfile
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageOps

from . import ocr, runeshapes

GAME_CLASSES = (b"steam_app_2694490", b"pathofexile")
IDLE, ACTIVE = 1.0, 0.45   # seconds between two looks: no list / list open
PART = 0.62                # the list stands on the left; this share of the window's width is read


# --- the rows of the list ------------------------------------------------------------------
def _blur(m, k):
    """Share of set pixels in a horizontal window of k pixels (closes the gaps of the letters)."""
    c = np.cumsum(np.pad(m.astype(np.float32), ((0, 0), (k // 2 + 1, k // 2))), axis=1)
    return (c[:, k:] - c[:, :-k]) / k


def _longest(row):
    """(start, end) of the longest run of True."""
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    if not len(a):
        return 0, 0
    i = int(np.argmax(b - a))
    return int(a[i]), int(b[i])


def _paper(a):
    """Mask of parchment pixels: light, nearly grey, a little warm (the page behind is darker)."""
    a = a.astype(np.int16)
    v = a.max(2)
    s = v - a.min(2)
    return (v > 138) & (v < 236) & (s > 8) & (s < 58) & (a[:, :, 0] >= a[:, :, 2] + 6)


def maybe(img, height=None):
    """A quick look (about 2 ms) whether there can be a list at all."""
    h = height or img.shape[0]
    f = max(1, round(h / 320))
    m = _paper(img[f // 2::2 * f, f // 2::f])
    u = h / f
    dense = _blur(m, max(3, int(u * 0.045))) > 0.42
    runs = np.array([_longest(r) for r in dense])
    long = runs[runs[:, 1] - runs[:, 0] >= u * 0.24]
    return len(long) >= 2 and int((np.abs(long[:, 1] - np.median(long[:, 1])) < u * 0.03).sum()) >= 2


def find_rows(img, height=None):
    """Boxes (x0, y0, x1, y1) of the parchment rows, top to bottom; [] if there is no list.

    img: RGB array; height: the game window's height (sizes scale with it)."""
    h = height or img.shape[0]
    f = max(1, round(h / 640))              # look at a smaller copy
    m = _paper(img[f // 2::f, f // 2::f])
    u = h / f                               # window height in the small copy
    dense = _blur(m, max(3, int(u * 0.045))) > 0.42
    runs = np.array([_longest(r) for r in dense])
    long = runs[runs[:, 1] - runs[:, 0] >= u * 0.24]
    if len(long) < u * 0.018:
        return []
    # all rows share their right and left edge: the most frequent ones, then the rows between them
    right, left = _mode(long[:, 1], u * 0.012), None
    near = long[np.abs(long[:, 1] - right) < u * 0.03]
    if len(near) < u * 0.018:
        return []
    left = int(np.percentile(near[:, 0], 12))
    if right - left < u * 0.24:
        return []
    light = m[:, left:right].mean(1) > 0.44
    rows, y0 = [], None
    for y in range(len(light) + 1):
        on = y < len(light) and (light[y] or (y0 is not None and y + 1 < len(light) and light[y + 1]
                                              and m[y, left:right].mean() > 0.3))
        if on and y0 is None:
            y0 = y
        elif not on and y0 is not None:
            if u * 0.02 <= y - y0 <= u * 0.16:
                rows.append((left * f, y0 * f, right * f, y * f))
            y0 = None
    return rows


def _mode(v, width):
    """The middle of the densest group of values."""
    v = np.sort(v)
    n = np.searchsorted(v, v + width, side="right") - np.arange(len(v))
    i = int(np.argmax(n))
    return int(np.median(v[i:i + n[i]]))


# --- the text of a row -----------------------------------------------------------------------
def _text_box(gray, h):
    """Crop a row to its text: from the right edge to the first gap wider than a word space.
    A row with six or more runes has them above the text: then only its lower half counts."""
    H, W = gray.shape
    if H > h * 0.05:
        gray = gray[int(H * 0.52):]
        H = gray.shape[0]
    pad = max(1, round(H * 0.11))           # the strip's dark upper and lower edge
    core = gray[pad:H - pad].astype(np.float32)
    paper = float(np.median(core))
    ink = (core < paper - 45).sum(0) >= 2
    ink[int(W - H * 0.12):] = False         # the torn right edge
    xs = np.flatnonzero(ink)
    if not len(xs):
        return None
    right = left = xs[-1]
    for x in xs[::-1]:
        if left - x > H * 0.85:
            break
        left = x
    if right - left < H:
        return None
    core = core[:, max(0, left - int(H * .3)):min(W - int(H * 0.1), right + int(H * .2))]
    dark = float(np.percentile(core, 1.5))
    # paper and its stains to white, the letters to black
    return np.clip((core - dark) / max(1.0, paper * 0.86 - dark), 0, 1)


def _tesseract(img):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        img.save(f.name)
    try:
        return ocr.run([f.name, "-", "--psm", "7"], 15, one_thread=True).strip()
    finally:
        os.remove(f.name)


def read_row(rgb, h):
    """(runeshape id or None, text as read) of one row."""
    gray = np.asarray(Image.fromarray(rgb).convert("L"))
    crop = _text_box(gray, h)
    if crop is None:
        return None, ""
    img = Image.fromarray((crop * 255).astype(np.uint8))
    seen = ""
    for size in (44, 60, 34):               # tesseract likes capitals of about 25 to 35 px
        k = size / img.height
        big = ImageOps.expand(img.resize((max(1, round(img.width * k)), size), Image.LANCZOS), 18, 255)
        text = _tesseract(big)
        seen = seen or text
        hit = runeshapes.match(text)
        if hit:
            return hit["id"], text
    return None, seen


class Reader:
    """Reads the rows of an image; rows seen before come from a small cache."""

    def __init__(self):
        self.cache = OrderedDict()
        self.pool = ThreadPoolExecutor(max_workers=min(4, max(2, (os.cpu_count() or 4) // 4)))

    @staticmethod
    def key(rgb):
        small = Image.fromarray(rgb).convert("L").resize((96, 10), Image.BOX)
        a = np.asarray(small).astype(np.int16)
        return ((a - a.mean()) > -14).tobytes()

    def rows(self, img, height=None):
        h = height or img.shape[0]
        boxes = find_rows(img, h) if maybe(img, h) else []
        if len(boxes) > 24:                 # stripes, not a list
            return []
        crops = [img[y0:y1, x0:x1] for x0, y0, x1, y1 in boxes]
        keys = [self.key(c) for c in crops]
        todo = {k: c for k, c in zip(keys, crops) if k not in self.cache}
        for k, r in zip(todo, self.pool.map(lambda c: read_row(c, h), todo.values())):
            self.cache[k] = r
        out = []
        for b, k in zip(boxes, keys):
            self.cache.move_to_end(k)
            rid, text = self.cache[k]
            if rid is None and not re.search(r"[A-Za-z]{4}", text):  # a two-line row's runes, an empty strip
                continue
            out.append({"id": rid, "text": text, "box": [int(v) for v in b]})
        while len(self.cache) > 400:
            self.cache.popitem(last=False)
        return out


def is_list(rows):
    """Is it really the remnant's list? At least one row must name a known reward, and
    unknown rows must not outnumber the known ones (a light wall is not a list)."""
    known = sum(r["id"] is not None for r in rows)
    return known >= 1 and known * 2 >= len(rows)


# --- the game window over X11 -------------------------------------------------------------------
class _Attr(C.Structure):
    _fields_ = [("x", C.c_int), ("y", C.c_int), ("width", C.c_int), ("height", C.c_int),
                ("border_width", C.c_int), ("depth", C.c_int), ("visual", C.c_void_p), ("root", C.c_ulong),
                ("c_class", C.c_int), ("bit_gravity", C.c_int), ("win_gravity", C.c_int),
                ("backing_store", C.c_int), ("planes", C.c_ulong), ("pixel", C.c_ulong),
                ("save_under", C.c_int), ("colormap", C.c_ulong), ("map_installed", C.c_int),
                ("map_state", C.c_int), ("all_masks", C.c_long), ("your_mask", C.c_long),
                ("no_propagate", C.c_long), ("override", C.c_int), ("screen", C.c_void_p)]


class _Hint(C.Structure):
    _fields_ = [("name", C.c_char_p), ("cls", C.c_char_p)]


class _Image(C.Structure):  # the first fields of an XImage are enough
    _fields_ = [("width", C.c_int), ("height", C.c_int), ("xoffset", C.c_int), ("format", C.c_int),
                ("data", C.c_void_p), ("byte_order", C.c_int), ("unit", C.c_int), ("bit_order", C.c_int),
                ("pad", C.c_int), ("depth", C.c_int), ("stride", C.c_int), ("bpp", C.c_int)]


class GameWindow:
    """Copies pixels of the game's window, nothing else of the screen."""

    def __init__(self):
        self.x = x = C.CDLL("libX11.so.6")
        P, U, I = C.c_void_p, C.c_ulong, C.c_int
        for name, res, args in (
                ("XOpenDisplay", P, [C.c_char_p]), ("XDefaultRootWindow", U, [P]),
                ("XInternAtom", U, [P, C.c_char_p, I]), ("XFree", I, [P]), ("XDestroyImage", I, [P]),
                ("XGetWindowProperty", I, [P, U, U, C.c_long, C.c_long, I, U, P, P, P, P, P]),
                ("XGetClassHint", I, [P, U, P]), ("XGetWindowAttributes", I, [P, U, P]),
                ("XGetImage", C.POINTER(_Image), [P, U, I, I, C.c_uint, C.c_uint, U, I])):
            f = getattr(x, name)
            f.restype, f.argtypes = res, args
        # a window may vanish between two calls: ignore the error instead of ending the process
        self._handler = C.CFUNCTYPE(I, P, P)(lambda d, e: 0)
        x.XSetErrorHandler(self._handler)
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise RuntimeError("no X11 display")
        self.root = x.XDefaultRootWindow(self.d)
        self.win = None

    def _attr(self, w):
        a = _Attr()
        return a if self.x.XGetWindowAttributes(self.d, w, C.byref(a)) else None

    def find(self):
        x, d = self.x, self.d
        t, f, n, rest, p = C.c_ulong(), C.c_int(), C.c_ulong(), C.c_ulong(), C.c_void_p()
        x.XGetWindowProperty(d, self.root, x.XInternAtom(d, b"_NET_CLIENT_LIST", 0), 0, 4096, 0, 0,
                             C.byref(t), C.byref(f), C.byref(n), C.byref(rest), C.byref(p))
        ids = [C.cast(p, C.POINTER(C.c_ulong))[i] for i in range(n.value)] if p else []
        if p:
            x.XFree(p)
        self.win = None
        size = 0
        for w in ids:
            hint, a = _Hint(), self._attr(w)
            if a is None or a.width < 400 or not x.XGetClassHint(d, w, C.byref(hint)):
                continue
            if (hint.cls or b"").lower().startswith(GAME_CLASSES) and a.width * a.height > size:
                self.win, size = w, a.width * a.height
        return self.win

    def grab(self, part=1.0, down=1.0):
        """(RGB array of the left and upper part of the window, width, height) or None."""
        a = self._attr(self.win) if self.win else None
        if a is None or a.map_state != 2:
            if not self.find():
                return None
            a = self._attr(self.win)
            if a is None or a.map_state != 2:
                return None
        rgb = self._copy(0, 0, int(a.width * part), int(a.height * down))
        return None if rgb is None else (rgb, a.width, a.height)

    def piece(self, x, y, w, h):
        """RGB array of a small part of the window found last, or None."""
        a = self._attr(self.win) if self.win else None
        if a is None or a.map_state != 2 or x < 0 or y < 0 or x + w > a.width or y + h > a.height:
            return None
        return self._copy(x, y, w, h)

    def _copy(self, x, y, w, h):
        im = self.x.XGetImage(self.d, self.win, x, y, w, h, C.c_ulong(-1).value, 2)
        if not im:
            self.win = None
            return None
        try:
            i = im.contents
            if i.bpp != 32:
                return None
            raw = np.ctypeslib.as_array(C.cast(i.data, C.POINTER(C.c_uint8)), (h, i.stride))
            return raw[:, :w * 4].reshape(h, w, 4)[:, :, 2::-1].copy()
        finally:
            self.x.XDestroyImage(C.cast(im, C.c_void_p))


def game_window(tell=None):
    """The game's window as this system lets us read it. tell(dict): a line for the bar."""
    if sys.platform == "win32":
        from .wingrab import GameWindow as Windows
        return Windows(tell)
    return GameWindow()


def modest():
    """A watcher ends together with the bar and gives way to the game."""
    if sys.platform == "win32":
        from . import win32
        win32.modest_child(os.environ.get("POEBAR_BAR_PID"))
        return
    try:
        C.CDLL("libc.so.6").prctl(1, 15)  # PR_SET_PDEATHSIG, SIGTERM
    except Exception:
        pass
    try:
        os.nice(10)
    except OSError:
        pass


def main():
    modest()
    keep = os.environ.get("POEBAR_REMNANT_SAVE")  # folder for the list's pictures (development)
    last, misses, wrong = None, 0, 0

    def say(o):
        nonlocal last
        if o != last:
            last = o
            print(json.dumps(o, ensure_ascii=False), flush=True)

    game, reader = game_window(say), Reader()
    while True:
        t = time.time()
        shot = game.grab(PART)
        rows = reader.rows(*[shot[0], shot[2]]) if shot else []
        if rows and is_list(rows):
            misses = wrong = 0
            new = {"open": True, "win": [shot[1], shot[2]], "rows": rows}
            if keep and new != last:
                os.makedirs(keep, exist_ok=True)
                Image.fromarray(shot[0]).save(os.path.join(keep, time.strftime("%H%M%S") + ".png"))
            say(new)
        else:
            misses += 1
            wrong = min(wrong + 1, 6) if rows else 0  # something light that is no list: look less often
            if misses >= 2 or last is None or "open" not in last:  # one bad picture does not close the hint
                say({"open": False})
        pause = ACTIVE if last and last.get("open") else IDLE * (1 + wrong * 0.5)
        time.sleep(max(0.1, pause - (time.time() - t)))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        sys.exit(0)

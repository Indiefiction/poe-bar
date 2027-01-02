"""Reads the game's tooltip of a unique item: which one it is and how good its values are.

No GTK and no network here: a picture of the game window in, plain data out (used by gamewatch.py).

  find()      the tooltip by its title bar. A unique's is copper: two long lines with the orange name
              between them; that of a currency item, rune or omen is sand-coloured (plain())
  read()      name, base and modifiers as text (tesseract, see ocr.py). Every kind of text has its own
              colour, so only the letters are left for tesseract to see
  rolls()     each modifier's place between the least and the most it can have (from poe.ninja)
"""
import os
import re
import tempfile
from difflib import SequenceMatcher

import numpy as np
from PIL import Image

from . import ocr
from .gamegrid import CELLS

NUMBER = r"-?\d+(?:\.\d+)?"
RANGE = re.compile(rf"\(({NUMBER})-({NUMBER})\)")
VALUE = re.compile(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?(?![A-Za-z\d])")     # not a letter misread as a digit ("ADD5")
TOKEN = re.compile(rf"\(({NUMBER})-({NUMBER})\)|(\d+(?:\.\d+)?)")
ALIKE = 0.80               # a line as read and a modifier's text: from here on they are the same
NAME = 0.78                # the same for a name
WIDE = 4.2                 # a tooltip is at least so many cells wide; a globe of life is not


# --- where it is ------------------------------------------------------------------------------------
def _runs(on, least):
    """[(start, end)] of the runs of True that are long enough."""
    e = np.flatnonzero(np.diff(np.concatenate(([0], on.astype(np.int8), [0]))))
    return [(int(a), int(b)) for a, b in zip(e[::2], e[1::2]) if b - a >= least]


def _orange(a):
    """How much of a pixel is the orange of a unique's name (0..1), also at a letter's soft edge."""
    a = a.astype(np.float32)
    return np.clip((a[..., 0] - a[..., 2] - 45) / 130, 0, 1) * (a[..., 0] > a[..., 1] * 1.35)


def _blue(a):
    """The same for the blue of the modifiers."""
    a = a.astype(np.float32)
    return np.clip((a[..., 2] - (a[..., 0] + a[..., 1]) / 2 - 12) / 72, 0, 1)


def find(img):
    """[(x0, y0, x1, y1)] of what may be the title bar of a unique item's tooltip: at most three."""
    H, W = img.shape[:2]
    u = H / CELLS
    a = img.astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    copper = (r > 70) & (r - b > 32) & (r > g * 1.3) & (g >= b - 6)
    k = int(2.2 * u)                        # the lines run over the whole width: here is a part of it
    c = np.cumsum(np.pad(copper.astype(np.int32), ((0, 0), (1, 0))), axis=1)
    rows = np.flatnonzero(((c[:, k:] - c[:, :-k]) > 0.9 * k).any(1))
    if not len(rows):
        return []
    lines = []                              # neighbouring rows are one line; candles behind it are more
    for y in rows:
        if lines and y - lines[-1][1] <= 2 and y - lines[-1][0] < 5:
            lines[-1][1] = int(y)
        else:
            lines.append([int(y), int(y)])
    found = []
    for i, (y0, y1) in enumerate(lines):
        for z0, z1 in lines[i + 1:]:
            if not 0.42 * u <= z0 - y1 <= 1.35 * u:
                continue
            inside = _orange(img[y1 + 1:z0]) > 0.45
            part = inside.mean(0)
            text = np.flatnonzero(part > 0.05)
            both = _line(copper[y0:y1 + 1].any(0), u) & _line(copper[z0:z1 + 1].any(0), u)
            for x0, x1 in _runs(both, WIDE * u):
                mid = text[(text > x0 + 0.4 * u) & (text < x1 - 0.4 * u)]
                if len(mid) < 0.5 * u:
                    continue
                # the name stands in the middle of the bar
                near = mid[np.abs(mid - (x0 + x1) / 2) < (x1 - x0) / 2 - 0.9 * u]
                if len(near) < 0.4 * u:
                    continue
                score = float(inside[:, near.min():near.max() + 1].mean())
                if 0.06 < score < 0.6 and not any(y0 < f[3] and f[1] < z1 and x0 < f[2] and f[0] < x1 for f in found):
                    found.append((x0, y0, x1, z1 + 1))
    return sorted(found, key=lambda f: f[0] - f[2])[:3]


def plain(img):
    """[(x0, y0, x1, y1)] of what may be the title bar of a currency item, rune, omen and the like."""
    H = img.shape[0]
    u = H / CELLS
    a = img[:int(H * 0.93)].astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    sand = (r > 95) & (r < 185) & (r - g > 3) & (r - g < 28) & (g - b > 12) & (g - b < 45)
    k = int(2 * u)
    c = np.cumsum(np.pad(sand.astype(np.int32), ((0, 0), (1, 0))), axis=1)
    out, last = [], -H              # a tooltip can begin at the very top
    for y in np.flatnonzero(((c[:, k:] - c[:, :-k]) > 0.94 * k).any(1)):
        y = int(y)
        if y - last < 0.5 * u:              # still the same line
            continue
        y1 = y + round(0.6 * u)
        for x0, x1 in _runs(_line(sand[y], u), 2.4 * u):
            v = a[y + round(0.1 * u):y1, x0:x1].max(2)
            text = np.flatnonzero((v > 125).mean(0) > 0.04)
            if not len(text) or np.median(v) > 45:
                continue
            # the name is centred, with some room to both sides
            left, right = text[0], len(v[0]) - 1 - text[-1]
            if text[-1] - text[0] > 0.8 * u and min(left, right) > 0.2 * u and abs(left - right) < 0.6 * u:
                out.append((x0, y, x1, y1))
                last = y
    return out


def plain_name(img, bar, names):
    """The good of that name, or None."""
    u = img.shape[0] / CELLS
    x0, y0, x1, y1 = bar
    v = img[y0 + round(0.1 * u):y1, x0:x1].max(2).astype(np.float32)
    said = max((letters(l, True) for l in _text(np.clip((v - 45) / 115, 0, 1), u)), key=len, default="")
    if len(said) < 5:
        return None
    s, n = max(((like(said, letters(k, True)), k) for k in names), default=(0, None))
    return n if s >= 0.9 else None


def _line(on, u):
    """A line with its small gaps closed."""
    k = max(3, int(0.2 * u)) | 1
    c = np.cumsum(np.pad(on.astype(np.int32), (k // 2 + 1, k // 2)))
    return (c[k:] - c[:-k]) > 0.55 * k


# --- what it says -----------------------------------------------------------------------------------
def _no_lines(ink, u):
    """Words the game explains are underlined: away with the lines, tesseract trips over them."""
    ink = ink.copy()
    on = ink > 0.35
    k = max(8, int(0.33 * u))
    c = np.cumsum(np.pad(on.astype(np.int32), ((0, 0), (1, 0))), axis=1)
    for y in np.flatnonzero(((c[:, k:] - c[:, :-k]) >= k).any(1)):
        for x0, x1 in _runs(on[y], k):
            ink[y, max(0, x0 - 1):x1 + 1] = 0
            for z in (y - 1, y + 1):        # the soft edge of the line
                if 0 <= z < len(ink):
                    ink[z, x0:x1] = np.where(ink[z, x0:x1] < 0.55, 0, ink[z, x0:x1])
    return ink


def _text(ink, u):
    """The lines of text in a picture of letters (0..1)."""
    ys, xs = np.flatnonzero((ink > 0.4).any(1)), np.flatnonzero((ink > 0.4).any(0))
    if len(ys) < 6 or len(xs) < 10:
        return []
    ink = ink[max(0, ys[0] - 4):ys[-1] + 5, max(0, xs[0] - 4):xs[-1] + 5]
    pic = Image.fromarray(255 - (np.clip(ink, 0, 1) * 255).astype(np.uint8))
    k = 124 / u                             # letters about 30 pixels high: what tesseract likes best
    pic = pic.resize((max(1, round(pic.width * k)), max(1, round(pic.height * k))), Image.LANCZOS)
    out = Image.new("L", (pic.width + 60, pic.height + 60), 255)
    out.paste(pic, (30, 30))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        out.save(f.name)
    try:
        t = ocr.run([f.name, "-", "--psm", "6"], 15, one_thread=True)
    finally:
        os.remove(f.name)
    return [l.strip() for l in t.splitlines() if re.search(r"[A-Za-z]{2}", l)]


def read(img, bar):
    """{"title": lines of the title, "mods": lines of the modifiers, "identified": bool}"""
    u = img.shape[0] / CELLS
    x0, y0, x1, y1 = bar
    pad = int(0.08 * u)
    title = _orange(img[y0 + pad:y1 - pad, x0 + int(0.75 * u):x1 - int(0.75 * u)])
    body = img[y1:min(img.shape[0], y1 + int(14 * u)), x0:x1]
    # the tooltip ends where the picture is no longer dark
    dark = np.median(body.max(2), axis=1) < 62
    for a, b in _runs(~dark, 0.35 * u):
        body = body[:a]
        break
    c = body.astype(np.int16)
    red = (c[..., 0] > 150) & (c[..., 1] < 50) & (c[..., 2] < 50)
    return {"title": _text(title, u), "mods": _text(_no_lines(_blue(body), u), u),
            "identified": not _word(red, u)}


def _word(on, u):
    """Is there a red word in the middle ("Unidentified")? Not "Corrupted": that one is shorter."""
    rows = np.flatnonzero(on.sum(1) > 0.12 * u)
    if len(rows) < 0.12 * u:
        return False
    xs = np.flatnonzero(on[rows[0]:rows[-1] + 1].any(0))
    return bool(len(xs) and xs[-1] - xs[0] > 1.75 * u and rows[-1] - rows[0] < 0.5 * u)


# --- which one it is ---------------------------------------------------------------------------------
def letters(s, digits=False):
    return re.sub(r"[^a-z0-9]" if digits else r"[^a-z]", "", s.lower())


def like(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def who(title, goods):
    """(name, base) of the unique a title names; (None, base) if it only names a base (unidentified);
    (None, None) if it is not known. goods: [{"name", "base"}]"""
    lines = [letters(l) for l in title]
    lines = [l for l in lines if len(l) > 2]
    if not lines:
        return None, None
    names, bases = {g["name"] for g in goods}, {g["base"] for g in goods}

    def best(text, known):
        s, n = max(((like(text, letters(k)), k) for k in known), default=(0, None))
        return (n, s) if s >= NAME else (None, 0)
    name, sure = best(lines[0], names)
    if len(lines) == 1:
        base, also = best(lines[0], bases)
        return (None, base) if also > sure else (name, None)
    base = best(" ".join(lines[1:]).replace(" ", ""), {g["base"] for g in goods if g["name"] == name} or bases)[0]
    return name, base


# --- how good it is -----------------------------------------------------------------------------------
GOOD = re.compile(r"on you\b|you\b.* potency|\bused\b|per use|potency|corrupted blood|against you|detonation|"
                  r"requirement|\bcosts?\b|while chilled|damage taken", re.I)
BAD = re.compile(r"^-\(|\bslower\b|^take \(|taken on minion death|bypasses|increased cost of|increased tribute|"
                 r"enemies in your presence gain", re.I)


def lower_is_better(text):
    """Is a modifier worse, the higher its number is?"""
    if BAD.search(text):
        return "cooldown" not in text.lower()
    if re.search(r"\)%? (?:reduced|less)\b", text):
        return not GOOD.search(text)
    return False


def _shape(s):
    """The letters of a line, with # for every number."""
    return re.sub(r"[^a-z#]", "", VALUE.sub("#", RANGE.sub("#", s).lower()))


def rolls(lines, mods):
    """[{"text": the modifier as it is on this item, "at": 0..1, how good}] of the modifiers that vary.

    lines: as read; mods: poe.ninja's texts with ranges, "+(80-120) to maximum Life"."""
    # with the game's advanced descriptions the range stands behind the value: 95(80-120)
    lines = [re.sub(rf"(?<=\d)\s*\({NUMBER}\s*-\s*{NUMBER}\)", "", l) for l in lines]
    joined = [(l, (i,)) for i, l in enumerate(lines)]
    joined += [(f"{a} {b}", (i, i + 1)) for i, (a, b) in enumerate(zip(lines, lines[1:]))]
    pairs = []
    for m, text in enumerate(mods):
        shape = _shape(text)
        for line, at in joined:
            s = like(shape, _shape(line))
            if s >= ALIKE:
                pairs.append((s, m, line, at))
    out, used, done = [], set(), set()
    for _s, m, line, at in sorted(pairs, key=lambda p: -p[0]):
        if m in done or used & set(at):
            continue
        place = _place(mods[m], line)
        if place is None:
            continue
        done.add(m)
        used |= set(at)
        out.append((m, place))
    return [{"text": t, "at": round(p, 3)} for _m, (t, p) in sorted(out)]


def _place(text, line):
    """(the modifier with the values of a line, 0..1) or None if the numbers do not go together."""
    want = list(TOKEN.finditer(text))
    have = [float(n) for n in VALUE.findall(line)]
    if len(want) != len(have):
        return None
    parts, shown, last = [], "", 0
    for w, v in zip(want, have):
        if w[3] is not None:                # a number that is always the same
            if float(w[3]) != v:
                return None
            continue
        lo, hi = float(w[1]), float(w[2])
        if lo < 0 and re.search(rf"-\s*{re.escape(f'{v:g}')}(?!\d)", line):
            v = -v
        lo, hi = min(lo, hi), max(lo, hi)
        if hi == lo or not lo - 1e-6 <= v <= hi + 1e-6:
            return None
        parts.append((v - lo) / (hi - lo))
        shown += text[last:w.start()] + f"{v:g}"
        last = w.end()
    if not parts:
        return None
    at = sum(parts) / len(parts)
    return shown + text[last:], 1 - at if lower_is_better(text) else at


def quality(found):
    """0..1 over all the modifiers that vary, or None if none was read."""
    return round(sum(f["at"] for f in found) / len(found), 3) if found else None

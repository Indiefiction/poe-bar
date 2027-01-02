"""Reads what the game's Ritual window says besides its items: the Tribute in hand, the rerolls left,
whether one is deferring, which favours came back or are put off already, and what an item costs.

No GTK and no network here: a picture of the game window in, plain data out (used by gamewatch.py).
All distances are in cells of the window's grid, from its upper left corner. Measured at 2560 x 1280.

The head of the window: a red button with dice and the number of rerolls, a black bar with a skull and
"20,701 Tribute", a button with an hourglass. While one defers, the hourglass is red and the bar says
"20,701( -800 ) Tribute". At the end of an item's tooltip stands its cost, or while one defers:
  Future Discount: 275x Tribute      6 % of the original cost
  Deferral Fee: 14x Tribute          what goes beyond that
  Total Deferral Cost: 289x Tribute  both: what is paid now
"""
import re

import numpy as np

from . import tooltip
from .gamegrid import CELLS, sides

DICE = (0.93, -1.45, 2.13, -0.32)
ROLLS = (0.983, -0.741, 0.92)   # the number at the dice: from here on, as large as a cell's so much
BAR = (2.75, -1.22, 9.28, -0.32)
GLASS = (9.93, -1.45, 11.13, -0.32)
NUMBER = re.compile(r"\d[\d.,]*")
CHEAP = 20                      # nothing costs less: then the number was not read as a whole


def part(img, g, box):
    """The part of the picture there."""
    x0, y0, x1, y1 = box
    return img[max(0, round(g.y + y0 * g.u)):max(0, round(g.y + y1 * g.u)),
               max(0, round(g.x + x0 * g.u)):max(0, round(g.x + x1 * g.u))]


def number(text):
    """The first number in a text: "20,701( -800 )" -> 20701; None if it is not written like one."""
    m = NUMBER.search(text)
    if not m:
        return None
    s = m[0].rstrip(".,")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+|\d+", s):
        return int(re.sub(r"[.,]", "", s))
    return None


# --- the head of the window ---------------------------------------------------------------------------
def is_head(img, g):
    """Is this the head of a Ritual window, in plain sight? A black bar with light letters, and the
    red button at its left. Another window with as many rows has tabs or stone there."""
    bar, dice = part(img, g, BAR), part(img, g, DICE)
    if bar.size == 0 or dice.size == 0:
        return False
    v = bar.max(2)
    c = dice.reshape(-1, 3).mean(0)
    return bool(np.median(v) < 16 and np.percentile(v, 98) > 85 and c[0] > c[1] * 1.3 and c[0] > c[2] * 1.5)


def mode(img, g):
    """"defer" while the hourglass is red, else "buy"; None if something covers it."""
    c = part(img, g, GLASS)
    if c.size == 0:
        return None
    r, gr, b = c.reshape(-1, 3).mean(0)     # measured: 75, 19, 19 and 75, 61, 37 (under the mouse 100, 83, 50)
    if r < 55:
        return None
    return "defer" if r > 2.2 * gr else "buy" if 1.1 * gr < r < 1.45 * gr and gr > 1.4 * b else None


def written(bar):
    """Which pixels of the bar are letters: only if they change there is something new to read. The bar
    itself is never quite still."""
    v = bar.astype(np.int16)
    return (v.max(2) > 110) & (v[..., 0] <= v[..., 1] * 1.6)


def tribute(bar, u):
    """The Tribute in hand, or None. bar: that part of the picture; u: a cell's width."""
    bar = bar.astype(np.float32)
    v = bar.max(2)
    ink = np.clip((v - 52) / 95, 0, 1)
    ink[bar[..., 0] > bar[..., 1] * 1.6] = 0        # "( -800 )", in red: what would be paid
    on = ink > 0.35
    xs = np.flatnonzero(on.any(0))
    if not len(xs):
        return None
    # the skull stands before the number and is taller than any letter
    tall = np.zeros(on.shape[1], bool)
    for x in xs:
        ys = np.flatnonzero(on[:, x])
        tall[x] = ys[-1] - ys[0] > 0.50 * u
    skull = np.flatnonzero(tall)
    if len(skull):
        x = int(skull[-1]) + 1
        gap = np.flatnonzero(~on[:, x:].any(0))
        ink[:, :x + (int(gap[0]) if len(gap) else 0)] = 0
    for line in tooltip._text(ink, u):
        n = number(line)
        if n is not None:
            return n
    return None


def rerolls(img, g, labels):
    """The number at the dice, or None. It is written like the size of a stack."""
    x, y, k = ROLLS
    x, y, n = round(g.x + x * g.u), round(g.y + y * g.u), round(k * g.u)
    cell = img[max(0, y):y + n, max(0, x):x + n]
    if cell.shape[:2] != (n, n):
        return None
    red = float(part(img, g, DICE)[..., 0].mean())      # at times the button is dark, and the number with it
    cell = cell.astype(np.float32) * min(2.4, max(1.0, 82 / max(red, 1.0)))
    return labels.count(np.clip(cell, 0, 255).astype(np.uint8))


# --- the items ----------------------------------------------------------------------------------------
def frame(img, box, u):
    """The frame around a favour: "back" (golden: it was deferred before, or is about to be), "off"
    (grey: put off in this map already), or None. u: a cell's width."""
    x0, y0, x1, y1 = box
    a = sides(img[y0:y1, x0:x1], u)
    return "back" if a.count("gold") >= 3 else "off" if a.count("grey") >= 3 else None


def cost(img, bar):
    """What the end of a tooltip says: {"cost": n} or {"off": future discount, "pay": all that is paid
    now}, or None. bar: its title bar. Below that only the Tribute is written in light brown."""
    u = img.shape[0] / CELLS
    x0, _y0, x1, y1 = bar
    mid, half = (x0 + x1) / 2, min((x1 - x0) / 2, 3.6 * u)
    a = img[y1:min(img.shape[0], y1 + int(16 * u)), max(0, int(mid - half)):int(mid + half)].astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    brown = (r > 112) & (r - b > 18) & (r - b < 72) & (r >= g) & (r - g < 30) & (g >= b)
    rows = tooltip._runs(_near(brown.sum(1) > 0.10 * u, round(0.07 * u)), 0.14 * u)
    lines = []
    for y in rows:                          # one line, or three below each other; then comes the world
        if y[1] - y[0] > 0.36 * u or lines and not 0.36 * u < y[0] - lines[-1][0] < 0.49 * u:
            break
        lines.append(y)
        if len(lines) == 3:
            break
    if not lines:
        return None
    d = round(0.10 * u)
    a = a[max(0, lines[0][0] - d):lines[-1][1] + d].astype(np.float32)
    return said(tooltip._text(np.clip((a.max(2) - 62) / 85, 0, 1), u))


def _near(on, k):
    """True also where a gap of up to k is between two True."""
    out = on.copy()
    at = np.flatnonzero(on)
    for p, q in zip(at, at[1:]):
        if 1 < q - p <= k + 1:
            out[p:q] = True
    return out


def said(lines):
    """The same from the lines of text."""
    out = {}
    for i, line in enumerate(lines):
        t = line.lower()
        m = re.search(r"(\d[\d.,]*)\s*[x×]", t)
        n = number(m[1]) if m else None
        if n is None:
            continue
        if "discount" in t or "future" in t:
            out["off"] = n
        elif "total" in t:
            out["pay"] = n
        elif "fee" not in t and "deferral" not in t and i == len(lines) - 1:
            out["cost"] = n
    if "off" in out and "pay" in out:
        return {"off": out["off"], "pay": out["pay"]} if out["off"] * 0.5 <= out["pay"] <= out["off"] * 1.8 else None
    return {"cost": out["cost"]} if out.get("cost", 0) >= CHEAP else None

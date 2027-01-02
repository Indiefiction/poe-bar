"""Draws the pictures the stand-in game shows in the Windows test (test.ps1), and prices for them.

usage: fake-screen.py FOLDER WIDTH HEIGHT CACHE
  FOLDER/items.png    a stash and an inventory with goods in them
  FOLDER/remnant.png  the "Runeshape Combinations" list of a Verisium Remnant
  CACHE               the bar's cache folder: gets a price book and the goods' pictures
Everything is drawn here: no picture from the game."""
import json
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
from poe_bar import gamegrid, pricebook, runeshapes  # noqa: E402

out, W, H, cache = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
os.makedirs(out, exist_ok=True)
u = H / gamegrid.CELLS
rnd = np.random.default_rng(7)

# --- goods: coloured patches, each its own; they are worth 2, 1, 0.5 … Divine a piece
pictures = os.path.join(cache, "items")
os.makedirs(pictures, exist_ok=True)
goods = []
for i in range(12):
    a = np.asarray(Image.fromarray(rnd.integers(40, 255, (6, 6, 3), np.uint8)).resize((108, 108), Image.BICUBIC))
    alpha = Image.new("L", (108, 108), 0)
    ImageDraw.Draw(alpha).ellipse((12, 12, 96, 96), fill=255)
    pic = Image.fromarray(a).convert("RGBA")
    pic.putalpha(alpha)
    url = pricebook.HOSTS[0] + f"test/{i}.png"
    pic.save(os.path.join(pictures, os.path.basename(pricebook.picture(url))))
    goods.append({"name": f"Test Orb {i}", "group": "Currency", "image": url, "div": 2 / 2 ** i, "trend": 25,
                  "traded": 1000, "pic": pic})
now = time.time()
with open(os.path.join(cache, "pricebook.json"), "w", encoding="utf-8") as f:
    json.dump({"v": pricebook.VERSION, "league": "Test", "exalted": 400, "fetched": now + 3600, "uniques": now + 3600,
               "goods": [{k: v for k, v in g.items() if k != "pic"} for g in goods]}, f)

with open(gamegrid.GLYPHS, encoding="utf-8") as f:
    glyphs = json.load(f)


def write(img, text, x, y, k):
    """A number the way the game writes it, from the same characters the reader knows."""
    for c in text:
        a, b = glyphs["span"][c]
        pic = Image.fromarray(np.array(glyphs["digits"][c], np.uint8)[:, max(0, a - 1):b + 1])
        pic = pic.resize((max(1, round(pic.width * k)), round(pic.height * k)), Image.BICUBIC)
        img.paste(Image.merge("RGB", (pic, pic, pic)), (round(x), round(y)))
        x += pic.width


def window(img, mid, top, down, cols, rows, items):
    """A title plate and the grid below it. items: {(column, row): (good, count)}"""
    d = ImageDraw.Draw(img)
    d.rectangle((mid - 6.6 * u, top - 0.6 * u, mid + 6.6 * u, top + (down + rows + 0.5) * u), fill=(16, 16, 16))
    d.rectangle((mid - 2.2 * u, top, mid + 2.2 * u, top + 0.55 * u), fill=(170, 130, 70))
    x0, y0 = mid - 6 * u, top + down * u
    at = lambda c, r: (round(x0 + c * u), round(y0 + r * u))  # noqa: E731
    for (c, r), (good, n) in items.items():
        x, y = at(c, r)
        s = at(c + 1, r)[0] - x
        d.rectangle((x, y, x + s, y + s), fill=(12, 12, 46))
        pic = goods[good]["pic"].resize((s, s), Image.BICUBIC)
        img.paste(pic, (x, y), pic)
        write(img, str(n), x + 12 * u / 111, y + 6 * u / 111, u / 111)
    for c in range(cols + 1):
        d.line((*at(c, 0), *at(c, rows)), fill=(70, 58, 40))
    for r in range(rows + 1):
        d.line((*at(0, r), *at(cols, r)), fill=(70, 58, 40))


def ground():
    """Something dark that is not one colour."""
    a = rnd.integers(20, 60, (H // 40 + 1, W // 40 + 1, 3), np.uint8)
    return Image.fromarray(a).resize((W, H), Image.BICUBIC)


img = ground()
window(img, 6.9 * u, 1.1 * u, 1.297, 12, 12, {(0, 0): (0, 3), (4, 2): (3, 7), (11, 11): (9, 12)})
window(img, W - 6.9 * u, 1.1 * u, 10.12, 12, 5, {(2, 1): (1, 5), (7, 3): (6, 40)})
img.save(os.path.join(out, "items.png"))

# --- the list of a remnant: light rows with dark capitals, right-aligned
img = ground()
d = ImageDraw.Draw(img)
font = ImageFont.truetype(os.path.join(ROOT, "packaging", "fonts", sorted(
    f for f in os.listdir(os.path.join(ROOT, "packaging", "fonts")) if f.endswith(".ttf"))[0]), round(H * 0.0195))
shapes = [e for e in runeshapes.load() if not e["boon"]][:40:8]
for i, e in enumerate(shapes):
    y0 = round(H * (0.25 + i * 0.056))
    x0, x1, y1 = round(H * 0.16), round(H * 0.66), y0 + round(H * 0.043)
    d.rectangle((x0, y0, x1, y1), fill=(186, 172, 148))
    text = runeshapes.label(e).upper()
    d.text((x1 - H * 0.015 - d.textlength(text, font), y0 + H * 0.009), text, font=font, fill=(35, 28, 22))
img.save(os.path.join(out, "remnant.png"))
with open(os.path.join(out, "expected.json"), "w", encoding="utf-8") as f:
    json.dump({"remnant": [e["id"] for e in shapes]}, f)

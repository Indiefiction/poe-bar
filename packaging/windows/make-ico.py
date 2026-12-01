"""Write the app icon as .ico (PNG images inside) with the bar's own drawing code:
    make-ico.py OUT.ico"""
import io
import struct
import sys

import cairo

from poe_bar.gfx import draw_app_icon

SIZES = (16, 20, 24, 32, 40, 48, 64, 256)
images = []
for s in SIZES:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, s, s)
    draw_app_icon(cairo.Context(surf), s)
    buf = io.BytesIO()
    surf.write_to_png(buf)
    images.append((s, buf.getvalue()))

out = struct.pack("<HHH", 0, 1, len(images))
offset = 6 + 16 * len(images)
for s, data in images:
    out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
with open(sys.argv[1], "wb") as f:
    f.write(out + b"".join(d for _s, d in images))

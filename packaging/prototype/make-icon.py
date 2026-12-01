"""Write the prototype's icon as PNG:  make-icon.py OUT.png [SIZE]"""
import sys

import cairo

out, s = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 256
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, s, s)
cr = cairo.Context(surf)
r = s * 0.18
cr.new_sub_path()
for cx, cy, a0 in ((s - r, r, -1.5708), (s - r, s - r, 0), (r, s - r, 1.5708), (r, r, 3.1416)):
    cr.arc(cx, cy, r, a0, a0 + 1.5708)
cr.close_path()
cr.set_source_rgb(0.13, 0.14, 0.16)
cr.fill_preserve()
cr.set_source_rgb(0.78, 0.80, 0.83)
cr.set_line_width(max(1, s / 16))
cr.stroke()
cr.set_source_rgb(0.79, 0.60, 0.43)
cr.rectangle(s * 0.18, s * 0.62, s * 0.64, s * 0.18)
cr.fill()
surf.write_to_png(out)

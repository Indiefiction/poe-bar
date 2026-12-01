"""Write the app icon as PNG with the bar's own drawing code:  make-icon.py OUT.png SIZE"""
import sys

import cairo

from poe_bar.gfx import draw_app_icon

out, size = sys.argv[1], int(sys.argv[2])
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
draw_app_icon(cairo.Context(surf), size)
surf.write_to_png(out)

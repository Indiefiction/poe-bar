"""An X11 window that stands in for Path of Exile in tests.

usage: fake-game.py X Y WIDTH HEIGHT SECONDS
Sets _NET_WM_PID to its own pid and asks for the given position."""
import os
import sys
import time

from Xlib import X, Xatom, Xutil, display

x, y, w, h, secs = (int(a) for a in sys.argv[1:6])
d = display.Display()
s = d.screen()
win = s.root.create_window(x, y, w, h, 0, s.root_depth, X.InputOutput, X.CopyFromParent,
                           background_pixel=s.black_pixel, event_mask=X.StructureNotifyMask)
win.set_wm_name("Path of Exile (test)")
win.set_wm_class("pathofexile_x64steam.exe", "pathofexile_x64steam.exe")
win.set_wm_normal_hints(flags=Xutil.USPosition | Xutil.USSize, x=x, y=y, width=w, height=h)
win.change_property(d.intern_atom("_NET_WM_PID"), Xatom.CARDINAL, 32, [os.getpid()])
win.map()
d.sync()
time.sleep(0.5)
win.configure(x=x, y=y)
d.sync()
print("FAKEGAME", os.getpid(), flush=True)
time.sleep(secs)

"""Start PoE Bar in the Windows build (docks itself as an app bar, tray icon).

PoE-Bar.exe --watch gamewatch / remnantwatch: the bar starts itself like this to look at the game's
window in a process of its own (overlay.py). It writes to the bar what it saw, nothing else."""
import os
import sys

os.environ["POEBAR_EDITION"] = "windows"
# software rendering: works on every graphics driver, the bar is mostly static
os.environ.setdefault("GSK_RENDERER", "cairo")

if len(sys.argv) == 3 and sys.argv[1] == "--watch" and sys.argv[2] in ("gamewatch", "remnantwatch"):
    _dir = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "poe-bar")
    os.makedirs(_dir, exist_ok=True)
    sys.stderr = open(os.path.join(_dir, sys.argv[2] + ".log"), "w", encoding="utf-8", buffering=1)
    if sys.stdout is None:  # a program without a console: Python does not look for the pipe by itself
        import ctypes
        import msvcrt
        ctypes.windll.kernel32.GetStdHandle.restype = ctypes.c_void_p
        sys.stdout = os.fdopen(msvcrt.open_osfhandle(ctypes.windll.kernel32.GetStdHandle(-11), 0), "w")
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    import importlib
    try:
        importlib.import_module("poe_bar." + sys.argv[2]).main()
    except (KeyboardInterrupt, OSError) as e:  # the bar is gone
        print(repr(e), file=sys.stderr)
    except BaseException:
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
    sys.exit(0)

# no console in the windowed build: messages go to %LOCALAPPDATA%\poe-bar\poe-bar.log
if sys.stdout is None or sys.stderr is None:
    _dir = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "poe-bar")
    try:
        os.makedirs(_dir, exist_ok=True)
        _log = open(os.path.join(_dir, "poe-bar.log"), "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or _log
        sys.stderr = sys.stderr or _log
    except OSError:
        pass

from poe_bar.app import main  # noqa: E402

sys.exit(main())

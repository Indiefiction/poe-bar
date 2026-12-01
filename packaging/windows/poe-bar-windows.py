"""Start PoE Bar in the Windows build (docks itself as an app bar, tray icon)."""
import os
import sys

os.environ["POEBAR_EDITION"] = "windows"
# software rendering: works on every graphics driver, the bar is mostly static
os.environ.setdefault("GSK_RENDERER", "cairo")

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

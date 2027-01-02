"""Runs tesseract, the program that reads text in pictures (remnantwatch.py, tooltip.py).

From source it is the system's own; the Windows build brings it along, with its English data."""
import os
import shutil
import subprocess
import sys

BUNDLE = getattr(sys, "_MEIPASS", None)     # the folder of the Windows build's files
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0    # else a console flashes up over the game


APPDIR = os.environ.get("APPDIR")          # inside the AppImage: it brings tesseract and its English data


def program():
    """Its path, or None if it is not there."""
    if BUNDLE:
        path = os.path.join(BUNDLE, "tesseract.exe")
        if os.path.isfile(path):
            return path
    if APPDIR:
        for sub in ("bin", "shared/bin"):
            path = os.path.join(APPDIR, sub, "tesseract")
            if os.path.isfile(path):
                return path
    return shutil.which("tesseract")


def run(args, timeout, one_thread=False):
    """tesseract with these arguments -> what it wrote"""
    env = dict(os.environ)
    if one_thread:
        env["OMP_THREAD_LIMIT"] = "1"
    exe = program() or "tesseract"
    if BUNDLE and exe.startswith(BUNDLE):
        env["TESSDATA_PREFIX"] = os.path.join(BUNDLE, "tessdata")
    elif APPDIR and exe.startswith(APPDIR):
        env["TESSDATA_PREFIX"] = os.path.join(APPDIR, "share", "tessdata")
    return subprocess.run([exe] + args, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                          env=env, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW).stdout or ""

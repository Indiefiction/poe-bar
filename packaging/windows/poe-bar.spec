# PyInstaller spec for the Windows build. Run from the repository root:
#   pyinstaller --noconfirm packaging/windows/poe-bar.spec
# Result: dist/PoE-Bar/PoE-Bar.exe with everything next to it.
import os

ROOT = os.path.abspath(".")
PKG = os.path.join(ROOT, "src", "poe_bar")

datas = []
for sub in ("assets", "data", "kwin"):
    datas.append((os.path.join(PKG, sub), os.path.join("poe_bar", sub)))
datas.append((os.path.join(ROOT, "packaging", "fonts"), os.path.join("poe_bar", "fonts")))
datas.append((os.path.join(ROOT, "build", "windows", "licenses"), "licenses"))
# the self-update (src/poe_bar/selfupdate.py): the build's version and the helper that swaps the folders
datas.append((os.path.join(ROOT, "build", "windows", "version.txt"), "poe_bar"))
datas.append((os.path.join(ROOT, "packaging", "windows", "update.ps1"), "."))

# tesseract reads the text in the game's lists (src/poe_bar/ocr.py): the program and its English data
MINGW = os.environ.get("MINGW_PREFIX", "/ucrt64")
if MINGW.startswith("/"):       # a path of the MSYS2 shell: as Windows calls it
    import subprocess
    MINGW = subprocess.check_output(["cygpath", "-m", MINGW], text=True).strip()
datas.append((os.path.join(MINGW, "share", "tessdata", "eng.traineddata"), "tessdata"))
binaries = [(os.path.join(MINGW, "bin", "tesseract.exe"), ".")]

a = Analysis(
    [os.path.join(ROOT, "packaging", "windows", "poe-bar-windows.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=datas,
    binaries=binaries,
    hiddenimports=["poe_bar.win32", "poe_bar.tray_win", "poe_bar.customize", "poe_bar.settings", "poe_bar.editmode", "poe_bar.linkeditor",
                   "poe_bar.chatview", "poe_bar.twitch", "poe_bar.emotes", "cairo", "gi.repository.PangoCairo",
                   "gi.repository.Graphene", "gi.repository.GdkPixbuf",
                   # windows over the game, and the two processes that look at it (--watch)
                   "poe_bar.winover", "poe_bar.winbrowser", "poe_bar.wingrab", "poe_bar.gamewatch",
                   "poe_bar.remnantwatch", "poe_bar.ocr", "poe_bar.tooltip", "poe_bar.favours", "poe_bar.ritualplan",
                   "poe_bar.topview", "poe_bar.risers", "poe_bar.selfupdate", "poe_bar.holdview", "poe_bar.holding", "numpy", "PIL.Image",
                   "PIL.PngImagePlugin", "PIL.WebPImagePlugin", "PIL.JpegImagePlugin"],
    hooksconfig={"gi": {"module-versions": {"Gtk": "4.0", "Gdk": "4.0"},
                        "icons": ["Adwaita"], "themes": ["Adwaita"], "languages": ["en_US"]}},
    excludes=["tkinter", "Xlib"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PoE-Bar", console=False,
          icon=os.path.join(ROOT, "build", "windows", "poe-bar.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="PoE-Bar")
